"""Public, permitted evidence metadata and committed run history. No source rows or tokens."""

from typing import Annotated, Literal

from pydantic import AwareDatetime, Field, StrictBool, StrictInt

from eva_force.contracts.operations import Operation
from eva_force.contracts.types import (
    SHA256,
    ApprovalState,
    BusinessOutcome,
    CalendarDate,
    Identifier,
    Lifecycle,
    SchemaVersion,
    Wire,
)


class EvidenceView(Wire):
    schema_version: SchemaVersion = 1
    run_id: Identifier
    receipt_ref: Identifier
    invocation_id: Identifier
    operation: Operation
    invocation_state: Literal["succeeded"]
    integrity: Literal["verified"]
    used_by_result: StrictBool
    scope: Identifier
    subject: Identifier
    period: CalendarDate
    release_id: Identifier
    rule_version: Identifier
    profile_digest: SHA256
    parameter_digest: SHA256
    content_digest: SHA256
    source_version: Identifier
    source_execution_id: Identifier
    source_as_of: AwareDatetime
    captured_at: AwareDatetime
    age_at_capture_seconds: Annotated[float, Field(allow_inf_nan=False)]
    max_source_age_seconds: Annotated[StrictInt, Field(gt=0)]
    row_count: Annotated[StrictInt, Field(ge=0)]
    complete: StrictBool
    truncated: StrictBool


class RecordedReason(Wire):
    code: Identifier
    description: Annotated[str, Field(max_length=200)]


class RunStep(RecordedReason):
    sequence: Annotated[StrictInt, Field(gt=0)]
    recorded_at: AwareDatetime


class RunHistory(Wire):
    schema_version: SchemaVersion = 1
    run_id: Identifier
    lifecycle: Lifecycle
    business_outcome: BusinessOutcome
    approval_state: ApprovalState
    reason: RecordedReason | None
    steps: Annotated[tuple[RunStep, ...], Field(max_length=100)]
    next_after: Annotated[StrictInt, Field(gt=0)] | None
