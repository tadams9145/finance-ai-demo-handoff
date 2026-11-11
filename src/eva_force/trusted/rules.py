"""Synthetic rule registry. Only the trusted service loads and validates retained facts."""

from datetime import datetime
from decimal import Context, Decimal, localcontext
from zoneinfo import ZoneInfo

from eva_force.contracts.operations import EvidenceInvalid, Profile, SourceRecord
from eva_force.contracts.types import (
    ACRStart,
    DSRStart,
    ReportResult,
    Start,
    TypedAdjustment,
    subject_of,
)

DSR_RULE = "DEMO-SUM-v1"
SQL_RULE = "DEMO-RETAINED-v1"
ACR_RULE = "DEMO-ACR-v1"


def _dsr_amount(start: DSRStart, record: SourceRecord, profile: Profile, now: datetime) -> str:
    if (
        record.grain != "report-period"
        or record.row_count != 1
        or start.timezone != profile.timezone
    ):
        raise EvidenceInvalid("wrong_grain")
    adjustment = start.adjustment
    if isinstance(adjustment, TypedAdjustment):
        if adjustment.currency != profile.currency or profile.authority != "python":
            raise EvidenceInvalid("unsupported_adjustment")
        value = adjustment.amount
    else:
        if (
            profile.loader_id != adjustment.approved_source_id
            or record.loader_id != profile.loader_id
            or record.locator != adjustment.locator
            or record.adjustment_revision != adjustment.revision
            or record.adjustment_effective_at is None
            or not 0
            <= (now - record.adjustment_effective_at).total_seconds()
            <= profile.max_age_seconds
            or abs((record.source_as_of - record.adjustment_effective_at).total_seconds())
            > profile.max_skew_seconds
        ):
            raise EvidenceInvalid("adjustment_binding_invalid")
        if profile.authority == "retained_sql":
            if (
                record.retained_total is None
                or record.calculation_version != profile.rule_version
                or profile.rule_version != SQL_RULE
            ):
                raise EvidenceInvalid("unqualified_calculation")
            return record.retained_total
        if record.adjustment_amount is None:
            raise EvidenceInvalid("missing_adjustment")
        value = record.adjustment_amount
    if profile.rule_version != DSR_RULE or record.base_amount is None:
        raise EvidenceInvalid("unqualified_calculation")
    # Two scale-2 inputs of at most 16 integral digits need at most 19 significant digits.
    with localcontext(Context(prec=19)):
        amount = Decimal(record.base_amount) + Decimal(value)
        if abs(amount) >= Decimal("1e16"):
            raise EvidenceInvalid("result_out_of_range")
        return format(amount, ".2f")


def calculate(
    start: Start, record: SourceRecord, profile: Profile, run_id: str, now: datetime
) -> ReportResult:
    age = (now - record.source_as_of).total_seconds()
    if (
        not 0 <= age <= profile.max_age_seconds
        or record.source_as_of.astimezone(ZoneInfo(profile.timezone)).date() < start.period
    ):
        raise EvidenceInvalid("stale_source")
    if (
        (
            record.scope,
            record.subject,
            record.period,
            record.source_version,
            record.currency,
            record.effective_identity,
        )
        != (
            start.scope,
            subject_of(start),
            start.period,
            profile.source_version,
            profile.currency,
            profile.effective_identity,
        )
        or not record.complete
        or record.truncated
    ):
        raise EvidenceInvalid("insufficient_coverage")

    revision: str | None = None
    finding: str | None = None
    amount: str | None
    if isinstance(start, ACRStart):
        if record.grain != "agreement-period" or profile.acr_rule_version != ACR_RULE:
            raise EvidenceInvalid("unqualified_agreement")
        rule_version = profile.acr_rule_version
        if record.row_count == 0 and profile.zero_rows_mean_absence and record.base_amount is None:
            finding, amount = "no_matching_records", None
        elif record.row_count == 1 and record.base_amount is not None:
            finding, amount = "agreement_amount_verified", record.base_amount
        else:
            raise EvidenceInvalid("insufficient_agreement_evidence")
    else:
        amount = _dsr_amount(start, record, profile, now)
        rule_version = profile.rule_version
        revision = start.adjustment.revision
    return ReportResult(
        run_id=run_id,
        workflow=start.workflow,
        subject=record.subject,
        period=start.period,
        amount=amount,
        currency=record.currency if amount is not None else None,
        scale=2 if amount is not None else None,
        source_as_of=record.source_as_of,
        generated_at=now,
        adjustment_revision=revision,
        rule_version=rule_version,
        source_version=record.source_version,
        finding=finding,
    )
