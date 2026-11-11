"""Authorized projections over retained records; never dispatch or expose raw evidence."""

import sqlite3
from datetime import datetime
from typing import TYPE_CHECKING

from eva_force.contracts.inspection import EvidenceView, RecordedReason, RunHistory, RunStep
from eva_force.contracts.operations import CapabilityDenied
from eva_force.contracts.types import Principal, Start, subject_of

if TYPE_CHECKING:
    from eva_force.trusted.runtime import Runtime


class InspectionUnavailable(Exception):
    pass


_DESCRIPTIONS = {
    "launch_reserved": "Worker launch reserved before delivery.",
    "launch_acknowledged": "Launcher acknowledged delivery; business status is separate.",
    "launch_rejected": "Launcher rejected delivery; recovery requires a fresh fenced attempt.",
    "launch_outcome_unknown": "Launch acknowledgment is unknown; inspect saved state before recovery.",
    "worker_started": "Worker start authorized once for this launch attempt.",
    "accepted": "Request accepted and saved.",
    "claimed": "Worker lease claimed; execution has not been confirmed.",
    "read_dispatched": "Approved source read dispatched.",
    "evidence_retained": "Source receipt retained; financial validation is separate.",
    "calculated": "Evidence validated and calculation prepared.",
    "published": "Validated result saved.",
    "review_pending": "Awaiting an independent review decision.",
    "review_approved": "Review approved. No source changes were posted.",
    "review_rejected": "Review rejected. No source changes were posted.",
    "review_expired": "Review packet expired.",
    "selection_required": "Confirmed agreement selection required.",
    "stale_source": "Source evidence failed the permitted age or reporting-date check.",
    "insufficient_coverage": "Source evidence did not cover the required scope and fields.",
    "insufficient_evidence": "Required evidence could not be validated.",
    "insufficient_agreement_evidence": "Agreement evidence was insufficient.",
    "wrong_grain": "Evidence did not have the required reporting grain.",
    "adjustment_binding_invalid": "Adjustment revision or freshness did not match the request.",
    "missing_adjustment": "Required adjustment was missing.",
    "unsupported_adjustment": "Adjustment was not supported by the selected calculation.",
    "unqualified_calculation": "Calculation did not match the qualified rule.",
    "unqualified_agreement": "Agreement evidence did not match the qualified rule.",
    "result_out_of_range": "Calculated value exceeded the permitted range.",
    "operation_denied": "Requested operation did not match the admitted run.",
    "invalid_request": "Worker request did not meet the contract.",
    "invalid_phase": "Requested operation was not permitted at this stage.",
    "evidence_invalid": "Retained evidence failed its integrity or binding check.",
    "evidence_denied": "Requested evidence did not belong to this run.",
    "access_denied": "Required permission was unavailable.",
    "access_revoked": "Required permission was revoked.",
    "application_revoked": "Application access was revoked.",
    "release_quarantined": "Run release was quarantined.",
    "release_unavailable": "Qualified release was unavailable.",
    "budget_exhausted": "Run read budget was exhausted.",
    "shared_budget_exhausted": "Shared read budget was exhausted.",
    "deadline_exceeded": "Run deadline was reached.",
    "attempts_exhausted": "Permitted worker attempts were exhausted.",
    "expired_lease": "Worker lease expired.",
    "stale_lease": "Worker attempt was superseded.",
    "lease_recovered": "Expired worker attempt was recovered for an authorized retry.",
    "outcome_unknown": "Dispatched source outcome is unknown; publication is withheld.",
    "source_unavailable": "Required source was unavailable.",
    "cancelled": "Run cancelled.",
    "superseded": "Run or review packet was superseded.",
}


def _reason(code: str) -> RecordedReason:
    if code in _DESCRIPTIONS:
        return RecordedReason(code=code, description=_DESCRIPTIONS[code])
    if code.endswith("_outcome_unknown") and code.removesuffix("_outcome_unknown") in _DESCRIPTIONS:
        return RecordedReason(
            code=code,
            description="Run stopped with an unresolved dispatched source call; publication is withheld.",
        )
    # Stored codes are not display text. Unknown values never become a disclosure channel.
    return RecordedReason(code="unavailable", description="Recorded detail is unavailable.")


def _evidence(
    runtime: "Runtime", connection: sqlite3.Connection, start: Start, receipt: sqlite3.Row
) -> EvidenceView:
    run_id = receipt["run_id"]
    row = connection.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
    assert row is not None
    profile = runtime.profile
    if row["profile_digest"] != profile.digest() or row["release_id"] != profile.release_id:
        raise InspectionUnavailable()
    record = runtime._verified_receipt(connection, run_id, start, receipt)
    if (
        record.scope,
        record.subject,
        record.period,
        record.source_version,
        record.effective_identity,
    ) != (
        start.scope,
        subject_of(start),
        start.period,
        profile.source_version,
        profile.effective_identity,
    ):
        raise InspectionUnavailable()
    captured = datetime.fromisoformat(receipt["captured_at"])
    # Capture and retention used separate clock samples in earlier fixtures. Corroborate
    # the timestamp against the committed read interval, rather than require equality.
    dispatched = connection.execute(
        "SELECT at FROM events WHERE run_id=? AND code='read_dispatched' ORDER BY id",
        (run_id,),
    ).fetchall()
    retained = connection.execute(
        "SELECT at FROM events WHERE run_id=? AND code='evidence_retained' ORDER BY id",
        (run_id,),
    ).fetchall()
    if (
        len(dispatched) != 1
        or len(retained) != 1
        or not datetime.fromisoformat(dispatched[0]["at"])
        <= captured
        <= datetime.fromisoformat(retained[0]["at"])
    ):
        raise InspectionUnavailable()
    result = connection.execute(
        "SELECT receipt_id FROM results WHERE run_id=?", (run_id,)
    ).fetchone()
    if result is not None and result["receipt_id"] != receipt["id"]:
        published_receipt = connection.execute(
            "SELECT * FROM receipts WHERE id=? AND run_id=?", (result["receipt_id"], run_id)
        ).fetchone()
        if published_receipt is None:
            raise InspectionUnavailable()
        runtime._verified_receipt(connection, run_id, start, published_receipt)
    return EvidenceView(
        run_id=run_id,
        receipt_ref=receipt["id"],
        invocation_id=receipt["invocation_id"],
        operation=receipt["operation"],
        invocation_state="succeeded",
        integrity="verified",
        used_by_result=result is not None and result["receipt_id"] == receipt["id"],
        scope=start.scope,
        subject=record.subject,
        period=start.period,
        release_id=row["release_id"],
        rule_version=profile.rule_version if start.workflow == "dsr" else profile.acr_rule_version,
        profile_digest=receipt["profile_digest"],
        parameter_digest=receipt["parameter_digest"],
        content_digest=receipt["content_digest"],
        source_version=record.source_version,
        source_execution_id=record.execution_id,
        source_as_of=record.source_as_of,
        captured_at=captured,
        age_at_capture_seconds=(captured - record.source_as_of).total_seconds(),
        max_source_age_seconds=profile.max_age_seconds,
        row_count=record.row_count,
        complete=record.complete,
        truncated=record.truncated,
    )


def evidence(
    runtime: "Runtime", principal: Principal, run_id: str, receipt_ref: str
) -> EvidenceView:
    with runtime.store.transaction() as connection:
        start = runtime._visible(connection, principal, run_id)
        receipt = connection.execute(
            "SELECT * FROM receipts WHERE id=? AND run_id=?", (receipt_ref, run_id)
        ).fetchone()
        if receipt is None:
            # Missing and wrong-run references have the same non-disclosing denial.
            raise CapabilityDenied("access_denied")
        result = None
        try:
            result = _evidence(runtime, connection, start, receipt)
        except Exception:
            pass
        if result is None:
            raise InspectionUnavailable()
        return result


def history(
    runtime: "Runtime", principal: Principal, run_id: str, after: int, limit: int
) -> RunHistory:
    if (
        type(after) is not int
        or not 0 <= after <= 1_000_000
        or type(limit) is not int
        or not 1 <= limit <= 100
    ):
        raise CapabilityDenied("invalid_request")
    with runtime.store.transaction() as connection:
        runtime._visible(connection, principal, run_id)
        from eva_force.trusted.review import expire_packets

        expire_packets(runtime, connection, run_id)
        row = connection.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
        assert row is not None
        events = connection.execute(
            "SELECT code,at FROM events WHERE run_id=? ORDER BY id LIMIT ? OFFSET ?",
            (run_id, limit + 1, after),
        ).fetchall()
        return RunHistory(
            run_id=run_id,
            lifecycle=row["lifecycle"],
            business_outcome=row["business_outcome"],
            approval_state=row["approval_state"],
            reason=_reason(row["reason_code"]) if row["reason_code"] is not None else None,
            steps=tuple(
                RunStep(
                    **_reason(event["code"]).model_dump(),
                    sequence=after + index + 1,
                    recorded_at=event["at"],
                )
                for index, event in enumerate(events[:limit])
            ),
            next_after=after + limit if len(events) > limit else None,
        )
