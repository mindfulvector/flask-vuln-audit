from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user
from sqlalchemy import or_
from app.models.note import Note
from app.models.user import User

search_bp = Blueprint("search", __name__)


@search_bp.route("/api/notes/search")
@login_required
def search_notes():
    query = request.args.get("q", "")
    if not query:
        return jsonify({"results": []})

    search_term = f"%{query}%"
    result = (
        Note.query.filter_by(user_id=current_user.id)
        .filter(or_(Note.title.like(search_term), Note.content.like(search_term)))
        .order_by(Note.created_at.desc())
        .limit(50)
        .all()
    )
    rows = [
        {
            "id": note.id,
            "title": note.title,
            "content": note.content[:200],
            "created_at": note.created_at.isoformat() if note.created_at else None,
        }
        for note in result
    ]
    return jsonify({"results": rows})


@search_bp.route("/api/users/search")
@login_required
def search_users():
    q = request.args.get("q", "")
    if not q:
        return jsonify({"results": []})

    search_term = f"%{q}%"
    result = User.query.filter(
        or_(User.username.like(search_term), User.email.like(search_term))
    ).all()
    rows = [
        {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "department": user.department,
        }
        for user in result
    ]
    return jsonify({"results": rows})
