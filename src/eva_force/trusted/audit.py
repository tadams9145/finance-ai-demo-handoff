"""Mandatory structured records committed with the existing business event and state."""

import json
import sqlite3
from datetime import datetime
from typing import Annotated, Literal, Self
from uuid import UUID, uuid4

from pydantic import AwareDatetime, BeforeValidator, Field, StrictInt, TypeAdapter, model_validator

from eva_force.contracts.launch import LaunchRequest
from eva_force.contracts.types import SHA256, Identifier, SchemaVersion, Start, Wire, Workflow
from eva_force.trusted.inspection import _DESCRIPTIONS

_CODES = frozenset(_DESCRIPTIONS) | {"scope_denied", "idempotency_conflict"}
_RECORDED_CODES = {
    "accepted",
    "claimed",
    "read_dispatched",
    "evidence_retained",
    "calculated",
    "published",
    "review_pending",
    "review_expired",
    "selection_required",
    "lease_recovered",
}
_LAUNCH_CODES = {
    "launch_reserved",
    "launch_acknowledged",
    "launch_rejected",
    "launch_outcome_unknown",
    "worker_started",
}
_OBSERVATION_CODES = _LAUNCH_CODES | {"superseded"}


def _code(value: object) -> str:
    if type(value) is str and (
        value in _CODES
        or value.endswith("_outcome_unknown")
        and value.removesuffix("_outcome_unknown") in _CODES
    ):
        return value
    raise ValueError("unsupported_event")


EventCode = Annotated[str, BeforeValidator(_code)]


class AuditEvent(Wire):
    schema_version: SchemaVersion = 1
    audit_id: UUID
    run_id: UUID
    code: EventCode
    recorded_at: AwareDatetime
    workflow: Workflow
    release_id: Identifier
    profile_digest: SHA256
    lease_epoch: Annotated[StrictInt, Field(ge=0)]
    actor_category: Literal["trusted_runtime", "reviewer"]
    outcome: Literal["recorded", "withheld", "review_decision"]
    invocation_id: UUID | None
    receipt_ref: UUID | None
    launch_id: UUID | None = None

    @model_validator(mode="after")
    def consistent_outcome(self) -> Self:
        decision = self.code in ("review_approved", "review_rejected")
        expected_actor = "reviewer" if decision else "trusted_runtime"
        allowed_outcomes = (
            {"review_decision"}
            if decision
            else {"recorded", "withheld"}
            if self.code in _OBSERVATION_CODES
            else {"recorded"}
            if self.code in _RECORDED_CODES
            else {"withheld"}
        )
        if self.actor_category != expected_actor or self.outcome not in allowed_outcomes:
            raise ValueError("inconsistent_audit_outcome")
        if (self.code in _LAUNCH_CODES) != (self.launch_id is not None):
            raise ValueError("inconsistent_launch_reference")
        return self


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate_field")
        result[key] = value
    return result


def read_record(raw: str) -> AuditEvent:
    """Retained evidence must carry an explicit version and unambiguous identity."""
    body = json.loads(raw, object_pairs_hook=_unique_object)
    if not isinstance(body, dict) or not ({"schema_version", "schemaVersion"} & body.keys()):
        raise ValueError("missing_schema_version")
    event = AuditEvent.model_validate(body)
    if body.get("audit_id", body.get("auditId")) != str(event.audit_id):
        raise ValueError("noncanonical_audit_id")
    return event


def launch_binding(connection: sqlite3.Connection, launch_id: UUID, run_id: str) -> LaunchRequest:
    row = connection.execute(
        "SELECT run_id,epoch,request_json FROM worker_launches WHERE launch_id=?",
        (str(launch_id),),
    ).fetchone()
    if row is None or row["run_id"] != run_id:
        raise ValueError("launch_binding_invalid")
    body = json.loads(row["request_json"], object_pairs_hook=_unique_object)
    if type(body) is not dict or set(body) != set(LaunchRequest.model_fields):
        raise ValueError("launch_binding_invalid")
    launch = LaunchRequest.model_validate(body)
    if launch.launch_id != launch_id or launch.run_id != run_id or launch.epoch != row["epoch"]:
        raise ValueError("launch_binding_invalid")
    return launch


def append(
    connection: sqlite3.Connection,
    event_id: int,
    run_id: str,
    code: str,
    now: datetime,
    launch_id: str | None = None,
) -> None:
    success = False
    try:
        row = connection.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
        assert row is not None
        start = TypeAdapter(Start).validate_json(row["start_json"])
        invocation = None
        epoch = row["epoch"]
        decision = code in ("review_approved", "review_rejected")
        if launch_id is not None:
            launch = launch_binding(connection, UUID(launch_id), run_id)
            if (
                launch.workflow != start.workflow
                or launch.profile_digest != row["profile_digest"]
                or launch.release_id != row["release_id"]
            ):
                raise ValueError("launch_binding_invalid")
            epoch = launch.epoch
        else:
            invocation = connection.execute(
                "SELECT id,receipt_id FROM invocations WHERE run_id=? ORDER BY rowid DESC LIMIT 1",
                (run_id,),
            ).fetchone()
        event = AuditEvent(
            audit_id=uuid4(),
            run_id=UUID(run_id),
            code=code,
            recorded_at=now,
            workflow=start.workflow,
            release_id=row["release_id"],
            profile_digest=row["profile_digest"],
            lease_epoch=epoch,
            actor_category="reviewer" if decision else "trusted_runtime",
            outcome="review_decision"
            if decision
            else "withheld"
            if row["lifecycle"] in ("blocked", "failed", "cancelled")
            else "recorded",
            invocation_id=UUID(invocation["id"]) if invocation else None,
            receipt_ref=UUID(invocation["receipt_id"])
            if invocation and invocation["receipt_id"]
            else None,
            launch_id=UUID(launch_id) if launch_id else None,
        )
        encoded = event.model_dump_json()
        inserted = connection.execute("INSERT INTO audit_events VALUES(?,?)", (event_id, encoded))
        retained = connection.execute(
            "SELECT audit_json FROM audit_events WHERE event_id=?", (event_id,)
        ).fetchone()
        if inserted.rowcount != 1 or retained is None or retained[0] != encoded:
            raise ValueError("audit_not_retained")
        success = True
    except Exception:
        pass
    if not success:
        # Do not leak input, provider errors or failed SQL in a mandatory-audit error.
        raise sqlite3.IntegrityError("audit_unavailable")
