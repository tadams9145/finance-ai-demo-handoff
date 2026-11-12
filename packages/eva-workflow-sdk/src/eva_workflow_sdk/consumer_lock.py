"""Load a strict lock manifest and verify that it pins the supplied release."""

import re

from pydantic import TypeAdapter

from .contracts import loads_document
from .release_contract import ReleaseContract, ReleaseManifest

_MANIFEST = TypeAdapter(ReleaseManifest)
_VERSION = r"(0|[1-9][0-9]{0,9})\.(0|[1-9][0-9]{0,9})\.(0|[1-9][0-9]{0,9})"
CONSUMER_LOCK_MAX_BYTES = 4096


def _validated_manifest(value: object) -> ReleaseManifest:
    if type(value) is not dict or value.keys() != ReleaseManifest.__required_keys__:
        raise ValueError("Invalid consumer lock manifest.")
    if type(value["schema_version"]) is not int or type(value["release_version"]) is not int:
        raise ValueError("Invalid consumer lock manifest version.")
    manifest = _MANIFEST.validate_python(value, strict=True)
    if (
        re.fullmatch(_VERSION, manifest["generator_version"]) is None
        or len(manifest["operation_digests"]) > 20
    ):
        raise ValueError("Invalid consumer lock manifest.")
    return manifest


def load_consumer_lock(document: str | bytes) -> ReleaseManifest:
    """Parse a bounded closed version-1 consumer lock."""
    try:
        return _validated_manifest(loads_document(document, max_bytes=CONSUMER_LOCK_MAX_BYTES))
    except (ValueError, TypeError, RecursionError):
        raise ValueError("Invalid consumer lock manifest.") from None


def check_consumer_lock(
    lock: ReleaseManifest, contract: ReleaseContract, *, generator_version: str | None = None
) -> ReleaseManifest:
    """Verify an exact existing pin. Raises on mismatch without rewriting the lock."""
    lock = _validated_manifest(lock)
    expected = contract.manifest(
        lock["generator_version"] if generator_version is None else generator_version
    )
    if lock != expected:
        raise ValueError("The consumer lock does not match the supplied release contract.")
    return lock
