"""Course member visibility and access through course creation and enrollment."""

import re
import tempfile
import unittest
from html import unescape
from pathlib import Path

from app import create_app
from app.models import create_user, get_db


class CourseMemberTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tempdir.cleanup)
        self.app = create_app({
            "TESTING": True,
            "SECRET_KEY": "course-members-test-secret",
            "DATABASE": str(Path(self.tempdir.name) / "test.sqlite3"),
        })
        with self.app.app_context():
            for name, role in (("teacher-a", "teacher"), ("teacher-b", "teacher"),
                               ("student-a", "student"), ("student-b", "student"),
                               ("student-other", "student"), ("outsider", "student")):
                create_user(name, "Test123", role)
        self.teacher_a = self.login("teacher-a")
        self.teacher_b = self.login("teacher-b")
        self.course_a, self.code_a = self.create_course(self.teacher_a, "Course A")
        self.course_b, self.code_b = self.create_course(self.teacher_b, "Course B")

    def token(self, client, path="/"):
        html = client.get(path).get_data(as_text=True)
        return re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)

    def login(self, username):
        client = self.app.test_client()
        response = client.post("/login", data={
            "username": username, "password": "Test123",
            "csrf_token": self.token(client, "/login"),
        })
        self.assertEqual(response.status_code, 302)
        return client

    def create_course(self, client, name):
        response = client.post("/courses/new", data={
            "name": name, "csrf_token": self.token(client),
        })
        self.assertEqual(response.status_code, 302)
        course_id = int(response.headers["Location"].split("/")[-1])
        with self.app.app_context():
            code = get_db().execute("SELECT code FROM courses WHERE id = ?",
                                    (course_id,)).fetchone()["code"]
        return course_id, code

    def join(self, client, code):
        return client.post("/courses/join", data={
            "code": code, "csrf_token": self.token(client),
        }, follow_redirects=True)

    def roster(self, client, course_id):
        response = client.get(f"/courses/{course_id}/members")
        self.assertEqual(response.status_code, 200)
        return [(unescape(name), role) for name, role in re.findall(
            r"<td>(.*?)</td>\s*<td>(.*?)</td>", response.get_data(as_text=True), re.S
        )]

    def test_each_course_has_entry_and_automatically_lists_its_creator(self):
        for client, course_id, name in ((self.teacher_a, self.course_a, "teacher-a"),
                                        (self.teacher_b, self.course_b, "teacher-b")):
            with self.subTest(course_id=course_id):
                detail = client.get(f"/courses/{course_id}").get_data(as_text=True)
                self.assertIn(f'href="/courses/{course_id}/members"', detail)
                html = client.get(f"/courses/{course_id}/members").get_data(as_text=True)
                self.assertIn(f'href="/courses/{course_id}"', html)
                self.assertEqual(self.roster(client, course_id), [(name, "教師")])

    def test_teacher_and_students_see_the_same_complete_roster_after_joining(self):
        student_a = self.login("student-a")
        student_b = self.login("student-b")
        self.assertEqual(self.join(student_a, self.code_a.lower()).status_code, 200)
        self.assertEqual(self.roster(self.teacher_a, self.course_a),
                         [("teacher-a", "教師"), ("student-a", "學生")])
        self.assertEqual(self.join(student_b, self.code_a).status_code, 200)
        expected = [("teacher-a", "教師"), ("student-a", "學生"), ("student-b", "學生")]
        for client in (self.teacher_a, student_a, student_b):
            self.assertEqual(self.roster(client, self.course_a), expected)

    def test_rosters_do_not_mix_members_from_other_courses(self):
        student_a = self.login("student-a")
        student_other = self.login("student-other")
        self.join(student_a, self.code_a)
        self.join(student_other, self.code_b)
        self.assertEqual(self.roster(self.teacher_a, self.course_a),
                         [("teacher-a", "教師"), ("student-a", "學生")])
        self.assertEqual(self.roster(student_a, self.course_a),
                         [("teacher-a", "教師"), ("student-a", "學生")])
        self.assertEqual(self.roster(self.teacher_b, self.course_b),
                         [("teacher-b", "教師"), ("student-other", "學生")])
        self.assertEqual(self.roster(student_other, self.course_b),
                         [("teacher-b", "教師"), ("student-other", "學生")])

    def test_unenrolled_students_and_other_teachers_cannot_open_roster(self):
        student_a = self.login("student-a")
        self.join(student_a, self.code_a)
        for client, course_id in ((self.login("outsider"), self.course_a),
                                  (student_a, self.course_b),
                                  (self.teacher_b, self.course_a),
                                  (self.teacher_a, self.course_b)):
            with self.subTest(course_id=course_id, client=client):
                response = client.get(f"/courses/{course_id}/members")
                self.assertEqual(response.status_code, 404)
                self.assertNotIn("teacher-a", response.get_data(as_text=True))
                self.assertNotIn("student-a", response.get_data(as_text=True))

    def test_login_required_and_missing_course(self):
        response = self.app.test_client().get(f"/courses/{self.course_a}/members")
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/login"))
        self.assertEqual(self.teacher_a.get("/courses/999999/members").status_code, 404)

    def test_invalid_code_and_repeat_join_do_not_add_extra_members(self):
        student = self.login("student-a")
        invalid = self.join(student, "INVALID")
        self.assertIn("找不到這個課碼", invalid.get_data(as_text=True))
        self.assertEqual(student.get(f"/courses/{self.course_a}/members").status_code, 404)
        self.assertEqual(self.roster(self.teacher_a, self.course_a), [("teacher-a", "教師")])
        self.join(student, self.code_a)
        repeat = self.join(student, self.code_a)
        self.assertIn("你已加入這門課程", repeat.get_data(as_text=True))
        self.assertEqual(self.roster(student, self.course_a),
                         [("teacher-a", "教師"), ("student-a", "學生")])
