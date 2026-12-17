"""AI-authored test-first draft for US-05; acceptance criteria supplied by the user."""

import re

from werkzeug.security import check_password_hash

from tests.agent.support import AcceptanceTestCase


class RegistrationAcceptanceTests(AcceptanceTestCase):
    def register(self, **changes):
        data = {
            "username": "new-user", "password": "Secret123",
            "confirm_password": "Secret123", "role": "student",
            "csrf_token": self.csrf(self.client),
        }
        for field, value in changes.items():
            if value is None:
                data.pop(field, None)
            else:
                data[field] = value
        return self.client.post("/register", data=data, follow_redirects=True)

    def test_ac01_home_and_login_have_registration_entry(self):
        for path in ("/", "/login"):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertIn('href="/register"', response.get_data(as_text=True))

    def test_ac02_ac03_form_has_fields_csrf_and_only_two_roles(self):
        response = self.client.get("/register")
        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        for field in ("username", "password", "confirm_password", "role"):
            self.assertIn(f'name="{field}"', html)
        self.assertEqual(re.findall(r'name="role"[^>]*value="([^"]+)"', html),
                         ["student", "teacher"])
        self.assertRegex(html, r'<input[^>]*type="hidden"[^>]*name="csrf_token"')
        self.assertRegex(html, r'<button[^>]*type="submit"[^>]*>註冊</button>')
        self.assertNotRegex(html, r'<button[^>]*disabled[^>]*>註冊</button>')

    def test_ac04_missing_empty_and_whitespace_fields_are_rejected(self):
        for field in ("username", "password", "confirm_password", "role"):
            for value in (None, "", " \t "):
                with self.subTest(field=field, value=value):
                    response = self.register(**{field: value})
                    self.assertEqual(self.users(), [])
                    self.assert_rejected(response, r"必填|空白|請.*(?:輸入|選擇)")

    def test_ac05_duplicate_username_is_rejected_without_overwriting_user(self):
        self.seed_user("existing-user", "student")
        original = self.users()
        response = self.register(username=" existing-user ", role="teacher")
        self.assertEqual(self.users(), original)
        self.assert_rejected(response, r"已存在|重複|已被使用")

    def test_ac06_confirmation_must_match(self):
        response = self.register(confirm_password="Different123")
        self.assertEqual(self.users(), [])
        self.assert_rejected(response, r"不一致|不相同|不符")
        html = response.get_data(as_text=True)
        self.assertNotIn('value="Secret123"', html)
        self.assertNotIn('value="Different123"', html)

    def test_ac07_invalid_passwords_are_rejected_on_backend(self):
        for password in ("a1234", "a" * 20 + "1", "abcdef", "123456", "!!!!!!", "中文測試12", "abcde１"):
            with self.subTest(password=password):
                response = self.register(password=password, confirm_password=password)
                self.assertEqual(self.users(), [])
                self.assert_rejected(response, r"密碼")

    def test_ac07_password_boundaries_are_accepted(self):
        for index, password in enumerate(("a12345", "A" * 19 + "1", "Ab1!@#")):
            with self.subTest(password=password):
                response = self.register(username=f"boundary-{index}", password=password,
                                         confirm_password=password)
                self.assertEqual(response.status_code, 200)
                self.assertRegex(self.alerts(response), r"註冊成功|帳號已建立")
                self.assertEqual(len(self.users()), index + 1)

    def test_ac08_ac09_both_roles_can_register_and_login(self):
        for role in ("student", "teacher"):
            with self.subTest(role=role):
                self.client = self.app.test_client()
                name = f"new-{role}"
                response = self.register(username=name, role=role)
                self.assertEqual(response.status_code, 200)
                self.assertRegex(self.alerts(response), r"註冊成功|帳號已建立")
                user = next((user for user in self.users() if user["username"] == name), None)
                self.assertIsNotNone(user)
                self.assertEqual(user["role"], role)
                client = self.login(name, "Secret123")
                self.assertEqual(client.get("/courses/new").status_code, 200 if role == "teacher" else 403)

    def test_ac10_tampered_roles_are_rejected_on_backend(self):
        for role in ("admin", "teacher ", "Teacher", "student,teacher", "管理員"):
            with self.subTest(role=role):
                response = self.register(role=role)
                self.assertEqual(self.users(), [])
                self.assert_rejected(response, r"身分|角色")

    def test_security_missing_or_invalid_csrf_is_rejected(self):
        for token in (None, "invalid-token"):
            with self.subTest(token=token):
                response = self.register(csrf_token=token)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(self.users(), [])

    def test_ac11_passwords_are_salted_hashes_and_support_login_verification(self):
        for name in ("hash-one", "hash-two"):
            response = self.register(username=name)
            self.assertEqual(response.status_code, 200)
        users = self.users()
        self.assertEqual(len(users), 2)
        for user in users:
            self.assertNotEqual(user["password_hash"], "Secret123")
            self.assertTrue(check_password_hash(user["password_hash"], "Secret123"))
            self.assertFalse(check_password_hash(user["password_hash"], "Wrong123"))
        self.assertNotEqual(users[0]["password_hash"], users[1]["password_hash"])
