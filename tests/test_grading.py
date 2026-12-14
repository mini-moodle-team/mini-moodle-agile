"""Teacher grading and student feedback visibility through real requests."""

import io
import re
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from html import unescape
from pathlib import Path

from app import create_app
from app.models import create_user, get_db


class GradingTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tempdir.cleanup)
        self.app = create_app({
            "TESTING": True,
            "SECRET_KEY": "grading-test-secret",
            "DATABASE": str(Path(self.tempdir.name) / "test.sqlite3"),
            "UPLOAD_FOLDER": str(Path(self.tempdir.name) / "uploads"),
        })
        self.ids = {}
        with self.app.app_context():
            for name, role in (("teacher-a", "teacher"), ("teacher-b", "teacher"),
                               ("student-a", "student"), ("student-b", "student"),
                               ("outsider", "student")):
                self.ids[name] = create_user(name, "Test123", role)
        self.teacher = self.login("teacher-a")
        self.other_teacher = self.login("teacher-b")
        self.student_a = self.login("student-a")
        self.student_b = self.login("student-b")
        self.course_id, self.url = self.create_assignment(
            self.teacher, "期中報告", (self.student_a, self.student_b)
        )

    def token(self, client):
        html = client.get("/").get_data(as_text=True)
        return re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)

    def login(self, username):
        client = self.app.test_client()
        html = client.get("/login").get_data(as_text=True)
        token = re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)
        response = client.post("/login", data={
            "username": username, "password": "Test123", "csrf_token": token,
        })
        self.assertEqual(response.status_code, 302)
        return client

    def create_assignment(self, teacher, title, students):
        response = teacher.post("/courses/new", data={
            "name": f"{title}課程", "csrf_token": self.token(teacher),
        })
        course_id = int(response.headers["Location"].split("/")[-1])
        due_at = datetime.now(timezone(timedelta(hours=8))) + timedelta(days=1)
        teacher.post(f"/courses/{course_id}/assignments", data={
            "title": title, "description": "繳交 PDF 檔案",
            "due_at": due_at.strftime("%Y-%m-%dT%H:%M"), "csrf_token": self.token(teacher),
        })
        with self.app.app_context():
            db = get_db()
            code = db.execute("SELECT code FROM courses WHERE id = ?", (course_id,)).fetchone()["code"]
            assignment_id = db.execute(
                "SELECT id FROM assignments WHERE course_id = ?", (course_id,)
            ).fetchone()["id"]
        for student in students:
            student.post("/courses/join", data={"code": code, "csrf_token": self.token(student)})
        return course_id, f"/courses/{course_id}/assignments/{assignment_id}"

    def submit(self, client, content, filename):
        response = client.post(f"{self.url}/submission", data={
            "file": (io.BytesIO(content), filename), "csrf_token": self.token(client),
        }, content_type="multipart/form-data", follow_redirects=True)
        self.assertIn("已繳交", response.get_data(as_text=True))

    def grade_url(self, student="student-a"):
        return f"{self.url}/submissions/{self.ids[student]}/grade"

    def stored_name(self, student="student-a"):
        html = self.teacher.get(self.grade_url(student)).get_data(as_text=True)
        return re.search(r'name="stored_name" value="([^"]+)"', html).group(1)

    def grade(self, score, feedback="", student="student-a", stored_name=None, client=None):
        client = client or self.teacher
        return client.post(self.grade_url(student), data={
            "score": score, "feedback": feedback,
            "stored_name": stored_name or self.stored_name(student),
            "csrf_token": self.token(client),
        }, follow_redirects=True)

    def grades(self):
        with self.app.app_context():
            return [dict(row) for row in get_db().execute("SELECT * FROM grades ORDER BY submission_id")]

    def roster(self):
        """Table rows as plain text, keyed by username."""
        html = self.teacher.get(self.url).get_data(as_text=True)
        rows = {}
        for row in re.findall(r"<tr>(.*?)</tr>", html, re.S):
            cells = [unescape(re.sub(r"<[^>]+>", "", cell)).strip()
                     for cell in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
            if cells:
                rows[cells[0]] = cells[1:]
        return rows

    def course_page(self, client=None):
        return (client or self.teacher).get(f"/courses/{self.course_id}").get_data(as_text=True)

    def test_teacher_sees_assignment_list_with_submission_progress(self):
        html = self.course_page()
        for text in ("期中報告", "繳交 PDF 檔案", "截止：", "已繳交 0／2 人", "待批改 0 份"):
            self.assertIn(text, html)
        self.submit(self.student_a, b"a", "a.pdf")
        self.assertIn("已繳交 1／2 人｜待批改 1 份", self.course_page())
        self.grade("80")
        self.assertIn("已繳交 1／2 人｜待批改 0 份", self.course_page())
        self.assertNotIn("待批改", self.course_page(self.student_a))

    def test_teacher_sees_status_and_time_of_every_enrolled_student(self):
        self.submit(self.student_a, b"a", "a.pdf")
        rows = self.roster()
        self.assertEqual(set(rows), {"student-a", "student-b"})
        self.assertEqual(rows["student-a"][0], "已繳交")
        self.assertRegex(rows["student-a"][1], r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}（台灣時間）$")
        self.assertEqual(rows["student-a"][2:], ["a.pdf", "待批改", "", "批改"])
        self.assertEqual(rows["student-b"], ["未繳交", "", "", "", "", ""])

    def test_teacher_downloads_the_latest_file(self):
        self.submit(self.student_a, b"first", "v1.pdf")
        self.submit(self.student_a, b"second", "第二版.txt")
        response = self.teacher.get(f"{self.url}/submissions/{self.ids['student-a']}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, b"second")
        self.assertIn("attachment", response.headers["Content-Disposition"])
        response.close()

    def test_grade_and_feedback_are_saved_and_can_be_revised(self):
        self.submit(self.student_a, b"a", "a.pdf")
        html = self.grade("0", "  請補上參考文獻\n<b>第二章</b>  ").get_data(as_text=True)
        self.assertIn("批改結果已儲存", html)
        self.assertEqual(self.roster()["student-a"][3:], ["已批改", "0", "修改"])
        self.assertEqual(self.grades()[0]["feedback"], "請補上參考文獻\n<b>第二章</b>")

        form = self.teacher.get(self.grade_url()).get_data(as_text=True)
        self.assertIn('value="0"', form)
        self.assertIn("請補上參考文獻", form)
        self.grade("100", "")
        self.assertEqual(len(self.grades()), 1)
        self.assertEqual((self.grades()[0]["score"], self.grades()[0]["feedback"]), (100, ""))

    def test_student_sees_only_their_own_result(self):
        self.submit(self.student_a, b"a", "a.pdf")
        self.submit(self.student_b, b"b", "b.pdf")
        self.assertIn("待批改", self.student_a.get(self.url).get_data(as_text=True))
        self.grade("87", "A 的回饋 <script>")
        own = self.student_a.get(self.url).get_data(as_text=True)
        for text in ("已批改", "成績：87", "A 的回饋 &lt;script&gt;", "批改時間："):
            self.assertIn(text, own)
        other = self.student_b.get(self.url).get_data(as_text=True)
        self.assertIn("待批改", other)
        for text in ("成績：", "A 的回饋", "a.pdf", "student-a", "學生繳交情況"):
            self.assertNotIn(text, other)
        for client in (self.student_a, self.student_b):
            for path in (self.grade_url(), f"{self.url}/submissions/{self.ids['student-a']}"):
                self.assertEqual(client.get(path).status_code, 403)
            response = self.grade("100", client=client)
            self.assertEqual(response.status_code, 403)
        self.assertEqual(self.grades()[0]["score"], 87)

    def test_resubmission_drops_the_old_grade(self):
        self.submit(self.student_a, b"first", "v1.pdf")
        self.grade("60", "舊回饋")
        self.submit(self.student_a, b"second", "v2.pdf")
        self.assertEqual(self.roster()["student-a"][2:], ["v2.pdf", "待批改", "", "批改"])
        student_html = self.student_a.get(self.url).get_data(as_text=True)
        self.assertIn("待批改", student_html)
        self.assertNotIn("成績：", student_html)
        self.assertNotIn("舊回饋", student_html)
        self.assertNotIn("舊回饋", self.teacher.get(self.grade_url()).get_data(as_text=True))
        self.grade("90", "新回饋")
        self.assertEqual([(row["score"], row["feedback"]) for row in self.grades()], [(90, "新回饋")])

    def test_grading_a_replaced_file_is_rejected_and_keeps_the_input(self):
        self.submit(self.student_a, b"first", "v1.pdf")
        old_version = self.stored_name()
        self.submit(self.student_a, b"second", "v2.pdf")
        html = self.grade("75", "針對第一版", stored_name=old_version).get_data(as_text=True)
        self.assertIn("學生已重新繳交，請查看最新檔案後再批改", html)
        self.assertIn('value="75"', html)
        self.assertIn("針對第一版", html)
        self.assertIn("v2.pdf", html)
        self.assertEqual(self.grades(), [])

    def test_unsubmitted_student_cannot_be_graded(self):
        self.submit(self.student_a, b"a", "a.pdf")
        version = self.stored_name()
        for student in ("student-b", "outsider"):
            with self.subTest(student=student):
                self.assertEqual(self.teacher.get(self.grade_url(student)).status_code, 404)
                self.assertEqual(
                    self.grade("90", student=student, stored_name=version).status_code, 404
                )
        self.assertEqual(self.grades(), [])
        self.assertEqual(self.roster()["student-b"][0], "未繳交")

    def test_invalid_scores_are_rejected_without_changing_the_saved_grade(self):
        self.submit(self.student_a, b"a", "a.pdf")
        invalid = ("", "   ", "-1", "101", "85.5", "abc", "nan", "9" * 5000)
        for score in invalid:
            with self.subTest(score=score[:10]):
                html = self.grade(score, "保留這段").get_data(as_text=True)
                self.assertIn("成績須為 0–100 的整數", html)
                self.assertIn("保留這段", html)
                self.assertEqual(self.grades(), [])
        self.grade("70", "原本的回饋")
        saved = self.grades()
        for score in invalid:
            with self.subTest(score=score[:10], regrade=True):
                self.grade(score, "不應儲存")
                self.assertEqual(self.grades(), saved)

    def test_score_range_follows_the_configuration(self):
        self.app.config.update(SCORE_MIN=1, SCORE_MAX=10)
        self.submit(self.student_a, b"a", "a.pdf")
        for score in ("0", "11"):
            self.assertIn("成績須為 1–10 的整數", self.grade(score).get_data(as_text=True))
        self.assertIn("批改結果已儲存", self.grade("10").get_data(as_text=True))

    def test_access_is_limited_to_the_course_teacher(self):
        self.submit(self.student_a, b"a", "a.pdf")
        version = self.stored_name()
        download = f"{self.url}/submissions/{self.ids['student-a']}"
        for client, get_status in ((self.other_teacher, 404), (self.login("outsider"), 403)):
            self.assertEqual(client.get(self.url).status_code, 404)
            self.assertEqual(client.get(download).status_code, get_status)
            self.assertEqual(client.get(self.grade_url()).status_code, get_status)
            self.assertEqual(
                self.grade("1", stored_name=version, client=client).status_code, get_status
            )
        anonymous = self.app.test_client()
        for path in (download, self.grade_url()):
            response = anonymous.get(path)
            self.assertEqual(response.status_code, 302)
            self.assertTrue(response.headers["Location"].endswith("/login"))

        other_course, _url = self.create_assignment(self.other_teacher, "別的作業", ())
        mixed = self.url.replace(f"/courses/{self.course_id}/", f"/courses/{other_course}/")
        path = f"{mixed}/submissions/{self.ids['student-a']}"
        self.assertEqual(self.other_teacher.get(path).status_code, 404)
        self.assertEqual(self.other_teacher.get(f"{path}/grade").status_code, 404)
        self.assertEqual(self.grades(), [])

    def test_grading_requires_csrf(self):
        self.submit(self.student_a, b"a", "a.pdf")
        response = self.teacher.post(self.grade_url(), data={
            "score": "90", "stored_name": self.stored_name(), "csrf_token": "invalid",
        })
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.grades(), [])
