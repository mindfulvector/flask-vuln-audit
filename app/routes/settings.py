import yaml
from flask import Blueprint, request, jsonify, session
from flask_login import login_required, current_user

settings_bp = Blueprint("settings", __name__)

# In-memory settings store (per-user)
_user_settings = {}


def _is_plain_setting_value(value):
    if value is None or isinstance(value, (str, int, float, bool)):
        return True
    if isinstance(value, list):
        return all(_is_plain_setting_value(item) for item in value)
    if isinstance(value, dict):
        return all(
            isinstance(key, str) and _is_plain_setting_value(item)
            for key, item in value.items()
        )
    return False


def _normalize_settings_payload(payload):
    if payload is None:
        return {}
    if not isinstance(payload, dict) or not _is_plain_setting_value(payload):
        raise ValueError("Settings must be a plain object")
    return payload


@settings_bp.route("/api/settings")
@login_required
def get_settings():
    uid = current_user.id
    return jsonify(_user_settings.get(uid, {
        "theme": "light",
        "notifications": True,
        "timezone": "UTC",
        "language": "en",
    }))


@settings_bp.route("/api/settings", methods=["PUT"])
@login_required
def update_settings():
    try:
        data = _normalize_settings_payload(request.get_json(silent=True))
    except ValueError as e:
        return jsonify({"error": str(e)}), 400

    uid = current_user.id
    current = _user_settings.get(uid, {})
    current.update(data)
    _user_settings[uid] = current
    return jsonify({"message": "Settings updated", "settings": current})


@settings_bp.route("/api/settings/import", methods=["POST"])
@login_required
def import_settings():
    """Import settings from a YAML file."""
    if "file" not in request.files:
        # Try raw body
        yaml_content = request.get_data(as_text=True)
    else:
        yaml_content = request.files["file"].read().decode("utf-8")

    if not yaml_content:
        return jsonify({"error": "No YAML content provided"}), 400

    try:
        settings = _normalize_settings_payload(yaml.safe_load(yaml_content))
    except yaml.YAMLError as e:
        return jsonify({"error": f"Invalid YAML: {e}"}), 400
    except ValueError as e:
        return jsonify({"error": str(e)}), 400

    uid = current_user.id
    _user_settings[uid] = settings
    return jsonify({"message": "Settings imported", "settings": settings})


@settings_bp.route("/api/settings/export")
@login_required
def export_settings():
    uid = current_user.id
    settings = _user_settings.get(uid, {})
    yaml_content = yaml.safe_dump(settings, default_flow_style=False, sort_keys=False)
    return yaml_content, 200, {"Content-Type": "text/yaml"}
