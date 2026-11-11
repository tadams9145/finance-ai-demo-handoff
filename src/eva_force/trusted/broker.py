"""Canonical binding helpers for the trusted, allowlisted read broker."""

import hashlib
import json
import sqlite3
from typing import TYPE_CHECKING
from uuid import uuid4

from pydantic import ValidationError

from eva_force.contracts.operations import (
    CapabilityDenied,
    EvidenceInvalid,
    Operation,
    QueryParameters,
    ReadRequest,
    SourceRecord,
    bind_query,
)
from eva_force.contracts.types import Start, subject_of
from eva_force.trusted.rules import calculate

if TYPE_CHECKING:
    from eva_force.trusted.runtime import Runtime


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def binding_digest(run_id: str, operation: str, parameters: QueryParameters) -> str:
    material = {
        "runId": run_id,
        "operation": operation,
        "parameters": parameters.model_dump(mode="json"),
    }
    return digest(json.dumps(material, sort_keys=True, separators=(",", ":")))


class Broker:
    """Allowlisted fixture egress, immutable receipts and result computation."""

    def __init__(self, runtime: "Runtime") -> None:
        self.runtime = runtime

    def read(self, run_id: str, epoch: int, request: ReadRequest) -> str:
        now = self.runtime.clock()
        with self.runtime.store.transaction() as connection:
            start = self.runtime._bound(connection, run_id, epoch)
            expected = Operation.DSR_READ if start.workflow == "dsr" else Operation.ACR_READ
            if (
                request.operation != expected
                or request.operation not in self.runtime.profile.operations
                or request.subject is not None
                and request.subject != subject_of(start)
            ):
                raise CapabilityDenied("operation_denied")
            bound_digest = binding_digest(run_id, expected, bind_query(start))
            old = connection.execute(
                "SELECT * FROM invocations WHERE run_id=? AND operation=? AND logical_key=?",
                (run_id, expected, request.logical_key),
            ).fetchone()
            if old is not None:
                if old["digest"] != bound_digest:
                    raise CapabilityDenied("idempotency_conflict")
                if old["state"] == "succeeded":
                    return str(old["receipt_id"])
                raise CapabilityDenied(
                    "invocation_pending" if old["state"] == "dispatched" else "outcome_unknown"
                )
            row = connection.execute("SELECT phase FROM runs WHERE id=?", (run_id,)).fetchone()
            assert row is not None
            if row["phase"] != "read":
                raise CapabilityDenied("invalid_phase")
            used = connection.execute("SELECT COUNT(*) FROM invocations WHERE run_id=?", (run_id,))
            if int(used.fetchone()[0]) >= self.runtime.profile.max_reads:
                raise CapabilityDenied("budget_exhausted")
            shared = connection.execute(
                "SELECT reads FROM shared_budgets WHERE release_id=?",
                (self.runtime.profile.release_id,),
            ).fetchone()
            if shared is not None and shared[0] >= self.runtime.profile.shared_read_limit:
                raise CapabilityDenied("shared_budget_exhausted")
            connection.execute(
                "INSERT INTO shared_budgets VALUES(?,1) ON CONFLICT(release_id) "
                "DO UPDATE SET reads=reads+1",
                (self.runtime.profile.release_id,),
            )
            invocation_id = str(uuid4())
            connection.execute(
                "INSERT INTO invocations VALUES(?,?,?,?,?,'dispatched',NULL)",
                (invocation_id, run_id, expected, request.logical_key, bound_digest),
            )
            self.runtime._event(connection, run_id, "read_dispatched", now)
        failure: str | None = None
        failure_state = "outcome_unknown"
        try:
            record = self.runtime.source.read(bind_query(start), expected, self.runtime.profile)
            record = SourceRecord.model_validate_json(record.model_dump_json(warnings=False))
        except EvidenceInvalid:
            failure, failure_state = "insufficient_evidence", "definitively_failed"
        except Exception:
            # A dispatched call cannot safely be repeated after an unclassified failure.
            failure = "outcome_unknown"
        if failure is not None:
            with self.runtime.store.transaction() as connection:
                changed = connection.execute(
                    "UPDATE invocations SET state=? WHERE id=? AND state='dispatched'",
                    (failure_state, invocation_id),
                )
                current = connection.execute(
                    "SELECT epoch,lifecycle FROM runs WHERE id=?", (run_id,)
                ).fetchone()
                if (
                    current is not None
                    and current["epoch"] == epoch
                    and current["lifecycle"] == "running"
                ):
                    self.runtime._stop(connection, run_id, failure, self.runtime.clock())
                elif changed.rowcount:
                    self.runtime._event(connection, run_id, failure, self.runtime.clock())
            raise CapabilityDenied(failure)
        with self.runtime.store.transaction() as connection:
            self.runtime._bound(connection, run_id, epoch)
            record_json = record.model_dump_json()
            receipt_id = str(uuid4())
            connection.execute(
                "INSERT INTO receipts VALUES(?,?,?,1,?,?,?,?,?,?)",
                (
                    receipt_id,
                    run_id,
                    invocation_id,
                    expected,
                    self.runtime.profile.digest(),
                    bound_digest,
                    digest(record_json),
                    record_json,
                    self.runtime.clock().isoformat(),
                ),
            )
            connection.execute(
                "UPDATE invocations SET state='succeeded',receipt_id=? WHERE id=?",
                (receipt_id, invocation_id),
            )
            connection.execute("UPDATE runs SET phase='calculate' WHERE id=?", (run_id,))
            self.runtime._event(connection, run_id, "evidence_retained", self.runtime.clock())
            return receipt_id

    def verified_receipt(
        self, connection: sqlite3.Connection, run_id: str, start: Start, receipt: sqlite3.Row
    ) -> SourceRecord:
        expected = Operation.DSR_READ if start.workflow == "dsr" else Operation.ACR_READ
        invocation = connection.execute(
            "SELECT * FROM invocations WHERE id=? AND run_id=?",
            (receipt["invocation_id"], run_id),
        ).fetchone()
        bound = binding_digest(run_id, expected, bind_query(start))
        if (
            receipt["run_id"] != run_id
            or receipt["schema_version"] != 1
            or receipt["operation"] != expected
            or receipt["profile_digest"] != self.runtime.profile.digest()
            or receipt["parameter_digest"] != bound
            or receipt["content_digest"] != digest(receipt["record_json"])
            or invocation is None
            or invocation["state"] != "succeeded"
            or invocation["operation"] != expected
            or invocation["receipt_id"] != receipt["id"]
            or invocation["digest"] != bound
        ):
            raise CapabilityDenied("evidence_invalid")
        try:
            return SourceRecord.model_validate_json(receipt["record_json"])
        except ValidationError:
            raise CapabilityDenied("evidence_invalid") from None

    def calculate(self, run_id: str, epoch: int, receipt_ref: str) -> None:
        with self.runtime.store.transaction() as connection:
            start = self.runtime._bound(connection, run_id, epoch)
            receipt = connection.execute(
                "SELECT * FROM receipts WHERE id=? AND run_id=?", (receipt_ref, run_id)
            ).fetchone()
            if receipt is None:
                raise CapabilityDenied("evidence_denied")
            row = connection.execute("SELECT phase FROM runs WHERE id=?", (run_id,)).fetchone()
            assert row is not None
            if row["phase"] not in ("calculate", "publish", "done"):
                raise CapabilityDenied("invalid_phase")
            if row["phase"] == "done":
                return
            record = self.verified_receipt(connection, run_id, start, receipt)
            result = calculate(start, record, self.runtime.profile, run_id, self.runtime.clock())
            inserted = connection.execute(
                "INSERT OR IGNORE INTO candidates VALUES(?,?,?)",
                (run_id, result.model_dump_json(), receipt_ref),
            )
            connection.execute("UPDATE runs SET phase='publish' WHERE id=?", (run_id,))
            if inserted.rowcount == 1:
                self.runtime._event(connection, run_id, "calculated", self.runtime.clock())

    def publish(self, run_id: str, epoch: int) -> None:
        with self.runtime.store.transaction() as connection:
            start = self.runtime._bound(connection, run_id, epoch)
            if connection.execute("SELECT 1 FROM results WHERE run_id=?", (run_id,)).fetchone():
                return
            candidate = connection.execute(
                "SELECT * FROM candidates WHERE run_id=?", (run_id,)
            ).fetchone()
            if candidate is None:
                raise CapabilityDenied("invalid_phase")
            receipt = connection.execute(
                "SELECT * FROM receipts WHERE id=? AND run_id=?",
                (candidate["receipt_id"], run_id),
            ).fetchone()
            if receipt is None:
                raise CapabilityDenied("evidence_denied")
            record = self.verified_receipt(connection, run_id, start, receipt)
            result = calculate(start, record, self.runtime.profile, run_id, self.runtime.clock())
            connection.execute(
                "INSERT INTO results VALUES(?,1,?,?)",
                (run_id, result.model_dump_json(), candidate["receipt_id"]),
            )
            connection.execute(
                "UPDATE runs SET lifecycle='completed',business_outcome='validated_result',"
                "phase='done',reason_code=NULL WHERE id=?",
                (run_id,),
            )
            self.runtime._event(connection, run_id, "published", self.runtime.clock())
            connection.execute(
                "UPDATE dispatch_intents SET state='closed' WHERE run_id=?", (run_id,)
            )
            if start.workflow == "acr" and start.change_type == "pricing":
                from eva_force.trusted.review import create_packet

                create_packet(self.runtime, connection, run_id, result)
