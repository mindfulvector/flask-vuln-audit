import base64
import io
import os
import pickle
import uuid
from pathlib import Path
from flask import Blueprint, abort, request, jsonify, current_app, send_file
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from app import db
from app.models.document import Document

documents_bp = Blueprint("documents", __name__)


class _SafeDocumentUnpickler(pickle.Unpickler):
    def find_class(self, module, name):
        raise pickle.UnpicklingError("global objects are not allowed")


def _get_upload_dir():
    upload_dir = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    upload_dir.mkdir(parents=True, exist_ok=True)
    return upload_dir


def _allocate_document_path(filename):
    safe_name = secure_filename(filename or "") or "document.bin"
    stored_name = f"{uuid.uuid4().hex}_{safe_name}"
    return safe_name, _get_upload_dir() / stored_name


def _path_is_within_upload_dir(path):
    upload_dir = _get_upload_dir()
    try:
        path.relative_to(upload_dir)
        return True
    except ValueError:
        return False


def _load_owned_document(doc_id):
    doc = Document.query.get_or_404(doc_id)
    if doc.user_id != current_user.id:
        abort(404)
    return doc


def _safe_document_loads(payload):
    return _SafeDocumentUnpickler(io.BytesIO(payload)).load()


def _extract_document_bytes(data):
    content = data.get("content")
    if isinstance(content, bytes):
        return content
    if isinstance(content, str):
        return content.encode("utf-8")

    encoded = data.get("content_b64")
    if isinstance(encoded, str):
        return base64.b64decode(encoded, validate=True)

    return b""


@documents_bp.route("/api/documents")
@login_required
def list_documents():
    docs = Document.query.filter_by(user_id=current_user.id).all()
    return jsonify({
        "documents": [
            {
                "id": d.id,
                "filename": d.filename,
                "content_type": d.content_type,
                "file_size": d.file_size,
                "created_at": d.created_at.isoformat(),
            }
            for d in docs
        ]
    })


@documents_bp.route("/api/documents/upload", methods=["POST"])
@login_required
def upload_document():
    if "file" not in request.files:
        return jsonify({"error": "No file provided"}), 400

    file = request.files["file"]
    if not file.filename:
        return jsonify({"error": "Empty filename"}), 400

    filename, filepath = _allocate_document_path(file.filename)
    file.save(str(filepath))

    doc = Document(
        filename=filename,
        filepath=str(filepath),
        content_type=file.content_type,
        file_size=filepath.stat().st_size,
        user_id=current_user.id,
    )
    db.session.add(doc)
    db.session.commit()
    return jsonify({"id": doc.id, "message": "Uploaded"}), 201


@documents_bp.route("/api/documents/import", methods=["POST"])
@login_required
def import_document():
    """Import a document from a serialized .pkl export file."""
    if "file" not in request.files:
        return jsonify({"error": "No file provided"}), 400

    file = request.files["file"]
    if not file.filename or not file.filename.endswith(".pkl"):
        return jsonify({"error": "Only .pkl files supported"}), 400

    try:
        data = _safe_document_loads(file.read())
    except Exception as e:
        return jsonify({"error": f"Failed to load: {e}"}), 400

    if not isinstance(data, dict):
        return jsonify({"error": "Imported document must be a serialized object"}), 400

    try:
        content = _extract_document_bytes(data)
    except (ValueError, TypeError) as e:
        return jsonify({"error": f"Failed to load: {e}"}), 400

    filename, filepath = _allocate_document_path(data.get("filename", "imported"))
    with open(filepath, "wb") as handle:
        handle.write(content)

    doc = Document(
        filename=filename,
        filepath=str(filepath),
        content_type=str(data.get("content_type") or "application/octet-stream"),
        file_size=len(content),
        user_id=current_user.id,
        description=str(data.get("description") or "Imported document"),
    )
    db.session.add(doc)
    db.session.commit()
    return jsonify({"id": doc.id, "message": "Imported"}), 201


@documents_bp.route("/api/documents/<int:doc_id>/download")
@login_required
def download_document(doc_id):
    doc = _load_owned_document(doc_id)
    filepath = Path(doc.filepath).resolve()

    if not _path_is_within_upload_dir(filepath) or not filepath.is_file():
        return jsonify({"error": "Document not found"}), 404

    return send_file(str(filepath), as_attachment=True, download_name=doc.filename)
