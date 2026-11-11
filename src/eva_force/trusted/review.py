"""Exact immutable review packets and independently authorized decisions."""

import sqlite3
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, cast
from uuid import uuid4

from eva_force.contracts.operations import CapabilityDenied
from eva_force.contracts.types import (
    ApprovalState,
    DecisionRequest,
    DecisionResponse,
    Principal,
    ReportResult,
    ReviewPacket,
    subject_of,
)
from eva_force.trusted.broker import digest
from eva_force.trusted.policy import require_grant
from eva_force.trusted.rules import calculate

if TYPE_CHECKING:
    from eva_force.trusted.runtime import Runtime


def create_packet(
    runtime: "Runtime", connection: sqlite3.Connection, run_id: str, result: ReportResult
) -> ReviewPacket:
    last = connection.execute(
        "SELECT COALESCE(MAX(version),0) FROM review_packets WHERE run_id=?", (run_id,)
    ).fetchone()
    assert last is not None
    version = int(last[0]) + 1
    expiry = runtime.clock() + timedelta(seconds=runtime.profile.review_seconds)
    material = f"{run_id}:{version}:{runtime.profile.digest()}:{expiry.isoformat()}:{result.model_dump_json()}"
    packet = ReviewPacket(
        run_id=run_id,
        packet_version=version,
        served_digest=digest(material),
        result=result,
        expires_at=expiry,
    )
    connection.execute("UPDATE review_packets SET state='superseded' WHERE run_id=?", (run_id,))
    connection.execute(
        "INSERT INTO review_packets VALUES(?,?,?,?,?,'pending')",
        (run_id, version, packet.served_digest, packet.model_dump_json(), expiry.isoformat()),
    )
    connection.execute("UPDATE runs SET approval_state='pending' WHERE id=?", (run_id,))
    runtime._event(connection, run_id, "review_pending", runtime.clock())
    return packet


def _reviewer(
    runtime: "Runtime", connection: sqlite3.Connection, principal: Principal, run_id: str
) -> None:
    start = runtime._visible(connection, principal, run_id)
    require_grant(connection, principal, start.scope, subject_of(start), "review")
    row = connection.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
    assert row is not None
    if row["user"] == principal.user:
        raise CapabilityDenied("independent_reviewer_required")
    if row["profile_digest"] != runtime.profile.digest():
        raise CapabilityDenied("release_unavailable")
    require_grant(
        connection,
        Principal(app=row["app"], user=row["user"]),
        start.scope,
        subject_of(start),
        "start",
    )
    result = connection.execute("SELECT * FROM results WHERE run_id=?", (run_id,)).fetchone()
    if result is None:
        raise CapabilityDenied("packet_unavailable")
    receipt = connection.execute(
        "SELECT * FROM receipts WHERE id=? AND run_id=?", (result["receipt_id"], run_id)
    ).fetchone()
    if receipt is None:
        raise CapabilityDenied("evidence_invalid")
    record = runtime._verified_receipt(connection, run_id, start, receipt)
    fresh = calculate(start, record, runtime.profile, run_id, runtime.clock())
    retained = ReportResult.model_validate_json(result["result_json"])
    if fresh.model_dump(exclude={"generated_at"}) != retained.model_dump(exclude={"generated_at"}):
        raise CapabilityDenied("material_change")


def _packet(
    runtime: "Runtime", connection: sqlite3.Connection, run_id: str, version: int
) -> sqlite3.Row:
    row = connection.execute(
        "SELECT * FROM review_packets WHERE run_id=? AND version=?", (run_id, version)
    ).fetchone()
    if row is None:
        raise CapabilityDenied("packet_unavailable")
    packet = ReviewPacket.model_validate_json(row["packet_json"])
    material = (
        f"{run_id}:{version}:{runtime.profile.digest()}:{packet.expires_at.isoformat()}:"
        f"{packet.result.model_dump_json()}"
    )
    if (
        packet.run_id != run_id
        or packet.packet_version != version
        or packet.served_digest != row["digest"]
        or digest(material) != row["digest"]
        or packet.expires_at.isoformat() != row["expires_at"]
    ):
        raise CapabilityDenied("packet_invalid")
    return cast(sqlite3.Row, row)


def get_packet(runtime: "Runtime", principal: Principal, run_id: str, version: int) -> ReviewPacket:
    with runtime.store.transaction() as connection:
        _reviewer(runtime, connection, principal, run_id)
        row = _packet(runtime, connection, run_id, version)
        if row["state"] == "superseded":
            raise CapabilityDenied("packet_superseded")
        if datetime.fromisoformat(row["expires_at"]) <= runtime.clock():
            raise CapabilityDenied("packet_expired")
        connection.execute(
            "INSERT OR REPLACE INTO packet_views VALUES(?,?,?,?,?)",
            (run_id, version, principal.app, principal.user, row["digest"]),
        )
        return ReviewPacket.model_validate_json(row["packet_json"])


def decide(
    runtime: "Runtime", principal: Principal, run_id: str, decision: DecisionRequest
) -> DecisionResponse:
    with runtime.store.transaction() as connection:
        _reviewer(runtime, connection, principal, run_id)
        body = decision.model_dump_json()
        old = connection.execute(
            "SELECT * FROM decisions WHERE run_id=? AND reviewer=? AND decision_key=?",
            (run_id, principal.user, decision.idempotency_key),
        ).fetchone()
        packet = _packet(runtime, connection, run_id, decision.packet_version)
        if datetime.fromisoformat(packet["expires_at"]) <= runtime.clock():
            raise CapabilityDenied("packet_expired")
        if old is not None:
            if old["body_json"] != body:
                raise CapabilityDenied("idempotency_conflict")
            if packet["state"] == "superseded":
                raise CapabilityDenied("packet_superseded")
            return DecisionResponse(
                run_id=run_id,
                packet_version=decision.packet_version,
                decision_id=old["id"],
                approval_state=packet["state"],
                existing=True,
            )
        if packet["state"] != "pending":
            raise CapabilityDenied("packet_not_pending")
        if datetime.fromisoformat(packet["expires_at"]) <= runtime.clock():
            raise CapabilityDenied("packet_expired")
        seen = connection.execute(
            "SELECT digest FROM packet_views WHERE run_id=? AND version=? AND app=? AND user=?",
            (run_id, decision.packet_version, principal.app, principal.user),
        ).fetchone()
        if (
            decision.served_digest != packet["digest"]
            or seen is None
            or seen["digest"] != decision.served_digest
        ):
            raise CapabilityDenied("packet_not_served")
        result = connection.execute(
            "SELECT result_json FROM results WHERE run_id=?", (run_id,)
        ).fetchone()
        assert result is not None
        retained = ReviewPacket.model_validate_json(packet["packet_json"])
        if retained.result.model_dump_json() != result["result_json"]:
            raise CapabilityDenied("material_change")
        state = "approved" if decision.action == "approve" else "rejected"
        decision_id = str(uuid4())
        connection.execute(
            "INSERT INTO decisions VALUES(?,?,?,?,?,?,?,?)",
            (
                decision_id,
                run_id,
                decision.packet_version,
                principal.user,
                decision.idempotency_key,
                decision.served_digest,
                body,
                runtime.clock().isoformat(),
            ),
        )
        connection.execute(
            "UPDATE review_packets SET state=? WHERE run_id=? AND version=?",
            (state, run_id, decision.packet_version),
        )
        connection.execute("UPDATE runs SET approval_state=? WHERE id=?", (state, run_id))
        runtime._event(connection, run_id, f"review_{state}", runtime.clock())
        return DecisionResponse(
            run_id=run_id,
            packet_version=decision.packet_version,
            decision_id=decision_id,
            approval_state=ApprovalState(state),
            existing=False,
        )


def refresh_packet(runtime: "Runtime", principal: Principal, run_id: str) -> ReviewPacket:
    with runtime.store.transaction() as connection:
        _reviewer(runtime, connection, principal, run_id)
        row = connection.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
        assert row is not None
        if row["approval_state"] not in ("pending", "expired"):
            raise CapabilityDenied("packet_not_pending")
        result = connection.execute(
            "SELECT result_json FROM results WHERE run_id=?", (run_id,)
        ).fetchone()
        if result is None or row["approval_state"] == "not_required":
            raise CapabilityDenied("packet_unavailable")
        return create_packet(
            runtime, connection, run_id, ReportResult.model_validate_json(result["result_json"])
        )


def expire_packets(runtime: "Runtime", connection: sqlite3.Connection, run_id: str) -> None:
    row = connection.execute(
        "SELECT version,expires_at FROM review_packets WHERE run_id=? AND state='pending'",
        (run_id,),
    ).fetchone()
    if row is not None and datetime.fromisoformat(row["expires_at"]) <= runtime.clock():
        connection.execute(
            "UPDATE review_packets SET state='expired' WHERE run_id=? AND version=?",
            (run_id, row["version"]),
        )
        connection.execute("UPDATE runs SET approval_state='expired' WHERE id=?", (run_id,))
        runtime._event(connection, run_id, "review_expired", runtime.clock())
