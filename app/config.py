import os


class Config:
    SECRET_KEY = os.environ.get("APP_SECRET_KEY") or os.environ.get("FLASK_SECRET")
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", "postgresql://portal:portal@localhost:5432/intracorp"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
    UPLOAD_FOLDER = os.environ.get("UPLOAD_FOLDER", "/tmp/uploads")
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB
    LOG_DIR = os.environ.get("LOG_DIR", "/var/log/intracorp")
