"""Public wire models. Authentication supplies the principal outside the request."""

from datetime import date
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import (
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StrictInt,
    StringConstraints,
)
from pydantic.alias_generators import to_camel

Identifier = Annotated[
    str, StringConstraints(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_.:-]+$")
]
Money = Annotated[
    str, StringConstraints(max_length=22, pattern=r"^-?(0|[1-9][0-9]{0,15})\.[0-9]{2}$")
]


def _version_one(value: object) -> int:
    if type(value) is not int or value != 1:
        raise ValueError("unsupported schema version")
    return value


def _calendar_date(value: object) -> date:
    if type(value) is date:
        return value
    if isinstance(value, str) and len(value) == 10:
        parsed = date.fromisoformat(value)
        if parsed.isoformat() == value:
            return parsed
    raise ValueError("expected ISO calendar date")


SchemaVersion = Annotated[Literal[1], BeforeValidator(_version_one)]
CalendarDate = Annotated[date, BeforeValidator(_calendar_date)]
SHA256 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
Currency = Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]
TimeZoneName = Annotated[
    str,
    StringConstraints(
        max_length=96, pattern=r"^[A-Za-z][A-Za-z0-9_+.-]*(/[A-Za-z][A-Za-z0-9_+.-]*)*$"
    ),
]
Workflow = Literal["dsr", "acr"]


class Wire(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, alias_generator=to_camel, populate_by_name=True
    )


class Principal(Wire):
    app: Identifier
    user: Identifier


class TypedAdjustment(Wire):
    kind: Literal["typed"]
    schema_version: SchemaVersion
    revision: Identifier
    amount: Money
    currency: Currency


class LoaderAdjustment(Wire):
    kind: Literal["loader"]
    approved_source_id: Identifier
    locator: Identifier
    revision: Identifier


class Selection(Wire):
    scope: Identifier
    period: CalendarDate
    supersedes_run_id: Identifier | None = None


class DSRStart(Selection):
    workflow: Literal["dsr"]
    report_id: Identifier
    timezone: TimeZoneName
    adjustment: Annotated[TypedAdjustment | LoaderAdjustment, Field(discriminator="kind")]


class ACRStart(Selection):
    workflow: Literal["acr"]
    agreement_selection: Identifier | None = None
    change_type: Literal["pricing", "inquiry"]
    input_ref: Identifier | None = None


Start = Annotated[DSRStart | ACRStart, Field(discriminator="workflow")]


def subject_of(start: Start) -> str | None:
    return start.report_id if isinstance(start, DSRStart) else start.agreement_selection


class Lifecycle(StrEnum):
    ACCEPTED = "accepted"
    RUNNING = "running"
    BLOCKED = "blocked"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    FAILED = "failed"


class BusinessOutcome(StrEnum):
    UNDETERMINED = "undetermined"
    NEEDS_CLARIFICATION = "needs_clarification"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    VALIDATED_RESULT = "validated_result"


class ApprovalState(StrEnum):
    NOT_REQUIRED = "not_required"
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXPIRED = "expired"
    SUPERSEDED = "superseded"


class Admission(Wire):
    run_id: Identifier
    status_url: str
    existing: bool


class ReportResult(Wire):
    schema_version: SchemaVersion = 1
    run_id: Identifier
    workflow: Workflow
    subject: Identifier
    period: CalendarDate
    amount: Money | None = None
    currency: Currency | None = None
    scale: int | None = None
    source_as_of: AwareDatetime
    generated_at: AwareDatetime
    adjustment_revision: Identifier | None = None
    rule_version: Identifier
    source_version: Identifier
    finding: Identifier | None = None


class RunView(Wire):
    run_id: Identifier
    lifecycle: Lifecycle
    business_outcome: BusinessOutcome
    approval_state: ApprovalState
    reason_code: Identifier | None = None
    summary: str | None = None
    result: ReportResult | None = None
    evidence_refs: list[str]
    events: list[str]
    supersedes_run_id: Identifier | None = None


class DecisionRequest(Wire):
    packet_version: Annotated[StrictInt, Field(gt=0)]
    served_digest: SHA256
    action: Literal["approve", "reject"]
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=256)]
    idempotency_key: Identifier


class ReviewPacket(Wire):
    schema_version: SchemaVersion = 1
    run_id: Identifier
    packet_version: Annotated[StrictInt, Field(gt=0)]
    served_digest: SHA256
    result: ReportResult
    expires_at: AwareDatetime


class DecisionResponse(Wire):
    run_id: Identifier
    packet_version: Annotated[StrictInt, Field(gt=0)]
    decision_id: Identifier
    approval_state: ApprovalState
    existing: bool
