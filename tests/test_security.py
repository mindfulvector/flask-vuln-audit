import hashlib
import io
import os
import pickle
import subprocess
from pathlib import Path

from app import db
from app.models.document import Document
from app.models.message import Message
from app.models.note import Note
from app.models.user import User


DEFAULT_ADMIN_HASH = "0192023a7bbd73250516f069df18b500"


class EvilPickle:
    def __reduce__(self):
        return (os.system, ("true",))


def _create_user(db_session, username, email, password="pass", role="user", password_hash=None):
    user = User(username=username, email=email, role=role)
    if password_hash is not None:
        user.password_hash = password_hash
    else:
        user.set_password(password)
    db_session.session.add(user)
    db_session.session.commit()
    return user


def _login(client, username, password, **extra):
    data = {"username": username, "password": password}
    data.update(extra)
    return client.post("/login", data=data, follow_redirects=False)


def test_non_admin_cannot_access_admin_routes(client, db):
    _create_user(db, "user", "user@test.com")
    _login(client, "user", "pass")

    resp = client.get("/admin/users")

    assert resp.status_code == 403


def test_render_note_does_not_evaluate_template_payload(client, db):
    user = _create_user(db, "author", "author@test.com")
    note = Note(title="Payload", content="{{ 7 * 7 }}", user_id=user.id)
    db.session.add(note)
    db.session.commit()

    _login(client, "author", "pass")
    resp = client.get(f"/notes/{note.id}/render")

    assert resp.status_code == 200
    assert b"{{ 7 * 7 }}" in resp.data
    assert b">49<" not in resp.data


def test_note_idor_is_blocked(client, db):
    owner = _create_user(db, "owner", "owner@test.com")
    _create_user(db, "other", "other@test.com")
    note = Note(title="Private", content="secret", user_id=owner.id)
    db.session.add(note)
    db.session.commit()

    _login(client, "other", "pass")
    resp = client.get(f"/api/notes/{note.id}")

    assert resp.status_code == 404


def test_message_body_is_escaped_in_inbox(client, db):
    sender = _create_user(db, "sender", "sender@test.com")
    recipient = _create_user(db, "recipient", "recipient@test.com")
    message = Message(
        sender_id=sender.id,
        recipient_id=recipient.id,
        subject="hello",
        body="<script>alert(1)</script>",
    )
    db.session.add(message)
    db.session.commit()

    _login(client, "recipient", "pass")
    resp = client.get("/messages")

    assert resp.status_code == 200
    assert b"<script>alert(1)</script>" not in resp.data
    assert b"&lt;script&gt;alert(1)&lt;/script&gt;" in resp.data


def test_message_idor_is_blocked(client, db):
    sender = _create_user(db, "sender2", "sender2@test.com")
    recipient = _create_user(db, "recipient2", "recipient2@test.com")
    outsider = _create_user(db, "outsider", "outsider@test.com")
    message = Message(
        sender_id=sender.id,
        recipient_id=recipient.id,
        subject="secret",
        body="body",
    )
    db.session.add(message)
    db.session.commit()

    _login(client, "outsider", "pass")
    resp = client.get(f"/api/messages/{message.id}")

    assert resp.status_code == 404


def test_settings_import_rejects_unsafe_yaml(client, db):
    _create_user(db, "yamluser", "yaml@test.com")
    _login(client, "yamluser", "pass")

    resp = client.post(
        "/api/settings/import",
        data="!!python/object/apply:os.system ['true']",
        content_type="text/plain",
    )

    assert resp.status_code == 400


def test_documents_import_rejects_unsafe_pickle(client, db):
    _create_user(db, "pickleuser", "pickle@test.com")
    _login(client, "pickleuser", "pass")

    payload = pickle.dumps(EvilPickle())
    resp = client.post(
        "/api/documents/import",
        data={"file": (io.BytesIO(payload), "evil.pkl")},
        content_type="multipart/form-data",
    )

    assert resp.status_code == 400


def test_document_download_requires_owner_and_managed_path(client, db, app):
    owner = _create_user(db, "docowner", "docowner@test.com")
    _create_user(db, "docother", "docother@test.com")

    upload_path = Path(app.config["UPLOAD_FOLDER"])
    upload_path.mkdir(parents=True, exist_ok=True)
    stored_file = upload_path / "owned.txt"
    stored_file.write_text("owned", encoding="utf-8")

    owned_doc = Document(
        filename="owned.txt",
        filepath=str(stored_file),
        content_type="text/plain",
        file_size=5,
        user_id=owner.id,
    )
    external_doc = Document(
        filename="passwd",
        filepath="/etc/passwd",
        content_type="text/plain",
        file_size=0,
        user_id=owner.id,
    )
    db.session.add_all([owned_doc, external_doc])
    db.session.commit()

    _login(client, "docother", "pass")
    resp = client.get(f"/api/documents/{owned_doc.id}/download")
    assert resp.status_code == 404

    client.get("/logout")
    _login(client, "docowner", "pass")
    resp = client.get(f"/api/documents/{external_doc.id}/download")
    assert resp.status_code == 404


def test_search_does_not_allow_sql_injection(client, db):
    user_one = _create_user(db, "search1", "search1@test.com")
    user_two = _create_user(db, "search2", "search2@test.com")
    db.session.add_all([
        Note(title="visible", content="mine", user_id=user_one.id),
        Note(title="hidden", content="other", user_id=user_two.id),
    ])
    db.session.commit()

    _login(client, "search1", "pass")
    resp = client.get("/api/notes/search?q=' OR 1=1 --")

    assert resp.status_code == 200
    assert resp.get_json() == {"results": []}


def test_login_rejects_seeded_default_password_hash(client, db):
    _create_user(
        db,
        "admin",
        "admin@intracorp.local",
        password_hash=DEFAULT_ADMIN_HASH,
        role="admin",
    )

    resp = _login(client, "admin", "admin123")

    assert resp.status_code == 403


def test_legacy_md5_hash_is_upgraded_after_login(client, db):
    password = "legacy-pass"
    legacy_hash = hashlib.md5(password.encode()).hexdigest()
    user = _create_user(
        db,
        "legacy",
        "legacy@test.com",
        password_hash=legacy_hash,
    )

    resp = _login(client, "legacy", password)

    assert resp.status_code == 302
    db.session.refresh(user)
    assert user.password_hash.startswith("pbkdf2:sha256:")
    assert user.password_hash != legacy_hash


def test_login_ignores_external_next_redirect(client, db):
    _create_user(db, "redirector", "redirect@test.com")

    resp = _login(client, "redirector", "pass", next="https://evil.example/phish")

    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/notes")


def test_inactive_user_cannot_login(client, db):
    _create_user(db, "inactive", "inactive@test.com")
    user = User.query.filter_by(username="inactive").first()
    user.is_active = False
    db.session.commit()

    resp = _login(client, "inactive", "pass")

    assert resp.status_code == 403
    with client.session_transaction() as session_state:
        assert "_user_id" not in session_state


def test_logout_clears_session_state(client, db):
    _create_user(db, "logoutuser", "logout@test.com")
    _login(client, "logoutuser", "pass")
    with client.session_transaction() as session_state:
        session_state["extra"] = "value"

    client.get("/logout")

    with client.session_transaction() as session_state:
        assert not session_state


def test_admin_log_path_traversal_is_blocked(client, db, app):
    admin = _create_user(db, "admin2", "admin2@test.com", role="admin")
    log_dir = Path(app.config["LOG_DIR"])
    log_dir.mkdir(parents=True, exist_ok=True)
    (log_dir / "app.log").write_text("ok", encoding="utf-8")

    _login(client, admin.username, "pass")
    resp = client.get("/admin/logs?file=../../etc/passwd")

    assert resp.status_code == 404


def test_backup_uses_safe_subprocess_invocation(client, db, monkeypatch):
    admin = _create_user(db, "admin3", "admin3@test.com", role="admin")
    recorded = {}

    def fake_run(cmd, **kwargs):
        recorded["cmd"] = cmd
        recorded["kwargs"] = kwargs
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr("app.routes.admin.subprocess.run", fake_run)
    _login(client, admin.username, "pass")

    resp = client.post("/admin/backup", json={"name": "nightly;rm -rf /"})

    assert resp.status_code == 200
    assert recorded["cmd"] == ["pg_dump", "sqlite:///:memory:"]
    assert "shell" not in recorded["kwargs"]
    assert ";" not in resp.get_json()["message"]


def test_admin_debug_redacts_sensitive_values(client, db):
    admin = _create_user(db, "admin4", "admin4@test.com", role="admin")
    _login(client, admin.username, "pass")

    resp = client.get("/admin/debug")
    data = resp.get_json()

    assert resp.status_code == 200
    assert data["database_url"] == "[redacted]"
    assert data["config"]["SECRET_KEY"] == "[redacted]"
