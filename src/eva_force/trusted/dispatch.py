"""Manual launch boundary; durable reservations and existing leases fence recovery."""

import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import datetime
from typing import Literal, Protocol
from uuid import uuid4

from eva_force.contracts.launch import (
    DispatchResult,
    LaunchAcknowledgment,
    LaunchRequest,
    StartOutcome,
)
from eva_force.contracts.operations import CapabilityDenied
from eva_force.contracts.types import Wire
from eva_force.trusted.broker import digest
from eva_force.trusted.runtime import Runtime


class Launcher(Protocol):
    def launch(
        self, request: LaunchRequest, start: Callable[[LaunchRequest], StartOutcome]
    ) -> LaunchAcknowledgment:
        """Deliver once. An acknowledgment means delivery acceptance, not business completion."""
        ...


def _envelope[T: Wire](value: object, model: type[T]) -> T:
    # model_copy/model_construct bypass validation, and serialization drops unknown
    # __dict__ keys. Reject those shapes before any normalization can hide them.
    if (
        not isinstance(value, Wire)
        or type(value) is not model
        or set(value.__dict__) != set(model.model_fields)
        or value.__pydantic_extra__
    ):
        raise ValueError("invalid_launch_envelope")
    return model.model_validate_json(value.model_dump_json(warnings=False))


class Dispatcher:
    """Trusted operator interface, never mounted on either HTTP application."""

    def __init__(self, runtime: Runtime, runner: Callable[[LaunchRequest], None]) -> None:
        self.runtime = runtime
        self._runner = runner

    @contextmanager
    def _lease_guard(self, expires_at: datetime) -> Iterator[Callable[[], None]]:
        def validate() -> None:
            if self.runtime.clock() >= expires_at:
                raise CapabilityDenied("expired_lease")

        validate()
        yield validate

    @contextmanager
    def _effect_transaction(self, expires_at: datetime) -> Iterator[sqlite3.Connection]:
        # Store acquires EXCLUSIVE before validation and checks again immediately
        # before commit, so a reader cannot park that commit across lease expiry.
        with self.runtime.store.authorized(lambda: self._lease_guard(expires_at)):
            with self.runtime.store.transaction() as connection:
                yield connection

    def _reserve(self) -> LaunchRequest | None:
        attempt = self.runtime.claim_attempt()
        if attempt is None:
            return None
        # A crash after claim but before reservation consumes this lease, but cannot
        # launch anything. Existing expiry/attempt limits govern the next claim.
        with self._effect_transaction(attempt.expires_at) as connection:
            self.runtime._bound(connection, attempt.run_id, attempt.epoch)
            request = LaunchRequest(
                **attempt.model_dump(),
                launch_id=uuid4(),
                release_id=self.runtime.profile.release_id,
                profile_digest=self.runtime.profile.digest(),
            )
            inserted = connection.execute(
                "INSERT INTO worker_launches(launch_id,run_id,epoch,request_json,delivery_status) "
                "VALUES(?,?,?,?,'reserved')",
                (str(request.launch_id), request.run_id, request.epoch, request.model_dump_json()),
            )
            retained = connection.execute(
                "SELECT request_json,delivery_status,started FROM worker_launches WHERE launch_id=?",
                (str(request.launch_id),),
            ).fetchone()
            if (
                inserted.rowcount != 1
                or retained is None
                or tuple(retained)
                != (
                    request.model_dump_json(),
                    "reserved",
                    0,
                )
            ):
                raise ValueError("launch_not_reserved")
            self.runtime._event(
                connection,
                request.run_id,
                "launch_reserved",
                self.runtime.clock(),
                launch_id=str(request.launch_id),
            )
        return request

    def dispatch_one(self, launcher: Launcher) -> DispatchResult:
        reserved = False
        request = None
        try:
            request = self._reserve()
            reserved = True
        except Exception:
            pass
        if not reserved:
            return DispatchResult(status="unavailable")
        if request is None:
            return DispatchResult(status="idle")
        status: Literal["acknowledged", "rejected", "outcome_unknown"] = "outcome_unknown"
        try:
            # The adapter owns its copy. Keep the canonical reservation out of its
            # mutable object graph so returned metadata cannot be contaminated.
            reply = launcher.launch(request.model_copy(), self.start)
            reply = _envelope(reply, LaunchAcknowledgment)
            if reply.launch_id == request.launch_id:
                status = reply.status
        except Exception:
            pass
        try:
            with self.runtime.store.transaction() as connection:
                row = connection.execute(
                    "SELECT * FROM worker_launches WHERE launch_id=?", (str(request.launch_id),)
                ).fetchone()
                if row is None or row["request_json"] != request.model_dump_json():
                    raise ValueError("launch_binding_invalid")
                # A contradictory rejection cannot erase a committed worker start.
                if status == "rejected" and row["started"]:
                    status = "outcome_unknown"
                updated = connection.execute(
                    "UPDATE worker_launches SET delivery_status=? WHERE launch_id=?",
                    (status, str(request.launch_id)),
                )
                retained = connection.execute(
                    "SELECT delivery_status FROM worker_launches WHERE launch_id=?",
                    (str(request.launch_id),),
                ).fetchone()
                if updated.rowcount != 1 or retained is None or retained[0] != status:
                    raise ValueError("launch_not_recorded")
                code = "launch_" + status
                self.runtime._event(
                    connection,
                    request.run_id,
                    code,
                    self.runtime.clock(),
                    launch_id=str(request.launch_id),
                )
        except Exception:
            # Launch may have occurred even when its acknowledgment cannot be retained.
            status = "outcome_unknown"
        return DispatchResult(status=status, launch=request)

    def start(self, request: LaunchRequest) -> StartOutcome:
        outcome: StartOutcome = "unavailable"
        ready = False
        try:
            request = _envelope(request, LaunchRequest)
        except Exception:
            return "denied"
        try:
            with self._effect_transaction(request.expires_at) as connection:
                launch = connection.execute(
                    "SELECT * FROM worker_launches WHERE launch_id=?", (str(request.launch_id),)
                ).fetchone()
                if (
                    launch is None
                    or launch["request_json"] != request.model_dump_json()
                    or launch["delivery_status"] == "rejected"
                ):
                    raise CapabilityDenied("invalid_request")
                start = self.runtime._bound(connection, request.run_id, request.epoch)
                run = connection.execute(
                    "SELECT * FROM runs WHERE id=?", (request.run_id,)
                ).fetchone()
                if (
                    run is None
                    or digest(run["start_json"]) != run["input_digest"]
                    or start.workflow != request.workflow
                    or run["release_id"] != request.release_id
                    or run["profile_digest"] != request.profile_digest
                    or run["lease_until"] != request.expires_at.isoformat()
                    or launch["run_id"] != request.run_id
                    or launch["epoch"] != request.epoch
                ):
                    raise CapabilityDenied("invalid_request")
                if launch["started"]:
                    return "duplicate"
                if run["lifecycle"] != "running":
                    raise CapabilityDenied("invalid_phase")
                changed = connection.execute(
                    "UPDATE worker_launches SET started=1 WHERE launch_id=? AND started=0",
                    (str(request.launch_id),),
                )
                retained = connection.execute(
                    "SELECT started FROM worker_launches WHERE launch_id=?",
                    (str(request.launch_id),),
                ).fetchone()
                if changed.rowcount != 1 or retained is None or retained[0] != 1:
                    raise ValueError("launch_not_started")
                self.runtime._event(
                    connection,
                    request.run_id,
                    "worker_started",
                    self.runtime.clock(),
                    launch_id=str(request.launch_id),
                )
            ready = True
        except CapabilityDenied:
            outcome = "denied"
        except Exception:
            pass
        if ready:
            try:
                self._runner(request)
                outcome = "executed"
            except Exception:
                pass
        return outcome


class InProcessLauncher:
    """Session-owned failure double. Delayed delivery requires an explicit deliver call."""

    def __init__(
        self, mode: Literal["success", "reject", "delayed", "lost_ack", "unknown"] = "success"
    ) -> None:
        self.mode = mode
        self.requests: list[LaunchRequest] = []
        self._deliveries: list[tuple[LaunchRequest, Callable[[LaunchRequest], StartOutcome]]] = []

    def launch(
        self, request: LaunchRequest, start: Callable[[LaunchRequest], StartOutcome]
    ) -> LaunchAcknowledgment:
        self.requests.append(request)
        if self.mode == "unknown":
            raise RuntimeError("synthetic_private_launch_error")
        if self.mode != "reject":
            self._deliveries.append((request, start))
            if self.mode != "delayed":
                start(request)
        if self.mode == "lost_ack":
            raise RuntimeError("synthetic_private_launch_error")
        return LaunchAcknowledgment(
            launch_id=request.launch_id,
            status="rejected" if self.mode == "reject" else "acknowledged",
        )

    def deliver(self, index: int = 0) -> StartOutcome:
        request, start = self._deliveries[index]
        return start(request)
