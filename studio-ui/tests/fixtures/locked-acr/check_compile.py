"""Compare the fixed canvas specimen and its contract to the real SDK compiler."""

import json
from datetime import UTC, datetime
from pathlib import Path

from eva_workflow_sdk.authoring import (
    LOCAL_ENVIRONMENT,
    LOCAL_PROFILE,
    LOCAL_PROFILE_DIGEST,
    LOCAL_WORKFLOW_ID,
    BuildRequest,
    compile_acr,
    source_digest,
)

FIXTURE = Path(__file__).resolve().parent
EXAMPLE = FIXTURE.parents[3] / "examples" / "m1-authoring"


def main() -> None:
    canvas = json.loads((FIXTURE / "acr.canvas.json").read_bytes())
    context = json.loads((FIXTURE / "acr.compile-context.json").read_bytes())
    selection_keys = (
        "schema_version",
        "workflow_id",
        "owner_role",
        "profile",
        "shape",
        "environment",
        "rules",
        "approvers",
        "tests",
    )
    assert canvas == {
        **{key: context[key] for key in selection_keys},
        "slots": {name: slot["product"] for name, slot in context["slots"].items()},
    }, "The canvas selects a different profile, policy, or named source"

    assert canvas["profile"] == LOCAL_PROFILE, "The canvas selects a different SDK profile"

    source = (EXAMPLE / "acr_with_sdk.py").read_bytes()
    compiled = compile_acr(
        source,
        BuildRequest(
            source_digest(source),
            LOCAL_WORKFLOW_ID,
            LOCAL_ENVIRONMENT,
            LOCAL_PROFILE,
            LOCAL_PROFILE_DIGEST,
        ),
        at=datetime(2026, 11, 29, tzinfo=UTC),
    )
    assert compiled.fixture_build_verified, "The SDK did not verify the source fixture review"

    declaration = {
        "schema_version": canvas["schema_version"],
        "id": canvas["workflow_id"],
        "owner": canvas["owner_role"],
        "shape": canvas["shape"],
        "environment": canvas["environment"],
        "data_class": max(
            (slot["data_class"] for slot in context["slots"].values()),
            key=context["class_order"].index,
        ),
        "inputs": context["input_schema"],
        "trigger": context["schedule"],
        "reads": [
            {"product": product, "data_class": slot["data_class"], "run_as": slot["run_as"]}
            for product, slot in sorted(
                (product, context["slots"][name]) for name, product in canvas["slots"].items()
            )
        ],
        "prompts": sorted(context["prompts"]),
        "rules": canvas["rules"],
        "approvers": canvas["approvers"],
        "tests": canvas["tests"],
        "pass_mark": context["pass_mark"],
        "exits": sorted(context["projections"]),
    }
    # All characters and numbers in this frozen specimen use JSON's simple encodings.
    canvas_bytes = json.dumps(declaration, sort_keys=True, separators=(",", ":")).encode()
    golden = (EXAMPLE / "acr.declaration.json").read_bytes()
    assert canvas_bytes == golden == compiled.declaration_bytes
    print(f"PASS canvas declaration, {len(golden)} bytes, {compiled.declaration_digest}")

    assert context["ordered_steps"] == compiled.ordered_steps
    print(f"PASS nine ordered steps with exact bindings and outcomes, {compiled.behavior_digest}")


if __name__ == "__main__":
    main()
