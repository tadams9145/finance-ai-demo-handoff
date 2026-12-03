"""Compare real, disconnected fixture inputs without altering their recorded profiles."""

import json
from collections.abc import Iterator
from typing import Any

import pytest
from eva_workflow_sdk.authoring import source_digest
from eva_workflow_sdk.authoring._registry import load_local_registry

from qualification.m1 import run, scorecard
from qualification.m1.bindings import __main__, report
from qualification.m1.run import ROOT, compiled_fixture, execution_identity, read_corpus
from studio_lab.m1_fixtures import build_corpus, content_digest
from studio_lab.m1_fixtures.adapter import scripted_extract
from studio_lab.m1_fixtures.contracts import ExtractionInput


@pytest.fixture(scope="module")
def in_process_adapter() -> Iterator[None]:
    # Studio tests forbid child processes. Keep the real extractor and exercise
    # the isolated CLI separately through the documented command.
    def extract(inputs: list[ExtractionInput]) -> list[dict[str, object]]:
        return [scripted_extract(value).to_wire() for value in inputs]

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(run, "evaluate_isolated", extract)
        yield


@pytest.fixture(scope="module")
def comparison(in_process_adapter: None) -> dict[str, Any]:
    return report.compare()


def _field(result: dict[str, Any], pin: str, name: str) -> dict[str, Any]:
    row = next(row for row in result["comparisons"] if row["binding"] == pin)
    return next(field for field in row["fields"] if field["field"] == name)


def test_compares_actual_reads_and_draft_fallbacks(comparison: dict[str, Any]) -> None:
    assert comparison["release_equivalence"] == "unqualified"
    for product, params, projection in (
        ("sap.get_acr@1", "acr-request-params@1", "acr-request-projection@1"),
        ("sap.open_price_change@1", "acr-agreement-params@1", "acr-open-changes@1"),
    ):
        assert _field(comparison, product, "exits")["status"] == "representation_only"
        assert _field(comparison, params, "binding")["status"] == "semantic_agreement"
        assert _field(comparison, params, "closed")["status"] == "semantic_agreement"
        assert _field(comparison, params, "parameter_names")["status"] == "semantic_agreement"
        types = _field(comparison, params, "fields")
        expected = (
            {"acr_id": "CaseId"} if product == "sap.get_acr@1" else {"agreement_id": "AgreementId"}
        )
        assert types["compiler"] == expected
        assert types["compiler_present"] is True
        assert types["runtime_present"] is False
        assert types["status"] == "unverified"
        for ref, evidence in (
            ("parameter_contract", params),
            ("projection_schema", projection),
            ("freshness", "acr-source-hour@1"),
        ):
            field = _field(comparison, product, ref)
            assert field["status"] == "reference_agreement"
            assert field["evidence_binding"] == evidence
        assert _field(comparison, projection, "closed")["status"] == "semantic_agreement"
        assert _field(comparison, projection, "fields")["status"] == "representation_only"
    extraction = _field(comparison, "acr-extract@3", "output_schema")
    assert extraction["status"] == "reference_agreement"
    assert extraction["evidence_binding"] == "acr-line-facts@1"
    assert _field(comparison, "coe-guidelines@1", "output")["status"] == "mismatch"
    for field in ("authority", "inputs"):
        assert _field(comparison, "coe-guidelines@1", field)["status"] == "unverified"
    rule = next(row for row in comparison["comparisons"] if row["binding"] == "coe-guidelines@1")
    assert rule["runtime"]["screen_parameters"]["normalized_documents"] == "KEYWORD_ONLY"
    assert _field(comparison, "acr-answer-key@1", "alias")["status"] == "mismatch"
    suite = _field(comparison, "acr-answer-key@1", "suite")
    assert (suite["status"], suite["evidence_binding"]) == ("reference_agreement", "acr-scorer@1")
    assert _field(comparison, "acr-scorer@1", "critical_denials")["status"] == "unverified"
    for prompt in ("summary", "return"):
        template = _field(comparison, f"acr-{prompt}-template@1", "template")
        assert template["status"] == "mismatch"
        assert "Verified checks: 1." in template["runtime"]
        assert template["compiler"] != template["runtime"]
        assert _field(comparison, f"acr-{prompt}@1", "output_schema")["status"] == "mismatch"


def test_evidence_retains_side_specific_identities_and_uncovered_pins(
    comparison: dict[str, Any],
) -> None:
    lock = compiled_fixture().lock
    covered = {row["binding"] for row in comparison["comparisons"]}
    registry = load_local_registry()
    runtime_manifest = comparison["runtime"]["manifest"]
    for row in comparison["comparisons"]:
        compiler = row["compiler"]
        runtime = row["runtime"]
        pin = row["binding"]
        assert compiler["artifact_digest"] == lock[pin]
        assert source_digest(registry.artifacts[lock[pin]]) == lock[pin]
        assert json.loads(registry.artifacts[lock[pin]]) == compiler["artifact"]
        for field in row["fields"]:
            if "evidence_binding" in field:
                assert field["evidence_binding"] in covered
        for path, checksum in runtime["files"].items():
            assert source_digest((ROOT / path).read_bytes()) == checksum
        if pin in runtime_manifest["broker_product_digests"]:
            assert runtime["descriptor_digest"] == runtime_manifest["broker_product_digests"][pin]
            assert runtime["descriptor_digest"] != compiler["artifact_digest"]
    uncovered = {
        row["pin"]: row["artifact_digest"] for row in comparison["uncovered_compiler_pins"]
    }
    assert uncovered == {pin: lock[pin] for pin in lock.keys() - covered}
    assert {"coe-specialist@1", "saved-result@1", "local-safeguards@1"} <= uncovered.keys()


def test_extraction_evidence_names_and_binds_the_same_final_case(
    comparison: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    corpus = build_corpus()
    _, digest = execution_identity(compiled_fixture())
    admitted = read_corpus(corpus, digest)
    extraction = next(row for row in comparison["comparisons"] if row["binding"] == "acr-extract@3")
    evidence = extraction["runtime"]
    assert evidence["case_id"] == admitted[-1].case_id != admitted[0].case_id
    assert evidence["input_digest"] == content_digest(admitted[-1].projection.to_wire())
    assert evidence["input_digest"] != content_digest(admitted[0].projection.to_wire())
    monkeypatch.setattr(report, "read_corpus", lambda *_: list(reversed(admitted)))
    with pytest.raises(ValueError, match="designated case"):
        report.compare()


def test_real_scorer_threshold_drift_and_controls(
    comparison: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    original = _field(comparison, "acr-scorer@1", "minimum_extraction_matches")
    assert (original["compiler"], original["runtime"], original["status"]) == (
        41,
        41,
        "semantic_agreement",
    )
    # This module constant is read by Score.passes_provisional_thresholds in the evaluator.
    monkeypatch.setattr(scorecard, "EXTRACTION_MINIMUM", 44)
    drift = report.compare()
    changed = _field(drift, "acr-scorer@1", "minimum_extraction_matches")
    assert (changed["compiler"], changed["runtime"], changed["status"]) == (41, 44, "mismatch")
    scorer = next(r for r in drift["comparisons"] if r["binding"] == "acr-scorer@1")
    assert scorer["runtime"]["extraction_matches"] == 43
    assert scorer["runtime"]["passes_provisional_thresholds"] is False
    assert _field(drift, "acr-scorer@1", "exact_route_outcome_cases") == _field(
        comparison, "acr-scorer@1", "exact_route_outcome_cases"
    )
    assert _field(drift, "sap.get_acr@1", "exits") == _field(comparison, "sap.get_acr@1", "exits")
    assert _field(drift, "acr-return-template@1", "template") == _field(
        comparison, "acr-return-template@1", "template"
    )
    assert drift["release_equivalence"] == "unqualified"


def test_missing_evidence_uses_bounded_cli_diagnostic(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def unavailable() -> None:
        raise KeyError("adapter detail must not be printed")

    monkeypatch.setattr(__main__, "compare", unavailable)
    assert __main__.main() == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert json.loads(output.err) == {
        "error": "binding_evidence_unavailable",
        "detail": "KeyError",
        "release_equivalence": "unqualified",
    }
