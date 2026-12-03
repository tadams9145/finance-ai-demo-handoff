"""Projection of one generated discrepancy used by Studio's read-only example."""

from collections import Counter
from dataclasses import asdict
from decimal import Decimal

from studio_lab.m1_fixtures import AttachmentMaterial, ExtractionInput, ExtractResult, Request
from studio_lab.m1_fixtures.adapter import EXTRACTION_PROMPT, SCRIPTED_MODEL
from studio_lab.m1_fixtures.drafts import DraftInput, render_draft, scripted_draft
from studio_lab.m1_read_broker import GET_ACR

PREVIEW_CASE = "6fa150b009efa6e06d2e"


def packet_example(
    request: Request,
    projection: ExtractionInput,
    reply: ExtractResult,
    material: tuple[AttachmentMaterial, ...],
) -> dict[str, object]:
    if reply.value is None or len(reply.value.lines) != 1 or len(request.lines) != 1:
        raise ValueError("Unexpected review preview case.")
    source, candidate = request.lines[0], reply.value.lines[0]
    span = next(span for span in reply.spans if span.value_path == "/lines/0")
    if (
        span.source_path != "/attachments/0"
        or span.start is None
        or span.end is None
        or candidate.item != source.item
        or source.requested_price == candidate.price
    ):
        raise ValueError("The preview requires a traceable price discrepancy.")
    document = next(entry for entry in material if entry.attachment == request.attachments[0])
    excerpt = projection.attachments[0][span.start : span.end]
    source_items = Counter(
        (row.item, Decimal(row.requested_price), row.currency) for row in request.lines
    )
    proposed_items = Counter(
        (row.item, Decimal(row.price), row.currency) for row in reply.value.lines
    )
    matched = (source_items & proposed_items).total()
    counts = DraftInput(
        verified_count=matched,
        review_count=max(len(request.lines), len(reply.value.lines)) - matched,
    )
    draft = render_draft(
        "acr-summary@1", counts, scripted_draft("acr-summary@1", counts), policy_permits=True
    )
    return {
        "caseId": PREVIEW_CASE,
        "source": {
            "item": source.item,
            "price": source.requested_price,
            "currency": source.currency,
            "route": GET_ACR,
            "fieldPath": "/lines/0/requested_price",
        },
        "candidate": {
            **asdict(candidate),
            "model": SCRIPTED_MODEL,
            "prompt": EXTRACTION_PROMPT,
            "document": document.filename,
            "start": span.start,
            "end": span.end,
            "excerpt": excerpt,
        },
        "draft": {"text": draft.text, "origin": draft.origin},
    }
