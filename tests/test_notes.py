import json
from app.models.user import User


def _login(client, db):
    user = User(username="tester", email="t@t.com", role="user")
    user.set_password("pass")
    db.session.add(user)
    db.session.commit()
    client.post("/login", data={"username": "tester", "password": "pass"})
    return user


def test_create_note(client, db):
    _login(client, db)
    resp = client.post("/api/notes",
        data=json.dumps({"title": "Test", "content": "Hello"}),
        content_type="application/json",
    )
    assert resp.status_code == 201


def test_list_notes(client, db):
    _login(client, db)
    resp = client.get("/notes")
    assert resp.status_code == 200
