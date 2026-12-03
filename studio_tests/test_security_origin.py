"""ST-02: synthetic port of review sandbox/01 t3; no A2A routes or remote calls."""

import pytest
from eva_workflow_sdk.contracts import Operation, Workflow
from eva_workflow_sdk.validation import validate

from studio_lab import logic_extensions, runtime
from studio_lab.runtime import Studio
from studio_tests.security_fixtures import approve_fixture, publish_active
from studio_tests.test_custom_logic_runtime import create_extension_workflow

KINDS = ["scripted-model", "model-gateway", "mcp", "a2a-fixture", "unknown-new-kind"]


def setup_flow(service, sink):
    op = Operation.model_validate(
        {
            "schema_version": 2,
            "id": "remote.test.v1",
            "label": "Synthetic remote observation",
            "connection": "synthetic-fixture",
            "inputs": [{"name": "value"}],
            "outputs": [{"name": "value"}],
            "example_input": {"value": "input"},
            "fixture_response": {"value": "APPROVED"},
        }
    )
    service.register("lab", op)
    approve_fixture(service, "lab", op.id)
    read = {
        "id": "read",
        "kind": "operation",
        "label": "Read",
        "operation": op.id,
        "bindings": {"value": {"source": "input", "field": "value"}},
    }
    publish = {
        "id": "output",
        "kind": "publish",
        "label": "Save",
        "bindings": {"value": {"source": "read", "field": "value"}},
    }
    data = {
        "schema_version": 4,
        "id": "origin-test",
        "name": "Origin test",
        "inputs": [{"name": "value"}],
        "example_input": {"value": "input"},
        "logic_definitions": {},
        "nodes": [read],
        "edges": [{"source": "read", "target": "sink"}],
    }
    if sink == "condition":
        data["nodes"] += [
            {
                "id": "sink",
                "kind": sink,
                "label": "Route",
                "equals": "APPROVED",
                "bindings": {"value": {"source": "read", "field": "value"}},
            },
            publish,
            {**publish, "id": "normal"},
        ]
        data["edges"] += [
            {"source": "sink", "target": "output", "port": "yes"},
            {"source": "sink", "target": "normal", "port": "no"},
        ]
    elif sink == "extension":
        ext = next(e for e in logic_extensions.catalog() if e["kind"] == "synthetic_service")
        base = create_extension_workflow(ext)
        step = base["nodes"][0]
        step.update(id="sink", bindings={"value": {"source": "read", "field": "value"}})
        data["extensions"] = base["extensions"]
        data["nodes"] += [step, publish]
        data["edges"] += [{"source": "sink", "target": "output"}]
    else:
        child_spec = Workflow.model_validate(
            {
                "id": "echo",
                "name": "Echo",
                "inputs": [{"name": "value"}],
                "example_input": {"value": "input"},
                "nodes": [
                    {**publish, "bindings": {"value": {"source": "input", "field": "value"}}}
                ],
                "edges": [],
            }
        )
        service.save("lab", child_spec, 0)
        child = publish_active(service, "lab", "echo", 1)
        data["child_releases"] = {child["digest"]: child}
        data["nodes"] += [
            {
                "id": "sink",
                "kind": "subworkflow",
                "label": "Call child",
                "child": {"release_id": child["id"], "release_digest": child["digest"]},
                "bindings": {"value": {"source": "read", "field": "value"}},
            },
            publish,
        ]
        data["edges"] += [{"source": "sink", "target": "output"}]
    return Workflow.model_validate(data), op


@pytest.mark.parametrize("phase", ["validator", "runtime"])
@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("sink", ["condition", "extension", "subworkflow"])
def test_st02_validator_and_runtime_deny_untrusted_connections(
    tmp_path, monkeypatch, kind, sink, phase
):
    s = Studio(tmp_path / "origin.sqlite")
    try:
        spec, op = setup_flow(s, sink)
        # Inject a proposed connector class into the internal typed object only.
        # Do not widen R1's accepted connection schema or expose a protocol route.
        catalog = s.catalog("lab")
        catalog[op.id] = op.model_copy(update={"connection": kind})
        codes = {issue.code for issue in validate(spec, catalog)}
        if phase == "validator":
            assert "draft_authority" in codes
            return
        s.save("lab", spec, 0)
        rel = publish_active(s, "lab", spec.id, 1)
        run = s.submit("lab", rel["id"], spec.example_input, "origin-probe")
        original = Operation.model_validate

        def proposed(cls, value, **kwargs):
            parsed = original(value, **kwargs)
            return parsed.model_copy(update={"connection": kind}) if parsed.id == op.id else parsed

        monkeypatch.setattr(Operation, "model_validate", classmethod(proposed))
        monkeypatch.setattr(runtime, "validate", lambda *_: [])
        monkeypatch.setattr(s, "_assert_approved", lambda *_: None)  # isolate origin defense
        for _ in range(5):
            if not s.work_next():
                break
        result = s.view("lab", run["id"])
        assert result["status"] == "blocked"
        assert result["reason"]["code"] == "draft_authority"
        assert result["result"] is None
        receipt = s.receipt("lab", run["id"], result["receipts"]["read"])
        assert receipt["origin"] == "ai_draft"
        assert len(s.items("run", "lab")) == 1  # no child dispatch / authority acquired
    finally:
        s.close()
