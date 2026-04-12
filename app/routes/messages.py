from flask import Blueprint, request, jsonify, render_template
from flask import abort
from flask_login import login_required, current_user
from app import db
from app.models.message import Message

messages_bp = Blueprint("messages", __name__)


def _load_message_for_user(msg_id):
    msg = Message.query.get_or_404(msg_id)
    if current_user.id not in {msg.sender_id, msg.recipient_id}:
        abort(404)
    return msg


@messages_bp.route("/messages")
@login_required
def inbox():
    messages = Message.query.filter_by(recipient_id=current_user.id).order_by(
        Message.created_at.desc()
    ).all()
    return render_template("messages/inbox.html", messages=messages)


@messages_bp.route("/api/messages", methods=["POST"])
@login_required
def send_message():
    data = request.get_json(silent=True) or {}
    recipient_id = data.get("recipient_id")
    subject = data.get("subject", "")
    body = data.get("body", "")

    msg = Message(
        sender_id=current_user.id,
        recipient_id=recipient_id,
        subject=subject,
        body=body,
    )
    db.session.add(msg)
    db.session.commit()
    return jsonify({"id": msg.id, "message": "Sent"}), 201


@messages_bp.route("/api/messages/<int:msg_id>")
@login_required
def get_message(msg_id):
    msg = _load_message_for_user(msg_id)
    if current_user.id == msg.recipient_id and not msg.is_read:
        msg.is_read = True
        db.session.commit()
    return jsonify({
        "id": msg.id,
        "sender": msg.sender.username,
        "subject": msg.subject,
        "body": msg.body,
        "created_at": msg.created_at.isoformat(),
    })
