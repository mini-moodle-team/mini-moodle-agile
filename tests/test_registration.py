"""Registration acceptance checks using real requests and an isolated database."""

import re
import tempfile
import unittest
from pathlib import Path

from werkzeug.security import check_password_hash

from app import create_app
from app.models import get_db


class RegistrationTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tempdir.cleanup)
        self.app = create_app({
            "TESTING": True,
            "SECRET_KEY": "registration-test-secret",
            "DATABASE": str(Path(self.tempdir.name) / "test.sqlite3"),
        })
        self.client = self.app.test_client()

    def token(self, path):
        html = self.client.get(path).get_data(as_text=True)
        return re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)

    def register(self, **changes):
        data = {
            "username": "new-user",
            "password": "Secret123",
            "confirm_password": "Secret123",
            "role": "student",
            "csrf_token": self.token("/register"),
        }
        data.update(changes)
        return self.client.post("/register", data=data, follow_redirects=True)

    def users(self):
        with self.app.app_context():
            return get_db().execute("SELECT * FROM users ORDER BY id").fetchall()

    def test_entry_points_and_form(self):
        for path in ("/", "/login"):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertIn('href="/register"', response.get_data(as_text=True))
        response = self.client.get("/register")
        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        for name in ("username", "password", "confirm_password", "role"):
            self.assertIn(f'name="{name}"', html)
        self.assertEqual(re.findall(r'name="role"[^>]*value="([^"]+)"', html),
                         ["student", "teacher"])
        self.assertIn('type="submit">註冊</button>', html)

    def test_student_and_teacher_can_register_and_login(self):
        for role in ("student", "teacher"):
            with self.subTest(role=role):
                self.client = self.app.test_client()
                response = self.register(username=f"new-{role}", role=role)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.request.path, "/login")
                self.assertIn("註冊成功，請登入", response.get_data(as_text=True))
                user = self.users()[-1]
                self.assertEqual(user["username"], f"new-{role}")
                self.assertEqual(user["role"], role)
                self.assertNotEqual(user["password_hash"], "Secret123")
                self.assertTrue(check_password_hash(user["password_hash"], "Secret123"))
                self.assertFalse(check_password_hash(user["password_hash"], "wrong"))
                login = self.client.post("/login", data={
                    "username": f"new-{role}", "password": "Secret123",
                    "csrf_token": self.token("/login"),
                }, follow_redirects=True)
                self.assertEqual(login.request.path, "/")
                with self.client.session_transaction() as session:
                    self.assertEqual(session["user_id"], user["id"])
                self.assertEqual(self.client.get("/courses/new").status_code,
                                 200 if role == "teacher" else 403)

    def test_required_fields_cannot_be_missing_empty_or_whitespace(self):
        for field in ("username", "password", "confirm_password", "role"):
            for value in (None, "", "   ", "\t\n"):
                with self.subTest(field=field, value=value):
                    response = self.register(**{field: value})
                    self.assertEqual(response.status_code, 200)
                    self.assertIn("所有欄位皆為必填", response.get_data(as_text=True))
                    self.assertEqual(len(self.users()), 0)

    def test_duplicate_username_is_rejected_without_changing_original(self):
        self.register()
        original = dict(self.users()[0])
        response = self.register(username="  new-user  ", role="teacher")
        self.assertIn("使用者名稱已存在", response.get_data(as_text=True))
        self.assertEqual([dict(user) for user in self.users()], [original])
        self.assertIn("註冊成功", self.register(username="another-user").get_data(as_text=True))

    def test_password_confirmation_must_match(self):
        response = self.register(confirm_password="Different123")
        html = response.get_data(as_text=True)
        self.assertIn("密碼與確認密碼不一致", html)
        self.assertIn('value="new-user"', html)
        self.assertIn('value="student" checked', html)
        self.assertNotIn("Secret123", html)
        self.assertNotIn("Different123", html)
        self.assertEqual(len(self.users()), 0)

    def test_password_length_and_ascii_letter_and_digit_are_required(self):
        for password in ("a1234", "a" * 20 + "1", "abcdef", "123456",
                         "!!!!!!", "中文測試12", "abcde１"):
            with self.subTest(password=password):
                response = self.register(password=password, confirm_password=password)
                self.assertIn("密碼須為 6–20 位", response.get_data(as_text=True))
                self.assertEqual(len(self.users()), 0)
        for index, password in enumerate(("a12345", "A" * 19 + "1", "Ab1!@#")):
            with self.subTest(password=password):
                response = self.register(username=f"boundary-{index}",
                                         password=password, confirm_password=password)
                self.assertIn("註冊成功", response.get_data(as_text=True))
        self.assertEqual(len(self.users()), 3)

    def test_tampered_roles_are_rejected_on_server(self):
        for role in ("admin", "Teacher", "teacher ", "student,teacher", "管理員"):
            with self.subTest(role=role):
                response = self.register(role=role)
                self.assertIn("身分只能選擇學生或教師", response.get_data(as_text=True))
                self.assertEqual(len(self.users()), 0)

    def test_registration_requires_csrf(self):
        for token in (None, "invalid-token"):
            with self.subTest(token=token):
                response = self.register(csrf_token=token)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(len(self.users()), 0)

    def test_logged_in_users_are_redirected_and_cannot_create_another_account(self):
        for role in ("student", "teacher"):
            with self.subTest(role=role):
                self.client = self.app.test_client()
                username = f"existing-{role}"
                self.register(username=username, role=role)
                login = self.client.post("/login", data={
                    "username": username, "password": "Secret123",
                    "csrf_token": self.token("/login"),
                })
                self.assertEqual(login.status_code, 302)
                with self.client.session_transaction() as session:
                    user_id = session["user_id"]
                before = [dict(user) for user in self.users()]
                get_response = self.client.get("/register")
                self.assertEqual(get_response.status_code, 302)
                self.assertEqual(get_response.headers["Location"], "/")
                post_response = self.client.post("/register", data={
                    "username": "unexpected-account", "password": "Secret123",
                    "confirm_password": "Secret123", "role": "teacher",
                    "csrf_token": self.token("/"),
                })
                self.assertEqual(post_response.status_code, 302)
                self.assertEqual(post_response.headers["Location"], "/")
                self.assertEqual([dict(user) for user in self.users()], before)
                with self.client.session_transaction() as session:
                    self.assertEqual(session["user_id"], user_id)
