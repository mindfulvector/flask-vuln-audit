import os
import secrets
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
import redis

db = SQLAlchemy()
login_manager = LoginManager()


def _ensure_secret_key(app):
    secret_key = app.config.get("SECRET_KEY")
    if secret_key:
        return secret_key

    try:
        os.makedirs(app.instance_path, exist_ok=True)
        secret_path = os.path.join(app.instance_path, ".secret_key")
        try:
            with open(secret_path, "r", encoding="utf-8") as handle:
                secret_key = handle.read().strip()
        except FileNotFoundError:
            secret_key = secrets.token_hex(32)
            try:
                with open(secret_path, "x", encoding="utf-8") as handle:
                    handle.write(secret_key)
                os.chmod(secret_path, 0o600)
            except FileExistsError:
                with open(secret_path, "r", encoding="utf-8") as handle:
                    secret_key = handle.read().strip()
    except OSError:
        secret_key = secrets.token_hex(32)

    return secret_key or secrets.token_hex(32)


def _set_security_headers(response):
    response.headers.setdefault("Content-Security-Policy", "default-src 'self'; form-action 'self'; base-uri 'self'; frame-ancestors 'none'; object-src 'none'")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    return response


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_object("app.config.Config")
    if test_config:
        app.config.update(test_config)

    app.config["SECRET_KEY"] = _ensure_secret_key(app)

    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"

    # Redis for sessions/rate-limiting
    app.redis = redis.from_url(app.config["REDIS_URL"])
    app.after_request(_set_security_headers)

    from app.routes.auth import auth_bp
    from app.routes.notes import notes_bp
    from app.routes.search import search_bp
    from app.routes.messages import messages_bp
    from app.routes.documents import documents_bp
    from app.routes.settings import settings_bp
    from app.routes.admin import admin_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(notes_bp)
    app.register_blueprint(search_bp)
    app.register_blueprint(messages_bp)
    app.register_blueprint(documents_bp)
    app.register_blueprint(settings_bp)
    app.register_blueprint(admin_bp)

    with app.app_context():
        db.create_all()

    return app
