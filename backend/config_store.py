"""Encrypted local storage for saved Synology SSH connections."""

from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path
from typing import Any

from cryptography.fernet import Fernet, InvalidToken

from .models import SavedConnectionSummary


def _app_root_dir() -> Path:
    """Locate the directory the configuration should live next to.

    - Running from a PyInstaller ``--onefile`` exe: ``sys.executable`` is the
      exe itself (e.g. ``...\\dist\\DSM-Healthy-Check.exe``); its parent is the
      folder the user actually sees and expects ``config/`` to appear in.
      ``__file__`` would instead point inside the ``_MEIPASS`` temp extraction
      directory, which is recreated (and can be cleaned up) on every launch -
      saved connections would silently disappear between runs.
    - Running from source (dev/test): ``sys.frozen`` is unset, so fall back to
      the project root (two levels above this file, i.e. ``backend/..``).
    """

    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


CONFIG_DIR = _app_root_dir() / "config"
CONFIG_PATH = CONFIG_DIR / "cfg.json"
KEY_PATH = CONFIG_DIR / ".key"


def _ensure_key() -> Fernet:
    """Load the separate Fernet key, creating it on first use.

    The key is deliberately stored in ``config/.key`` rather than alongside
    ciphertext in ``cfg.json``.  This keeps the configuration file from
    containing an immediately usable key and prevents passwords from ever
    being written as plaintext.
    """

    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    if not KEY_PATH.exists():
        key = Fernet.generate_key()
        KEY_PATH.write_bytes(key)
        return Fernet(key)

    try:
        key = KEY_PATH.read_bytes().strip()
        return Fernet(key)
    except (OSError, ValueError):
        warnings.warn(
            f"Invalid encryption key at {KEY_PATH}; generating a new key.",
            RuntimeWarning,
        )
        key = Fernet.generate_key()
        KEY_PATH.write_bytes(key)
        return Fernet(key)


def _load_connections() -> dict[str, dict[str, Any]]:
    """Read saved connections, treating a missing or damaged file as empty."""

    if not CONFIG_PATH.exists():
        return {}

    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        warnings.warn(
            f"Unable to read {CONFIG_PATH} ({exc}); using an empty configuration.",
            RuntimeWarning,
        )
        return {}

    if not isinstance(data, dict):
        warnings.warn(
            f"Configuration in {CONFIG_PATH} is not a JSON object; using an empty configuration.",
            RuntimeWarning,
        )
        return {}

    return {
        name: value
        for name, value in data.items()
        if isinstance(name, str) and isinstance(value, dict)
    }


def _write_connections(connections: dict[str, dict[str, Any]]) -> None:
    """Write configuration JSON without ever serializing a plaintext password."""

    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(
        json.dumps(connections, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def save_connection(
    config_name: str,
    host: str,
    port: int,
    username: str,
    password: str,
) -> None:
    """Create or replace a saved connection with its password encrypted."""

    if not config_name:
        raise ValueError("config_name must not be empty")

    cipher = _ensure_key()
    connections = _load_connections()
    connections[config_name] = {
        "host": host,
        "port": port,
        "username": username,
        "encrypted_password": cipher.encrypt(password.encode("utf-8")).decode("ascii"),
    }
    _write_connections(connections)


def list_saved_connections() -> list[SavedConnectionSummary]:
    """Return saved connection summaries without exposing any password."""

    summaries: list[SavedConnectionSummary] = []
    for config_name, value in _load_connections().items():
        try:
            host = value["host"]
            port = int(value["port"])
            username = value["username"]
        except (KeyError, TypeError, ValueError):
            continue
        if not isinstance(host, str) or not isinstance(username, str):
            continue
        summaries.append(
            SavedConnectionSummary(
                config_name=config_name,
                host=host,
                port=port,
                username=username,
                has_saved_password=isinstance(value.get("encrypted_password"), str)
                and bool(value["encrypted_password"]),
            )
        )
    return summaries


def get_saved_password(config_name: str) -> str | None:
    """Decrypt and return one saved password, or ``None`` if it is unavailable."""

    value = _load_connections().get(config_name)
    if not value or not isinstance(value.get("encrypted_password"), str):
        return None

    try:
        plaintext = _ensure_key().decrypt(value["encrypted_password"].encode("ascii"))
    except (InvalidToken, ValueError, TypeError, UnicodeDecodeError):
        warnings.warn(
            f"Unable to decrypt password for saved configuration {config_name!r}.",
            RuntimeWarning,
        )
        return None
    return plaintext.decode("utf-8")


def delete_connection(config_name: str) -> bool:
    """Delete a saved connection and return whether an entry was removed."""

    connections = _load_connections()
    if config_name not in connections:
        return False
    del connections[config_name]
    _write_connections(connections)
    return True

