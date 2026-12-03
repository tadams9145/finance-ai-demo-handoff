"""Regression checks for the provisional oracle, exact scorer and displayed packet."""

import json

import pytest
from pydantic import ValidationError

from qualification.m1 import scorecard
from qualification.m1.predictions import verify_reply
from qualification.m1.preview import PREVIEW_CASE, packet_example
from qualification.m1.run import ROOT, shifted_labels
from qualification.m1.scorecard import CaseValue, ProvisionalKey, ScoredLine, score
from studio_lab.m1_fixtures import (
    build_corpus,
    content_digest,
    project_extraction,
    scripted_extract,
)


@pytest.fixture
def key() -> ProvisionalKey:
    return ProvisionalKey.load()[0]


def test_oracle_requires_complete_unique_explicit_labels(key):
    with pytest.raises(ValidationError):
        ProvisionalKey.model_validate({**key.model_dump(), "cases": key.cases[1:]})
    with pytest.raises(ValidationError):
        ProvisionalKey.model_validate(
            {**key.model_dump(), "cases": [*key.cases[1:], key.cases[-1]]}
        )
    for field in ("route", "extracted_lines"):
        row = next(v.model_dump() for v in key.cases if v.route is None)
        del row[field]
        with pytest.raises(ValidationError):
            CaseValue.model_validate(row)


def test_duplicate_field_in_key_is_refused(monkeypatch, tmp_path):
    duplicate = scorecard.ORACLE.read_text().replace('"route":', '"route": null, "route":', 1)
    path = tmp_path / "key.json"
    path.write_text(duplicate)
    monkeypatch.setattr(scorecard, "ORACLE", path)
    with pytest.raises(ValueError, match="Duplicate field"):
        ProvisionalKey.load()


def test_complete_exact_score_and_negative_control(key):
    exact = score(key, key.cases)
    assert exact.passes_provisional_thresholds and (
        exact.extraction_passed,
        exact.routing_passed,
    ) == (43, 43)
    assert not score(shifted_labels(key), key.cases).passes_provisional_thresholds
    wrong_route = key.cases[0].model_copy(update={"route": None})
    changed = score(key, [wrong_route, *key.cases[1:]])
    assert (changed.extraction_passed, changed.routing_passed) == (43, 42)
    assert not changed.passes_provisional_thresholds


def test_label_identity_duplicates_unknown_and_missing(key):
    unknown = key.cases[0].model_copy(update={"case_id": "0" * 20})
    results = score(key, [*key.cases[1:], key.cases[1], unknown])
    assert results.missing == (key.cases[0].case_id,)
    assert results.unexpected == (unknown.case_id,)
    assert results.duplicates == (key.cases[1].case_id,)
    assert not results.passes_provisional_thresholds


def test_threshold_compares_exact_decimal_and_currency_with_multiplicity(key):
    row = key.cases[0]
    money = row.extracted_lines[0]
    extra = ScoredLine(item="other", price="11.75", currency="CAD")
    reference = row.model_copy(update={"extracted_lines": [money, extra, money]})
    decimal_equivalent = money.model_copy(update={"price": "150.000000"})
    equal = row.model_copy(update={"extracted_lines": [extra, decimal_equivalent, money]})
    assert reference.comparable_facts() == equal.comparable_facts()
    for changed in (
        [money, extra],
        [extra, money, extra],
        [money, money, extra.model_copy(update={"currency": "USD"})],
    ):
        assert (
            reference.comparable_facts()
            != row.model_copy(update={"extracted_lines": changed}).comparable_facts()
        )
    for invalid_price in (150.0, "1e2", "NaN"):
        with pytest.raises(ValidationError):
            ScoredLine.model_validate({**money.model_dump(), "price": invalid_price})
    wrong = [v.model_copy(update={"agreement_id": "different"}) for v in key.cases[:3]]
    assert score(key, [*wrong[:2], *key.cases[2:]]).passes_provisional_thresholds
    assert not score(key, [*wrong, *key.cases[3:]]).passes_provisional_thresholds


def test_refused_and_invalid_are_distinct_even_with_no_lines(key):
    invalid = next(row for row in key.cases if row.extraction_status == "invalid")
    assert (
        invalid.comparable_facts()
        != invalid.model_copy(update={"extraction_status": "refused"}).comparable_facts()
    )


def fixture_reply():
    corpus = build_corpus()
    request = next(case.request for case in corpus.cases if case.case_id == PREVIEW_CASE)
    projection = project_extraction(request, corpus.attachments)
    return corpus, request, projection, scripted_extract(projection).to_wire()


def test_studio_example_is_the_scored_discrepancy():
    corpus, request, projection, raw = fixture_reply()
    reply = verify_reply(raw, projection)
    generated = packet_example(request, projection, reply, corpus.attachments)
    assert generated == json.loads(
        (ROOT / "studio-ui/src/fixtures/m1-acr-packet.json").read_bytes()
    )
    assert generated["source"]["price"] == "150.00" and generated["candidate"]["price"] == "162.00"


@pytest.mark.parametrize("field", ["schema", "value", "input_digest", "spans"])
def test_omitted_response_field_cannot_score(field):
    _, _, projection, raw = fixture_reply()
    del raw[field]
    with pytest.raises(ValueError):
        verify_reply(raw, projection)


@pytest.mark.parametrize(
    "mutation",
    [
        "span_range",
        "unbound_field",
        "wrong_candidate",
        "unknown_issue",
        "wrong_request",
        "wrong_digest",
    ],
)
def test_original_request_and_source_spans_validate(mutation):
    _, _, projection, raw = fixture_reply()
    if mutation == "span_range":
        raw["spans"][1]["end"] -= 1
    if mutation == "unbound_field":
        raw["spans"][1]["source_path"] = "/unused"
    if mutation == "wrong_candidate":
        raw["value"]["lines"][0]["price"] = "160.00"
        raw["output_digest"] = content_digest(raw["value"])
    if mutation == "unknown_issue":
        raw.update(value=None, spans=[], issue="policy_hold")
    if mutation == "wrong_request":
        raw["input_digest"] = "a" * 64
    if mutation == "wrong_digest":
        raw["spans"][1]["source_digest"] = "a" * 64
    with pytest.raises(ValueError):
        verify_reply(raw, projection)
