"""Teacher assignments within an owned course, student file submissions, and grading."""

from flask import (
    Blueprint, abort, current_app, flash, g, redirect, render_template, request,
    send_from_directory, url_for,
)

from app.models import (
    accessible_course, assignment_submissions, course_assignment, create_assignment,
    delete_assignment, due_input_value, get_db, grade_submission, own_submission, past_due,
    submit_assignment, update_assignment,
)
from app.routes.auth import login_required, teacher_required

bp = Blueprint("assignments", __name__)


@bp.post("/courses/<int:course_id>/assignments")
@teacher_required
def create(course_id):
    if accessible_course(course_id, g.user) is None:
        abort(404)
    try:
        create_assignment(
            course_id,
            request.form.get("title", ""),
            request.form.get("description", ""),
            request.form.get("due_at", ""),
        )
    except ValueError as exc:
        flash(str(exc), "danger")
    return redirect(url_for("courses.detail", course_id=course_id))


def member_assignment(course_id, assignment_id):
    course = accessible_course(course_id, g.user)
    assignment = course_assignment(course_id, assignment_id) if course else None
    if assignment is None:
        abort(404)
    return course, assignment


@bp.get("/courses/<int:course_id>/assignments/<int:assignment_id>")
@login_required
def detail(course_id, assignment_id):
    course, assignment = member_assignment(course_id, assignment_id)
    is_student = g.user["role"] == "student"
    submission = own_submission(assignment_id, g.user["id"]) if is_student else None
    return render_template(
        "assignment_detail.html",
        course=course,
        assignment=assignment,
        submission=submission,
        students=[] if is_student else assignment_submissions(assignment),
        closed=past_due(assignment),
        allowed_extensions=current_app.config["ALLOWED_EXTENSIONS"],
        max_upload_mb=current_app.config["MAX_UPLOAD_BYTES"] // 1024 ** 2,
    )


@bp.route(
    "/courses/<int:course_id>/assignments/<int:assignment_id>/edit", methods=["GET", "POST"]
)
@teacher_required
def edit(course_id, assignment_id):
    course, assignment = member_assignment(course_id, assignment_id)
    form = {
        "title": assignment["title"],
        "description": assignment["description"],
        "due_at": due_input_value(assignment["due_at"]),
    }
    if request.method == "POST":
        form = {key: request.form.get(key, "") for key in form}
        try:
            update_assignment(assignment, form["title"], form["description"], form["due_at"])
            flash("作業已更新", "success")
            return redirect(
                url_for("assignments.detail", course_id=course_id, assignment_id=assignment_id)
            )
        except ValueError as exc:
            flash(str(exc), "danger")
    return render_template("assignment_edit.html", course=course, assignment=assignment, form=form)


@bp.route(
    "/courses/<int:course_id>/assignments/<int:assignment_id>/delete", methods=["GET", "POST"]
)
@teacher_required
def delete(course_id, assignment_id):
    """GET asks for confirmation; only the POST from that page deletes."""
    course, assignment = member_assignment(course_id, assignment_id)
    if request.method == "POST":
        delete_assignment(assignment)
        flash("作業已刪除", "success")
        return redirect(url_for("courses.detail", course_id=course_id))
    submitted = get_db().execute(
        "SELECT COUNT(*) FROM submissions WHERE assignment_id = ?", (assignment_id,)
    ).fetchone()[0]
    return render_template(
        "assignment_delete.html", course=course, assignment=assignment, submitted=submitted
    )


@bp.post("/courses/<int:course_id>/assignments/<int:assignment_id>/submission")
@login_required
def submit(course_id, assignment_id):
    _course, assignment = member_assignment(course_id, assignment_id)
    if g.user["role"] != "student":
        abort(403)
    try:
        submit_assignment(assignment, g.user["id"], request.files.get("file"))
        flash("已繳交", "success")
    except ValueError as exc:
        flash(str(exc), "danger")
    return redirect(url_for("assignments.detail", course_id=course_id, assignment_id=assignment_id))


@bp.get("/courses/<int:course_id>/assignments/<int:assignment_id>/submission")
@login_required
def download(course_id, assignment_id):
    member_assignment(course_id, assignment_id)
    if g.user["role"] != "student":
        abort(403)
    return send_submission(own_submission(assignment_id, g.user["id"]))


def send_submission(submission):
    if submission is None:
        abort(404)
    return send_from_directory(
        current_app.config["UPLOAD_FOLDER"],
        submission["stored_name"],
        as_attachment=True,
        download_name=submission["original_name"],
    )


@bp.get("/courses/<int:course_id>/assignments/<int:assignment_id>/submissions/<int:student_id>")
@teacher_required
def download_student(course_id, assignment_id, student_id):
    member_assignment(course_id, assignment_id)
    return send_submission(own_submission(assignment_id, student_id))


@bp.route(
    "/courses/<int:course_id>/assignments/<int:assignment_id>/submissions/<int:student_id>/grade",
    methods=["GET", "POST"],
)
@teacher_required
def grade(course_id, assignment_id, student_id):
    course, assignment = member_assignment(course_id, assignment_id)
    submission = own_submission(assignment_id, student_id)
    if submission is None:
        abort(404)
    score, feedback = submission["score"], submission["feedback"]
    if request.method == "POST":
        score = request.form.get("score", "")
        feedback = request.form.get("feedback", "")
        try:
            grade_submission(
                submission["id"], request.form.get("stored_name", ""), score, feedback
            )
            flash("批改結果已儲存", "success")
            return redirect(
                url_for("assignments.detail", course_id=course_id, assignment_id=assignment_id)
            )
        except ValueError as exc:
            flash(str(exc), "danger")
    return render_template(
        "assignment_grade.html",
        course=course,
        assignment=assignment,
        submission=submission,
        score=score,
        feedback=feedback,
        score_min=current_app.config["SCORE_MIN"],
        score_max=current_app.config["SCORE_MAX"],
    )
