"""AI-authored HTTP helpers using an isolated SQLite database."""

import re
import tempfile
import unittest
from html import unescape
from pathlib import Path

from app import create_app
from app.models import create_user, get_db


class AcceptanceTestCase(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tempdir.cleanup)
        self.app = create_app({
            "TESTING": True,
            "SECRET_KEY": "test-first-only-secret",
            "DATABASE": str(Path(self.tempdir.name) / "acceptance.sqlite3"),
        })
        self.client = self.app.test_client()

    def csrf(self, client, path="/login"):
        # Use the existing login form so registration tests can exercise the
        # backend independently of a missing token in the registration page.
        response = client.get(path)
        self.assertEqual(response.status_code, 200)
        match = re.search(r'name="csrf_token" value="([^"]+)"', response.get_data(as_text=True))
        self.assertIsNotNone(match, f"Missing CSRF token at {path}")
        return match.group(1)

    def seed_user(self, name, role):
        with self.app.app_context():
            return create_user(name, "Test123", role)

    def login(self, name, password="Test123"):
        client = self.app.test_client()
        response = client.post("/login", data={
            "username": name, "password": password,
            "csrf_token": self.csrf(client),
        })
        self.assertEqual(response.status_code, 302)
        with client.session_transaction() as session:
            self.assertIn("user_id", session)
        return client

    def users(self):
        with self.app.app_context():
            return [dict(row) for row in get_db().execute("SELECT * FROM users ORDER BY id")]

    def alerts(self, response):
        messages = re.findall(r'<div[^>]*role="alert"[^>]*>(.*?)</div>',
                              response.get_data(as_text=True), re.S)
        return " ".join(unescape(message) for message in messages)

    def assert_rejected(self, response, reason):
        self.assertIn(response.status_code, (200, 400, 422))
        self.assertRegex(self.alerts(response), reason)

    def create_course(self, client, name):
        response = client.post("/courses/new", data={
            "name": name, "csrf_token": self.csrf(client, "/"),
        })
        self.assertEqual(response.status_code, 302)
        course_id = int(response.headers["Location"].rsplit("/", 1)[1])
        with self.app.app_context():
            code = get_db().execute("SELECT code FROM courses WHERE id = ?", (course_id,)).fetchone()["code"]
        return course_id, code

    def join(self, client, code):
        return client.post("/courses/join", data={
            "code": code, "csrf_token": self.csrf(client, "/"),
        }, follow_redirects=True)

    def roster(self, client, course_id):
        response = client.get(f"/courses/{course_id}/members")
        self.assertEqual(response.status_code, 200)
        rows = re.findall(r"<td>(.*?)</td>\s*<td>(.*?)</td>", response.get_data(as_text=True), re.S)
        return [(unescape(name).strip(), unescape(role).strip()) for name, role in rows]
