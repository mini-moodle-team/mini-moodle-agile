"""Login and role checks."""

from functools import wraps
import re
import sqlite3

from flask import Blueprint, abort, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from app.models import create_user, get_db

bp = Blueprint("auth", __name__)


def login_required(view):
    @wraps(view)
    def wrapped(**kwargs):
        if g.user is None:
            return redirect(url_for("auth.login"))
        return view(**kwargs)
    return wrapped


def teacher_required(view):
    @wraps(view)
    @login_required
    def wrapped(**kwargs):
        if g.user["role"] != "teacher":
            abort(403)
        return view(**kwargs)
    return wrapped

def is_valid_password(password):
    return (
        6 <= len(password) <= 20
        and re.search(r"[A-Za-z]", password)
        and re.search(r"[0-9]", password)
    )

@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = get_db().execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        if user is None or not check_password_hash(user["password_hash"], password):
            flash("使用者名稱或密碼錯誤", "danger")
        else:
            session.clear()
            session["user_id"] = user["id"]
            return redirect(url_for("dashboard"))
    return render_template("login.html")


@bp.route("/register", methods=["GET", "POST"])
def register():
    if g.user is not None:
        return redirect(url_for("dashboard"))
    username = ""
    role = ""
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirmation = request.form.get("confirm_password", "")
        role = request.form.get("role", "")
        error = None
        if not all(value.strip() for value in (username, password, confirmation, role)):
            error = "所有欄位皆為必填"
        elif role not in {"student", "teacher"}:
            error = "身分只能選擇學生或教師"
        elif password != confirmation:
            error = "密碼與確認密碼不一致"
        elif not is_valid_password(password):
            error = "密碼須為 6–20 位，至少包含一個英文字母與一個數字"
        else:
            try:
                create_user(username, password, role)
            except sqlite3.IntegrityError as exc:
                get_db().rollback()
                if "users.username" not in str(exc):
                    raise
                error = "使用者名稱已存在"
            else:
                flash("註冊成功，請登入", "success")
                return redirect(url_for("auth.login"))
        flash(error, "danger")
    return render_template("register.html", username=username, role=role)


@bp.post("/logout")
@login_required
def logout():
    session.clear()
    return redirect(url_for("dashboard"))
