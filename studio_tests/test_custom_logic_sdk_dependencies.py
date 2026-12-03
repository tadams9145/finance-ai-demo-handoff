from copy import deepcopy

import pytest
from eva_workflow_sdk import ReleaseContract, Workflow, WorkflowBundle, generate_types
from eva_workflow_sdk.consumer_lock import check_consumer_lock, load_consumer_lock
from eva_workflow_sdk.contracts import digest, encoded
from eva_workflow_sdk.release_contract import ReleaseMaterial, ReleaseRecord
from test_custom_logic_sdk_contract import _contract, _definition


def _parent_spec(child: ReleaseRecord, workflow_id: str = "parent") -> dict:
    return {
        "schema_version": 4,
        "id": workflow_id,
        "name": "Parent",
        "inputs": [{"name": "minutes", "type": "integer"}],
        "example_input": {"minutes": 5},
        "logic_definitions": {},
        "child_releases": {child.digest: child.model_dump()},
        "nodes": [
            {
                "id": "call",
                "kind": "subworkflow",
                "label": "Call",
                "child": {"release_id": child.id, "release_digest": child.digest},
                "bindings": {"minutes": {"source": "input", "field": "minutes"}},
            },
            {
                "id": "end",
                "kind": "publish",
                "label": "Publish",
                "bindings": {"elapsed": {"source": "call", "field": "elapsed"}},
            },
        ],
        "edges": [{"source": "call", "target": "end"}],
    }


def _release(spec: dict, number: int, *, team: str = "support") -> ReleaseContract:
    material = ReleaseMaterial(spec=Workflow.model_validate(spec), operations={}, team=team)
    return ReleaseContract(
        schema_version=2,
        release=ReleaseRecord(
            id=f"rel_{number:024x}",
            workflow_id=material.spec.id,
            version=number,
            digest=digest(material),
            material=material,
            created_at="2026-11-17T00:00:00Z",
        ),
    )


def test_nested_child_releases_export_transitive_pins_and_result_type():
    child = _contract(_definition()).release
    middle = _release(_parent_spec(child, "middle"), 2).release
    parent = _release(_parent_spec(middle), 3)
    assert ReleaseContract.load(parent.dumps()) == parent
    manifest = load_consumer_lock(encoded(parent.manifest("0.10.0")))
    assert manifest["child_digests"] == {middle.id: middle.digest, child.id: child.digest}
    assert len(manifest["logic_digests"]) == 1
    assert check_consumer_lock(manifest, parent) == manifest
    bundle = WorkflowBundle.build(parent.release.material.spec, [])
    assert WorkflowBundle.load(bundle.dumps()) == bundle
    assert '"elapsed": number' in generate_types(bundle, "typescript")


def test_child_team_depth_and_exact_wire_hash():
    child = _contract(_definition()).release
    with pytest.raises(ValueError, match="same workspace"):
        _release(_parent_spec(child), 4, team="elsewhere")
    parent = _release(_parent_spec(child), 4)
    document = WorkflowBundle.build(parent.release.material.spec, []).model_dump()
    # Model validation fills in omitted defaults, but a version-2 wire digest covers exact bytes.
    del document["content"]["workflow"]["description"]
    with pytest.raises(ValueError, match="exact wire content"):
        WorkflowBundle.model_validate(document)
    for version in (2, 3, 4):
        child = _release(_parent_spec(child, f"parent-{version}"), version).release
    with pytest.raises(ValueError, match="nesting"):
        _release(_parent_spec(child), 5)


def _extension_spec() -> dict:
    extension = {
        "id": "ledger",
        "version": 1,
        "label": "Synthetic ledger",
        "kind": "synthetic_service",
        "inputs": [{"name": "value"}],
        "outputs": [{"name": "confirmation", "type": "string"}],
        "permissions": ["synthetic_ledger_write"],
        "dependencies": [],
        "limits": {"max_steps": 30, "max_bytes": 100, "timeout_ms": 50},
        "effect": "write",
        "implementation": {"adapter": "synthetic-ledger/1"},
    }
    key = digest(extension)
    return {
        "schema_version": 4,
        "id": "ledger-workflow",
        "name": "Ledger",
        "logic_definitions": {},
        "extensions": {key: extension},
        "inputs": [{"name": "item", "type": "string"}],
        "example_input": {"item": "Offline"},
        "nodes": [
            {
                "id": "write",
                "kind": "extension",
                "label": "Write",
                "extension": {"id": extension["id"], "version": 1, "digest": key},
                "bindings": {"value": {"source": "input", "field": "item"}},
            },
            {
                "id": "end",
                "kind": "publish",
                "label": "Publish",
                "bindings": {"confirmation": {"source": "write", "field": "confirmation"}},
            },
        ],
        "edges": [{"source": "write", "target": "end"}],
    }


def test_extension_digest_preserves_omissions_and_capability_is_closed():
    spec = _extension_spec()
    release = _release(spec, 1)
    assert ReleaseContract.load(release.dumps()) == release
    manifest = load_consumer_lock(encoded(release.manifest("0.10.0")))
    key = next(iter(spec["extensions"]))
    assert manifest["extension_digests"][key] == {
        "id": "ledger",
        "version": 1,
        "kind": "synthetic_service",
        "effect": "write",
    }
    assert "child_digests" not in manifest
    changed = deepcopy(spec)
    changed["extensions"][key]["inputs"][0]["type"] = "string"
    with pytest.raises(ValueError, match="exact embedded content"):
        Workflow.model_validate(changed)
    changed = deepcopy(spec)
    changed["extensions"][key]["permissions"] = ["network"]
    with pytest.raises(ValueError, match="synthetic ledger"):
        Workflow.model_validate(changed)
