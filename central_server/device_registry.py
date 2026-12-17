
import hashlib
import hmac
import json
import secrets
from pathlib import Path


# Store registered device credentials in this file.
REGISTRY_FILE = Path(__file__).with_name("device_registry.json")


def load_registry():
    """Load registered devices from the JSON file."""

    if not REGISTRY_FILE.exists():
        return {}

    with open(REGISTRY_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


def save_registry(registry):
    """Save registered devices to the JSON file."""

    with open(REGISTRY_FILE, "w", encoding="utf-8") as file:
        json.dump(registry, file, indent=4)


def register_device(device_id, hostname):
    """Register a device and generate its unique API token."""

    registry = load_registry()

    token = secrets.token_urlsafe(32)

    token_hash = hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()

    registry[device_id] = {
        "hostname": hostname,
        "token_hash": token_hash,
        "active": True
    }

    save_registry(registry)

    return token


def authenticate_device(device_id, token):
    """Check whether a device has valid credentials."""

    registry = load_registry()

    device = registry.get(device_id)

    if not device or not device["active"]:
        return False

    supplied_hash = hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()

    return hmac.compare_digest(
        supplied_hash,
        device["token_hash"]
    )
