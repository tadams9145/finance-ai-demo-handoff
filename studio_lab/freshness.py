"""Trusted offline freshness policy and source-version bindings, separate from capture time."""

from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Any

from eva_workflow_sdk.origins import DETERMINISTIC_CONNECTIONS

from .contracts import Denied, Operation, digest

if TYPE_CHECKING:
    from .runtime import Studio


@dataclass(frozen=True)
class Policy:
    expires_after_seconds: int = 3600
    evidence_max_age_seconds: int = 3600

    def __post_init__(self):
        if not all(
            60 <= n <= 86400 for n in (self.expires_after_seconds, self.evidence_max_age_seconds)
        ):
            raise ValueError("Invalid trusted review freshness policy.")


def seed(s: "Studio", team: str, operation: Operation) -> None:
    if operation.connection not in DETERMINISTIC_CONNECTIONS:
        return
    if s.get("fixture_source", operation.id, team, required=False) is None:
        # This version is the fixed offline fixture data, not a claim about a live source.
        s._insert(
            "fixture_source", operation.id, team, {"version": digest(operation), "as_of": s.clock()}
        )


def observe(s: "Studio", team: str, operation: Operation) -> dict[str, str] | None:
    if operation.connection not in DETERMINISTIC_CONNECTIONS:
        return None
    raw = (
        s.source_provider(team, operation)
        if s.source_provider
        else s.get("fixture_source", operation.id, team, required=False)
    )
    try:
        if not isinstance(raw, dict) or not isinstance(raw["version"], str) or not raw["version"]:
            raise ValueError()
        as_of = datetime.fromisoformat(raw["as_of"])
        if as_of.tzinfo is None:
            raise ValueError()
        return {"operation_id": operation.id, "version": raw["version"], "as_of": raw["as_of"]}
    except (TypeError, ValueError, KeyError):
        raise Denied(
            "review_source_unverified", "Trusted source version and as-of time are required.", 409
        ) from None


def bind(
    s: "Studio",
    team: str,
    operation: Operation | None,
    receipt: dict[str, Any],
    snapshot: dict[str, str] | None,
) -> None:
    if snapshot is None or operation is None:
        return
    if observe(s, team, operation) != snapshot:
        raise Denied(
            "review_superseded", "The source changed while this observation was produced.", 409
        )
    s._insert(
        "receipt_source", receipt["id"], team, {**snapshot, "receipt_digest": digest(receipt)}
    )


def check(
    s: "Studio",
    team: str,
    run: dict[str, Any],
    maximum_age: int,
    receipt_ids: list[str] | None = None,
) -> None:
    now = datetime.fromisoformat(s.clock())
    release = s.release(team, run["release_id"])
    operations = release["material"]["operations"]
    for receipt_id in receipt_ids if receipt_ids is not None else run["receipts"].values():
        receipt = s.receipt(team, run["id"], receipt_id)
        operation = operations.get(receipt["operation_id"])
        if operation is None:
            continue
        op = Operation.model_validate(operation)
        current = observe(s, team, op)
        if current is None:
            continue
        pinned = s.get("receipt_source", receipt_id, team, required=False)
        if pinned is None or pinned["receipt_digest"] != digest(receipt):
            raise Denied("review_source_unverified", "The source observation is not verified.", 409)
        if {k: pinned[k] for k in ("operation_id", "version", "as_of")} != current:
            raise Denied(
                "review_superseded", "The source version changed. Prepare a new proposal.", 409
            )
        age = (now - datetime.fromisoformat(pinned["as_of"])).total_seconds()
        if age < 0 or age > min(maximum_age, s.review_policy.evidence_max_age_seconds):
            raise Denied("review_evidence_stale", "The trusted source is no longer fresh.", 409)
    for child_id in run.get("_children", {}).values():
        check(s, team, s.get("run", child_id, team), maximum_age)
