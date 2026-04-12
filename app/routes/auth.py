from urllib.parse import urljoin, urlsplit
from flask import Blueprint, request, redirect, url_for, render_template, flash, session
from flask_login import login_user, logout_user, login_required
from app import db
from app.models.user import User

auth_bp = Blueprint("auth", __name__)


def _is_safe_redirect_target(target):
    if not target:
        return False

    host_url = urlsplit(request.host_url)
    redirect_url = urlsplit(urljoin(request.host_url, target))
    return redirect_url.scheme in {"http", "https"} and host_url.netloc == redirect_url.netloc


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")

        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            if user.has_seeded_default_password():
                flash("Password reset required. Contact IT.", "error")
                return render_template("auth/login.html"), 403

            if user.uses_legacy_password_hash():
                user.set_password(password)
                db.session.commit()

            session.clear()
            if not login_user(user):
                flash("Account disabled", "error")
                return render_template("auth/login.html"), 403

            next_page = request.args.get("next") or request.form.get("next")
            if _is_safe_redirect_target(next_page):
                return redirect(next_page)
            return redirect(url_for("notes.list_notes"))
        flash("Invalid credentials", "error")

    return render_template("auth/login.html")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        if User.query.filter_by(username=username).first():
            flash("Username already exists", "error")
            return render_template("auth/register.html")

        if User.query.filter_by(email=email).first():
            flash("Email already exists", "error")
            return render_template("auth/register.html")

        user = User(username=username, email=email, role="user")
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        flash("Registration successful", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/register.html")


@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()
    session.clear()
    return redirect(url_for("auth.login"))
