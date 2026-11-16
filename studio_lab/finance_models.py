"""Wire models for the trusted synthetic ACR case API."""

from typing import Annotated, Any, Literal

from eva_workflow_sdk.models import Digest, RunId
from eva_workflow_sdk.release_contract import ReleaseId, WireTimestamp
from eva_workflow_sdk.reviews import ReviewId
from pydantic import Field

from .contracts import Wire

MAX_SEQUENCE = 2**53 - 1
CaseId = Annotated[str, Field(pattern=r"^ACR-[0-9]{1,24}$")]
AgreementId = Annotated[str, Field(pattern=r"^AGR-[0-9]{1,24}$")]
RequestKey = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{8,80}$")]
EventId = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$")]
Generation = Annotated[int, Field(ge=1, le=MAX_SEQUENCE)]
ExpectedGeneration = Annotated[int, Field(ge=0, le=MAX_SEQUENCE)]
Revision = Annotated[int, Field(ge=1, le=MAX_SEQUENCE)]
Subject = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_-]{0,63}$")]
Recommendation = Literal["continue", "return"]
DecisionId = Annotated[str, Field(pattern=r"^dec_[a-f0-9]{24}$")]
CaseReason = Annotated[str, Field(min_length=1, max_length=240)]
DownstreamStatus = Literal[
    "submitted",
    "rejected",
    "correction_requested",
    "corrected",
    "approved",
    "posting_pending",
    "posting_succeeded",
    "posting_failed",
    "posting_unknown",
]


class RequestIntent(Wire):
    request_key: RequestKey


class CaseUpdate(RequestIntent):
    dossier: dict[str, Any]
    expected_generation: ExpectedGeneration
    reason: CaseReason | None = None


class CaseAssignment(RequestIntent):
    assignee: Subject
    expected_generation: Generation


class DownstreamAppend(RequestIntent):
    event_id: EventId
    sequence: Generation
    revision: Revision
    status: DownstreamStatus
    source_time: WireTimestamp


class DownstreamSnapshot(Wire):
    sequence: Generation
    revision: Revision
    status: DownstreamStatus
    source_time: WireTimestamp
    received_at: WireTimestamp


class DownstreamEvent(DownstreamSnapshot):
    event_id: EventId


class DownstreamPage(Wire):
    events: Annotated[list[DownstreamEvent], Field(max_length=100)]
    next_cursor: str | None
    snapshot: DownstreamSnapshot | None


class Assignment(Wire):
    assignee: Subject
    assigned_by: Subject
    assigned_at: WireTimestamp


class CaseRun(Wire):
    run_id: RunId
    release_id: ReleaseId
    generation: Generation
    status: Literal[
        "queued", "running", "recovering", "awaiting_review", "completed", "blocked", "rejected"
    ]
    created_at: WireTimestamp
    finished_at: WireTimestamp | None
    review_id: ReviewId | None


class Disposition(Wire):
    run_id: RunId
    generation: Generation
    review_id: ReviewId
    decision_id: DecisionId
    packet_digest: Digest
    result_digest: Digest
    recommendation: Recommendation
    published_at: WireTimestamp
    current: bool


class CaseHistory(Wire):
    generation: Generation
    revision: Revision
    source_as_of: WireTimestamp
    changed_at: WireTimestamp
    reason: CaseReason
    run: CaseRun | None
    disposition: Disposition | None


class CaseSummary(Wire):
    acr_id: CaseId
    generation: Generation
    revision: Revision
    division: Annotated[str, Field(min_length=1, max_length=64)]
    agreement_id: AgreementId
    source_as_of: WireTimestamp
    source_fresh: bool
    updated_at: WireTimestamp
    age_seconds: Annotated[int, Field(ge=0)]
    current_run: CaseRun | None
    current_disposition: Disposition | None
    assignment: Assignment | None
    downstream: DownstreamSnapshot | None


class CaseList(Wire):
    cases: Annotated[list[CaseSummary], Field(max_length=100)]


class CaseSnapshot(CaseSummary):
    dossier: dict[str, Any]
    history: Annotated[list[CaseHistory], Field(max_length=50)]
    history_truncated: bool
    policy_disclaimer: str
    sla: Literal["not_configured"]
    risk: Literal["not_configured"]


class Claim(Wire):
    claim_id: Annotated[str, Field(pattern=r"^clm_[a-f0-9]{24}$")]
    acr_id: CaseId
    generation: Generation
    run_id: RunId
    release_id: ReleaseId
    review_id: ReviewId
    decision_id: DecisionId
    packet_digest: Digest
    result_digest: Digest
    recommendation: Recommendation
    fields: dict[str, Any]
    claimed_at: WireTimestamp
    current: bool
    synthetic: Literal[True]


class FixtureRole(Wire):
    subject: Subject
    role: Literal["specialist", "independent_coe", "controls_observer", "supervisor"]
    divisions: Annotated[list[str], Field(max_length=8)]


class PolicyView(Wire):
    policy: dict[str, Any]
    digest: Digest
    disclaimer: str
    unresolved_decisions: Annotated[list[str], Field(max_length=12)]
    roles: Annotated[list[FixtureRole], Field(max_length=8)]
