"""Teachers editing and deleting assignments, through real requests."""

import io
import os
import re
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from app import create_app
from app.models import TAIPEI, create_user, get_db


def local(delta):
    """A datetime-local form value in Taiwan time, relative to now."""
    return (datetime.now(TAIPEI) + delta).strftime("%Y-%m-%dT%H:%M")


class AssignmentManagementTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tempdir.cleanup)
        self.uploads = Path(self.tempdir.name) / "uploads"
        self.app = create_app({
            "TESTING": True,
            "SECRET_KEY": "assignment-management-secret",
            "DATABASE": str(Path(self.tempdir.name) / "test.sqlite3"),
            "UPLOAD_FOLDER": str(self.uploads),
        })
        with self.app.app_context():
            for name, role in (("teacher-a", "teacher"), ("teacher-b", "teacher"),
                               ("student-a", "student"), ("outsider", "student")):
                create_user(name, "Test123", role)
        self.teacher = self.login("teacher-a")
        self.student = self.login("student-a")
        self.course_id = self.create_course(self.teacher, "軟體工程")
        self.join(self.student, self.course_id)
        self.url = self.create_assignment(self.teacher, self.course_id, "期中報告")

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

    def create_course(self, teacher, name):
        response = teacher.post("/courses/new", data={
            "name": name, "csrf_token": self.token(teacher),
        })
        return int(response.headers["Location"].split("/")[-1])

    def join(self, student, course_id):
        with self.app.app_context():
            code = get_db().execute(
                "SELECT code FROM courses WHERE id = ?", (course_id,)
            ).fetchone()["code"]
        student.post("/courses/join", data={"code": code, "csrf_token": self.token(student)})

    def create_assignment(self, teacher, course_id, title):
        teacher.post(f"/courses/{course_id}/assignments", data={
            "title": title, "description": "繳交 PDF 檔案", "due_at": local(timedelta(days=1)),
            "csrf_token": self.token(teacher),
        })
        with self.app.app_context():
            assignment_id = get_db().execute(
                "SELECT id FROM assignments WHERE course_id = ? AND title = ?", (course_id, title)
            ).fetchone()["id"]
        return f"/courses/{course_id}/assignments/{assignment_id}"

    def submit(self, url, content=b"report", filename="report.pdf"):
        return self.student.post(f"{url}/submission", data={
            "file": (io.BytesIO(content), filename), "csrf_token": self.token(self.student),
        }, content_type="multipart/form-data", follow_redirects=True).get_data(as_text=True)

    def grade(self, url, score):
        student_id = self.user_id("student-a")
        form = self.teacher.get(f"{url}/submissions/{student_id}/grade").get_data(as_text=True)
        stored_name = re.search(r'name="stored_name" value="([^"]+)"', form).group(1)
        self.teacher.post(f"{url}/submissions/{student_id}/grade", data={
            "score": score, "feedback": "", "stored_name": stored_name,
            "csrf_token": self.token(self.teacher),
        })

    def edit(self, title="期中報告", description="繳交 PDF 檔案", due_at=None, client=None,
             url=None):
        client = client or self.teacher
        return client.post(f"{url or self.url}/edit", data={
            "title": title, "description": description,
            "due_at": due_at if due_at is not None else local(timedelta(days=1)),
            "csrf_token": self.token(client),
        }, follow_redirects=True)

    def delete(self, client=None, url=None):
        client = client or self.teacher
        return client.post(f"{url or self.url}/delete", data={
            "csrf_token": self.token(client),
        }, follow_redirects=True)

    def user_id(self, username):
        with self.app.app_context():
            return get_db().execute(
                "SELECT id FROM users WHERE username = ?", (username,)
            ).fetchone()["id"]

    def rows(self, sql):
        with self.app.app_context():
            return [tuple(row) for row in get_db().execute(sql)]

    def assignment(self):
        return self.rows("SELECT id, title, description, due_at FROM assignments ORDER BY id")[0]

    def close_assignment(self):
        """Move the deadline into the past, which the edit form itself does not allow."""
        with self.app.app_context():
            db = get_db()
            db.execute("UPDATE assignments SET due_at = '2020-01-01 00:00:00'")
            db.commit()

    def test_teacher_edits_and_students_see_the_update(self):
        form = self.teacher.get(f"{self.url}/edit").get_data(as_text=True)
        self.assertIn('value="期中報告"', form)
        self.assertIn("繳交 PDF 檔案", form)
        self.assertIn(f'value="{local(timedelta(days=1))[:10]}', form)

        self.submit(self.url)
        self.grade(self.url, "88")
        new_due = local(timedelta(days=3))
        html = self.edit("期末報告", "改交 zip 檔案", new_due).get_data(as_text=True)
        self.assertIn("作業已更新", html)
        self.assertIn("期末報告", html)

        due_text = new_due.replace("T", " ") + "（台灣時間）"
        for page in (self.student.get(self.url), self.student.get(f"/courses/{self.course_id}")):
            text = page.get_data(as_text=True)
            for expected in ("期末報告", "改交 zip 檔案", due_text):
                self.assertIn(expected, text)
            self.assertNotIn("期中報告", text)
        student_page = self.student.get(self.url).get_data(as_text=True)
        self.assertIn("report.pdf", student_page)
        self.assertIn("成績：88", student_page)
        self.assertEqual(len(self.rows("SELECT * FROM submissions")), 1)
        self.assertEqual(self.rows("SELECT score FROM grades"), [(88,)])

    def test_invalid_edits_are_rejected_and_keep_the_input(self):
        before = self.assignment()
        cases = (
            ("   ", local(timedelta(days=2)), "作業標題與截止時間不可空白"),
            ("新標題", "", "作業標題與截止時間不可空白"),
            ("新標題", local(timedelta(hours=-1)), "截止時間不可早於現在"),
            ("新標題", "明天", "截止時間格式不正確"),
        )
        for title, due_at, message in cases:
            with self.subTest(message=message, due_at=due_at):
                html = self.edit(title, "保留這段說明", due_at).get_data(as_text=True)
                self.assertIn(message, html)
                self.assertIn("保留這段說明", html)
                self.assertIn(f'value="{due_at}"', html)
                self.assertNotIn("作業已更新", html)
                self.assertEqual(self.assignment(), before)

    def test_closed_assignment_text_can_be_fixed_without_moving_the_deadline(self):
        self.close_assignment()
        form = self.teacher.get(f"{self.url}/edit").get_data(as_text=True)
        self.assertIn('value="2020-01-01T08:00"', form)

        html = self.edit("期中報告", "修正錯字", "2020-01-01T08:00").get_data(as_text=True)
        self.assertIn("作業已更新", html)
        self.assertEqual(self.assignment()[2:], ("修正錯字", "2020-01-01 00:00:00"))
        self.assertIn("已截止", self.student.get(self.url).get_data(as_text=True))

        html = self.edit("期中報告", "修正錯字", "2020-01-02T08:00").get_data(as_text=True)
        self.assertIn("截止時間不可早於現在", html)
        self.assertEqual(self.assignment()[3], "2020-01-01 00:00:00")

    def test_extending_the_deadline_reopens_submission(self):
        self.close_assignment()
        self.assertIn("已截止", self.submit(self.url))
        self.assertEqual(self.rows("SELECT * FROM submissions"), [])

        self.edit(due_at=local(timedelta(days=2)))
        page = self.student.get(self.url).get_data(as_text=True)
        self.assertNotIn("已截止", page)
        self.assertIn('name="file"', page)
        self.assertIn("已繳交", self.submit(self.url))
        self.assertEqual(len(self.rows("SELECT * FROM submissions")), 1)

    def test_delete_asks_for_confirmation_first(self):
        self.submit(self.url)
        page = self.teacher.get(f"{self.url}/delete")
        self.assertEqual(page.status_code, 200)
        html = page.get_data(as_text=True)
        for text in ("確定要刪除「期中報告」嗎？", "1 份作業檔案", "確定刪除", "取消"):
            self.assertIn(text, html)
        self.assertEqual(len(self.rows("SELECT * FROM assignments")), 1)

        detail = self.teacher.get(self.url).get_data(as_text=True)
        self.assertIn(f'href="{self.url}/delete"', detail)
        self.assertIn(f'href="{self.url}/edit"', detail)

        html = self.delete().get_data(as_text=True)
        self.assertIn("作業已刪除", html)
        self.assertIn("尚無作業", html)
        self.assertNotIn("期中報告", html)
        self.assertNotIn("期中報告", self.student.get(f"/courses/{self.course_id}").get_data(as_text=True))

    def test_delete_removes_files_grades_and_submissions_of_that_assignment_only(self):
        other_url = self.create_assignment(self.teacher, self.course_id, "期末報告")
        self.submit(self.url, b"midterm", "midterm.pdf")
        self.submit(other_url, b"final", "final.pdf")
        self.grade(self.url, "70")
        self.grade(other_url, "90")
        self.assertEqual(len(os.listdir(self.uploads)), 2)

        self.delete()
        other_id = int(other_url.rsplit("/", 1)[-1])
        self.assertEqual(self.rows("SELECT id FROM assignments"), [(other_id,)])
        self.assertEqual(self.rows("SELECT assignment_id FROM submissions"), [(other_id,)])
        self.assertEqual(self.rows("SELECT score FROM grades"), [(90,)])
        remaining = os.listdir(self.uploads)
        self.assertEqual(len(remaining), 1)
        self.assertEqual((self.uploads / remaining[0]).read_bytes(), b"final")
        self.assertIn("成績：90", self.student.get(other_url).get_data(as_text=True))

    def test_deleted_assignment_cannot_be_opened(self):
        self.submit(self.url)
        student_id = self.user_id("student-a")
        self.delete()
        teacher_paths = (
            self.url, f"{self.url}/edit", f"{self.url}/delete",
            f"{self.url}/submissions/{student_id}", f"{self.url}/submissions/{student_id}/grade",
        )
        for path in teacher_paths:
            with self.subTest(path=path):
                self.assertEqual(self.teacher.get(path).status_code, 404)
        for path in (self.url, f"{self.url}/submission"):
            with self.subTest(path=path):
                self.assertEqual(self.student.get(path).status_code, 404)
        self.assertEqual(self.edit().status_code, 404)
        self.assertEqual(self.delete().status_code, 404)

    def test_students_cannot_edit_or_delete(self):
        self.submit(self.url)
        before = self.assignment()
        detail = self.student.get(self.url).get_data(as_text=True)
        self.assertNotIn("修改作業", detail)
        self.assertNotIn("刪除作業", detail)
        for path in (f"{self.url}/edit", f"{self.url}/delete"):
            with self.subTest(path=path):
                self.assertEqual(self.student.get(path).status_code, 403)
        self.assertEqual(self.edit("學生改的", client=self.student).status_code, 403)
        self.assertEqual(self.delete(client=self.student).status_code, 403)
        self.assertEqual(self.assignment(), before)
        self.assertEqual(len(self.rows("SELECT * FROM submissions")), 1)

    def test_access_is_limited_to_the_course_teacher(self):
        before = self.assignment()
        other_teacher = self.login("teacher-b")
        outsider = self.login("outsider")
        for client, status in ((other_teacher, 404), (outsider, 403)):
            for path in (f"{self.url}/edit", f"{self.url}/delete"):
                self.assertEqual(client.get(path).status_code, status)
            self.assertEqual(self.edit("別人改的", client=client).status_code, status)
            self.assertEqual(self.delete(client=client).status_code, status)

        anonymous = self.app.test_client()
        for path in (f"{self.url}/edit", f"{self.url}/delete"):
            response = anonymous.get(path)
            self.assertEqual(response.status_code, 302)
            self.assertTrue(response.headers["Location"].endswith("/login"))

        other_course = self.create_course(other_teacher, "別的課程")
        mixed = self.url.replace(f"/courses/{self.course_id}/", f"/courses/{other_course}/")
        self.assertEqual(other_teacher.get(f"{mixed}/edit").status_code, 404)
        self.assertEqual(self.edit("混用網址", client=other_teacher, url=mixed).status_code, 404)
        self.assertEqual(self.delete(client=other_teacher, url=mixed).status_code, 404)
        self.assertEqual(self.assignment(), before)

    def test_edit_and_delete_require_csrf(self):
        before = self.assignment()
        for path, data in ((f"{self.url}/edit", {"title": "沒有 token"}), (f"{self.url}/delete", {})):
            with self.subTest(path=path):
                response = self.teacher.post(path, data={**data, "csrf_token": "invalid"})
                self.assertEqual(response.status_code, 400)
        self.assertEqual(self.assignment(), before)
