"""Approved fixture operations, the release manifest and trusted connector boundary."""

import hashlib
import json
from enum import StrEnum
from typing import Annotated, Literal, Protocol, Self
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import AwareDatetime, Field, StrictBool, model_validator

from .types import (
    CalendarDate,
    Currency,
    DSRStart,
    Identifier,
    LoaderAdjustment,
    Money,
    SchemaVersion,
    Start,
    TimeZoneName,
    Wire,
    subject_of,
)


def digest(value: Wire) -> str:
    canonical = json.dumps(value.model_dump(mode="json"), separators=(",", ":"), sort_keys=True)
    return hashlib.sha256(canonical.encode()).hexdigest()


class Operation(StrEnum):
    DSR_READ = "dsr.read.v1"
    ACR_READ = "acr.read.v1"


class ReadRequest(Wire):
    operation: Operation
    logical_key: Identifier
    subject: Identifier | None = None


PositiveLimit = Annotated[int, Field(strict=True, ge=1, le=2**31 - 1)]


class Profile(Wire):
    release_id: Identifier
    scope: Identifier
    reports: tuple[Identifier, ...]
    agreements: tuple[Identifier, ...]
    operations: tuple[Operation, ...]
    rule_version: Identifier
    acr_rule_version: Identifier
    source_version: Identifier
    lease_seconds: PositiveLimit
    run_seconds: PositiveLimit
    max_attempts: PositiveLimit
    max_reads: PositiveLimit
    shared_read_limit: PositiveLimit
    max_concurrent: PositiveLimit
    max_concurrent_per_app: PositiveLimit
    effective_identity: Identifier
    max_skew_seconds: PositiveLimit
    max_age_seconds: PositiveLimit
    review_seconds: PositiveLimit
    currency: Currency
    timezone: TimeZoneName
    authority: Literal["python", "retained_sql"]
    loader_id: Identifier | None = None
    zero_rows_mean_absence: StrictBool

    @model_validator(mode="after")
    def check_routes(self) -> Self:
        try:
            ZoneInfo(self.timezone)
        except ZoneInfoNotFoundError:
            raise ValueError("unknown report timezone") from None
        for subjects, operation in (
            (self.reports, Operation.DSR_READ),
            (self.agreements, Operation.ACR_READ),
        ):
            if bool(subjects) != (operation in self.operations):
                raise ValueError("each fixture subject set requires its declared operation")
        return self

    def digest(self) -> str:
        return digest(self)


class CapabilityDenied(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


class EvidenceInvalid(CapabilityDenied):
    """The required facts cannot support a financial conclusion."""


class OutcomeUnknown(Exception):
    """Fixture connector lost the disposition after dispatch."""


class SourceRecord(Wire):
    schema_version: SchemaVersion = 1
    scope: Identifier
    subject: Identifier
    period: CalendarDate
    source_version: Identifier
    source_as_of: AwareDatetime
    execution_id: Identifier
    effective_identity: Identifier
    currency: Currency
    row_count: Annotated[int, Field(ge=0, strict=True)]
    complete: StrictBool
    truncated: StrictBool
    grain: Literal["report-period", "agreement-period"]
    base_amount: Money | None = None
    adjustment_amount: Money | None = None
    adjustment_revision: Identifier | None = None
    adjustment_effective_at: AwareDatetime | None = None
    loader_id: Identifier | None = None
    locator: Identifier | None = None
    retained_total: Money | None = None
    calculation_version: Identifier | None = None


class QueryParameters(Wire):
    scope: Identifier
    subject: Identifier
    period: CalendarDate
    loader: LoaderAdjustment | None = None


def bind_query(start: Start) -> QueryParameters:
    subject = subject_of(start)
    if subject is None:
        raise CapabilityDenied("selection_required")
    loader = (
        start.adjustment
        if isinstance(start, DSRStart) and isinstance(start.adjustment, LoaderAdjustment)
        else None
    )
    return QueryParameters(scope=start.scope, subject=subject, period=start.period, loader=loader)


class Source(Protocol):
    def read(
        self, parameters: QueryParameters, op: Operation, profile: Profile
    ) -> SourceRecord: ...
