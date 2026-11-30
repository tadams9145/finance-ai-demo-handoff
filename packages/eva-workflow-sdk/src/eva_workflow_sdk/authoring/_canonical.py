"""Canonical JSON for authoring contract 0.1."""

import hashlib
import json
from decimal import Decimal, InvalidOperation
from typing import Any

MAX_SAFE_NUMBER = 9_007_199_254_740_991
MAX_DECLARATION_BYTES = 64 * 1024


class AuthoringError(ValueError):
    """A bounded failure from the local authoring compiler or registry."""

    def __init__(self, code: str, message: str, *, line: int | None = None):
        self.code = code
        self.line = line
        self.message = message
        super().__init__(message)


def source_digest(source: bytes) -> str:
    """Hash the original bytes of an artifact or author source document."""

    return f"sha256:{hashlib.sha256(source).hexdigest()}"


def _number(value: int | Decimal) -> str:
    if isinstance(value, int):
        if abs(value) > MAX_SAFE_NUMBER:
            raise ValueError("JSON integer exceeds the contract range.")
        return str(value)
    if not value.is_finite() or value.copy_abs() > MAX_SAFE_NUMBER:
        raise ValueError("JSON decimal exceeds the contract range.")
    if value.is_zero():
        return "0"
    parts = value.as_tuple()
    exponent = parts.exponent
    assert isinstance(exponent, int)
    fraction = max(-exponent, 0)
    if fraction > 6:
        insignificant = 0
        # Count insignificant zeros without rounding or using the decimal context.
        for digit in reversed(parts.digits):
            if digit != 0:
                break
            insignificant += 1
        if fraction - insignificant > 6:
            raise ValueError("JSON decimal exceeds six significant fractional places.")
    return format(value, "f").rstrip("0").rstrip(".") if exponent < 0 else format(value, "f")


def _encode(value: Any) -> str:
    if value is None or type(value) is bool or isinstance(value, str):
        return json.dumps(value, ensure_ascii=False, allow_nan=False)
    if isinstance(value, (int, Decimal)):
        return _number(value)
    if isinstance(value, dict) and all(isinstance(key, str) for key in value):
        return (
            "{" + ",".join(_encode(key) + ":" + _encode(value[key]) for key in sorted(value)) + "}"
        )
    if isinstance(value, list):
        return "[" + ",".join(_encode(item) for item in value) + "]"
    raise ValueError("Value is outside the supported JSON profile.")


def canonical_json(value: Any) -> bytes:
    """Serialize supported JSON types with exact integers and Decimal numbers."""

    return _encode(value).encode("utf-8", errors="strict")


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("JSON object contains duplicate keys.")
        obj[key] = value
    return obj


def _nonfinite(_value: str) -> None:
    raise ValueError("Nonfinite JSON numbers are outside the contract.")


def read_json(raw: bytes) -> Any:
    """Parse strict UTF-8 JSON and enforce the canonical profile's value limits."""

    try:
        obj = json.loads(
            raw.decode("utf-8", errors="strict"),
            object_pairs_hook=_unique_object,
            parse_float=Decimal,
            parse_constant=_nonfinite,
        )
    except InvalidOperation as exc:
        raise ValueError("A JSON numeric token is outside the contract.") from exc
    canonical_json(obj)
    return obj
