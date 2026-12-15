"""Small SQLite data layer for the agreed Jira stories."""

import os
import secrets
import sqlite3
import string
import uuid
from datetime import datetime, timedelta, timezone

from flask import current_app, g
from werkzeug.security import generate_password_hash

TAIPEI = timezone(timedelta(hours=8))

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('teacher', 'student'))
);
CREATE TABLE IF NOT EXISTS courses (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    description TEXT NOT NULL DEFAULT '',
    code TEXT NOT NULL UNIQUE,
    teacher_id INTEGER NOT NULL REFERENCES users(id)
);
CREATE TABLE IF NOT EXISTS enrollments (
    student_id INTEGER NOT NULL REFERENCES users(id),
    course_id INTEGER NOT NULL REFERENCES courses(id),
    PRIMARY KEY (student_id, course_id)
);
CREATE TABLE IF NOT EXISTS announcements (
    id INTEGER PRIMARY KEY,
    course_id INTEGER NOT NULL REFERENCES courses(id),
    teacher_id INTEGER NOT NULL REFERENCES users(id),
    title TEXT NOT NULL CHECK (length(trim(title)) > 0),
    body TEXT NOT NULL CHECK (length(trim(body)) > 0),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY,
    course_id INTEGER NOT NULL REFERENCES courses(id),
    author_id INTEGER NOT NULL REFERENCES users(id),
    body TEXT NOT NULL CHECK (length(trim(body)) > 0),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS assignments (
    id INTEGER PRIMARY KEY,
    course_id INTEGER NOT NULL REFERENCES courses(id),
    title TEXT NOT NULL CHECK (length(trim(title)) > 0),
    description TEXT NOT NULL DEFAULT '',
    due_at TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS submissions (
    id INTEGER PRIMARY KEY,
    assignment_id INTEGER NOT NULL REFERENCES assignments(id),
    student_id INTEGER NOT NULL REFERENCES users(id),
    original_name TEXT NOT NULL,
    stored_name TEXT NOT NULL,
    submitted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (assignment_id, student_id)
);
CREATE TABLE IF NOT EXISTS grades (
    submission_id INTEGER PRIMARY KEY REFERENCES submissions(id),
    stored_name TEXT NOT NULL,
    score INTEGER NOT NULL,
    feedback TEXT NOT NULL DEFAULT '',
    graded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


def get_db():
    if "db" not in g:
        db = sqlite3.connect(current_app.config["DATABASE"])
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        g.db = db
    return g.db


def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    get_db().executescript(SCHEMA)
    get_db().commit()


def create_user(username, password, role):
    if role not in {"teacher", "student"}:
        raise ValueError("角色必須是 teacher 或 student")
    username = username.strip()
    if not username or not password:
        raise ValueError("帳號與密碼不可空白")
    db = get_db()
    cursor = db.execute(
        "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
        (username, generate_password_hash(password), role),
    )
    db.commit()
    return cursor.lastrowid


def new_course_code():
    letters = string.ascii_uppercase
    digits = string.digits
    return "".join(secrets.choice(letters) for _ in range(2)) + "".join(
        secrets.choice(digits) for _ in range(7)
    )


def create_course(name, description, teacher_id):
    name = name.strip()
    if not name:
        raise ValueError("課程名稱不可空白")
    db = get_db()
    for _ in range(12):
        try:
            cursor = db.execute(
                "INSERT INTO courses (name, description, code, teacher_id) VALUES (?, ?, ?, ?)",
                (name, description.strip(), new_course_code(), teacher_id),
            )
            db.commit()
            return cursor.lastrowid
        except sqlite3.IntegrityError as exc:
            if "courses.code" not in str(exc):
                raise
    raise RuntimeError("無法產生不重複的課碼")


def assignment_fields(title, description, due_input, now=None, current_due=None):
    """Store the deadline in UTC; the form's datetime-local value is Taiwan time.

    An unchanged deadline is not compared with now, so a closed assignment's text can be fixed.
    """
    title = title.strip()
    if not title or not due_input:
        raise ValueError("作業標題與截止時間不可空白")
    try:
        due_local = datetime.strptime(due_input, "%Y-%m-%dT%H:%M").replace(tzinfo=TAIPEI)
    except ValueError:
        raise ValueError("截止時間格式不正確") from None
    due_utc = due_local.astimezone(timezone.utc)
    due_at = due_utc.strftime("%Y-%m-%d %H:%M:%S")
    if due_at != current_due and due_utc < (now or datetime.now(timezone.utc)):
        raise ValueError("截止時間不可早於現在")
    return title, description.strip(), due_at


def due_input_value(due_at):
    """The stored UTC deadline as a datetime-local value in Taiwan time."""
    due = datetime.strptime(due_at, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
    return due.astimezone(TAIPEI).strftime("%Y-%m-%dT%H:%M")


def create_assignment(course_id, title, description, due_input, now=None):
    db = get_db()
    cursor = db.execute(
        "INSERT INTO assignments (course_id, title, description, due_at) VALUES (?, ?, ?, ?)",
        (course_id, *assignment_fields(title, description, due_input, now)),
    )
    db.commit()
    return cursor.lastrowid


def update_assignment(assignment, title, description, due_input, now=None):
    """Submissions and grades stay as they are."""
    fields = assignment_fields(title, description, due_input, now, assignment["due_at"])
    db = get_db()
    db.execute(
        "UPDATE assignments SET title = ?, description = ?, due_at = ? WHERE id = ?",
        (*fields, assignment["id"]),
    )
    db.commit()


def delete_assignment(assignment):
    """Remove the assignment with its submissions and grades, then the uploaded files."""
    db = get_db()
    stored_names = [
        row["stored_name"] for row in db.execute(
            "SELECT stored_name FROM submissions WHERE assignment_id = ?", (assignment["id"],)
        )
    ]
    db.execute(
        "DELETE FROM grades WHERE submission_id IN "
        "(SELECT id FROM submissions WHERE assignment_id = ?)",
        (assignment["id"],),
    )
    db.execute("DELETE FROM submissions WHERE assignment_id = ?", (assignment["id"],))
    db.execute("DELETE FROM assignments WHERE id = ?", (assignment["id"],))
    db.commit()
    for stored_name in stored_names:
        try:
            os.remove(os.path.join(current_app.config["UPLOAD_FOLDER"], stored_name))
        except FileNotFoundError:
            pass


def course_assignment(course_id, assignment_id):
    return get_db().execute(
        "SELECT * FROM assignments WHERE id = ? AND course_id = ?", (assignment_id, course_id)
    ).fetchone()


def past_due(assignment, now=None):
    due = datetime.strptime(assignment["due_at"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
    return (now or datetime.now(timezone.utc)) > due


def own_submission(assignment_id, student_id):
    """A grade only counts for the file it was given to, so resubmitting drops it."""
    return get_db().execute(
        "SELECT s.*, u.username, gr.score, gr.feedback, gr.graded_at FROM submissions s "
        "JOIN users u ON u.id = s.student_id "
        "LEFT JOIN grades gr ON gr.submission_id = s.id AND gr.stored_name = s.stored_name "
        "WHERE s.assignment_id = ? AND s.student_id = ?",
        (assignment_id, student_id),
    ).fetchone()


def assignment_submissions(assignment):
    """Every enrolled student, including those who have not submitted."""
    return get_db().execute(
        "SELECT u.id AS student_id, u.username, s.original_name, s.submitted_at, "
        "gr.score, gr.graded_at FROM enrollments e "
        "JOIN users u ON u.id = e.student_id "
        "LEFT JOIN submissions s ON s.student_id = u.id AND s.assignment_id = ? "
        "LEFT JOIN grades gr ON gr.submission_id = s.id AND gr.stored_name = s.stored_name "
        "WHERE e.course_id = ? ORDER BY u.username COLLATE NOCASE",
        (assignment["id"], assignment["course_id"]),
    ).fetchall()


def grade_submission(submission_id, stored_name, score_input, feedback):
    """Save only if stored_name, the file the teacher was shown, is still the latest one."""
    low, high = current_app.config["SCORE_MIN"], current_app.config["SCORE_MAX"]
    try:
        score = int(score_input)
    except ValueError:
        score = None
    if score is None or not low <= score <= high:
        raise ValueError(f"成績須為 {low}–{high} 的整數")
    db = get_db()
    cursor = db.execute(
        "INSERT INTO grades (submission_id, stored_name, score, feedback) "
        "SELECT id, stored_name, ?, ? FROM submissions WHERE id = ? AND stored_name = ? "
        "ON CONFLICT (submission_id) DO UPDATE SET stored_name = excluded.stored_name, "
        "score = excluded.score, feedback = excluded.feedback, graded_at = CURRENT_TIMESTAMP",
        (score, feedback.strip(), submission_id, stored_name),
    )
    db.commit()
    if cursor.rowcount == 0:
        raise ValueError("學生已重新繳交，請查看最新檔案後再批改")


def upload_limit_message():
    return f"檔案超過 {current_app.config['MAX_UPLOAD_BYTES'] // 1024 ** 2} MB"


def submit_assignment(assignment, student_id, upload, now=None):
    """Validate before writing anything; a resubmission replaces the student's only record."""
    if past_due(assignment, now):
        raise ValueError("已截止")
    original_name = (upload.filename or "").replace("\\", "/").rsplit("/", 1)[-1].strip() if upload else ""
    if not original_name:
        raise ValueError("請選擇要繳交的檔案")
    extension = original_name.rsplit(".", 1)[-1].lower() if "." in original_name else ""
    allowed = current_app.config["ALLOWED_EXTENSIONS"]
    if extension not in allowed:
        raise ValueError("只接受 " + "、".join(allowed) + " 檔案")
    upload.stream.seek(0, os.SEEK_END)
    size = upload.stream.tell()
    upload.stream.seek(0)
    if size > current_app.config["MAX_UPLOAD_BYTES"]:
        raise ValueError(upload_limit_message())

    folder = current_app.config["UPLOAD_FOLDER"]
    stored_name = f"{uuid.uuid4().hex}.{extension}"
    upload.save(os.path.join(folder, stored_name))
    previous = own_submission(assignment["id"], student_id)
    db = get_db()
    try:
        db.execute(
            "INSERT INTO submissions (assignment_id, student_id, original_name, stored_name) "
            "VALUES (?, ?, ?, ?) ON CONFLICT (assignment_id, student_id) DO UPDATE SET "
            "original_name = excluded.original_name, stored_name = excluded.stored_name, "
            "submitted_at = CURRENT_TIMESTAMP",
            (assignment["id"], student_id, original_name, stored_name),
        )
        db.commit()
    except Exception:
        os.remove(os.path.join(folder, stored_name))
        raise
    if previous is not None:
        try:
            os.remove(os.path.join(folder, previous["stored_name"]))
        except FileNotFoundError:
            pass


def visible_courses(user):
    db = get_db()
    if user["role"] == "teacher":
        return db.execute(
            "SELECT * FROM courses WHERE teacher_id = ? ORDER BY id DESC", (user["id"],)
        ).fetchall()
    return db.execute(
        "SELECT c.* FROM courses c JOIN enrollments e ON e.course_id = c.id "
        "WHERE e.student_id = ? ORDER BY c.id DESC",
        (user["id"],),
    ).fetchall()


def course_members(course_id):
    return get_db().execute(
        "SELECT u.username, u.role FROM users u "
        "JOIN courses c ON c.teacher_id = u.id WHERE c.id = ? "
        "UNION ALL "
        "SELECT u.username, u.role FROM users u "
        "JOIN enrollments e ON e.student_id = u.id "
        "WHERE e.course_id = ? AND u.role = 'student' "
        "ORDER BY role DESC, username COLLATE NOCASE",
        (course_id, course_id),
    ).fetchall()


def accessible_course(course_id, user):
    db = get_db()
    if user["role"] == "teacher":
        return db.execute(
            "SELECT * FROM courses WHERE id = ? AND teacher_id = ?",
            (course_id, user["id"]),
        ).fetchone()
    return db.execute(
        "SELECT c.* FROM courses c JOIN enrollments e ON e.course_id = c.id "
        "WHERE c.id = ? AND e.student_id = ?",
        (course_id, user["id"]),
    ).fetchone()
