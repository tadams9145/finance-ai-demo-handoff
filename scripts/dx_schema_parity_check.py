"""Compare Python and TypeScript validation of the same canonical JSON payloads."""

import argparse
import json
import subprocess
from pathlib import Path
from typing import Any

from eva_workflow_sdk.codegen import _published_fields
from eva_workflow_sdk.contracts import FieldSpec, ValueSchema, Workflow, digest, encoded
from eva_workflow_sdk.release_contract import ReleaseContract

from studio_lab.contracts import check_payload

ROOT = Path(__file__).resolve().parents[1]


def branch_contract(fields: list[FieldSpec], inputs: dict[str, Any]) -> ReleaseContract:
    workflow = Workflow.model_validate(
        {
            "schema_version": 2,
            "id": "parity",
            "name": "Parity fixture",
            "inputs": [item.model_dump() for item in fields],
            "example_input": inputs,
            "nodes": [
                {
                    "id": "choice",
                    "kind": "condition",
                    "label": "Choose",
                    "equals": "fast",
                    "bindings": {"value": {"source": "input", "field": "route"}},
                },
                {
                    "id": "fast",
                    "kind": "publish",
                    "label": "Fast",
                    "bindings": {"date": {"source": "input", "field": "profile", "path": ["date"]}},
                },
                {
                    "id": "slow",
                    "kind": "publish",
                    "label": "Slow",
                    "bindings": {"details": {"source": "input", "field": "profile"}},
                },
            ],
            "edges": [
                {"source": "choice", "target": "fast", "port": "yes"},
                {"source": "choice", "target": "slow", "port": "no"},
            ],
        }
    )
    material = {"spec": workflow.model_dump(), "operations": {}, "team": "fixture"}
    return ReleaseContract.model_validate(
        {
            "schema_version": 1,
            "release": {
                "id": "rel_" + "1" * 24,
                "workflow_id": "parity",
                "version": 1,
                "digest": digest(material),
                "material": material,
                "created_at": "2026-11-12T00:00:00Z",
            },
        }
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dist",
        type=Path,
        default=ROOT / "packages/eva-workflow-client/dist",
        help="Compiled TypeScript SDK directory.",
    )
    args = parser.parse_args()
    rich = [
        FieldSpec(name="route", enum=["fast", "slow"]),
        FieldSpec(
            name="profile",
            type="object",
            properties=[
                FieldSpec(name="date", format="date"),
                FieldSpec(name="amount", format="decimal", nullable=True),
                FieldSpec(
                    name="counts",
                    type="array",
                    required=False,
                    items=ValueSchema(type="integer"),
                    max_items=2,
                ),
            ],
        ),
    ]
    inputs = {
        "route": "fast",
        "profile": {"date": "2024-02-29", "amount": "0.01", "counts": [0, 1]},
    }
    contract = branch_contract(rich, inputs)
    published = _published_fields(contract.bundle())
    properties = [FieldSpec(name=f"field_{number}", required=False) for number in range(12)]
    groups = [
        FieldSpec(name=f"group_{number}", type="object", properties=properties, required=False)
        for number in range(5)
    ]
    # Four groups have 52 nodes. Two six-node groups reach the bound.
    additional = [
        FieldSpec(name=f"item_{number}", type="object", properties=properties[:5], required=False)
        for number in range(2)
    ]
    schemas = {
        "rich": rich,
        "text": [FieldSpec(name="value")],
        "number": [FieldSpec(name="value", type="number", enum=[0, 1.0])],
        "portable": [FieldSpec(name="value", type="number")],
        "array": [FieldSpec(name="value", type="array", items=ValueSchema(type="string"))],
        "schema64": groups[:4] + additional,
        "schema65": groups,
    }
    cases: list[dict[str, Any]] = []
    expected: dict[str, bool] = {}

    def add(name: str, schema: str, value: Any, valid: bool, *, branch: str | None = None) -> None:
        if name in expected:
            raise AssertionError("Duplicate fixture name.")
        fields = published[branch] if branch else schemas[schema]
        try:
            check_payload(fields, value)
            accepted = True
        except (TypeError, ValueError):
            accepted = False
        if accepted != valid:
            raise AssertionError(f"Python disagrees with the declared result for {name}.")
        cases.append({"name": name, "schema": schema, "value": value, "branch": branch})
        expected[name] = valid

    def profile(**changes: Any) -> dict[str, Any]:
        return {**inputs, "profile": {**inputs["profile"], **changes}}

    add("nested-valid", "rich", inputs, True)
    add(
        "optional-missing-nullable-present",
        "rich",
        {"route": "fast", "profile": {"date": "0001-01-01", "amount": None}},
        True,
    )
    add(
        "required-nullable-missing",
        "rich",
        {"route": "fast", "profile": {"date": "2024-02-29"}},
        False,
    )
    add("closed-root", "rich", {**inputs, "extra": None}, False)
    add("closed-nested", "rich", profile(extra=None), False)
    add("wrong-root-type", "rich", [], False)
    add("nonnull-object", "rich", {**inputs, "profile": None}, False)
    add("enum-unknown", "rich", {**inputs, "route": "other"}, False)
    add("date-century-leap", "rich", profile(date="2000-02-29"), True)
    add("date-century-invalid", "rich", profile(date="1900-02-29"), False)
    add("date-february-overflow", "rich", profile(date="2025-02-29"), False)
    add("date-zero-year", "rich", profile(date="0000-01-01"), False)
    add("date-trailing-newline", "rich", profile(date="2024-02-29\n"), False)
    add("decimal-exact", "rich", profile(amount="-999999999999999999.123456"), True)
    add("decimal-float", "rich", profile(amount=0.01), False)
    add("decimal-leading-zero", "rich", profile(amount="01.20"), False)
    add("decimal-exponent", "rich", profile(amount="1.0e2"), False)
    add("decimal-long-fraction", "rich", profile(amount="0.1234567"), False)
    add("array-length", "rich", profile(counts=[1, 2, 3]), False)
    add("integer-wire-float", "rich", profile(counts=[1.0]), False)
    add("integer-wire-bool", "rich", profile(counts=[True]), False)
    add("number-enum-integer", "number", {"value": 1}, True)
    add("number-enum-float", "number", {"value": 1.0}, True)
    add("number-enum-negative-zero", "number", {"value": -0.0}, True)
    add("number-enum-bool", "number", {"value": True}, False)
    add("number-enum-miss", "number", {"value": 0.1}, False)
    add("number-portable-limit", "portable", {"value": 2**53 - 1}, True)
    add("number-portable-overflow", "portable", {"value": 2**53}, False)
    add("number-small-float", "portable", {"value": 1e-50}, True)
    add("string-codepoint-limit", "text", {"value": "🧪" * 2000}, False)
    add("string-unicode-under-wire-limit", "text", {"value": "🧪" * 1300}, True)
    add("string-character-limit", "text", {"value": "a" * 2000}, True)
    add("string-character-overflow", "text", {"value": "a" * 2001}, False)
    add("array-default-limit", "array", {"value": [""] * 50}, True)
    add("array-default-overflow", "array", {"value": [""] * 51}, False)
    exact = {"value": ["a" * 2000] * 7 + ["b" * 1965]}
    assert len(encoded(exact)) == 16000
    add("payload-exact-limit", "array", exact, True)
    add("payload-over-limit", "array", {"value": [*exact["value"][:-1], "b" * 1966]}, False)
    add("schema-exact-limit", "schema64", {}, True)
    add("schema-over-limit", "schema65", {}, False)
    add("publish-fast-valid", "", {"date": "2024-02-29"}, True, branch="fast")
    add("publish-fast-wrong-branch", "", {"details": inputs["profile"]}, False, branch="fast")
    add("publish-fast-format", "", {"date": "2024-02-30"}, False, branch="fast")
    add("publish-slow-valid", "", {"details": inputs["profile"]}, True, branch="slow")
    add(
        "publish-slow-extra-field",
        "",
        {"details": inputs["profile"], "date": "2024-02-29"},
        False,
        branch="slow",
    )
    add(
        "publish-slow-nested-float",
        "",
        {"details": {**inputs["profile"], "counts": [1.0]}},
        False,
        branch="slow",
    )

    document = {
        "contract": contract.dumps(),
        "cases": cases,
        "schemas": {
            name: [field.model_dump() for field in fields] for name, fields in schemas.items()
        },
    }
    result = subprocess.run(
        ["node", str(ROOT / "scripts/dx_schema_parity_check.mjs"), str(args.dist.resolve())],
        input=encoded(document),
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )
    actual = json.loads(result.stdout)
    if actual != expected:
        disagreements = sorted(name for name in expected if expected[name] != actual.get(name))
        raise AssertionError(f"Cross-language validation disagreement: {', '.join(disagreements)}")
    print(
        json.dumps(
            {
                "schema_version": 1,
                "cases": len(expected),
                "accepted": sum(expected.values()),
                "rejected": len(expected) - sum(expected.values()),
                "branch_cases": sum(case["branch"] is not None for case in cases),
                "disagreements": [],
                "results": expected,
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
