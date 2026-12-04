"""More than one scripted model operation is allowed, and each new one is an AI draft."""

from typing import Any

import pytest
from eva_workflow_sdk import certified_types as types
from eva_workflow_sdk.bundles import ConnectorPack
from eva_workflow_sdk.contracts import Denied, Operation, Workflow
from eva_workflow_sdk.origins import classify_origin
from eva_workflow_sdk.validation import validate, validate_graph

from studio_lab import fixtures, pricing_demo, type_packs
from studio_lab.model_adapter import Reply, ScriptedAdapter, is_model_call
from studio_lab.runtime import Studio
from studio_tests import sample_type

BUILT_IN = next(op for op in fixtures.operations() if op.id == "model.summary.v1")
NOT_A_DRAFT = "An AI draft operation always returns exactly one text field."


def _model(**changes: Any) -> dict[str, Any]:
    """A second scripted model operation: its own ID and one required text output."""
    return {
        "id": "model.handover-note.v1",
        "label": "Draft handover note",
        "connection": "scripted-model",
        "inputs": [{"name": "topic", "type": "string"}],
        "outputs": [{"name": "note", "type": "string"}],
        "example_input": {"topic": "A fictional handover."},
        "fixture_response": {"note": "Synthetic draft. Check it before use."},
        **changes,
    }


def test_a_second_model_operation_with_its_own_id_and_output_name_is_accepted():
    operation = Operation.model_validate(_model())
    assert operation.id != BUILT_IN.id and classify_origin(operation.connection) == "ai_draft"
    assert types.draft_output(operation) == "note"
    rich = Operation.model_validate(
        _model(
            schema_version=2,
            inputs=[{"name": "topic", "type": "string", "nullable": True}],
            example_input={"topic": None},
        )
    )
    assert types.draft_output(rich) == "note"
    for other in ("model.summary.v2", "drafts.reply", "x"):
        assert Operation.model_validate(_model(id=other)).id == other


def _two_outputs() -> dict[str, Any]:
    outputs = [{"name": "note", "type": "string"}, {"name": "tone", "type": "string"}]
    return _model(outputs=outputs, fixture_response={"note": "Synthetic.", "tone": "calm"})


def _optional_output() -> dict[str, Any]:
    outputs = [{"name": "note", "type": "string", "required": False}]
    return _model(schema_version=2, outputs=outputs, fixture_response={})


def _nullable_output() -> dict[str, Any]:
    outputs = [{"name": "note", "type": "string", "nullable": True}]
    return _model(schema_version=2, outputs=outputs, fixture_response={"note": None})


def _number_output() -> dict[str, Any]:
    return _model(outputs=[{"name": "score", "type": "number"}], fixture_response={"score": 0.5})


def _object_output() -> dict[str, Any]:
    outputs = [
        {"name": "note", "type": "object", "properties": [{"name": "text", "type": "string"}]}
    ]
    return _model(schema_version=2, outputs=outputs, fixture_response={"note": {"text": "x"}})


def _list_output() -> dict[str, Any]:
    outputs = [{"name": "notes", "type": "array", "items": {"type": "string"}}]
    return _model(schema_version=2, outputs=outputs, fixture_response={"notes": ["x"]})


@pytest.mark.parametrize(
    "document",
    [
        _two_outputs,
        _optional_output,
        _nullable_output,
        _number_output,
        _object_output,
        _list_output,
    ],
)
def test_a_new_model_operation_that_is_not_an_ai_draft_is_refused(document):
    data = document()
    with pytest.raises(ValueError, match=NOT_A_DRAFT):
        Operation.model_validate(data)
    # The same contract is an ordinary operation on a connection that writes no draft.
    data.update(schema_version=2, connection="synthetic-fixture")
    assert Operation.model_validate(data).connection == "synthetic-fixture"


def test_every_other_rule_for_an_operation_still_holds_for_a_model_operation():
    case = {"inputs": {"topic": "Another."}, "response": {"note": "Synthetic."}}
    with pytest.raises(ValueError, match="Cases require a synthetic fixture connector"):
        Operation.model_validate(_model(schema_version=2, fixture_cases=[case]))
    with pytest.raises(ValueError, match="Rich contracts require schema version 2"):
        Operation.model_validate(
            _model(inputs=[{"name": "topic", "type": "string", "nullable": True}])
        )
    with pytest.raises(ValueError):  # the example response must be a draft too
        Operation.model_validate(_model(fixture_response={}))
    with pytest.raises(ValueError):
        Operation.model_validate(_model(fixture_response={"note": 7}))
    with pytest.raises(ValueError):
        Operation.model_validate(_model(example_input={}))
    with pytest.raises(ValueError):
        Operation.model_validate(_model(outputs=[], fixture_response={}))
    with pytest.raises(ValueError):
        Operation.model_validate(_model(connection="another-model"))
    with pytest.raises(ValueError, match="synthetic fixtures"):
        ConnectorPack(id="drafts", version="1.0.0", operations=[Operation.model_validate(_model())])


def test_the_built_in_model_operation_is_accepted_exactly_as_before():
    document = BUILT_IN.model_dump(mode="json")
    assert Operation.model_validate(document) == BUILT_IN
    assert types.draft_output(BUILT_IN) == "summary"
    # Its contract was never held to a shape here; a certified type holds it to one.
    document.update(schema_version=2, fixture_response={})
    document["outputs"][0]["required"] = False
    sometimes = Operation.model_validate(document)
    with pytest.raises(ValueError, match=NOT_A_DRAFT):
        types.draft_output(sometimes)
    pricing = type_packs.get("pricing-review").descriptor
    catalog = {op.id: op for op in pricing_demo.operations()}
    assert [
        issue.code for issue in types.check_parts(pricing, {**catalog, sometimes.id: sometimes})
    ] == ["pricing_part_origin"]


def test_a_new_model_operation_s_draft_is_kept_from_facts_and_decisions_like_any_other():
    operation = Operation.model_validate(_model())
    lookup = next(op for op in fixtures.operations() if op.id == "customer.lookup.v1")
    spec = Workflow.model_validate(
        {
            "id": "handover",
            "name": "Handover",
            "inputs": [{"name": "topic", "type": "string"}],
            "example_input": {"topic": "A fictional handover."},
            "nodes": [
                {
                    "id": "draft",
                    "kind": "operation",
                    "label": "Draft the note",
                    "operation": operation.id,
                    "bindings": {"topic": {"source": "input", "field": "topic"}},
                },
                {
                    "id": "lookup",
                    "kind": "operation",
                    "label": "Look someone up",
                    "operation": lookup.id,
                    "bindings": {"customer_id": {"source": "draft", "field": "note"}},
                },
                {
                    "id": "save",
                    "kind": "publish",
                    "label": "Save",
                    "bindings": {"note": {"source": "draft", "field": "note"}},
                },
            ],
            "edges": [
                {"source": "draft", "target": "lookup"},
                {"source": "lookup", "target": "save"},
            ],
        }
    )
    catalog = {operation.id: operation, lookup.id: lookup}
    for check in (validate, validate_graph):
        found = check(spec, catalog)
        assert [(issue.code, issue.node_id, issue.field) for issue in found] == [
            ("draft_authority", "lookup", "customer_id")
        ]


def test_the_shared_second_type_has_its_own_model_operation_and_output_name():
    model = sample_type.MODEL
    assert model.connection == "scripted-model" and model.id != BUILT_IN.id
    assert types.draft_output(model) not in {"summary", types.AI_DRAFT_FIELD}
    assert model.id not in {op.id for op in fixtures.operations()}
    assert model.id not in {op.id for op in pricing_demo.operations()}
    draft_role = next(role for role in sample_type.TYPE.roles if role.ai_draft)
    assert draft_role.operation == model.id
    for include_summary in (True, False):
        spec = sample_type.workflow(include_summary=include_summary)
        used = {node.operation for node in spec.nodes if node.operation}
        assert used == ({model.id} if include_summary else set())
    assert types.check_parts(sample_type.TYPE, {model.id: model}) == []
    type_packs.check(sample_type.PACK)
    # The pricing review's model operation is no part of the second type.
    stranger = sample_type.pinned_document()
    next(n for n in stranger["nodes"] if n["id"] == "summary")["operation"] = BUILT_IN.id
    refused = validate(
        Workflow.model_validate(stranger), {BUILT_IN.id: BUILT_IN}, types=[sample_type.TYPE]
    )
    assert "type_operation_forbidden" in {issue.code for issue in refused}


# On the server: a model operation never runs as a fixture.


class _Recording:
    """The adapter the Studio ships with, and a record of every time it was asked."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, object]]] = []

    def invoke(self, operation_id: str, inputs: Any) -> Reply:
        self.calls.append((operation_id, dict(inputs)))
        return ScriptedAdapter().invoke(operation_id, inputs)


def _brief_workflow() -> Workflow:
    """An ordinary workflow, of no certified type, that saves the second type's draft."""
    return Workflow.model_validate(
        {
            "id": "ticket-brief",
            "name": "Ticket brief",
            "inputs": [{"name": "severity", "type": "string"}, {"name": "queue", "type": "string"}],
            "example_input": {"severity": "normal", "queue": "standard"},
            "nodes": [
                {
                    "id": "draft",
                    "kind": "operation",
                    "label": "Draft a ticket brief",
                    "operation": sample_type.MODEL.id,
                    "bindings": {
                        "severity": {"source": "input", "field": "severity"},
                        "queue": {"source": "input", "field": "queue"},
                    },
                },
                {
                    "id": "save",
                    "kind": "publish",
                    "label": "Save the brief",
                    "bindings": {"brief": {"source": "draft", "field": "brief"}},
                },
            ],
            "edges": [{"source": "draft", "target": "save"}],
        }
    )


def test_every_operation_on_the_model_connection_is_a_model_call():
    assert is_model_call("model.summary.v1", "scripted-model")
    assert is_model_call(sample_type.MODEL.id, sample_type.MODEL.connection)
    assert is_model_call("anything.else.v1", "scripted-model")
    for connection in ("snowflake-fixture", "azure-function-fixture", "synthetic-fixture"):
        assert not is_model_call("model.summary.v1", connection)
        assert not is_model_call(sample_type.MODEL.id, connection)


def test_a_new_model_operation_reaches_the_adapter_and_never_runs_its_fixture(tmp_path):
    adapter = _Recording()
    service = Studio(tmp_path / "model.sqlite", model_adapter=adapter)
    try:
        model, spec = sample_type.MODEL, _brief_workflow()
        service.register("lab", model, actor="author")
        with pytest.raises(Denied):  # the person who registered it cannot approve it
            service.approve("lab", model.id, actor="author")
        assert model.id not in service.catalog("lab")
        service.approve("lab", model.id, actor="approver")
        assert model.id in service.catalog("lab")
        service.save("lab", spec, 0)
        release = service.publish("lab", spec.id, 1)
        service.activate("lab", release["id"], actor="publisher")

        run = service.submit("lab", release["id"], spec.example_input, "brief-run-0001")
        assert service.work_next()
        final = service.view("lab", run["id"])

        # The adapter was asked once, for this operation, with the two bound inputs.
        assert adapter.calls == [(model.id, {"severity": "normal", "queue": "standard"})]
        # It has no script for the operation, so the run stops and nothing is saved.
        assert final["status"] == "blocked" and final["result"] is None
        assert final["reason"] == {
            "code": "model_unavailable",
            "message": "The model produced no usable draft. No result was published.",
        }
        assert "save" not in final["receipts"]
        assert [step["node_id"] for step in final["steps"] if step["status"] == "completed"] == []
        stored = service.get("run", run["id"], "lab")
        assert stored["result"] is None
        # The operation's own example response was never used in place of a model reply.
        assert model.fixture_response["brief"] not in str(final) + str(stored)
        assert not service.work_next()
        assert adapter.calls == [(model.id, {"severity": "normal", "queue": "standard"})]
    finally:
        service.close()
