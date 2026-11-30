"""Bounded text candidates and pinned fallbacks for the synthetic review profile."""

from dataclasses import dataclass
from typing import Literal

DraftPrompt = Literal["acr-summary@1", "acr-return@1"]
DraftStatus = Literal[
    "candidate", "model_refused", "route_unavailable", "quota_held", "outcome_unknown"
]


@dataclass(frozen=True, slots=True)
class DraftInput:
    """Projected trusted findings counts. Raw claims and attachment text stay out."""

    verified_count: int
    review_count: int

    def __post_init__(self) -> None:
        if not all(
            type(count) is int and 0 <= count <= 100
            for count in (self.verified_count, self.review_count)
        ):
            raise ValueError("fixture_findings_count")


@dataclass(frozen=True, slots=True)
class DraftReply:
    status: DraftStatus
    candidate: object = None


@dataclass(frozen=True, slots=True)
class DraftRender:
    text: str | None
    origin: Literal["scripted_model", "trusted_template"] | None
    template: str | None
    reason: str | None


@dataclass(frozen=True, slots=True)
class _Template:
    candidate_prefix: str
    fallback_prefix: str
    version: str


_TEMPLATES = {
    "acr-summary@1": _Template("Review summary", "Review checklist", "acr-summary-template@1"),
    "acr-return@1": _Template("Return note", "Return checklist", "acr-return-template@1"),
}


def _render(prefix: str, findings: DraftInput) -> str:
    return (
        f"{prefix}. Verified checks: {findings.verified_count}. "
        f"Checks for reviewer follow-up: {findings.review_count}."
    )


def scripted_draft(prompt: DraftPrompt, findings: DraftInput) -> DraftReply:
    template = _TEMPLATES[prompt]
    return DraftReply("candidate", {"text": _render(template.candidate_prefix, findings)})


def render_draft(
    prompt: DraftPrompt,
    findings: DraftInput,
    reply: DraftReply,
    *,
    policy_permits: bool,
) -> DraftRender:
    """Validate template-only claims and retain a distinct bounded hold for uncertain calls."""
    template = _TEMPLATES[prompt]
    if reply.status == "outcome_unknown":
        return DraftRender(None, None, None, "outcome_unknown")
    if policy_permits is not True:
        return DraftRender(None, None, None, "policy_filter_held")
    if reply.status == "candidate":
        expected = scripted_draft(prompt, findings).candidate
        candidate = reply.candidate
        if (
            type(candidate) is dict
            and candidate.keys() == {"text"}
            and type(candidate["text"]) is str
            and candidate == expected
        ):
            return DraftRender(candidate["text"], "scripted_model", None, None)
        reason = "draft_schema_invalid"
    elif reply.status in {"model_refused", "route_unavailable", "quota_held"}:
        reason = reply.status
    else:
        raise ValueError("fixture_draft_status")
    return DraftRender(
        _render(template.fallback_prefix, findings), "trusted_template", template.version, reason
    )
