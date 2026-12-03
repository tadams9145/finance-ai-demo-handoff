"""Validate the disconnected gateway's reply against the actual projected request."""

import re
from dataclasses import asdict
from typing import Literal

from studio_lab.m1_fixtures import (
    ExtractionInput,
    ExtractResult,
    LineFacts,
    SourceSpan,
    content_digest,
)
from studio_lab.m1_fixtures.adapter import EXTRACTION_SCHEMA
from studio_lab.m1_fixtures.contracts import Request

from .scorecard import CaseValue, ScoredLine, Status
from .screen import preview_disposition

DIGEST = re.compile(r"[a-f0-9]{64}")
INDEX = re.compile(r"/(attachments|lines)/(0|[1-9][0-9]{0,2})")


def _verified_span(
    raw: object, candidate_path: str, projection: ExtractionInput, facts: LineFacts
) -> SourceSpan:
    if not isinstance(raw, dict) or set(raw) != {
        "value_path",
        "source_path",
        "start",
        "end",
        "source_digest",
    }:
        raise ValueError("Incomplete source span.")
    path = raw["source_path"]
    if raw["value_path"] != candidate_path or not isinstance(path, str):
        raise ValueError("Span does not identify the candidate field.")
    start, end = raw["start"], raw["end"]
    source: object
    if path == "/agreement_id" and candidate_path == path:
        source = projection.agreement_id
        if start is not None or end is not None or source != facts.agreement_id:
            raise ValueError("Invalid agreement span.")
    else:
        match = INDEX.fullmatch(path)
        if match is None or candidate_path == "/agreement_id":
            raise ValueError("Span is outside the extraction projection.")
        index = int(match.group(2))
        candidate = facts.lines[int(candidate_path.rsplit("/", 1)[1])]
        if match.group(1) == "lines":
            if index >= len(projection.lines) or start is not None or end is not None:
                raise ValueError("Invalid source line span.")
            source = asdict(projection.lines[index])
            if source != asdict(candidate):
                raise ValueError("Source span does not support the candidate line.")
        else:
            if index >= len(projection.attachments):
                raise ValueError("Unknown attachment span.")
            source = projection.attachments[index]
            if (
                type(start) is not int
                or type(end) is not int
                or not 0 <= start < end <= len(source)
            ):
                raise ValueError("Invalid normalized text range.")
            if source[start:end] != "|".join((candidate.item, candidate.price, candidate.currency)):
                raise ValueError("Excerpt differs from the proposed line.")
    if raw["source_digest"] != content_digest(source):
        raise ValueError("Source span digest differs from the admitted input.")
    return SourceSpan(candidate_path, path, raw["source_digest"], start, end)


def verify_reply(raw: dict[str, object], projection: ExtractionInput) -> ExtractResult:
    if (
        set(raw) != {"schema", "input_digest", "value", "issue", "output_digest", "spans"}
        or raw["schema"] != EXTRACTION_SCHEMA
        or raw["input_digest"] != content_digest(projection.to_wire())
    ):
        raise ValueError("Extraction has no matching schema and request binding.")
    output_digest, spans, issue = raw["output_digest"], raw["spans"], raw["issue"]
    if (
        not isinstance(output_digest, str)
        or not DIGEST.fullmatch(output_digest)
        or not isinstance(spans, list)
    ):
        raise ValueError("Incomplete extraction evidence.")
    input_digest = content_digest(projection.to_wire())
    if issue is not None:
        if raw["value"] is not None or spans:
            raise ValueError("Extraction issue carries an undeclared value.")
        typed_issue: Literal["model_refused", "extract_schema_invalid"]
        if issue == "model_refused" and output_digest == content_digest({"refused": True}):
            typed_issue = "model_refused"
        elif issue == "extract_schema_invalid":
            typed_issue = "extract_schema_invalid"
        else:
            raise ValueError("Unknown or unbound extraction issue.")
        return ExtractResult(None, typed_issue, (), input_digest, output_digest)
    facts = LineFacts.from_wire(raw["value"])
    if content_digest(facts.to_wire()) != output_digest or len(spans) != len(facts.lines) + 1:
        raise ValueError("Candidate value or span count differs from its binding.")
    paths = ["/agreement_id", *(f"/lines/{i}" for i in range(len(facts.lines)))]
    verified = tuple(
        _verified_span(span, path, projection, facts)
        for span, path in zip(spans, paths, strict=True)
    )
    return ExtractResult(facts, None, verified, input_digest, output_digest)


def case_prediction(
    case_id: str,
    request: Request,
    changes: list[str],
    reply: ExtractResult,
    projection: ExtractionInput,
) -> CaseValue:
    value = reply.value
    status: Status
    if value is not None:
        status = "valid" if value.lines else "empty"
    elif reply.issue == "model_refused":
        status = "refused"
    elif reply.issue == "extract_schema_invalid":
        status = "invalid"
    else:
        raise ValueError("Missing extraction cannot be scored.")
    disposition, route = preview_disposition(
        request, changes, value, normalized_documents=projection.attachments
    )
    return CaseValue(
        case_id=case_id,
        agreement_id=value.agreement_id if value is not None else request.agreement_id,
        extraction_status=status,
        extracted_lines=[ScoredLine(**asdict(line)) for line in value.lines]
        if value is not None
        else [],
        disposition=disposition,
        route=route,
    )
