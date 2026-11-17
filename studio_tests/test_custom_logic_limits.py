"""Deterministic boundary checks without opening sockets or running processes."""

from io import BytesIO

import pytest
from eva_workflow_sdk import ReleaseContract, Workflow, WorkflowBundle
from eva_workflow_sdk.consumer_lock import load_consumer_lock
from eva_workflow_sdk.contracts import ReleaseMaterial, ReleaseRecord, digest, encoded
from eva_workflow_sdk.logic_contract import validate_case_batch, validate_definition_shape

from scripts.verify_logic_limits import KIB, MIB, logic_definition, workflow_spec
from studio_lab.logic_engine import evaluate_definition, parse_expression
from studio_lab.server import _BodyError, _request_body
from studio_lab.strict_json import check_depth


def test_loopback_defers_body_reads_until_framing_is_accepted():
    payload = BytesIO(b"test")
    for lengths, transfer in [(["1", "1"], []), (["1"], ["chunked"]), ([], ["gzip", "chunked"])]:
        with pytest.raises(_BodyError) as failure:
            _request_body(payload, lengths, transfer, 4)
        assert failure.value.status == 400
        assert payload.tell() == 0

    with pytest.raises(_BodyError) as failure:
        _request_body(payload, ["5"], [], 4)
    assert failure.value.status == 413
    assert payload.tell() == 0
    assert _request_body(payload, ["4"], [], 4) == b"test"

    framed = BytesIO(b"2\r\nte\r\n3\r\nXXX\r\n0\r\n\r\n")
    with pytest.raises(_BodyError) as failure:
        _request_body(framed, [], ["chunked"], 4)
    assert failure.value.status == 413
    assert framed.read() == b"XXX\r\n0\r\n\r\n"


def test_json_depth_ceiling_ignores_quoted_delimiters():
    check_depth("[" * 64 + '"literal []{}\\""' + "]" * 64)
    with pytest.raises(ValueError, match="json_depth"):
        check_depth("[" * 65 + "0" + "]" * 65)


def base_rule():
    return logic_definition(1024, fill="a")


def literal(clause, value, kind="integer"):
    return {"id": clause, "op": "literal", "type": kind, "value": value}


def test_ast_node_count_at_and_over():
    rule = base_rule()
    rule["cases"] = []
    rule["output_fields"] = [{"name": "answer", "type": "string"}]
    args = [literal(f"term-{i}", "x", "string") for i in range(511)]
    rule["outputs"]["answer"] = {"id": "concat", "op": "concat", "args": args}
    assert evaluate_definition(rule, {})["outputs"] == {"answer": "x" * 511}
    args.append(literal("overflow", "x", "string"))
    with pytest.raises(ValueError, match="depth limit"):
        validate_definition_shape(rule)


def test_ast_depth_at_and_over():
    rule = base_rule()
    rule["cases"] = []
    result = literal("initial", 0)

    def add(i, arg):
        return {"id": f"add-{i}", "op": "add", "args": [arg, literal(f"increment-{i}", 1)]}

    for i in range(15):
        result = add(i, result)
    rule["outputs"]["answer"] = result
    assert evaluate_definition(rule, {})["outputs"] == {"answer": 15}
    rule["outputs"]["answer"] = add(15, result)
    with pytest.raises(ValueError, match="depth limit"):
        validate_definition_shape(rule)


def test_table_rows_at_and_over():
    rule = base_rule()
    rule["cases"] = []
    rule["outputs"] = {}
    rows = [
        {
            "id": f"r-{i}",
            "when": literal(f"when-{i}", i == 49, "boolean"),
            "outputs": {"answer": literal(f"out-{i}", i)},
        }
        for i in range(50)
    ]
    rule["table"] = {"rows": rows, "otherwise": {"answer": literal("else", -1)}}
    assert evaluate_definition(rule, {})["outputs"] == {"answer": 49}
    rows.append(
        {
            "id": "extra-row",
            "when": literal("extra-condition", False, "boolean"),
            "outputs": {"answer": literal("extra-answer", -1)},
        }
    )
    with pytest.raises(ValueError, match="collection"):
        validate_definition_shape(rule)


def test_case_count_and_payload_canonical_bytes_at_and_over():
    rule = base_rule()
    cases = [{**rule["cases"][0], "id": f"case-{i}"} for i in range(100)]
    validate_case_batch(cases, rule)
    with pytest.raises(ValueError, match="collection"):
        validate_case_batch([*cases, {**cases[0], "id": "extra"}], rule)

    payload = {"notes": [""] * 8}
    # Each non-ASCII character expands from two raw bytes to six canonical bytes.
    count, tail = divmod(16000 - len(encoded(payload)), 6)
    for i in range(len(payload["notes"])):
        payload["notes"][i] = "é" * min(count, 1000)
        count -= min(count, 1000)
    payload["notes"][-1] += "x" * tail
    assert len(encoded(payload)) == 16000
    assert evaluate_definition(rule, payload)["outputs"] == {"answer": 3}
    payload["notes"][-1] += "x"
    result = evaluate_definition(rule, payload)
    assert result["kind"] == "input_error" and result["code"] == "invalid_input"


def test_operation_count_at_and_over():
    rule = base_rule()
    rule["inputs"][0]["required"] = True
    padding = ",".join(['""'] * 294)
    rule["derived"] = [
        {
            "id": "mapping",
            "name": "mapped",
            "expr": parse_expression(
                'map(notes,map(notes,to_decimal(length(concat(""))),"inner"),"outer")',
                id_prefix="mapping",
            ),
        },
        {
            "id": "padding",
            "name": "padded",
            "expr": parse_expression(f"concat({padding})", id_prefix="padding"),
        },
    ]
    result = evaluate_definition(rule, {"notes": ["x"] * 49})
    assert result["outputs"] == {"answer": 3}
    assert result["budget"] == {"operations": 10_000}
    rule["outputs"]["answer"] = parse_expression('length("")', id_prefix="out")
    result = evaluate_definition(rule, {"notes": ["x"] * 49})
    assert result["kind"] == "evaluation_error" and result["code"] == "budget_exceeded"
    assert result["budget"] == {"operations": 10_000}


def frozen_rule(label, size):
    rule = logic_definition(size, identifier=label, fill="a")
    return {"id": label, "version": 1, "digest": digest(rule), "definition": rule}


def release_record(workflow, version):
    material = ReleaseMaterial(spec=workflow, operations={}, team="lab")
    return ReleaseRecord(
        id=f"rel_{version:024x}",
        workflow_id=workflow.id,
        version=1,
        digest=digest(material),
        material=material,
        created_at="2026-11-17T00:00:00Z",
    )


@pytest.fixture(scope="module")
def aggregate():
    full = [frozen_rule(f"full-{i}", 256 * KIB) for i in range(31)]
    first = release_record(Workflow.model_validate(workflow_spec("first", full[:16])), 1)

    def parent(last_size):
        second_rule = frozen_rule("variable", last_size)
        second = release_record(
            Workflow.model_validate(workflow_spec("second", [*full[16:], second_rule])), 2
        )
        children = [first, second]
        nodes = [
            {
                "id": f"step-{i}",
                "kind": "subworkflow",
                "label": "Call",
                "child": {"release_id": child.id, "release_digest": child.digest},
            }
            for i, child in enumerate(children)
        ]
        nodes.append(
            {
                "id": "end",
                "kind": "publish",
                "label": "Publish",
                "bindings": {"answer": {"source": "step-1", "field": "answer"}},
            }
        )
        return Workflow.model_validate(
            {
                "id": "parent",
                "name": "Aggregate capacity check",
                "schema_version": 4,
                "inputs": [],
                "example_input": {},
                "nodes": nodes,
                "logic_definitions": {},
                "child_releases": {item.digest: item.model_dump() for item in children},
                "edges": [
                    {"source": "step-0", "target": "step-1"},
                    {"source": "step-1", "target": "end"},
                ],
            }
        )

    return parent


def test_bundle_canonical_artifact_at_and_over(aggregate):
    initial_size = 225 * KIB
    base = WorkflowBundle.build(aggregate(initial_size), [])
    size_at_limit = initial_size + (8 * MIB - len(base.dumps()))
    accepted = WorkflowBundle.build(aggregate(size_at_limit), [])
    assert len(accepted.dumps().encode()) == 8 * MIB
    assert WorkflowBundle.load(accepted.dumps()).digest == accepted.digest
    with pytest.raises(ValueError, match="Bundle is too large"):
        WorkflowBundle.build(aggregate(size_at_limit + 1), [])


def test_release_contract_canonical_artifact_and_manifest_at_and_over(aggregate):
    initial_size = 225 * KIB

    def release(last_size):
        return ReleaseContract(schema_version=2, release=release_record(aggregate(last_size), 3))

    base = release(initial_size)
    size_at_limit = initial_size + (8 * MIB - len(base.dumps()))
    accepted = release(size_at_limit)
    assert len(accepted.dumps().encode()) == 8 * MIB
    assert ReleaseContract.load(accepted.dumps()).release.digest == accepted.release.digest
    with pytest.raises(ValueError, match="Release contract is too large"):
        release(size_at_limit + 1)

    manifest = accepted.manifest("0.10.0")
    assert len(manifest["logic_digests"]) == 32
    maximum = encoded(manifest).ljust(256 * KIB)
    assert load_consumer_lock(maximum) == manifest
    with pytest.raises(ValueError, match="Invalid consumer lock manifest"):
        load_consumer_lock(maximum + " ")
