"""Shared course access checks for authenticated route handlers."""

from flask import abort, g

from app.models import accessible_course


def require_accessible_course(course_id):
    """Return the current user's course, or reject it with the existing 404."""
    course = accessible_course(course_id, g.user)
    if course is None:
        abort(404)
    return course
