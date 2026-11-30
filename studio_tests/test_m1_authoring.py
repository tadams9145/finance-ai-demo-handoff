import json
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from eva_workflow_sdk.authoring import (
    LOCAL_ENVIRONMENT,
    LOCAL_PROFILE,
    LOCAL_PROFILE_DIGEST,
    LOCAL_WORKFLOW_ID,
    AuthoringError,
    BuildRequest,
    BuildResult,
    compile_acr,
    load_local_registry,
    source_digest,
    validate_acr_declaration,
)

SAMPLE_DIR = Path(__file__).resolve().parents[1] / "examples" / "m1-authoring"
SAMPLE = (SAMPLE_DIR / "acr_with_sdk.py").read_bytes()
INSTANT = datetime(2026, 11, 29, tzinfo=UTC)
REQUEST = BuildRequest(
    source_digest(SAMPLE), LOCAL_WORKFLOW_ID, LOCAL_ENVIRONMENT, LOCAL_PROFILE, LOCAL_PROFILE_DIGEST
)
DECLARATION_DIGEST = "sha256:81f1a5c79ac92189078da434d9bc041c6f82ce70b8dac05f663eae8034a9c584"
BEHAVIOR_DIGEST = "sha256:b06d66ea28fb374f415105a9944fb975560cc232c4558689daa478a05c3a050b"


def build(source: bytes = SAMPLE, **kwargs: Any) -> BuildResult:
    return compile_acr(
        source, replace(REQUEST, source_digest=source_digest(source)), at=INSTANT, **kwargs
    )


def test_exact_source_compiles_to_closed_golden_and_ordered_effects() -> None:
    assert REQUEST.source_digest == (
        "sha256:fe927b4c4889462f418463f89287b4748c4b84146ffec43688cda823f07c623a"
    )
    result = build()
    golden = (SAMPLE_DIR / "acr.declaration.json").read_bytes()
    assert result.declaration_bytes == golden
    assert result.declaration == json.loads(golden)
    assert len(result.declaration_bytes) == 766
    assert result.declaration_digest == DECLARATION_DIGEST
    assert result.behavior_digest == BEHAVIOR_DIGEST
    assert [step["id"] for step in result.ordered_steps] == [
        "read_acr",
        "read_open",
        "extract_lines",
        "apply_rules",
        "draft_summary",
        "review_request",
        "finish_approved",
        "draft_return",
        "finish_return",
    ]
    assert result.ordered_steps[1]["binding"] == ["slot:open_change", "parameters:open_change"]
    assert result.ordered_steps[2]["next"] == {"ok": "apply_rules", "needs_review": "apply_rules"}
    assert result.ordered_steps[3]["binding"] == [
        "rules",
        "handle:read_acr",
        "handle:read_open",
        "handle:extract_lines",
    ]
    assert result.ordered_steps[5]["next"] == {
        "approve": "finish_approved",
        "return": "draft_return",
    }
    assert result.ordered_steps[6]["next"] == {"ok": "approved_result"}
    assert result.ordered_steps[8]["next"] == {"ok": "returned"}
    assert result.fixture_build_verified
    assert result.source_attestation_ref == "fixture://acr/build/acr-source-v1"
    assert (
        len(
            {
                result.declaration_digest,
                result.behavior_digest,
                result.policy_bindings_digest,
                result.artifact_digest,
                result.source_digest,
            }
        )
        == 5
    )
    assert result.to_dict()["authority"] == "synthetic-fixture-only"
    for pin in (
        "sap.get_acr@1",
        "sap.open_price_change@1",
        "acr-request-params@1",
        "acr-request-projection@1",
        "acr-agreement-params@1",
        "acr-open-changes@1",
        "acr-extract@3",
        "acr-summary@1",
        "acr-return@1",
        "coe-guidelines@1",
        "acr-review@1",
        "acr-behavior@1",
        LOCAL_ENVIRONMENT,
        LOCAL_PROFILE,
        "fixture-acr-reviewers@1",
        "acr-answer-key@1",
        "acr-scorer@1",
        "acr-summary-template@1",
        "acr-return-template@1",
        "local-safeguards@1",
    ):
        assert pin in result.lock


@pytest.mark.parametrize(
    "edits",
    [
        [
            (
                b"reads=[sap.get_acr, sap.open_price_change]",
                b"reads=[sap.open_price_change,sap.get_acr]",
            ),
            (
                b'"acr-extract", "acr-summary", "acr-return"',
                b'"acr-return","acr-extract","acr-summary"',
            ),
            (b"=0.95", b"=9.500e-1"),
        ],
        [
            (
                b"import sources, workflow",
                b"import workflow as workflow_decl, sources as source_decl",
            ),
            (b"= sources(", b"= source_decl("),
            (b"@workflow(", b"@workflow_decl("),
            (b"def review(run,", b"def review(harness,"),
            (b"run.", b"harness."),
            (b"    opa = ", b"    related_price = "),
            (b", opa, facts", b", related_price, facts"),
            (b"LineFacts", b"ItemFacts"),
        ],
        [
            (
                b'    return run.finish(run.draft("acr-return", findings))',
                b'    else:\n        returned_draft = run.draft("acr-return", findings)\n        return run.finish(returned_draft)',
            )
        ],
        [
            (
                b'    return run.finish(run.draft("acr-return", findings))',
                b'    returned_draft = run.draft("acr-return", findings)\n    return run.finish(returned_draft)',
            )
        ],
        [(b"    item: str\n    price: str", b"    price: str\n    item: str")],
    ],
)
def test_equivalent_source_compiles_as_draft_pending_exact_source_review(
    edits: list[tuple[bytes, bytes]],
) -> None:
    variant = SAMPLE
    for before, after in edits:
        assert before in variant
        variant = variant.replace(before, after)
    original = build()
    draft = build(variant)
    assert draft.declaration_bytes == original.declaration_bytes
    assert draft.behavior_digest == original.behavior_digest
    assert draft.policy_bindings_digest == original.policy_bindings_digest
    assert draft.source_digest != original.source_digest
    assert draft.artifact_digest != original.artifact_digest
    assert not draft.fixture_build_verified
    assert draft.source_attestation_ref is None


@pytest.mark.parametrize(
    ("before", "after", "code"),
    [
        (
            b"from pydantic import BaseModel",
            b"from somewhere import BaseModel",
            "unsupported_syntax",
        ),
        (
            b"class Line(BaseModel):",
            b"class Line(BaseModel):\n    title = 'example'",
            "schema_pin_mismatch",
        ),
        (b"item: str", b"item: int", "schema_pin_mismatch"),
        (
            b"def review(run, acr_id: str):",
            b"def review(run, acr_id: str = 'SYN-1'):",
            "invalid_input_schema",
        ),
        (b"sap = sources", b"acr_id = sources", "symbol_unresolved"),
        (
            b'id="finance.acr-review",',
            b'id="finance.acr-review", id="finance.acr-review",',
            "unsupported_syntax",
        ),
        (
            b'id="finance.acr-review",',
            b'id="finance.acr-review", exits=["send"],',
            "unsupported_syntax",
        ),
        (b"sap.get_acr, sap.open_price_change", b"sap.get_acr, sap.get_acr", "invalid_declaration"),
        (b"sap.open_price_change", b"sap.list_changes", "symbol_unresolved"),
        (b"acr-extract", b"acr-extract@4", "symbol_unresolved"),
        (b"cases/acr-answer-key.csv", b"cases/other.csv", "symbol_unresolved"),
        (b"=0.95,", b"=0.9500000000000000001,", "invalid_declaration"),
        (b"internal-financial", b"operational-metadata", "class_mismatch"),
        (
            b"run.read(sap.open_price_change, acr)",
            b"run.read(sap.open_price_change, acr_id)",
            "unbound_parameter",
        ),
        (b"output=LineFacts", b"output=Line", "schema_pin_mismatch"),
        (b"acr, opa, facts)", b"acr, facts, opa)", "invalid_shape_topology"),
        (b'("acr-summary", findings)', b'("acr-return", findings)', "invalid_shape_topology"),
        (b"if decision.approved:", b"if facts.approved:", "branch_mismatch"),
        (b"if decision.approved:", b"if not decision.approved:", "branch_mismatch"),
        (b"return run.finish(findings)", b"return run.finish(summary)", "invalid_shape_topology"),
        (
            b'run.draft("acr-return", findings)',
            b'run.draft("acr-summary", findings)',
            "invalid_shape_topology",
        ),
        (
            b'return run.finish(run.draft("acr-return", findings))',
            b"return run.finish(findings)",
            "unsupported_syntax",
        ),
        (
            b"    facts = run.extract",
            b"    while acr_id:\n        pass\n    facts = run.extract",
            "unsupported_syntax",
        ),
    ],
)
def test_closed_compiler_rejects_other_meanings(before: bytes, after: bytes, code: str) -> None:
    assert before in SAMPLE
    with pytest.raises(AuthoringError) as error:
        build(SAMPLE.replace(before, after))
    assert error.value.code == code


def test_never_executes_author_module(tmp_path: Path) -> None:
    marker = tmp_path / "unexpected-module-call"
    source = SAMPLE + f"\nopen({str(marker)!r}, 'w')\n".encode()
    with pytest.raises(AuthoringError, match="Expected two imports"):
        build(source)
    assert not marker.exists()


def test_build_context_rejects_missing_or_mismatched_identity() -> None:
    for request, code in [
        (replace(REQUEST, profile=""), "profile_missing"),
        (replace(REQUEST, profile_digest=""), "profile_missing"),
        (replace(REQUEST, profile="acr-local-profile@latest"), "pin_unresolved"),
        (replace(REQUEST, workflow_id="finance.unknown"), "profile_mismatch"),
        (replace(REQUEST, environment="another@1"), "profile_mismatch"),
        (replace(REQUEST, profile_digest=REQUEST.source_digest), "pin_digest_mismatch"),
        (replace(REQUEST, source_digest=DECLARATION_DIGEST), "source_digest_mismatch"),
    ]:
        with pytest.raises(AuthoringError) as error:
            compile_acr(SAMPLE, request, at=INSTANT)
        assert error.value.code == code


def test_registry_rejects_unresolved_ambiguous_and_altered_artifacts() -> None:
    registry = load_local_registry()
    pin = "acr-extract@3"
    registered = registry.entries[pin][0]
    digest = registered["digest"]
    variants = [
        (
            replace(
                registry, entries={key: val for key, val in registry.entries.items() if key != pin}
            ),
            "pin_unresolved",
        ),
        (
            replace(registry, entries={**registry.entries, pin: [registered, registered]}),
            "pin_unresolved",
        ),
        (
            replace(
                registry,
                artifacts={key: val for key, val in registry.artifacts.items() if key != digest},
            ),
            "pin_unresolved",
        ),
        (
            replace(
                registry,
                artifacts={
                    **registry.artifacts,
                    digest: registry.artifacts[digest].replace(b"agreement", b"customer"),
                },
            ),
            "pin_digest_mismatch",
        ),
    ]
    for variant, code in variants:
        with pytest.raises(AuthoringError) as error:
            build(registry=variant)
        assert error.value.code == code


def test_registry_checks_issuer_signature_subject_expiry_and_revocation() -> None:
    registry = load_local_registry()
    pin = "sap.get_acr@1"
    entry = registry.entries[pin][0]
    for key, record in [
        ("consumer", entry["registration"]),
        ("consumer", registry.entries["sap.open_price_change@1"][0]["consumer"]),
        ("registration", {**entry["registration"], "signature": "falsified"}),
    ]:
        invalid = replace(registry, entries={**registry.entries, pin: [{**entry, key: record}]})
        with pytest.raises(AuthoringError) as error:
            build(registry=invalid)
        assert error.value.code == "attestation_invalid"
    with pytest.raises(AuthoringError) as error:
        compile_acr(SAMPLE, REQUEST, at=datetime(2030, 1, 1, tzinfo=UTC))
    assert error.value.code == "attestation_expired"

    for ref in (entry["consumer"]["ref"], build().source_attestation_ref):
        revoked = replace(registry, revoked=frozenset({ref}))
        with pytest.raises(AuthoringError) as error:
            build(registry=revoked)
        assert error.value.code == "attestation_revoked"


def test_wire_declaration_enforces_closed_canonical_set_semantics() -> None:
    result = build()
    assert (
        validate_acr_declaration((SAMPLE_DIR / "acr.declaration.json").read_bytes(), result)
        == result.declaration_bytes
    )
    for raw in (
        result.declaration_bytes.replace(b'"id":', b'"id":"duplicate","id":'),
        result.declaration_bytes.replace(b'"id":', b'"unregistered":false,"id":'),
        result.declaration_bytes.replace(
            b'"acr-return@1","acr-summary@1"', b'"acr-summary@1","acr-return@1"'
        ),
        result.declaration_bytes.replace(b"0.95", b"NaN"),
        result.declaration_bytes.replace(b"0.95", b"1e99999999999999999999999999999999"),
        result.declaration_bytes.replace(b"0.95", b"0.9500001"),
        result.declaration_bytes.replace(b'"agent"', b'"agent\\ud800"'),
        b" " * (64 * 1024 + 1),
    ):
        with pytest.raises(AuthoringError) as error:
            validate_acr_declaration(raw, result)
        assert error.value.code == "invalid_declaration"
    pretty = json.dumps(result.declaration, indent=2).encode()
    assert validate_acr_declaration(pretty, result) == result.declaration_bytes
    decimal_spelling = result.declaration_bytes.replace(b"0.95", b"9.500e-1")
    assert validate_acr_declaration(decimal_spelling, result) == result.declaration_bytes
