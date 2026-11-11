"""Independent review of local launch ordering and retained evidence."""

import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from threading import Event
from uuid import uuid4

import pytest
from pydantic import TypeAdapter
from support import Clock, dsr_body

from eva_force.contracts.launch import LaunchAcknowledgment
from eva_force.contracts.operations import Operation, ReadRequest
from eva_force.contracts.types import Start
from eva_force.fixture import ANALYST, Fixture, demo_fixture
from eva_force.trusted.audit import AuditEvent
from eva_force.trusted.diagnostics import MemorySink, export_batch
from eva_force.trusted.dispatch import InProcessLauncher

CANARY = "SYNTHETIC_LAUNCH_PRIVATE_MARKER"


def admit(fixture):
    with fixture.public_session(ANALYST) as client:
        return client.start(TypeAdapter(Start).validate_python(dsr_body()), "independent").run_id


def saved_run(fixture, run_id):
    with fixture.public_session(ANALYST) as client:
        return client.status(run_id)


def launch_audit(fixture, launch_id):
    with fixture.store.transaction() as connection:
        records = [
            AuditEvent.model_validate_json(row[0])
            for row in connection.execute("SELECT audit_json FROM audit_events ORDER BY event_id")
        ]
    return [record for record in records if record.launch_id == launch_id]


@pytest.mark.parametrize("status", ["acknowledged", "rejected"])
def test_late_ack_stays_bound_to_original_epoch(tmp_path, status):
    clock = Clock()
    path = tmp_path / "db"
    fixture = demo_fixture(path, clock=clock)
    run_id = admit(fixture)
    replacement = []

    class LateLauncher:
        def launch(self, request, start):
            clock.now = request.expires_at
            reopened = Fixture(path, clock=clock, source=fixture.source)
            replacement.append(reopened.dispatch_one())
            assert start(request) == "denied"
            return LaunchAcknowledgment(launch_id=request.launch_id, status=status)

    first = fixture.dispatch_one(LateLauncher())
    assert first.status == status
    assert replacement[0].launch.epoch > first.launch.epoch
    assert saved_run(fixture, run_id).result.amount == "97.50"
    assert len(fixture.source.reads) == 1
    records = launch_audit(fixture, first.launch.launch_id)
    assert [record.code for record in records] == ["launch_reserved", f"launch_{status}"]
    assert [
        (record.lease_epoch, record.invocation_id, record.receipt_ref) for record in records
    ] == [
        (first.launch.epoch, None, None),
        (first.launch.epoch, None, None),
    ]
    assert export_batch(fixture.store, MemorySink()).status == "ok"


def test_dispatcher_rejects_undeclared_fields_on_typed_start_envelope(tmp_path):
    fixture = demo_fixture(tmp_path / "db")
    admit(fixture)
    launcher = InProcessLauncher("delayed")
    launch = fixture.dispatch_one(launcher).launch
    mutated = launch.model_copy(update={"credential": CANARY})
    assert fixture.dispatcher.start(mutated) == "denied"
    assert not fixture.source.reads
    assert launcher.deliver() == "executed"
    assert len(fixture.source.reads) == 1


def test_dispatcher_does_not_trust_extra_fields_on_typed_ack(tmp_path, capsys, caplog):
    fixture = demo_fixture(tmp_path / "db")
    admit(fixture)

    class ExtraFieldLauncher(InProcessLauncher):
        def launch(self, request, start):
            reply = super().launch(request, start)
            return reply.model_copy(update={"private_metadata": CANARY})

    launcher = ExtraFieldLauncher("delayed")
    first = fixture.dispatch_one(launcher)
    assert first.status == "outcome_unknown"
    assert launcher.deliver() == "executed"
    assert len(fixture.source.reads) == 1
    captured = capsys.readouterr()
    assert CANARY not in first.model_dump_json() + captured.out + captured.err + caplog.text


def test_adapter_mutation_cannot_replace_dispatchers_retained_envelope(tmp_path, capsys, caplog):
    fixture = demo_fixture(tmp_path / "db")
    admit(fixture)

    class MutatingLauncher:
        def launch(self, request, start):
            object.__setattr__(request, "release_id", CANARY)
            assert start(request) == "denied"
            return LaunchAcknowledgment(launch_id=request.launch_id, status="acknowledged")

    first = fixture.dispatch_one(MutatingLauncher())
    assert first.launch.release_id == fixture.runtime.profile.release_id
    assert not fixture.source.reads
    captured = capsys.readouterr()
    assert CANARY not in first.model_dump_json() + captured.out + captured.err + caplog.text


@pytest.mark.parametrize("stage", ["launch_reserved", "worker_started"])
def test_lease_expiry_during_launch_transaction_fences_effect(tmp_path, monkeypatch, stage):
    clock = Clock()
    fixture = demo_fixture(tmp_path / "db", clock=clock)
    run_id = admit(fixture)
    launcher = InProcessLauncher("delayed")
    record = fixture.runtime._event
    issued = []
    issue = fixture.worker_credential

    def event(connection, run_id, code, now, **fields):
        record(connection, run_id, code, now, **fields)
        if code == stage:
            clock.advance(fixture.runtime.profile.lease_seconds)

    def capture(attempt):
        issued.append(attempt.epoch)
        return issue(attempt)

    monkeypatch.setattr(fixture.runtime, "_event", event)
    monkeypatch.setattr(fixture, "worker_credential", capture)
    first = fixture.dispatch_one(launcher)
    if stage == "launch_reserved":
        assert first.status == "unavailable"
        assert not launcher.requests
        assert fixture.store.count("worker_launches") == 0
    else:
        assert launcher.deliver() == "denied"
        assert [record.code for record in launch_audit(fixture, first.launch.launch_id)] == [
            "launch_reserved",
            "launch_acknowledged",
        ]
    assert not issued and not fixture.source.reads
    monkeypatch.setattr(fixture.runtime, "_event", record)
    assert fixture.dispatch_one().status == "acknowledged"
    assert saved_run(fixture, run_id).result.amount == "97.50"
    assert len(issued) == len(fixture.source.reads) == 1


def test_lease_expiry_while_worker_start_waits_for_sqlite_reader(tmp_path, monkeypatch):
    clock = Clock()
    path = tmp_path / "db"
    fixture = demo_fixture(path, clock=clock)
    run_id = admit(fixture)
    launcher = InProcessLauncher("delayed")
    first = fixture.dispatch_one(launcher)
    writer_waiting = Event()
    connect = sqlite3.connect

    class ObservedConnection(sqlite3.Connection):
        def execute(self, statement, *args):
            if statement == "BEGIN EXCLUSIVE":
                writer_waiting.set()
            return super().execute(statement, *args)

        def commit(self):
            writer_waiting.set()
            return super().commit()

    monkeypatch.setattr(
        sqlite3,
        "connect",
        lambda *args, **kwargs: connect(*args, factory=ObservedConnection, **kwargs),
    )
    reader = connect(path, isolation_level=None)
    try:
        reader.execute("BEGIN")
        assert reader.execute("SELECT epoch FROM runs WHERE id=?", (run_id,)).fetchone() == (1,)
        with ThreadPoolExecutor(max_workers=1) as pool:
            delivery = pool.submit(launcher.deliver)
            try:
                assert writer_waiting.wait(5)
                clock.now = first.launch.expires_at
            finally:
                reader.rollback()
            assert delivery.result(timeout=5) == "denied"
    finally:
        reader.close()
    assert not fixture.source.reads
    assert [record.code for record in launch_audit(fixture, first.launch.launch_id)] == [
        "launch_reserved",
        "launch_acknowledged",
    ]


@pytest.mark.parametrize("field", ["launch_id", "lease_epoch"])
def test_export_stops_at_inconsistent_launch_audit_binding(tmp_path, field):
    fixture = demo_fixture(tmp_path / "db")
    admit(fixture)
    assert fixture.dispatch_one().status == "acknowledged"
    with fixture.store.transaction() as connection:
        row = connection.execute(
            "SELECT e.id,a.audit_json FROM events e JOIN audit_events a ON e.id=a.event_id "
            "WHERE e.code='launch_reserved'"
        ).fetchone()
        audit = json.loads(row[1])
        audit[field] = str(uuid4()) if field == "launch_id" else 0
        connection.execute(
            "UPDATE audit_events SET audit_json=? WHERE event_id=?", (json.dumps(audit), row[0])
        )
    sink = MemorySink()
    result = export_batch(fixture.store, sink)
    assert result.status == "invalid_record" and result.has_more
    assert [event.code for event in sink.events.values()] == ["accepted", "claimed"]


@pytest.mark.parametrize(
    "stage", ["claimed", "launch_reserved", "worker_started", "launch_acknowledged"]
)
def test_committed_transition_with_lost_local_reply_is_never_retried(
    tmp_path, monkeypatch, capsys, caplog, stage
):
    clock = Clock()
    path = tmp_path / "db"
    fixture = demo_fixture(path, clock=clock)
    run_id = admit(fixture)
    original = fixture.store.transaction
    failures = []

    @contextmanager
    def lose_commit_reply():
        statements = []
        with original() as connection:
            connection.set_trace_callback(statements.append)
            yield connection
        if not failures and any(
            statement.startswith("INSERT INTO events(") and f"'{stage}'" in statement
            for statement in statements
        ):
            failures.append(stage)
            raise RuntimeError(CANARY)

    monkeypatch.setattr(fixture.store, "transaction", lose_commit_reply)
    launcher = InProcessLauncher("delayed" if stage == "worker_started" else "success")
    first = fixture.dispatch_one(launcher)
    if stage in {"claimed", "launch_reserved"}:
        assert first.status == "unavailable" and not launcher.requests
        assert fixture.store.count("worker_launches") == int(stage == "launch_reserved")
    elif stage == "worker_started":
        assert first.status == "acknowledged"
        assert launcher.deliver() == "unavailable"
        assert launcher.deliver() == "duplicate"
        assert not fixture.source.reads
    else:
        assert first.status == "outcome_unknown"
        assert launcher.deliver() == "duplicate"
        assert saved_run(fixture, run_id).result.amount == "97.50"
    assert failures == [stage]
    reopened = Fixture(path, clock=clock, source=fixture.source)
    assert reopened.dispatch_one().status == "idle"
    clock.advance(fixture.runtime.profile.lease_seconds + 1)
    second = reopened.dispatch_one()
    assert second.status == ("idle" if stage == "launch_acknowledged" else "acknowledged")
    assert saved_run(reopened, run_id).result.amount == "97.50"
    assert len(fixture.source.reads) == fixture.store.count("results") == 1
    captured = capsys.readouterr()
    assert CANARY not in first.model_dump_json() + captured.out + captured.err + caplog.text


def test_rejection_racing_a_committed_start_does_not_preempt_the_worker(tmp_path, monkeypatch):
    fixture = demo_fixture(tmp_path / "db")
    run_id = admit(fixture)
    runner_entered = Event()
    finish_runner = Event()
    runner = fixture.dispatcher._runner

    def wait_before_work(request):
        runner_entered.set()
        assert finish_runner.wait(5)
        runner(request)

    monkeypatch.setattr(fixture.dispatcher, "_runner", wait_before_work)
    with ThreadPoolExecutor(max_workers=1) as pool:
        deliveries = []

        class ConcurrentLauncher:
            def launch(self, request, start):
                deliveries.append(pool.submit(start, request))
                assert runner_entered.wait(5)
                return LaunchAcknowledgment(launch_id=request.launch_id, status="rejected")

        try:
            first = fixture.dispatch_one(ConcurrentLauncher())
            assert first.status == "outcome_unknown"
            assert saved_run(fixture, run_id).lifecycle == "running"
            assert not fixture.source.reads
            assert fixture.dispatcher.start(first.launch) == "duplicate"
            assert fixture.dispatch_one().status == "idle"
        finally:
            finish_runner.set()
        assert deliveries[0].result(timeout=5) == "executed"
    assert saved_run(fixture, run_id).result.amount == "97.50"
    assert len(fixture.source.reads) == fixture.store.count("results") == 1


def test_recovery_after_retained_receipt_does_not_repeat_source(tmp_path, monkeypatch):
    import eva_force.fixture as composition

    clock = Clock()
    path = tmp_path / "db"
    fixture = demo_fixture(path, clock=clock)
    run_id = admit(fixture)
    execute = composition.execute
    retained = []

    def fail_after_read(_run_id, _workflow, client):
        retained.append(
            client.read(ReadRequest(operation=Operation.DSR_READ, logical_key="bound-read"))
        )
        raise RuntimeError(CANARY)

    monkeypatch.setattr(composition, "execute", fail_after_read)
    launcher = InProcessLauncher()
    first = fixture.dispatch_one(launcher)
    assert first.status == "acknowledged" and launcher.deliver() == "duplicate"
    assert fixture.store.count("receipts") == len(fixture.source.reads) == 1
    assert fixture.store.count("results") == 0

    monkeypatch.setattr(composition, "execute", execute)
    clock.now = first.launch.expires_at
    reopened = Fixture(path, clock=clock, source=fixture.source)
    replacement = reopened.dispatch_one()
    assert replacement.status == "acknowledged" and replacement.launch.epoch > first.launch.epoch
    assert launcher.deliver() == "denied"
    saved = saved_run(reopened, run_id)
    assert saved.result.amount == "97.50" and list(saved.evidence_refs) == retained
    assert len(reopened.source.reads) == reopened.store.count("invocations") == 1
    assert reopened.store.count("results") == 1
