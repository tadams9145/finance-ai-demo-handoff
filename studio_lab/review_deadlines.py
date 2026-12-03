"""When a review must be decided, and whether a decision submitted now would be accepted.

Reads only. The deadlines mirror the checks a decision passes through: the packet expiry in
`reviews.live`, source freshness in `freshness.check`, and for the pricing review the
source watermark limit that `finance.eligible` applies.
"""

from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any, Literal

from eva_workflow_sdk.origins import DETERMINISTIC_CONNECTIONS

from . import finance, finance_domain, governance, reviews
from .contracts import Denied, Operation

if TYPE_CHECKING:
    from .runtime import Studio

Blocker = Literal["not_pending", "release_inactive", "review_expired", "evidence_stale"]


def _time(value: str) -> datetime:
    return datetime.fromisoformat(value)


def _earliest(*moments: datetime | None) -> datetime | None:
    known = [moment for moment in moments if moment is not None]
    return min(known) if known else None


def _source_deadline(
    s: "Studio",
    team: str,
    run: dict[str, Any],
    limit: int,
    receipt_ids: list[str] | None = None,
) -> datetime | None:
    """The first moment a pinned source observation becomes too old, as `freshness.check`."""
    operations = s.release(team, run["release_id"])["material"]["operations"]
    deadline = None
    for receipt_id in receipt_ids if receipt_ids is not None else run["receipts"].values():
        receipt = s.receipt(team, run["id"], receipt_id)
        operation = operations.get(receipt["operation_id"])
        if operation is None:
            continue
        if Operation.model_validate(operation).connection not in DETERMINISTIC_CONNECTIONS:
            continue
        pinned = s.get("receipt_source", receipt_id, team, required=False)
        if pinned is None:
            # The decision is refused as unverified; that is not a deadline.
            continue
        deadline = _earliest(deadline, _time(pinned["as_of"]) + timedelta(seconds=limit))
    for child_id in run.get("_children", {}).values():
        deadline = _earliest(
            deadline, _source_deadline(s, team, s.get("run", child_id, team), limit)
        )
    return deadline


def evidence_valid_until(
    s: "Studio", team: str, run: dict[str, Any], packet: dict[str, Any]
) -> datetime | None:
    deadline = None
    if finance.protected_id(packet["workflow_id"]) or run.get("_finance"):
        try:
            as_of = finance.bound(run)["source_as_of"]
        except Denied:
            as_of = None
        if as_of is not None:
            deadline = _time(as_of) + timedelta(seconds=finance_domain._MAX_AGE)
    if not run.get("_finance"):
        limit = min(packet["evidence_max_age_seconds"], s.review_policy.evidence_max_age_seconds)
        deadline = _earliest(
            deadline, _source_deadline(s, team, run, limit, list(packet["receipt_digests"]))
        )
    return deadline


def _expiry(s: "Studio", packet: dict[str, Any]) -> datetime:
    return min(
        _time(packet["expires_at"]),
        _time(packet["created_at"]) + timedelta(seconds=s.review_policy.expires_after_seconds),
    )


def entry(s: "Studio", team: str, review: dict[str, Any]) -> dict[str, Any]:
    """Describe one review at the server clock. The caller has already authorized the read."""
    checked_at = s.clock()
    now = _time(checked_at)
    packet = review["packet"]
    run = s.get("run", packet["run_id"], team)
    release_status = governance.state(s, team, run["release_id"])["status"]
    expires = _expiry(s, packet)
    evidence = evidence_valid_until(s, team, run, packet)
    pending = (
        review["status"] == "pending"
        and not review["decision"]
        and run["status"] == "awaiting_review"
    )
    blocker: Blocker | None = None
    if not pending:
        blocker = "not_pending"
    elif release_status != "active":
        blocker = "release_inactive"
    elif now >= expires:
        blocker = "review_expired"
    elif evidence is not None and now > evidence:
        blocker = "evidence_stale"
    can_decide = blocker is None
    if can_decide:
        # Any other check a decision runs, apart from who the reviewer is.
        try:
            reviews.live(s, team, run, review)
        except Denied:
            can_decide = False
    decide_by = _earliest(expires, evidence) if pending else None
    return {
        "review_id": packet["id"],
        "run_id": packet["run_id"],
        "status": review["status"],
        "release_status": release_status,
        "expires_at": packet["expires_at"],
        "evidence_valid_until": evidence.isoformat() if evidence else None,
        "decide_by": decide_by.isoformat() if decide_by else None,
        "can_decide": can_decide,
        "blocker": blocker,
        "checked_at": checked_at,
    }
