from dataclasses import replace

import pytest

from qualification.m1.screen import preview_disposition
from studio_lab.m1_fixtures import (
    Corpus,
    FixtureCase,
    build_corpus,
    project_extraction,
    scripted_extract,
)


def _documented_cases() -> tuple[Corpus, list[FixtureCase]]:
    corpus = build_corpus()
    cases = [
        case
        for case in corpus.cases
        if any(line.category == "documented" for line in case.request.lines)
    ]
    assert len(cases) == 3
    return corpus, cases


@pytest.mark.parametrize(
    "case_index",
    [
        pytest.param(0, id="attachment-absent"),
        pytest.param(1, id="reference-absent"),
        pytest.param(2, id="reference-incomplete"),
    ],
)
def test_documented_request_holds_without_complete_reference(case_index: int) -> None:
    corpus, cases = _documented_cases()
    request = cases[case_index].request
    projection = project_extraction(request, corpus.attachments)
    reply = scripted_extract(projection)
    assert reply.value is not None
    assert preview_disposition(
        request, [], reply.value, normalized_documents=projection.attachments
    ) == ("insufficient", None)


def test_complete_reference_and_matching_facts_still_require_senior_review() -> None:
    corpus, cases = _documented_cases()
    request = cases[2].request
    attachments = tuple(
        replace(material, normalized_text="Amendment note\nReference: SYN-NOTE-X7")
        if material.attachment == request.attachments[0]
        else material
        for material in corpus.attachments
    )
    projection = project_extraction(request, attachments)
    reply = scripted_extract(projection)
    assert reply.value is not None
    assert preview_disposition(
        request, [], reply.value, normalized_documents=projection.attachments
    ) == ("additional_review", "fixture-senior-review")

    changed = replace(reply.value, lines=(replace(reply.value.lines[0], price="151.00"),))
    assert preview_disposition(
        request, [], changed, normalized_documents=projection.attachments
    ) == ("insufficient", None)
    assert preview_disposition(
        replace(request, attachments=()),
        [],
        reply.value,
        normalized_documents=projection.attachments,
    ) == ("insufficient", None)
