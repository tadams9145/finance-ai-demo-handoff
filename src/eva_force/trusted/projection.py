"""Pure rendering over an already-authorized committed view; no model authority."""

from dataclasses import dataclass
from typing import Literal

from pydantic import Field, ValidationError

from eva_force.contracts.types import ApprovalState, BusinessOutcome, RunView, Wire

TemplateId = Literal[
    "awaiting_review",
    "approved",
    "rejected",
    "expired",
    "superseded",
    "validated",
    "clarification",
    "insufficient_evidence",
    "cancelled",
    "in_progress",
]


class NarrationDraft(Wire):
    """A model may select known IDs only. Free prose and protected values are forbidden."""

    template_id: TemplateId
    fact_refs: tuple[str, ...] = Field(max_length=1)
    event_refs: tuple[str, ...] = Field(max_length=64)


@dataclass(frozen=True, slots=True)
class NarrationProjection:
    template_id: TemplateId
    text: str
    fact_refs: tuple[str, ...]
    event_refs: tuple[str, ...]
    accepted_draft: bool
    fallback_used: bool


def _template(view: RunView) -> tuple[TemplateId, str]:
    if view.lifecycle == "cancelled":
        return "cancelled", "Run cancelled."
    match view.approval_state:
        case ApprovalState.PENDING:
            return "awaiting_review", "Awaiting review."
        case ApprovalState.APPROVED:
            return "approved", "Review approved. No source changes were posted."
        case ApprovalState.REJECTED:
            return "rejected", "Review rejected."
        case ApprovalState.EXPIRED:
            return "expired", "Review expired."
        case ApprovalState.SUPERSEDED:
            return "superseded", "Review superseded."
    match view.business_outcome:
        case BusinessOutcome.VALIDATED_RESULT:
            return "validated", "Validated result available."
        case BusinessOutcome.NEEDS_CLARIFICATION:
            return "clarification", "Confirmed agreement selection required."
        case BusinessOutcome.INSUFFICIENT_EVIDENCE:
            return "insufficient_evidence", "Required evidence unavailable."
    return "in_progress", "Run in progress."


def project_narration(view: RunView, draft: str | None = None) -> NarrationProjection:
    """Call only after current view authorization; optional draft is an offline input.

    The deterministic template owns every word and financial value. Even a valid
    draft only names the exact template and refs already selected from the view.
    """
    template_id, text = _template(view)
    fact_refs = (f"result-{view.run_id}",) if view.result is not None else ()
    event_refs = tuple(f"event-{view.run_id}-{index}" for index in range(min(len(view.events), 64)))
    accepted = False
    if draft is not None and len(draft.encode("utf-8")) <= 4096:
        try:
            selected = NarrationDraft.model_validate_json(draft)
            accepted = (
                selected.template_id == template_id
                and selected.fact_refs == fact_refs
                and selected.event_refs == event_refs
            )
        except ValidationError:
            pass
    if view.result is not None and view.result.amount is not None:
        # Only the trusted template receives these committed financial fields.
        text += f" Validated result: {view.result.currency} {view.result.amount}."
    return NarrationProjection(
        template_id=template_id,
        text=text,
        fact_refs=fact_refs,
        event_refs=event_refs,
        accepted_draft=accepted,
        fallback_used=draft is not None and not accepted,
    )
