
import re
import tempfile
import unittest
from pathlib import Path

from app import create_app
from app.models import create_user, get_db
from app.routes.auth import is_valid_password

GOOD_PASSWORD  = "abc123"
LOGIN_ERROR    = "使用者名稱或密碼錯誤"
STRENGTH_ERROR = "密碼須為 6–20 位，至少包含一個英文字母與一個數字"


def make_password(length):
    """產生指定長度、含英文與數字的密碼，確保只有「長度」這個條件不合格。"""
    return ("a1" * length)[:length]


class OddInputTests(unittest.TestCase):

    # ---------- helpers ----------

    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tempdir.cleanup)
        self.app = create_app({
            "TESTING": True,
            "SECRET_KEY": "odd-input-test-secret",
            "DATABASE": str(Path(self.tempdir.name) / "test.sqlite3"),
        })
        self.client = self.app.test_client()

    def csrf(self, path):
        html = self.client.get(path).get_data(as_text=True)
        return re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)

    def register(self, username, password, confirm=None, role="student"):
        return self.client.post("/register", data={
            "username": username,
            "password": password,
            "confirm_password": password if confirm is None else confirm,
            "role": role,
            "csrf_token": self.csrf("/register"),
        })

    def login(self, username, password):
        return self.client.post("/login", data={
            "username": username,
            "password": password,
            "csrf_token": self.csrf("/login"),
        })

    def body(self, resp):
        return resp.get_data(as_text=True)

    def user_count(self):
        with self.app.app_context():
            return get_db().execute("SELECT COUNT(*) FROM users").fetchone()[0]

    def add_user(self, username, password, role="student"):
        """直接寫進資料庫，略過註冊表單的驗證。"""
        with self.app.app_context():
            create_user(username, password, role)

    # =====================================================================
    # 一、超長輸入
    # =====================================================================

    def test_is_valid_password_rejects_overlong(self):
        for length in [21, 100, 10_000, 1_000_000]:
            with self.subTest(length=length):
                assert not is_valid_password(make_password(length))

    def test_register_rejects_overlong_password(self):
        for length in [21, 1_000, 100_000]:
            with self.subTest(length=length):
                resp = self.register("alice", make_password(length))
                assert resp.status_code == 200
                assert STRENGTH_ERROR in self.body(resp)
                assert self.user_count() == 0

    def test_login_with_overlong_password_fails_cleanly(self):
        # 登入沒有長度檢查，超長密碼會直接拿去比對雜湊；要確認不會 500
        self.add_user("alice", GOOD_PASSWORD)
        for length in [21, 10_000, 1_000_000]:
            with self.subTest(length=length):
                resp = self.login("alice", "a" * length)
                assert resp.status_code == 200
                assert LOGIN_ERROR in self.body(resp)

    def test_length_counts_characters_not_bytes(self):
        pw = "a1" + "🤡" * 18            # 20 個字元，但 UTF-8 是 74 bytes
        assert len(pw) == 20 and len(pw.encode()) == 74
        assert self.register("alice", pw).status_code == 302
        assert self.login("alice", pw).status_code == 302

    def test_21_multibyte_characters_are_rejected(self):
        resp = self.register("alice", "a1" + "🤡" * 19)
        assert STRENGTH_ERROR in self.body(resp)

    def test_zwj_emoji_counts_as_several_characters(self):
        family = "🤡\u200d🤡\u200d🤡"     # 畫面上 1 個圖示，實際是 5 個 code point
        assert len(family) == 5
        assert is_valid_password("a1" + family * 3)       # 17 個字元
        # 使用者眼中只有 6 個字，卻會被當成 22 個字而拒絕
        assert not is_valid_password("a1" + family * 4)

    def test_password_is_not_truncated_at_72_bytes(self):
        # bcrypt 只看前 72 bytes。這組密碼只有最後一個 emoji 不同，
        # 而且差異落在第 73–74 byte；若哪天改用會截斷的雜湊，這裡會抓到。
        pw = "a1" + "🤡" * 18
        almost = "a1" + "🤡" * 17 + "😀"
        assert pw.encode()[:72] == almost.encode()[:72]
        assert self.register("alice", pw).status_code == 302
        assert self.login("alice", almost).status_code == 200

    def test_long_stored_password_must_match_exactly(self):
        pw = "a1" + "x" * 200            # 繞過註冊直接寫入，模擬舊資料或未來放寬長度
        self.add_user("alice", pw)
        assert self.login("alice", pw[:-1]).status_code == 200
        assert self.login("alice", pw + "x").status_code == 200
        assert self.login("alice", pw).status_code == 302
