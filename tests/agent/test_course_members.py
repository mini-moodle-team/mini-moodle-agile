"""AI-authored test-first draft for US-07; acceptance criteria supplied by the user."""

from tests.agent.support import AcceptanceTestCase


class CourseMemberAcceptanceTests(AcceptanceTestCase):
    def setUp(self):
        super().setUp()
        for name, role in (("teacher-a", "teacher"), ("teacher-b", "teacher"),
                           ("student-a", "student"), ("student-b", "student"),
                           ("student-other", "student"), ("outsider", "student")):
            self.seed_user(name, role)
        self.teacher_a = self.login("teacher-a")
        self.teacher_b = self.login("teacher-b")
        self.course_a, self.code_a = self.create_course(self.teacher_a, "Course A")
        self.course_b, self.code_b = self.create_course(self.teacher_b, "Course B")

    def test_ac01_ac03_ac04_each_course_lists_its_creator_as_teacher(self):
        for client, course, teacher in ((self.teacher_a, self.course_a, "teacher-a"),
                                         (self.teacher_b, self.course_b, "teacher-b")):
            with self.subTest(course=course):
                html = client.get(f"/courses/{course}").get_data(as_text=True)
                self.assertIn(f'href="/courses/{course}/members"', html)
                self.assertEqual(self.roster(client, course), [(teacher, "教師")])

    def test_ac02_ac05_student_appears_immediately_after_join(self):
        student = self.login("student-a")
        self.assertEqual(student.get(f"/courses/{self.course_a}/members").status_code, 404)
        joined = self.join(student, self.code_a.lower())
        self.assertEqual(joined.status_code, 200)
        expected = [("teacher-a", "教師"), ("student-a", "學生")]
        self.assertCountEqual(self.roster(self.teacher_a, self.course_a), expected)
        self.assertCountEqual(self.roster(student, self.course_a), expected)

    def test_ac06_ac07_teacher_and_students_see_all_course_members(self):
        student_a = self.login("student-a")
        student_b = self.login("student-b")
        self.join(student_a, self.code_a)
        self.join(student_b, self.code_a)
        expected = [("teacher-a", "教師"), ("student-a", "學生"), ("student-b", "學生")]
        for client in (self.teacher_a, student_a, student_b):
            with self.subTest(client=client):
                self.assertCountEqual(self.roster(client, self.course_a), expected)

    def test_ac09_other_course_members_do_not_leak(self):
        student_a = self.login("student-a")
        student_other = self.login("student-other")
        self.join(student_a, self.code_a)
        self.join(student_other, self.code_b)
        for client, course, teacher, student in (
            (self.teacher_a, self.course_a, "teacher-a", "student-a"),
            (student_a, self.course_a, "teacher-a", "student-a"),
            (self.teacher_b, self.course_b, "teacher-b", "student-other"),
            (student_other, self.course_b, "teacher-b", "student-other"),
        ):
            with self.subTest(course=course, client=client):
                self.assertCountEqual(self.roster(client, course), [(teacher, "教師"), (student, "學生")])

    def test_ac08_ac10_outsiders_and_other_teachers_are_denied(self):
        student = self.login("student-a")
        self.join(student, self.code_a)
        for client, course in ((self.login("outsider"), self.course_a),
                               (student, self.course_b),
                               (self.teacher_a, self.course_b),
                               (self.teacher_b, self.course_a)):
            with self.subTest(course=course, client=client):
                response = client.get(f"/courses/{course}/members")
                self.assertEqual(response.status_code, 404)
                self.assertNotIn("teacher-a", response.get_data(as_text=True))
                self.assertNotIn("student-a", response.get_data(as_text=True))

    def test_security_login_required_and_nonexistent_course(self):
        response = self.client.get(f"/courses/{self.course_a}/members")
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/login"))
        self.assertEqual(self.teacher_a.get("/courses/999999/members").status_code, 404)

    def test_invalid_code_and_repeat_join_do_not_add_extra_members(self):
        student = self.login("student-a")
        invalid = self.join(student, "INVALID")
        self.assertRegex(self.alerts(invalid), r"找不到|不存在|無效")
        self.assertEqual(student.get(f"/courses/{self.course_a}/members").status_code, 404)
        self.join(student, self.code_a)
        repeat = self.join(student, self.code_a)
        self.assertRegex(self.alerts(repeat), r"已加入")
        self.assertCountEqual(self.roster(student, self.course_a),
                              [("teacher-a", "教師"), ("student-a", "學生")])
