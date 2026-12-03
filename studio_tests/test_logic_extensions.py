"""The local service and restricted Wasm runtime exercise different effects."""

import base64
from copy import deepcopy

import pytest

from studio_lab.contracts import Denied
from studio_lab.logic_extensions import (
    catalog,
    dispatch_synthetic,
    execute_pure,
    inspect_synthetic,
    validate_extension,
)
from studio_lab.runtime import Studio


def binary(ext):
    return base64.b64decode(ext["implementation"]["module_base64"])


def payload(ext, data):
    ext["implementation"]["module_base64"] = base64.b64encode(data).decode()
    return ext


def test_signed_input_range_before_execution():
    ext = catalog()[0]
    for value in (True, 2**31):
        with pytest.raises(Denied, match="extension_input"):
            execute_pure(ext, {"left": value, "right": 7})


@pytest.mark.parametrize(
    "change",
    [
        lambda b: b[:8] + bytes([2, 1, 0]) + b[8:],  # imports section, including empty
        lambda b: b[:8] + bytes([8, 1, 0]) + b[8:],  # start section
        lambda b: b + bytes([6, 1, 0]),  # extra state section
        lambda b: b[:-2] + bytes([0x10, 0x0B]),  # call opcode outside the subset
        lambda b: b[:-2] + bytes([0x03, 0x0B]),  # loop opcode outside the subset
        lambda b: b[:-1],
        lambda b: b + bytes(1000),
    ],
)
def test_unsupported_module_shapes_rejected_before_helper(monkeypatch, change):
    ext = catalog()[0]
    payload(ext, change(binary(ext)))
    monkeypatch.setattr(
        "studio_lab.logic_extensions.subprocess.run", lambda *a, **k: pytest.fail("helper ran")
    )
    with pytest.raises(Denied, match="invalid_extension"):
        execute_pure(ext, {"left": 2, "right": 3})


def test_resources_and_unavailable_runtime(monkeypatch):
    ext = catalog()[0]
    under = deepcopy(ext)
    under["limits"]["max_steps"] = 3
    with pytest.raises(Denied, match="invalid_extension"):
        validate_extension(under)
    monkeypatch.setattr("studio_lab.logic_extensions.shutil.which", lambda _: None)
    with pytest.raises(Denied, match="extension_unavailable"):
        execute_pure(ext, {"left": 2, "right": 3})


def test_synthetic_ledger_reconcile_same_key_and_grants(tmp_path):
    ext = catalog()[1]
    db = tmp_path / "local.db"
    service = Studio(db)
    key = "sample-intent-001"
    try:
        # Grant explicitly in this test to isolate adapter behavior from fixture provisioning.
        service.put(
            "principal",
            "author",
            "lab",
            {"enabled": True, "permissions": ["read", "submit", "synthetic_ledger_write"]},
        )
        assert inspect_synthetic(service, "lab", "author", key)["status"] == "absent"
        result = dispatch_synthetic(service, "lab", "author", ext, {"value": "demo"}, key)
        assert inspect_synthetic(service, "lab", "author", key)["record"]["result"] == result
        with pytest.raises(Denied):
            inspect_synthetic(service, "lab", "observer", key)
    finally:
        service.close()
    reopened = Studio(db)
    try:
        assert dispatch_synthetic(reopened, "lab", "author", ext, {"value": "demo"}, key) == result
        with pytest.raises(Denied, match="intent_conflict"):
            dispatch_synthetic(reopened, "lab", "author", ext, {"value": "changed"}, key)
        assert len(reopened.items("synthetic_ledger", "lab")) == 1
    finally:
        reopened.close()
