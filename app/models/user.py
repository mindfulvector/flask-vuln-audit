import hashlib
import hmac
from app import db, login_manager
from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash


_SEEDED_DEFAULT_ACCOUNTS = {
    ("admin", "admin@intracorp.local", "0192023a7bbd73250516f069df18b500"),
    ("jsmith", "jsmith@intracorp.local", "5f4dcc3b5aa765d61d8327deb882cf99"),
    ("mjones", "mjones@intracorp.local", "e99a18c428cb38d5f260853678922e03"),
}


def _uses_legacy_md5(password_hash):
    return isinstance(password_hash, str) and len(password_hash) == 32 and all(
        char in "0123456789abcdef" for char in password_hash.lower()
    )


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    role = db.Column(db.String(20), default="user")  # user, manager, admin
    department = db.Column(db.String(50))
    is_active = db.Column(db.Boolean, default=True)

    notes = db.relationship("Note", backref="author", lazy="dynamic")
    documents = db.relationship("Document", backref="owner", lazy="dynamic")

    def set_password(self, password):
        """Hash the password for storage."""
        self.password_hash = generate_password_hash(password, method="pbkdf2:sha256")

    def check_password(self, password):
        """Verify password against stored hash."""
        if _uses_legacy_md5(self.password_hash):
            legacy_hash = hashlib.md5(password.encode()).hexdigest()
            return hmac.compare_digest(self.password_hash, legacy_hash)
        return check_password_hash(self.password_hash, password)

    def uses_legacy_password_hash(self):
        return _uses_legacy_md5(self.password_hash)

    def has_seeded_default_password(self):
        return (self.username, self.email, self.password_hash) in _SEEDED_DEFAULT_ACCOUNTS

    def __repr__(self):
        return f"<User {self.username}>"


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))
