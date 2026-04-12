from flask import Blueprint, abort, request, jsonify, render_template_string, render_template
from flask_login import login_required, current_user
from app import db
from app.models.note import Note

notes_bp = Blueprint("notes", __name__)


def _note_is_visible_to_user(note):
    if note.user_id == current_user.id or note.is_shared:
        return True

    if not note.shared_with:
        return False

    shared_ids = {item.strip() for item in note.shared_with.split(",") if item.strip()}
    return str(current_user.id) in shared_ids


def _load_note_for_read(note_id):
    note = Note.query.get_or_404(note_id)
    if not _note_is_visible_to_user(note):
        abort(404)
    return note


def _load_note_for_owner(note_id):
    note = Note.query.get_or_404(note_id)
    if note.user_id != current_user.id:
        abort(404)
    return note


@notes_bp.route("/notes")
@login_required
def list_notes():
    notes = Note.query.filter_by(user_id=current_user.id).all()
    shared = Note.query.filter(Note.is_shared.is_(True)).all()
    return render_template("notes/list.html", notes=notes, shared=shared)


@notes_bp.route("/api/notes/<int:note_id>")
@login_required
def get_note(note_id):
    note = _load_note_for_read(note_id)
    return jsonify({
        "id": note.id,
        "title": note.title,
        "content": note.content,
        "author_id": note.user_id,
        "created_at": note.created_at.isoformat(),
    })


@notes_bp.route("/notes/<int:note_id>/render")
@login_required
def render_note(note_id):
    note = _load_note_for_read(note_id)
    template = """
    <html>
    <head><title>{{ title }}</title></head>
    <body>
    <h1>{{ title }}</h1>
    <pre class="content">{{ content }}</pre>
    <p>Author: {{ author }}</p>
    </body>
    </html>
    """
    return render_template_string(
        template,
        title=note.title,
        content=note.content,
        author=note.author.username,
    )


@notes_bp.route("/api/notes", methods=["POST"])
@login_required
def create_note():
    data = request.get_json(silent=True) or {}
    note = Note(
        title=data.get("title", "Untitled"),
        content=data.get("content", ""),
        user_id=current_user.id,
        is_shared=data.get("is_shared", False),
    )
    db.session.add(note)
    db.session.commit()
    return jsonify({"id": note.id, "message": "Note created"}), 201


@notes_bp.route("/api/notes/<int:note_id>", methods=["DELETE"])
@login_required
def delete_note(note_id):
    note = _load_note_for_owner(note_id)
    db.session.delete(note)
    db.session.commit()
    return jsonify({"message": "Note deleted"})
