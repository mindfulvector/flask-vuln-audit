import os
from functools import wraps
from pathlib import Path
import subprocess
from flask import Blueprint, abort, request, jsonify, render_template, current_app, session
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from app import db
from app.models.user import User

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


_VALID_ROLES = {"user", "manager", "admin"}
_SENSITIVE_KEYWORDS = (
    "AUTH",
    "COOKIE",
    "DATABASE",
    "KEY",
    "PASS",
    "PASSWORD",
    "REDIS",
    "SECRET",
    "TOKEN",
)


def admin_required(view):
    @login_required
    @wraps(view)
    def wrapped(*args, **kwargs):
        if current_user.role != "admin":
            abort(403)
        return view(*args, **kwargs)

    return wrapped


def _redact_mapping(values):
    redacted = {}
    for key, value in values.items():
        rendered = str(value)
        if any(keyword in str(key).upper() for keyword in _SENSITIVE_KEYWORDS):
            rendered = "[redacted]"
        redacted[str(key)] = rendered
    return redacted


def _resolve_log_path(log_file):
    log_dir = Path(current_app.config["LOG_DIR"]).resolve()
    candidate = (log_dir / log_file).resolve()
    try:
        candidate.relative_to(log_dir)
    except ValueError:
        return None
    return candidate


@admin_bp.route("/")
@admin_required
def dashboard():
    users = User.query.all()
    return render_template("admin/dashboard.html", users=users)


@admin_bp.route("/users")
@admin_required
def list_users():
    users = User.query.all()
    return jsonify({
        "users": [
            {
                "id": u.id,
                "username": u.username,
                "email": u.email,
                "role": u.role,
                "department": u.department,
                "is_active": u.is_active,
            }
            for u in users
        ]
    })


@admin_bp.route("/users/<int:user_id>/role", methods=["PUT"])
@admin_required
def change_role(user_id):
    data = request.get_json(silent=True) or {}
    user = User.query.get_or_404(user_id)
    role = data.get("role", user.role)
    if role not in _VALID_ROLES:
        return jsonify({"error": "Invalid role"}), 400

    user.role = role
    db.session.commit()
    return jsonify({"message": f"Role updated to {user.role}"})


@admin_bp.route("/backup", methods=["POST"])
@admin_required
def backup_database():
    """Create a database backup."""
    data = request.get_json() or {}
    backup_name = secure_filename(data.get("name", "backup")).strip(".") or "backup"

    backup_dir = "/tmp/backups"
    os.makedirs(backup_dir, exist_ok=True)

    backup_file = os.path.join(backup_dir, f"{backup_name}.sql")
    database_url = current_app.config["SQLALCHEMY_DATABASE_URI"]
    try:
        with open(backup_file, "wb") as handle:
            subprocess.run(
                ["pg_dump", database_url],
                check=True,
                stdout=handle,
                stderr=subprocess.PIPE,
            )
    except subprocess.CalledProcessError as e:
        return jsonify({"error": f"Backup failed: {e.stderr.decode(errors='replace')}"}), 500

    return jsonify({"message": f"Backup created: {backup_file}"})


@admin_bp.route("/logs")
@admin_required
def view_log():
    """View application log files."""
    log_file = request.args.get("file", "app.log")
    log_path = _resolve_log_path(log_file)
    if not log_path or not log_path.is_file():
        return jsonify({"error": "Log file not found"}), 404

    try:
        with open(log_path, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()
        return jsonify({"file": log_file, "content": content})
    except FileNotFoundError:
        return jsonify({"error": "Log file not found"}), 404
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@admin_bp.route("/debug")
@admin_required
def debug_info():
    return jsonify({
        "config": _redact_mapping(current_app.config),
        "environment": _redact_mapping(os.environ),
        "session": _redact_mapping(dict(session)),
        "database_url": "[redacted]",
    })
