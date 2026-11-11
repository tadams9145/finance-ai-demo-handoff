"""Trusted admission, fixed-route execution and protected publication."""

import sqlite3
from collections.abc import Callable
from datetime import datetime, timedelta
from time import monotonic, sleep
from typing import TYPE_CHECKING
from uuid import uuid4

from pydantic import TypeAdapter, ValidationError

from eva_force.contracts.operations import (
    CapabilityDenied,
    Profile,
    ReadRequest,
    Source,
    SourceRecord,
)
from eva_force.contracts.types import (
    ACRStart,
    Admission,
    DecisionRequest,
    DSRStart,
    Identifier,
    Principal,
    ReportResult,
    RunView,
    Start,
    TypedAdjustment,
    Workflow,
    subject_of,
)
from eva_force.contracts.worker import ClaimedAttempt
from eva_force.trusted.broker import Broker, digest
from eva_force.trusted.policy import require_grant
from eva_force.trusted.store import Store

if TYPE_CHECKING:
    from eva_force.contracts.inspection import EvidenceView, RunHistory
    from eva_force.contracts.types import DecisionResponse, ReviewPacket

_START = TypeAdapter(Start)


class Runtime:
    def __init__(
        self, store: Store, source: Source, profile: Profile, clock: Callable[[], datetime]
    ) -> None:
        self.store = store
        self.source = source
        self.profile = profile
        self.clock = clock
        self.broker = Broker(self)

    def enroll(self, app: str) -> None:
        with self.store.transaction() as connection:
            connection.execute("INSERT OR REPLACE INTO apps VALUES(?,1)", (app,))

    def grant(self, principal: Principal, scope: str, subject: str, permission: str) -> None:
        with self.store.transaction() as connection:
            connection.execute(
                "INSERT OR IGNORE INTO grants VALUES(?,?,?,?,?)",
                (principal.app, principal.user, scope, subject, permission),
            )

    def revoke(self, principal: Principal, scope: str, subject: str, permission: str) -> None:
        with self.store.transaction() as connection:
            connection.execute(
                "DELETE FROM grants WHERE app=? AND user=? AND scope=? AND subject=? "
                "AND permission=?",
                (principal.app, principal.user, scope, subject, permission),
            )

            rows = connection.execute(
                "SELECT * FROM runs WHERE app=?",
                (principal.app,),
            ).fetchall()
            for row in rows:
                start = _START.validate_json(row["start_json"])
                if start.scope != scope or subject_of(start) not in (subject, None):
                    continue
                if permission in ("view", "review"):
                    connection.execute(
                        "DELETE FROM packet_views WHERE run_id=? AND app=? AND user=?",
                        (row["id"], principal.app, principal.user),
                    )
                if permission == "start" and row["user"] == principal.user:
                    if row["lifecycle"] in ("accepted", "running"):
                        self._stop(connection, row["id"], "access_revoked", self.clock())
                    else:
                        connection.execute("UPDATE runs SET epoch=epoch+1 WHERE id=?", (row["id"],))
                    connection.execute("DELETE FROM packet_views WHERE run_id=?", (row["id"],))

    @staticmethod
    def _event(
        connection: sqlite3.Connection,
        run_id: str,
        code: str,
        now: datetime,
        *,
        launch_id: str | None = None,
    ) -> None:
        from eva_force.trusted.audit import append

        cursor = connection.execute(
            "INSERT INTO events(run_id,code,at) VALUES(?,?,?)", (run_id, code, now.isoformat())
        )
        if cursor.rowcount != 1 or cursor.lastrowid is None:
            raise sqlite3.IntegrityError("audit_unavailable")
        retained = connection.execute(
            "SELECT run_id,code,at FROM events WHERE id=?", (cursor.lastrowid,)
        ).fetchone()
        if retained is None or tuple(retained) != (run_id, code, now.isoformat()):
            raise sqlite3.IntegrityError("audit_unavailable")
        append(connection, cursor.lastrowid, run_id, code, now, launch_id)

    def _allowed_start(self, start: Start) -> None:
        subjects = self.profile.reports if start.workflow == "dsr" else self.profile.agreements
        if start.scope != self.profile.scope or (
            subject_of(start) is not None and subject_of(start) not in subjects
        ):
            raise CapabilityDenied("scope_denied")
        if isinstance(start, ACRStart) and start.input_ref is not None:
            raise CapabilityDenied("document_route_unavailable")
        if isinstance(start, DSRStart):
            adjustment = start.adjustment
            if start.timezone != self.profile.timezone:
                raise CapabilityDenied("timezone_mismatch")
            if isinstance(adjustment, TypedAdjustment):
                if adjustment.currency != self.profile.currency:
                    raise CapabilityDenied("currency_mismatch")
                if self.profile.authority != "python":
                    raise CapabilityDenied("typed_sql_unqualified")
            elif adjustment.approved_source_id != self.profile.loader_id:
                raise CapabilityDenied("loader_unqualified")

    def admit(self, principal: Principal, start: Start, key: str) -> Admission:
        if not key or len(key) > 128:
            raise CapabilityDenied("invalid_idempotency_key")
        # Entry points outside HTTP receive the same strict schema validation.
        try:
            start = _START.validate_json(_START.dump_json(start, warnings=False))
        except (AttributeError, ValueError, TypeError):
            raise CapabilityDenied("invalid_request") from None
        body = _START.dump_json(start, warnings=False).decode()
        input_digest = digest(body)
        now = self.clock()
        with self.store.transaction() as connection:
            require_grant(connection, principal, start.scope, subject_of(start), "start")
            old = connection.execute(
                "SELECT * FROM runs WHERE app=? AND user=? AND admission_key=?",
                (principal.app, principal.user, key),
            ).fetchone()
            if old is not None:
                self._require_release(connection, old["release_id"], old["profile_digest"])
                if old["input_digest"] != input_digest:
                    raise CapabilityDenied("idempotency_conflict")
                return Admission(
                    run_id=old["id"], status_url=f"/v1/runs/{old['id']}", existing=True
                )
            self._require_release(connection)
            self._allowed_start(start)
            if start.supersedes_run_id is not None:
                parent = self._visible(connection, principal, start.supersedes_run_id)
                prior = connection.execute(
                    "SELECT user FROM runs WHERE id=?", (start.supersedes_run_id,)
                ).fetchone()
                assert prior is not None
                if (
                    prior["user"] != principal.user
                    or parent.workflow != start.workflow
                    or parent.period != start.period
                    or parent.scope != start.scope
                    or (subject_of(parent) is not None and subject_of(parent) != subject_of(start))
                ):
                    raise CapabilityDenied("scope_denied")
            run_id = str(uuid4())
            connection.execute(
                "INSERT INTO runs(id,app,user,admission_key,input_digest,start_json,profile_digest,"
                "lifecycle,business_outcome,approval_state,phase,deadline,created_at,supersedes_run_id,release_id) "
                "VALUES(?,?,?,?,?,?,?,'accepted','undetermined','not_required','read',?,?,?,?)",
                (
                    run_id,
                    principal.app,
                    principal.user,
                    key,
                    input_digest,
                    body,
                    self.profile.digest(),
                    (now + timedelta(seconds=self.profile.run_seconds)).isoformat(),
                    now.isoformat(),
                    start.supersedes_run_id,
                    self.profile.release_id,
                ),
            )
            connection.execute("INSERT INTO dispatch_intents VALUES(?,'pending')", (run_id,))
            self._event(connection, run_id, "accepted", now)
            if start.supersedes_run_id is not None:
                prior = connection.execute(
                    "SELECT lifecycle FROM runs WHERE id=?", (start.supersedes_run_id,)
                ).fetchone()
                assert prior is not None
                if prior["lifecycle"] in ("accepted", "running"):
                    self._stop(connection, start.supersedes_run_id, "superseded", now)
                connection.execute(
                    "UPDATE runs SET approval_state='superseded',epoch=epoch+1 "
                    "WHERE id=? AND approval_state IN ('pending','approved','rejected','expired')",
                    (start.supersedes_run_id,),
                )
                connection.execute(
                    "UPDATE review_packets SET state='superseded' WHERE run_id=?",
                    (start.supersedes_run_id,),
                )
                self._event(connection, start.supersedes_run_id, "superseded", now)
            if subject_of(start) is None:
                connection.execute(
                    "UPDATE runs SET lifecycle='completed',business_outcome='needs_clarification',"
                    "reason_code='selection_required',phase='done' WHERE id=?",
                    (run_id,),
                )
                connection.execute(
                    "UPDATE dispatch_intents SET state='closed' WHERE run_id=?", (run_id,)
                )
                self._event(connection, run_id, "selection_required", now)
        return Admission(run_id=run_id, status_url=f"/v1/runs/{run_id}", existing=False)

    def _visible(self, connection: sqlite3.Connection, principal: Principal, run_id: str) -> Start:
        row = connection.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
        if row is None or row["app"] != principal.app:
            raise CapabilityDenied("access_denied")
        if digest(row["start_json"]) != row["input_digest"]:
            raise CapabilityDenied("access_denied")
        start = _START.validate_json(row["start_json"])
        if subject_of(start) is None and row["user"] != principal.user:
            raise CapabilityDenied("access_denied")
        self._require_release(connection, row["release_id"], row["profile_digest"])
        require_grant(connection, principal, start.scope, subject_of(start), "view")
        return start

    def view(self, principal: Principal, run_id: str) -> RunView:
        with self.store.transaction() as connection:
            self._visible(connection, principal, run_id)
            from eva_force.trusted.review import expire_packets

            expire_packets(self, connection, run_id)
            row = connection.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
            assert row is not None
            result = connection.execute(
                "SELECT * FROM results WHERE run_id=?", (run_id,)
            ).fetchone()
            refs = [
                item[0]
                for item in connection.execute(
                    "SELECT id FROM receipts WHERE run_id=? ORDER BY id", (run_id,)
                )
            ]
            events = [
                item[0]
                for item in connection.execute(
                    "SELECT code FROM events WHERE run_id=? ORDER BY id", (run_id,)
                )
            ]
            view = RunView(
                run_id=run_id,
                lifecycle=row["lifecycle"],
                business_outcome=row["business_outcome"],
                approval_state=row["approval_state"],
                reason_code=row["reason_code"],
                result=ReportResult.model_validate_json(result["result_json"]) if result else None,
                evidence_refs=refs,
                events=events,
                supersedes_run_id=row["supersedes_run_id"],
            )

            from eva_force.trusted.projection import project_narration

            return view.model_copy(update={"summary": project_narration(view).text})

    def evidence(self, principal: Principal, run_id: str, receipt_ref: str) -> "EvidenceView":
        from eva_force.trusted.inspection import evidence

        return evidence(self, principal, run_id, receipt_ref)

    def history(
        self, principal: Principal, run_id: str, after: int = 0, limit: int = 50
    ) -> "RunHistory":
        from eva_force.trusted.inspection import history

        return history(self, principal, run_id, after, limit)

    def activate(self, profile: Profile) -> None:
        """Explicit synthetic qualification; reopening never restores authority."""
        with self.store.transaction() as connection:
            old = connection.execute(
                "SELECT * FROM releases WHERE release_id=?", (profile.release_id,)
            ).fetchone()
            if old is not None:
                if old["qualified_digest"] != profile.digest() or old["state"] != "active":
                    raise CapabilityDenied("release_unavailable")
                return
            connection.execute(
                "INSERT INTO releases VALUES(?,'active',?)", (profile.release_id, profile.digest())
            )

    def _require_release(
        self,
        connection: sqlite3.Connection,
        release_id: str | None = None,
        profile_digest: str | None = None,
    ) -> None:
        row = connection.execute(
            "SELECT * FROM releases WHERE release_id=?",
            (release_id if release_id is not None else self.profile.release_id,),
        ).fetchone()
        if (
            row is None
            or row["state"] != "active"
            or not row["qualified_digest"]
            or row["qualified_digest"]
            != (profile_digest if profile_digest is not None else self.profile.digest())
        ):
            raise CapabilityDenied("release_unavailable")

    def _fence_authority(
        self, connection: sqlite3.Connection, column: str, value: str, code: str
    ) -> None:
        # Column is selected by trusted callers only, never by public input.
        if column not in ("app", "release_id"):
            raise ValueError("invalid_authority")
        rows = connection.execute(f"SELECT * FROM runs WHERE {column}=?", (value,)).fetchall()
        for row in rows:
            if row["lifecycle"] in ("accepted", "running"):
                self._stop(connection, row["id"], code, self.clock())
            else:
                connection.execute("UPDATE runs SET epoch=epoch+1 WHERE id=?", (row["id"],))
            connection.execute("DELETE FROM packet_views WHERE run_id=?", (row["id"],))

    def revoke_app(self, app: str) -> None:
        with self.store.transaction() as connection:
            connection.execute("UPDATE apps SET enrolled=0 WHERE app=?", (app,))
            self._fence_authority(connection, "app", app, "application_revoked")

    def quarantine_release(self, release_id: str) -> None:
        with self.store.transaction() as connection:
            connection.execute(
                "INSERT INTO releases VALUES(?,'quarantined','') ON CONFLICT(release_id) "
                "DO UPDATE SET state='quarantined'",
                (release_id,),
            )
            self._fence_authority(connection, "release_id", release_id, "release_quarantined")

    def restore_release(self, release_id: str) -> None:
        with self.store.transaction() as connection:
            changed = connection.execute(
                "UPDATE releases SET state='active' WHERE release_id=? AND qualified_digest!=''",
                (release_id,),
            )
            if changed.rowcount != 1:
                raise CapabilityDenied("release_unavailable")

    def _stop(
        self,
        connection: sqlite3.Connection,
        run_id: str,
        code: str,
        now: datetime,
        *,
        lifecycle: str = "blocked",
    ) -> None:
        uncertain = connection.execute(
            "SELECT 1 FROM invocations WHERE run_id=? AND state IN ('dispatched','outcome_unknown')",
            (run_id,),
        ).fetchone()
        if uncertain is not None:
            if code != "outcome_unknown":
                code = f"{code}_outcome_unknown"
            connection.execute(
                "UPDATE invocations SET state='outcome_unknown' WHERE run_id=? AND state='dispatched'",
                (run_id,),
            )
        connection.execute(
            "UPDATE runs SET lifecycle=?,business_outcome='insufficient_evidence',"
            "reason_code=?,epoch=epoch+1,phase='done' WHERE id=? AND lifecycle IN ('accepted','running')",
            (lifecycle, code, run_id),
        )
        connection.execute("UPDATE dispatch_intents SET state='closed' WHERE run_id=?", (run_id,))
        self._event(connection, run_id, code, now)

    def recover(self) -> None:
        now = self.clock()
        with self.store.transaction() as connection:
            rows = connection.execute(
                "SELECT * FROM runs WHERE lifecycle IN ('accepted','running')"
            ).fetchall()
            for row in rows:
                if datetime.fromisoformat(row["deadline"]) <= now:
                    self._stop(connection, row["id"], "deadline_exceeded", now)
                elif row["lifecycle"] == "running" and (
                    row["lease_until"] is None or datetime.fromisoformat(row["lease_until"]) <= now
                ):
                    unknown = connection.execute(
                        "SELECT 1 FROM invocations WHERE run_id=? AND "
                        "state IN ('dispatched','outcome_unknown')",
                        (row["id"],),
                    ).fetchone()
                    if unknown is not None:
                        connection.execute(
                            "UPDATE invocations SET state='outcome_unknown' WHERE run_id=? "
                            "AND state='dispatched'",
                            (row["id"],),
                        )
                        self._stop(connection, row["id"], "outcome_unknown", now)
                    elif row["attempts"] >= self.profile.max_attempts:
                        self._stop(connection, row["id"], "attempts_exhausted", now)
                    else:
                        connection.execute(
                            "UPDATE runs SET lifecycle='accepted',epoch=epoch+1,lease_until=NULL "
                            "WHERE id=?",
                            (row["id"],),
                        )
                        connection.execute(
                            "UPDATE dispatch_intents SET state='pending' WHERE run_id=?",
                            (row["id"],),
                        )
                        self._event(connection, row["id"], "lease_recovered", now)

    def claim(self) -> tuple[str, Workflow, "RunCapability"] | None:
        """Legacy direct capability for runtime unit tests. Demos use claim_attempt and HTTP."""
        attempt = self.claim_attempt()
        if attempt is None:
            return None
        return (
            attempt.run_id,
            attempt.workflow,
            RunCapability(self, attempt.run_id, attempt.epoch),
        )

    def claim_attempt(self) -> ClaimedAttempt | None:
        self.recover()
        now = self.clock()
        with self.store.transaction() as connection:
            active = connection.execute(
                "SELECT COUNT(*) FROM runs WHERE lifecycle='running'"
            ).fetchone()
            assert active is not None
            if active[0] >= self.profile.max_concurrent:
                return None
            rows = connection.execute(
                "SELECT r.* FROM runs r JOIN dispatch_intents d ON d.run_id=r.id "
                "LEFT JOIN app_claims a ON a.app=r.app WHERE d.state='pending' "
                "ORDER BY COALESCE(a.last_claim,''),r.created_at,r.id"
            ).fetchall()
            for row in rows:
                in_app = connection.execute(
                    "SELECT COUNT(*) FROM runs WHERE lifecycle='running' AND app=?", (row["app"],)
                ).fetchone()
                assert in_app is not None
                if in_app[0] >= self.profile.max_concurrent_per_app:
                    continue
                start = _START.validate_json(row["start_json"])
                try:
                    self._require_release(connection, row["release_id"], row["profile_digest"])
                    if (
                        row["profile_digest"] != self.profile.digest()
                        or row["release_id"] != self.profile.release_id
                    ):
                        raise CapabilityDenied("release_unavailable")
                    require_grant(
                        connection,
                        Principal(app=row["app"], user=row["user"]),
                        start.scope,
                        subject_of(start),
                        "start",
                    )
                except CapabilityDenied as error:
                    self._stop(connection, row["id"], error.code, now)
                    continue
                epoch = int(row["epoch"]) + 1
                expires_at = min(
                    now + timedelta(seconds=self.profile.lease_seconds),
                    datetime.fromisoformat(row["deadline"]),
                )
                connection.execute(
                    "UPDATE runs SET lifecycle='running',epoch=?,attempts=attempts+1,lease_until=? "
                    "WHERE id=?",
                    (
                        epoch,
                        expires_at.isoformat(),
                        row["id"],
                    ),
                )
                connection.execute(
                    "UPDATE dispatch_intents SET state='claimed' WHERE run_id=?", (row["id"],)
                )
                sequence = connection.execute("SELECT COALESCE(MAX(id),0)+1 FROM events").fetchone()
                assert sequence is not None
                connection.execute(
                    "INSERT OR REPLACE INTO app_claims VALUES(?,?)",
                    (row["app"], f"{int(sequence[0]):020d}"),
                )
                self._event(connection, row["id"], "claimed", now)
                return ClaimedAttempt(
                    run_id=row["id"], workflow=start.workflow, epoch=epoch, expires_at=expires_at
                )
            return None

    def cancel(self, principal: Principal, run_id: str) -> RunView:
        with self.store.transaction() as connection:
            self._visible(connection, principal, run_id)
            row = connection.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
            assert row is not None
            if row["user"] != principal.user:
                raise CapabilityDenied("access_denied")
            if row["lifecycle"] in ("accepted", "running"):
                self._stop(connection, run_id, "cancelled", self.clock(), lifecycle="cancelled")
        return self.view(principal, run_id)

    def _bound(self, connection: sqlite3.Connection, run_id: str, epoch: int) -> Start:
        row = connection.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
        if row is None or row["epoch"] != epoch:
            raise CapabilityDenied("stale_lease")
        now = self.clock()
        if (
            row["lease_until"] is None
            or datetime.fromisoformat(row["lease_until"]) <= now
            or datetime.fromisoformat(row["deadline"]) <= now
        ):
            raise CapabilityDenied("expired_lease")
        self._require_release(connection, row["release_id"], row["profile_digest"])
        if (
            row["profile_digest"] != self.profile.digest()
            or row["release_id"] != self.profile.release_id
        ):
            raise CapabilityDenied("release_unavailable")
        if row["lifecycle"] not in ("running", "completed"):
            raise CapabilityDenied("invalid_phase")
        start = _START.validate_json(row["start_json"])
        require_grant(
            connection,
            Principal(app=row["app"], user=row["user"]),
            start.scope,
            subject_of(start),
            "start",
        )
        return start

    def _deny_current(self, run_id: str, epoch: int, code: str) -> None:
        with self.store.transaction() as connection:
            row = connection.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
            if row is not None and row["epoch"] == epoch and row["lifecycle"] == "running":
                self._stop(connection, run_id, code, self.clock())

    def read(self, run_id: str, epoch: int, request: ReadRequest) -> str:
        try:
            request = ReadRequest.model_validate_json(request.model_dump_json(warnings=False))
        except (AttributeError, ValueError, TypeError):
            self._deny_current(run_id, epoch, "invalid_request")
            raise CapabilityDenied("invalid_request") from None
        join_until = monotonic() + 1.0
        while True:
            try:
                return self.broker.read(run_id, epoch, request)
            except CapabilityDenied as error:
                if error.code == "invocation_pending":
                    if monotonic() < join_until:
                        sleep(0.005)
                        continue
                    raise
                self._deny_current(run_id, epoch, error.code)
                raise

    def calculate(self, run_id: str, epoch: int, receipt_ref: str) -> None:
        try:
            try:
                receipt_ref = TypeAdapter(Identifier).validate_python(receipt_ref, strict=True)
            except ValidationError:
                raise CapabilityDenied("invalid_request") from None
            self.broker.calculate(run_id, epoch, receipt_ref)
        except CapabilityDenied as error:
            self._deny_current(run_id, epoch, error.code)
            raise

    def publish(self, run_id: str, epoch: int) -> None:
        try:
            self.broker.publish(run_id, epoch)
        except CapabilityDenied as error:
            self._deny_current(run_id, epoch, error.code)
            raise

    def _verified_receipt(
        self, connection: sqlite3.Connection, run_id: str, start: Start, receipt: sqlite3.Row
    ) -> SourceRecord:
        return self.broker.verified_receipt(connection, run_id, start, receipt)

    def get_packet(self, principal: Principal, run_id: str, version: int) -> "ReviewPacket":
        from eva_force.trusted.review import get_packet

        return get_packet(self, principal, run_id, version)

    def decide(
        self, principal: Principal, run_id: str, decision: "DecisionRequest"
    ) -> "DecisionResponse":
        from eva_force.trusted.review import decide

        try:
            decision = DecisionRequest.model_validate_json(decision.model_dump_json(warnings=False))
        except (AttributeError, ValueError, TypeError):
            raise CapabilityDenied("invalid_request") from None
        return decide(self, principal, run_id, decision)

    def refresh_packet(self, principal: Principal, run_id: str) -> "ReviewPacket":
        from eva_force.trusted.review import refresh_packet

        return refresh_packet(self, principal, run_id)


def _worker_call[T](operation: Callable[[], T]) -> T:
    """Raise only after leaving the handler so no private exception chain escapes."""
    try:
        return operation()
    except CapabilityDenied as error:
        code = error.code
    except (sqlite3.Error, ValidationError):
        code = "store_unavailable"
    raise CapabilityDenied(code)


class RunCapability:
    """Session-owned fixture capability; the graph receives no source payloads."""

    def __init__(self, runtime: Runtime, run_id: str, epoch: int) -> None:
        self._runtime = runtime
        self._run_id = run_id
        self._epoch = epoch

    def read(self, request: ReadRequest) -> str:
        return _worker_call(lambda: self._runtime.read(self._run_id, self._epoch, request))

    def calculate(self, receipt_ref: str) -> None:
        _worker_call(lambda: self._runtime.calculate(self._run_id, self._epoch, receipt_ref))

    def publish(self) -> None:
        _worker_call(lambda: self._runtime.publish(self._run_id, self._epoch))
