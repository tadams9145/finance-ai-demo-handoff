"""Restricted Wasm i32 functions and the separate local synthetic ledger adapter."""

import base64
import binascii
import hashlib
import json
import re
import shutil
import subprocess
from dataclasses import dataclass
from time import monotonic
from typing import TYPE_CHECKING, Any

from . import reviews
from .contracts import Denied, FieldSpec, check_payload, digest, encoded

if TYPE_CHECKING:
    from .runtime import Studio

# The guest exports one pure integer function. This trusted wrapper supplies no imports.
_WASM_RUNNER = """
const fs = require('node:fs');
try {
  const r = JSON.parse(fs.readFileSync(0, 'utf8'));
  const m = new WebAssembly.Module(Buffer.from(r.module, 'base64'));
  const instance = new WebAssembly.Instance(m, {});
  const result = instance.exports.run(...r.inputs);
  if (!Number.isInteger(result)) process.exit(2);
  process.stdout.write(JSON.stringify(result));
} catch { process.exit(2); }
"""
_I32_MIN = -(2**31)
_I32_MAX = 2**31 - 1
_BINARY = {0x6A, 0x6B, 0x6C, 0x6D, 0x6F}  # add, sub, mul, signed div and remainder


def _invalid() -> Denied:
    return Denied("invalid_extension", "The extension exceeds the supported local profile.")


@dataclass
class _Bytes:
    data: bytes
    offset: int = 0

    def take(self, count: int) -> bytes:
        if count < 0 or count > len(self.data) - self.offset:
            raise _invalid()
        result = self.data[self.offset : self.offset + count]
        self.offset += count
        return result

    def byte(self) -> int:
        return self.take(1)[0]

    def number(self, *, signed: bool = False) -> int:
        result = 0
        for index in range(5):
            item = self.byte()
            result |= (item & 127) << (7 * index)
            if item < 128:
                if signed and item & 64:
                    result -= 1 << (7 * (index + 1))
                if signed:
                    if not _I32_MIN <= result <= _I32_MAX:
                        raise _invalid()
                elif result > 2**32 - 1:
                    raise _invalid()
                return result
        raise _invalid()

    def exact(self, expected: bytes) -> None:
        if self.take(len(expected)) != expected:
            raise _invalid()

    def finished(self) -> None:
        if self.offset != len(self.data):
            raise _invalid()

    def section(self, kind: int) -> "_Bytes":
        if self.byte() != kind:
            raise _invalid()
        return _Bytes(self.take(self.number()))


def _wasm(program: str, arity: int, max_steps: int, max_bytes: int) -> bytes:
    if len(program) > 4 * ((max_bytes + 2) // 3):
        raise _invalid()
    try:
        data = base64.b64decode(program, validate=True)
    except (binascii.Error, ValueError):
        raise _invalid() from None
    if len(data) > max_bytes or base64.b64encode(data).decode("ascii") != program:
        raise _invalid()
    raw = _Bytes(data)
    raw.exact(b"\x00asm\x01\x00\x00\x00")
    types = raw.section(1)
    types.exact(bytes([1, 0x60, arity]) + b"\x7f" * arity + b"\x01\x7f")
    types.finished()
    functions = raw.section(3)
    functions.exact(b"\x01\x00")
    functions.finished()
    exports = raw.section(7)
    exports.exact(b"\x01\x03run\x00\x00")
    exports.finished()
    code = raw.section(10)
    raw.finished()
    code.exact(b"\x01")
    body = _Bytes(code.take(code.number()))
    code.finished()
    body.exact(b"\x00")  # Zero additional local declarations.
    stack = 0
    for _ in range(max_steps):
        opcode = body.byte()
        if opcode == 0x0B:
            body.finished()
            if stack != 1:
                raise _invalid()
            return data
        if opcode == 0x20:
            if body.number() >= arity:
                raise _invalid()
            stack += 1
        elif opcode == 0x41:
            body.number(signed=True)
            stack += 1
        elif opcode in _BINARY and stack >= 2:
            stack -= 1
        else:
            raise _invalid()
        if stack > 32:
            raise _invalid()
    raise _invalid()


def _fields(extension: dict[str, Any], key: str) -> list[FieldSpec]:
    fields = [FieldSpec.model_validate(f) for f in extension[key]]
    if len({f.name for f in fields}) != len(fields) or any(
        not f.required or f.nullable for f in fields
    ):
        raise _invalid()
    return fields


def validate_extension(extension: dict[str, Any]) -> None:
    try:
        if set(extension) != {
            "id",
            "version",
            "label",
            "kind",
            "inputs",
            "outputs",
            "permissions",
            "dependencies",
            "limits",
            "effect",
            "implementation",
        }:
            raise _invalid()
        if (
            not re.fullmatch(r"[a-z][a-z0-9_.-]{0,63}", extension["id"])
            or type(extension["version"]) is not int
            or not 1 <= extension["version"] <= 2**53 - 1
            or type(extension["label"]) is not str
            or not 1 <= len(extension["label"]) <= 60
            or extension["dependencies"] != []
        ):
            raise _invalid()
        limits = extension["limits"]
        maxima = {"max_steps": 256, "max_bytes": 4096, "timeout_ms": 1000}
        if set(limits) != set(maxima) or any(
            type(limits[k]) is not int or not 1 <= limits[k] <= bound for k, bound in maxima.items()
        ):
            raise _invalid()
        inputs, outputs = _fields(extension, "inputs"), _fields(extension, "outputs")
        if len(inputs) > 12 or len(outputs) != 1:
            raise _invalid()
        impl = extension["implementation"]
        if extension["kind"] == "wasm_i32":
            if (
                extension["effect"] != "pure"
                or extension["permissions"] != []
                or set(impl) != {"module_base64", "export_name"}
                or impl["export_name"] != "run"
                or type(impl["module_base64"]) is not str
                or any(f.type != "integer" for f in inputs + outputs)
            ):
                raise _invalid()
            _wasm(impl["module_base64"], len(inputs), limits["max_steps"], limits["max_bytes"])
        elif extension["kind"] == "synthetic_service":
            if (
                extension["effect"] != "write"
                or extension["permissions"] != ["synthetic_ledger_write"]
                or impl != {"adapter": "synthetic-ledger/1"}
                or [f.name for f in inputs] != ["value"]
                or outputs[0].name != "confirmation"
                or any(f.type != "string" for f in inputs + outputs)
            ):
                raise _invalid()
        else:
            raise _invalid()
    except (TypeError, AttributeError, KeyError, ValueError, RecursionError):
        raise _invalid() from None


def execute_pure(extension: dict[str, Any], inputs: dict[str, Any]) -> dict[str, Any]:
    validate_extension(extension)
    if extension["kind"] != "wasm_i32":
        raise _invalid()
    fields = _fields(extension, "inputs")
    try:
        check_payload(fields, inputs)
        if not all(_I32_MIN <= value <= _I32_MAX for value in inputs.values()):
            raise ValueError()
    except (ValueError, TypeError):
        raise Denied("extension_input", "Supply the declared signed integer inputs.") from None
    node = shutil.which("node")
    if node is None:
        raise Denied("extension_unavailable", "The local WebAssembly runtime is unavailable.", 503)
    request = {
        "module": extension["implementation"]["module_base64"],
        "inputs": [inputs[f.name] for f in fields],
    }
    try:
        result = subprocess.run(
            [node, "--no-warnings", "-e", _WASM_RUNNER],
            input=json.dumps(request).encode("ascii"),
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env={},
            timeout=extension["limits"]["timeout_ms"] / 1000,
            check=False,
        )
    except subprocess.TimeoutExpired:
        raise Denied(
            "extension_deadline", "The local function exceeded its wall deadline."
        ) from None
    except OSError:
        raise Denied(
            "extension_unavailable", "The local WebAssembly runtime is unavailable.", 503
        ) from None
    if result.returncode or len(result.stdout) > 12:
        raise Denied("extension_trap", "The bounded function did not produce a result.")
    try:
        value = json.loads(result.stdout)
        if type(value) is not int or not _I32_MIN <= value <= _I32_MAX:
            raise ValueError()
        outputs = _fields(extension, "outputs")
        payload = {outputs[0].name: value}
        check_payload(outputs, payload)
    except (ValueError, TypeError):
        raise Denied("extension_output", "The local function returned an invalid result.") from None
    return payload


def _ledger_access(service: "Studio", team: str, actor: str, key: str) -> None:
    reviews.authorize(service, team, actor, "read")
    reviews.authorize(service, team, actor, "synthetic_ledger_write")
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,80}", key):
        raise Denied("invalid_intent_key", "Use the original bounded service intent key.")


def dispatch_synthetic(
    service: "Studio",
    team: str,
    actor: str,
    extension: dict[str, Any],
    inputs: dict[str, Any],
    key: str,
) -> dict[str, Any]:
    validate_extension(extension)
    if extension["kind"] != "synthetic_service":
        raise _invalid()
    deadline = monotonic() + extension["limits"]["timeout_ms"] / 1000
    with service.lock:
        _ledger_access(service, team, actor, key)
        reviews.authorize(service, team, actor, "submit")
        try:
            check_payload(_fields(extension, "inputs"), inputs)
        except ValueError:
            raise Denied(
                "extension_input", "Supply the declared synthetic-service input."
            ) from None
        if len(encoded(inputs)) > extension["limits"]["max_bytes"]:
            raise Denied("extension_budget", "The service input exceeds its byte budget.")
        identity = digest({"extension": digest(extension), "inputs": inputs})
        prior = service.get("synthetic_ledger", key, team, required=False)
        if prior is not None:
            if prior["intent_digest"] != identity:
                raise Denied(
                    "intent_conflict",
                    "This service key already identifies a different intent.",
                    409,
                )
            return dict(prior["result"])
        confirmation = hashlib.sha256((team + "/" + key + "/" + identity).encode()).hexdigest()[:24]
        result = {"confirmation": "synthetic_" + confirmation}
        try:
            check_payload(_fields(extension, "outputs"), result)
        except ValueError:
            raise Denied(
                "extension_output", "The confirmation does not fit the declared output."
            ) from None
        if len(encoded(result)) > extension["limits"]["max_bytes"]:
            raise Denied("extension_budget", "The service result exceeds its byte budget.")
        if monotonic() >= deadline:
            raise Denied("extension_deadline", "The service deadline expired before its write.")
        service.put(
            "synthetic_ledger", key, team, {"key": key, "intent_digest": identity, "result": result}
        )
        if monotonic() >= deadline:
            raise Denied(
                "outcome_unknown", "Reconcile the original service intent before resuming."
            )
        return result


def inspect_synthetic(service: "Studio", team: str, actor: str, key: str) -> dict[str, Any]:
    with service.lock:
        _ledger_access(service, team, actor, key)
        record = service.get("synthetic_ledger", key, team, required=False)
        return {"key": key, "status": "recorded" if record else "absent", "record": record}


def catalog() -> list[dict[str, Any]]:
    """Example contracts for local authoring, including the exact executable bytes."""
    addition = bytes.fromhex(
        "0061736d01000000 01070160027f7f017f 03020100 0707010372756e0000 0a09010700200020016a0b"
    )
    return [
        {
            "id": "signed-add",
            "version": 1,
            "label": "Add two signed integers",
            "kind": "wasm_i32",
            "inputs": [{"name": "left", "type": "integer"}, {"name": "right", "type": "integer"}],
            "outputs": [{"name": "total", "type": "integer"}],
            "permissions": [],
            "dependencies": [],
            "limits": {"max_steps": 4, "max_bytes": 128, "timeout_ms": 1000},
            "effect": "pure",
            "implementation": {
                "module_base64": base64.b64encode(addition).decode(),
                "export_name": "run",
            },
        },
        {
            "id": "record-local-value",
            "version": 1,
            "label": "Record a synthetic value",
            "kind": "synthetic_service",
            "inputs": [{"name": "value", "type": "string"}],
            "outputs": [{"name": "confirmation", "type": "string"}],
            "permissions": ["synthetic_ledger_write"],
            "dependencies": [],
            "limits": {"max_steps": 1, "max_bytes": 4096, "timeout_ms": 1000},
            "effect": "write",
            "implementation": {"adapter": "synthetic-ledger/1"},
        },
    ]
