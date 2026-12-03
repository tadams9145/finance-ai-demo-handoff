"""Unsigned routing examples used only by the synthetic evaluator."""

import re
from collections import Counter
from decimal import Decimal

from studio_lab.m1_fixtures.contracts import LineFacts, Request

from .scorecard import Disposition

_REFERENCE = re.compile(r"Reference: SYN-NOTE-[A-Z0-9]{2,16}")


def _has_document_reference(request: Request, normalized_documents: tuple[str, ...]) -> bool:
    if not request.attachments or len(normalized_documents) != len(request.attachments):
        return False
    references = {
        line
        for document in normalized_documents
        for line in document.split("\n")
        if line.startswith("Reference:")
    }
    return len(references) == 1 and all(_REFERENCE.fullmatch(line) for line in references)


def preview_disposition(
    request: Request,
    changes: list[str],
    extracted: LineFacts | None,
    *,
    normalized_documents: tuple[str, ...] = (),
) -> tuple[Disposition, str | None]:
    """Calculate a provisional queue from source data and admitted document projections."""
    if request.division != "SYN-MERCURY":
        return "outside_scope", None
    if changes:
        return "open_change", "fixture-return-to-preparer"
    if extracted is None or not extracted.lines or extracted.agreement_id != request.agreement_id:
        return "insufficient", None
    # A document or extraction can raise scrutiny. Only matching original source values
    # can qualify a case for one of the two synthetic queues.
    observed = Counter((r.item, Decimal(r.price), r.currency) for r in extracted.lines)
    original = Counter((r.item, Decimal(r.requested_price), r.currency) for r in request.lines)
    if observed != original:
        return "insufficient", None
    if any(
        row.category not in {"supply", "machine", "documented"} or row.reference_price is None
        for row in request.lines
    ):
        return "insufficient", None
    if any(row.category == "documented" for row in request.lines):
        if not _has_document_reference(request, normalized_documents):
            return "insufficient", None
        return "additional_review", "fixture-senior-review"
    for row in request.lines:
        price = Decimal(row.requested_price)
        if (
            row.category == "machine"
            or price < Decimal("100")
            or price >= Decimal("400")
            or (row.reference_price is not None and price < Decimal(row.reference_price))
        ):
            return "additional_review", "fixture-senior-review"
    return "eligible", "fixture-standard-review"
