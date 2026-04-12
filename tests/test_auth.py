from app.models.user import User


def test_register(client, db):
    resp = client.post("/register", data={
        "username": "testuser",
        "email": "test@test.com",
        "password": "password123",
    }, follow_redirects=True)
    assert resp.status_code == 200


def test_login(client, db):
    # Create user first
    user = User(username="testuser", email="test@test.com", role="user")
    user.set_password("password123")
    db.session.add(user)
    db.session.commit()

    resp = client.post("/login", data={
        "username": "testuser",
        "password": "password123",
    }, follow_redirects=True)
    assert resp.status_code == 200


def test_login_invalid(client, db):
    resp = client.post("/login", data={
        "username": "nouser",
        "password": "wrong",
    }, follow_redirects=True)
    assert resp.status_code == 200
