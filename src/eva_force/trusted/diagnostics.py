"""Manually invoked, local diagnostics. No exporters run on the business path."""

import sqlite3
from typing import Annotated, Literal, Protocol
from uuid import UUID

from pydantic import AwareDatetime, Field, StrictInt, TypeAdapter

from eva_force.contracts.types import SHA256, SchemaVersion, Start, Wire, Workflow
from eva_force.trusted.audit import EventCode, launch_binding, read_record
from eva_force.trusted.broker import digest
from eva_force.trusted.store import Store


class DiagnosticEvent(Wire):
    schema_version: SchemaVersion = 1
    audit_id: UUID
    run_id: UUID
    code: EventCode
    recorded_at: AwareDatetime
    workflow: Workflow
    profile_digest: SHA256
    lease_epoch: Annotated[StrictInt, Field(ge=0)]
    outcome: Literal["recorded", "withheld", "review_decision"]


class ExportResult(Wire):
    status: Literal["ok", "source_unavailable", "invalid_record", "sink_unavailable"]
    after: Annotated[StrictInt, Field(ge=0)]
    delivered: Annotated[StrictInt, Field(ge=0)]
    legacy_skipped: Annotated[StrictInt, Field(ge=0)]
    has_more: bool


class DiagnosticSink(Protocol):
    def write(self, event: DiagnosticEvent) -> None:
        """Acknowledge only after retention; deduplicate retries by audit_id."""
        ...


class MemorySink:
    """Session-owned fixture sink. Its duplicate memory lasts only for this instance."""

    def __init__(self) -> None:
        self.events: dict[UUID, DiagnosticEvent] = {}

    def write(self, event: DiagnosticEvent) -> None:
        previous = self.events.get(event.audit_id)
        if previous is not None and previous != event:
            raise ValueError("audit_identity_conflict")
        self.events.setdefault(event.audit_id, event)


def _project(connection: sqlite3.Connection, row: sqlite3.Row) -> DiagnosticEvent:
    audit = read_record(row["audit_json"])
    if audit.launch_id is not None:
        launch = launch_binding(connection, audit.launch_id, row["run_id"])
        if (
            audit.lease_epoch != launch.epoch
            or audit.workflow != launch.workflow
            or audit.release_id != launch.release_id
            or audit.profile_digest != launch.profile_digest
        ):
            raise ValueError("launch_binding_invalid")
    start = TypeAdapter(Start).validate_json(row["start_json"])
    if (
        str(audit.run_id) != row["run_id"]
        or audit.code != row["code"]
        or audit.recorded_at.isoformat() != row["at"]
        or digest(row["start_json"]) != row["input_digest"]
        or audit.workflow != start.workflow
        or audit.profile_digest != row["profile_digest"]
        or audit.release_id != row["release_id"]
        or audit.lease_epoch > row["epoch"]
    ):
        raise ValueError("binding_mismatch")
    # Migration 6 indexes this exact safe expression. At most two IDs are read,
    # including rows outside this page, so a reused ID cannot silently deduplicate.
    matches = connection.execute(
        "SELECT event_id FROM audit_events WHERE "
        "CASE WHEN json_valid(audit_json) THEN "
        "coalesce(json_extract(audit_json,'$.audit_id'),json_extract(audit_json,'$.auditId')) "
        "END = ? LIMIT 2",
        (str(audit.audit_id),),
    ).fetchall()
    if len(matches) != 1 or matches[0][0] != row["id"]:
        raise ValueError("audit_identity_conflict")
    return DiagnosticEvent.model_validate(
        audit.model_dump(include=set(DiagnosticEvent.model_fields))
    )


def export_batch(
    store: Store, sink: DiagnosticSink, *, after: int = 0, limit: int = 100
) -> ExportResult:
    if type(after) is not int or after < 0 or type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("invalid_export_bounds")
    prepared: list[tuple[int, Literal["ready", "legacy", "invalid"], DiagnosticEvent | None]] = []
    source_ok = False
    has_more = True
    try:
        with store.transaction() as connection:
            boundary = connection.execute(
                "SELECT legacy_event_id FROM audit_migration WHERE singleton=1"
            ).fetchone()
            assert boundary is not None
            legacy_boundary = boundary[0]
            if type(legacy_boundary) is not int or legacy_boundary < 0:
                raise ValueError("invalid_legacy_boundary")
            rows = connection.execute(
                "SELECT e.id,e.run_id,e.code,e.at,a.audit_json,"
                "r.start_json,r.input_digest,r.profile_digest,r.release_id,r.epoch FROM events e "
                "LEFT JOIN audit_events a ON a.event_id=e.id "
                "LEFT JOIN runs r ON r.id=e.run_id WHERE e.id>? ORDER BY e.id LIMIT ?",
                (after, limit + 1),
            ).fetchall()
            has_more = len(rows) > limit
            for row in rows[:limit]:
                if row["audit_json"] is None and row["id"] <= legacy_boundary:
                    prepared.append((row["id"], "legacy", None))
                    continue
                projected = None
                try:
                    projected = _project(connection, row)
                except sqlite3.Error:
                    raise
                except Exception:
                    pass
                prepared.append((row["id"], "ready" if projected else "invalid", projected))
                if projected is None:
                    break
        source_ok = True
    except Exception:
        pass
    if not source_ok:
        return ExportResult(
            status="source_unavailable", after=after, delivered=0, legacy_skipped=0, has_more=True
        )
    delivered, skipped = 0, 0
    for event_id, state, projected in prepared:
        if state == "legacy":
            # Old unstructured rows are explicit gaps, never invented structured evidence.
            skipped += 1
            after = event_id
            continue
        if projected is None:
            return ExportResult(
                status="invalid_record",
                after=after,
                delivered=delivered,
                legacy_skipped=skipped,
                has_more=True,
            )
        accepted = False
        try:
            sink.write(projected)
            accepted = True
        except Exception:
            pass
        if not accepted:
            return ExportResult(
                status="sink_unavailable",
                after=after,
                delivered=delivered,
                legacy_skipped=skipped,
                has_more=True,
            )
        after = event_id
        delivered += 1
    return ExportResult(
        status="ok",
        after=after,
        delivered=delivered,
        legacy_skipped=skipped,
        has_more=has_more,
    )
