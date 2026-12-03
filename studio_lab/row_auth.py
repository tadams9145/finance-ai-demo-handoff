"""Local row authentication; key material is injected independently of SQLite.

This detects forged/relocated rows, not rollback of an entire signed database.
Key Vault and restore-independent grant journals remain platform decisions.
"""

import hmac
import os
import secrets
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .contracts import encoded


def disposable_store_key() -> Callable[[], bytes]:
    """Keep one key for the lifetime of a disposable store, including its rehearsal restart."""
    if "EVA_STORE_MAC_KEY" in os.environ or "EVA_STORE_MAC_KEY_FILE" in os.environ:
        return environment_key
    key = secrets.token_bytes(32)
    return lambda: key


def environment_key() -> bytes:
    key_hex = os.environ.get("EVA_STORE_MAC_KEY")
    key_path = os.environ.get("EVA_STORE_MAC_KEY_FILE")
    if bool(key_hex) == bool(key_path):
        raise ValueError("Configure exactly one external store MAC key provider.")
    try:
        if key_path:
            path = Path(key_path)
            if not path.is_absolute() or path.is_symlink() or not path.is_file():
                raise ValueError()
            key_hex = path.read_text().strip()
        key = bytes.fromhex(key_hex or "")
        if len(key) < 32:
            raise ValueError()
        return key
    except (OSError, ValueError):
        raise ValueError("The external store MAC key is unavailable or invalid.") from None


def row_mac(key: bytes, kind: str, identity: str, team: str, body: Any, namespace: str = "") -> str:
    message = encoded(["eva.store.row.v1", namespace, kind, identity, team, body]).encode()
    return "hmac-sha256-v1:" + hmac.digest(key, message, "sha256").hex()


def cursor_key(key: bytes, namespace: str) -> bytes:
    return hmac.digest(key, encoded(["eva.store.event-cursor.v1", namespace]).encode(), "sha256")
