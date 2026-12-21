"""AI-authored regression checks for moving upload I/O out of models."""

import io
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from werkzeug.datastructures import FileStorage

from app import create_app, storage
from app.models import (
    TAIPEI, create_assignment, create_course, create_user, delete_assignment,
    get_db, own_submission, submit_assignment,
)


def upload(filename="report.pdf", content=b"report"):
    return FileStorage(stream=io.BytesIO(content), filename=filename)


class UploadStorageTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tempdir.cleanup)
        self.folder = Path(self.tempdir.name)

    def test_save_preserves_content_and_normalizes_display_name(self):
        original, stored = storage.save_upload(
            upload(r"C:\fakepath\Report.PDF", b"complete content"), self.folder, ("pdf",), 1024
        )
        self.assertEqual(original, "Report.PDF")
        self.assertRegex(stored, r"^[0-9a-f]{32}\.pdf$")
        self.assertEqual((self.folder / stored).read_bytes(), b"complete content")

    def test_missing_name_and_wrong_extension_write_nothing(self):
        for file, message in ((None, "請選擇"), (upload(""), "請選擇"),
                              (upload("report.exe"), "只接受")):
            with self.subTest(message=message, file=file):
                with self.assertRaisesRegex(ValueError, message):
                    storage.save_upload(file, self.folder, ("pdf", "txt"), 1024)
                self.assertEqual(list(self.folder.iterdir()), [])

    def test_size_boundary_and_stream_rewind(self):
        limit = 1024 * 1024
        file = upload(content=b"a" * limit)
        file.stream.seek(5)
        _, stored = storage.save_upload(file, self.folder, ("pdf",), limit)
        self.assertEqual((self.folder / stored).read_bytes(), b"a" * limit)
        with self.assertRaisesRegex(ValueError, "檔案超過 1 MB"):
            storage.save_upload(upload(content=b"b" * (limit + 1)), self.folder, ("pdf",), limit)
        self.assertEqual([path.name for path in self.folder.iterdir()], [stored])

    def test_remove_preserves_missing_file_and_permission_error_policies(self):
        path = self.folder / "saved.pdf"
        path.write_bytes(b"content")
        storage.remove_upload(self.folder, path.name)
        self.assertFalse(path.exists())
        storage.remove_upload(self.folder, path.name)
        with self.assertRaises(FileNotFoundError):
            storage.remove_upload(self.folder, path.name, missing_ok=False)
        with patch("app.storage.os.remove", side_effect=PermissionError("denied")):
            with self.assertRaises(PermissionError):
                storage.remove_upload(self.folder, path.name)


class SubmissionStorageIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tempdir.cleanup)
        self.folder = Path(self.tempdir.name) / "uploads"
        self.app = create_app({
            "TESTING": True,
            "SECRET_KEY": "storage-refactor-test-only",
            "DATABASE": str(Path(self.tempdir.name) / "test.sqlite3"),
            "UPLOAD_FOLDER": str(self.folder),
        })
        with self.app.app_context():
            teacher = create_user("teacher", "Test123", "teacher")
            self.student = create_user("student", "Test123", "student")
            course = create_course("Course", "", teacher)
            get_db().execute("INSERT INTO enrollments (student_id, course_id) VALUES (?, ?)",
                             (self.student, course))
            get_db().commit()
            due = (datetime.now(TAIPEI) + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M")
            assignment_id = create_assignment(course, "Assignment", "", due)
            self.assignment = get_db().execute("SELECT * FROM assignments WHERE id = ?",
                                               (assignment_id,)).fetchone()

    def test_failed_database_write_removes_new_file_and_keeps_previous_submission(self):
        with self.app.app_context():
            submit_assignment(self.assignment, self.student, upload(content=b"original"))
            previous = own_submission(self.assignment["id"], self.student)
            real_db = get_db()

            class FailingWrite:
                def execute(self, sql, parameters=()):
                    if sql.lstrip().startswith("INSERT INTO submissions"):
                        raise sqlite3.OperationalError("simulated write failure")
                    return real_db.execute(sql, parameters)

                def commit(self):
                    return real_db.commit()

            with patch("app.models.get_db", return_value=FailingWrite()):
                with self.assertRaisesRegex(sqlite3.OperationalError, "simulated write failure"):
                    submit_assignment(self.assignment, self.student, upload(content=b"replacement"))
            current = own_submission(self.assignment["id"], self.student)
            self.assertEqual(current["stored_name"], previous["stored_name"])
            self.assertEqual([path.name for path in self.folder.iterdir()], [previous["stored_name"]])
            self.assertEqual((self.folder / previous["stored_name"]).read_bytes(), b"original")

    def test_delete_commits_records_before_removing_files(self):
        with self.app.app_context():
            submit_assignment(self.assignment, self.student, upload())
            previous = own_submission(self.assignment["id"], self.student)
            real_remove = storage.remove_upload

            def check_committed(folder, name, **options):
                self.assertFalse(get_db().in_transaction)
                self.assertIsNone(get_db().execute("SELECT id FROM assignments WHERE id = ?",
                                                  (self.assignment["id"],)).fetchone())
                self.assertIsNone(own_submission(self.assignment["id"], self.student))
                return real_remove(folder, name, **options)

            with patch("app.storage.remove_upload", side_effect=check_committed) as remove:
                delete_assignment(self.assignment)
            self.assertEqual(remove.call_count, 1)
            self.assertFalse((self.folder / previous["stored_name"]).exists())

    def test_delete_tolerates_file_already_missing(self):
        with self.app.app_context():
            submit_assignment(self.assignment, self.student, upload())
            previous = own_submission(self.assignment["id"], self.student)
            (self.folder / previous["stored_name"]).unlink()
            delete_assignment(self.assignment)
            self.assertIsNone(get_db().execute("SELECT id FROM assignments WHERE id = ?",
                                              (self.assignment["id"],)).fetchone())
            self.assertIsNone(own_submission(self.assignment["id"], self.student))
