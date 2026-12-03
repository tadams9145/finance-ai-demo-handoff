"""Offline launch handoff: one start per attempt, bounded recovery and no secrets."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import timedelta
from uuid import uuid4

import pytest
from pydantic import TypeAdapter
from support import Clock, acr_body, dsr_body

from eva_force.contracts.auth import InvalidCredential
from eva_force.contracts.launch import LaunchAcknowledgment
from eva_force.contracts.types import Start
from eva_force.fixture import ANALYST, Fixture, demo_fixture, demo_source
from eva_force.trusted.audit import AuditEvent
from eva_force.trusted.diagnostics import MemorySink, export_batch
from eva_force.trusted.dispatch import InProcessLauncher

CANARY = "PRIVATE_LAUNCH_CANARY"


def admit(fixture, workflow="dsr", key="launch-case"):
    with fixture.public_session(ANALYST) as client:
        return client.start(
            TypeAdapter(Start).validate_python(acr_body() if workflow == "acr" else dsr_body()), key
        ).run_id


def status(fixture, run):
    with fixture.public_session(ANALYST) as client:
        return client.status(run)


def fault(fixture, code, ignore=False):
    action = "IGNORE" if ignore else "ABORT,'PRIVATE_LAUNCH_CANARY'"
    with fixture.store.transaction() as c:
        c.execute(
            "CREATE TRIGGER fail_launch_audit BEFORE INSERT ON audit_events "
            f"WHEN (SELECT code FROM events WHERE id=NEW.event_id)='{code}' "
            f"BEGIN SELECT RAISE({action}); END"
        )


def clear(fixture):
    with fixture.store.transaction() as c:
        c.execute("DROP TRIGGER fail_launch_audit")


@pytest.mark.parametrize(
    "workflow,amount,approval", [("dsr", "97.50", "not_required"), ("acr", "12.00", "pending")]
)
def test_launch_completes_both_workflows_with_audit_links(tmp_path, workflow, amount, approval):
    fixture = demo_fixture(tmp_path / "db")
    run = admit(fixture, workflow)
    launcher = InProcessLauncher()
    result = fixture.dispatch_one(launcher)
    assert result.status == "acknowledged" and result.launch.run_id == run
    saved = status(fixture, run)
    assert saved.result.amount == amount and saved.approval_state == approval
    assert launcher.deliver() == "duplicate"
    assert fixture.dispatch_one().status == "idle"
    assert len(fixture.source.reads) == fixture.store.count("results") == 1
    with fixture.store.transaction() as c:
        records = [
            AuditEvent.model_validate_json(r[0])
            for r in c.execute("SELECT audit_json FROM audit_events ORDER BY event_id")
        ]
    linked = [r for r in records if r.launch_id == result.launch.launch_id]
    assert [r.code for r in linked] == ["launch_reserved", "worker_started", "launch_acknowledged"]
    sink = MemorySink()
    assert export_batch(fixture.store, sink).status == "ok"
    assert len(sink.events) == len(records)


@pytest.mark.parametrize("mode", ["reject", "unknown", "delayed"])
def test_no_immediate_relaunch_and_expiry_fences_delayed_delivery(tmp_path, mode):
    clock = Clock()
    path = tmp_path / "db"
    fixture = demo_fixture(path, clock=clock)
    run = admit(fixture)
    launcher = InProcessLauncher(mode)
    first = fixture.dispatch_one(launcher)
    assert fixture.dispatch_one(launcher).status == "idle" and len(launcher.requests) == 1
    assert len(fixture.source.reads) == 0
    if mode == "reject":
        assert fixture.dispatcher.start(first.launch) == "denied"
    clock.advance(fixture.runtime.profile.lease_seconds + 1)
    reopened = Fixture(path, source=fixture.source, clock=clock)
    second = reopened.dispatch_one()
    assert second.status == "acknowledged" and second.launch.epoch > first.launch.epoch
    assert fixture.dispatcher.start(first.launch) == "denied"
    assert status(reopened, run).result.amount == "97.50"
    assert len(fixture.source.reads) == fixture.store.count("results") == 1


def test_lost_launch_ack_preserves_completed_result_and_never_relaunches(tmp_path, caplog, capsys):
    fixture = demo_fixture(tmp_path / "db")
    run = admit(fixture, key=CANARY)
    launcher = InProcessLauncher("lost_ack")
    result = fixture.dispatch_one(launcher)
    assert result.status == "outcome_unknown"
    assert status(fixture, run).result.amount == "97.50"
    assert fixture.dispatch_one().status == "idle" and launcher.deliver() == "duplicate"
    with fixture.store.transaction() as c:
        texts = [r[0] for r in c.execute("SELECT request_json FROM worker_launches")]
    captured = capsys.readouterr()
    observed = "".join(texts) + result.model_dump_json() + caplog.text + captured.out + captured.err
    assert CANARY not in observed and "synthetic_private_launch_error" not in observed
    assert len(fixture.source.reads) == 1


@pytest.mark.parametrize(
    "mutation", ["run", "epoch", "release", "profile", "expiry", "workflow", "id", "extra"]
)
def test_forged_launch_envelopes_do_not_start_worker(tmp_path, mutation):
    fixture = demo_fixture(tmp_path / "db")
    admit(fixture)
    launcher = InProcessLauncher("delayed")
    result = fixture.dispatch_one(launcher)
    updates = {
        "run": {"run_id": str(uuid4())},
        "epoch": {"epoch": result.launch.epoch + 1},
        "release": {"release_id": "unapproved"},
        "profile": {"profile_digest": "0" * 64},
        "expiry": {"expires_at": result.launch.expires_at + timedelta(seconds=1)},
        "workflow": {"workflow": "acr"},
        "id": {"launch_id": uuid4()},
        "extra": {"credential": CANARY},
    }
    if mutation == "extra":
        with pytest.raises(ValueError):
            type(result.launch).model_validate({**result.launch.model_dump(), **updates[mutation]})
    else:
        assert (
            fixture.dispatcher.start(result.launch.model_copy(update=updates[mutation])) == "denied"
        )
    assert not fixture.source.reads
    assert launcher.deliver() == "executed" and len(fixture.source.reads) == 1


@pytest.mark.parametrize("control", ["cancel", "grant", "app", "release"])
def test_control_changes_between_launch_and_start_are_rechecked(tmp_path, control):
    fixture = demo_fixture(tmp_path / "db")
    run = admit(fixture)
    launcher = InProcessLauncher("delayed")
    fixture.dispatch_one(launcher)
    if control == "cancel":
        fixture.runtime.cancel(ANALYST, run)
    elif control == "grant":
        fixture.runtime.revoke(ANALYST, "DEMO-BUSINESS", "DEMO-DSR", "start")
    elif control == "app":
        fixture.runtime.revoke_app(ANALYST.app)
    else:
        fixture.runtime.quarantine_release(fixture.runtime.profile.release_id)
    assert launcher.deliver() == "denied"
    assert fixture.store.count("results") == 0 and not fixture.source.reads


def test_concurrent_dispatchers_and_duplicate_delivery_start_once(tmp_path):
    fixture = demo_fixture(tmp_path / "db")
    run = admit(fixture)
    launcher = InProcessLauncher("delayed")
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: fixture.dispatch_one(launcher), range(2)))
    assert sorted(r.status for r in results) == ["acknowledged", "idle"]
    with ThreadPoolExecutor(max_workers=2) as pool:
        starts = list(pool.map(lambda _: launcher.deliver(), range(2)))
    assert sorted(starts) == ["duplicate", "executed"]
    assert len(fixture.source.reads) == 1 and status(fixture, run).result.amount == "97.50"


@pytest.mark.parametrize("code", ["launch_reserved", "worker_started", "launch_acknowledged"])
@pytest.mark.parametrize("ignore", [False, True])
def test_audit_failure_never_permits_unaudited_launch_or_start(tmp_path, code, ignore):
    fixture = demo_fixture(tmp_path / "db")
    admit(fixture)
    launcher = InProcessLauncher("delayed" if code == "worker_started" else "success")
    fault(fixture, code, ignore)
    result = fixture.dispatch_one(launcher)
    if code == "launch_reserved":
        assert result.status == "unavailable" and not launcher.requests
        assert fixture.store.count("worker_launches") == 0
    elif code == "worker_started":
        assert launcher.deliver() == "unavailable" and not fixture.source.reads
        clear(fixture)
        assert launcher.deliver() == "executed"
    else:
        assert result.status == "outcome_unknown"
        assert fixture.store.count("results") == len(fixture.source.reads) == 1
        assert launcher.deliver() == "duplicate"


@pytest.mark.parametrize("kind", ["wrong_ack", "malformed_ack", "exception", "contradiction"])
def test_untrusted_launcher_responses_are_bounded(tmp_path, kind, caplog, capsys):
    fixture = demo_fixture(tmp_path / "db")
    admit(fixture)

    class Launcher:
        def launch(self, request, start):
            if kind == "exception":
                raise RuntimeError(CANARY)
            if kind == "malformed_ack":
                return {"secret": CANARY}
            if kind == "contradiction":
                assert start(request) == "executed"
            return LaunchAcknowledgment(
                launch_id=uuid4() if kind == "wrong_ack" else request.launch_id, status="rejected"
            )

    result = fixture.dispatch_one(Launcher())
    assert result.status == "outcome_unknown"
    captured = capsys.readouterr()
    assert CANARY not in result.model_dump_json() + caplog.text + captured.out + captured.err
    assert len(fixture.source.reads) == int(kind == "contradiction")


@pytest.mark.parametrize("phase", ["before_launch", "after_start", "after_source"])
def test_crash_recovery_uses_ledger_and_never_repeats_uncertain_source(
    tmp_path, monkeypatch, phase
):
    class Crash(BaseException):
        pass

    clock = Clock()
    path = tmp_path / "db"
    source = demo_source()
    fixture = demo_fixture(path, source=source, clock=clock)
    run = admit(fixture)
    original_read = source.read

    def crash_read(*args):
        original_read(*args)
        raise Crash()

    if phase == "after_source":
        monkeypatch.setattr(source, "read", crash_read)
    elif phase == "after_start":

        def crash_runner(_request):
            raise Crash()

        monkeypatch.setattr(fixture.dispatcher, "_runner", crash_runner)

    class Launcher(InProcessLauncher):
        def launch(self, request, start):
            if phase == "before_launch":
                raise Crash()
            return super().launch(request, start)

    if phase == "after_source":
        # The in-process HTTP transport may bound the interrupted server task. Its
        # response is not proof that the source call completed or can be repeated.
        fixture.dispatch_one(Launcher())
        assert fixture.store.count("receipts") == fixture.store.count("results") == 0
    else:
        with pytest.raises(Crash):
            fixture.dispatch_one(Launcher())
    clock.advance(fixture.runtime.profile.lease_seconds + 1)
    monkeypatch.setattr(source, "read", original_read)
    reopened = Fixture(path, source=source, clock=clock)
    recovered = reopened.dispatch_one()
    saved = status(reopened, run)
    if phase == "after_source":
        assert recovered.status == "idle" and saved.reason_code == "outcome_unknown"
        assert saved.result is None
    else:
        assert recovered.status == "acknowledged" and saved.result.amount == "97.50"
    assert len(source.reads) == 1


def test_attempt_and_deadline_limits_bound_rejected_launches(tmp_path):
    clock = Clock()
    fixture = demo_fixture(tmp_path / "db", clock=clock)
    run = admit(fixture)
    launcher = InProcessLauncher("reject")
    for _ in range(fixture.runtime.profile.max_attempts):
        assert fixture.dispatch_one(launcher).status == "rejected"
        clock.advance(fixture.runtime.profile.lease_seconds + 1)
    assert fixture.dispatch_one(launcher).status == "idle"
    assert status(fixture, run).reason_code == "attempts_exhausted"
    assert len(launcher.requests) == fixture.runtime.profile.max_attempts
    assert not fixture.source.reads


def test_credentials_only_exist_in_private_session_and_are_revoked(
    tmp_path, monkeypatch, caplog, capsys
):
    fixture = demo_fixture(tmp_path / "db")
    admit(fixture)
    issued = []
    original = fixture.worker_credential

    def capture(attempt):
        token = original(attempt)
        issued.append(token)
        return token

    monkeypatch.setattr(fixture, "worker_credential", capture)
    result = fixture.dispatch_one()
    assert len(issued) == 1
    with pytest.raises(InvalidCredential):
        fixture.tokens.verify(issued[0].get_secret_value())
    with fixture.store.transaction() as c:
        stored = str([tuple(r) for r in c.execute("SELECT * FROM worker_launches")])
        stored += str([tuple(r) for r in c.execute("SELECT * FROM audit_events")])
    sink = MemorySink()
    export_batch(fixture.store, sink)
    captured = capsys.readouterr()
    observed = (
        stored + repr(result) + result.model_dump_json() + caplog.text + captured.out + captured.err
    )
    observed += str([e.model_dump_json() for e in sink.events.values()])
    assert issued[0].get_secret_value() not in observed


def test_storage_exit_failure_prevents_launch(tmp_path, monkeypatch):
    fixture = demo_fixture(tmp_path / "db")
    admit(fixture)
    original = fixture.store.transaction
    calls = 0

    @contextmanager
    def fail():
        nonlocal calls
        calls += 1
        with original() as c:
            yield c
            if calls == 3:  # recover, claim, then reserve
                raise RuntimeError(CANARY)

    monkeypatch.setattr(fixture.store, "transaction", fail)
    launcher = InProcessLauncher()
    assert fixture.dispatch_one(launcher).status == "unavailable"
    assert not launcher.requests and not fixture.source.reads


@pytest.mark.parametrize("expiry", ["lease", "deadline"])
def test_expired_start_denied_without_recovery_or_credential_issuance(
    tmp_path, monkeypatch, expiry
):
    clock = Clock()
    fixture = demo_fixture(tmp_path / "db", clock=clock)
    admit(fixture)
    launcher = InProcessLauncher("delayed")
    fixture.dispatch_one(launcher)
    issued = []
    monkeypatch.setattr(fixture, "worker_credential", lambda attempt: issued.append(attempt))
    clock.advance(
        getattr(fixture.runtime.profile, "lease_seconds" if expiry == "lease" else "run_seconds")
        + 1
    )
    assert launcher.deliver() == "denied" and not issued and not fixture.source.reads


def test_revocation_after_worker_start_still_fences_source_api(tmp_path, monkeypatch):
    fixture = demo_fixture(tmp_path / "db")
    run = admit(fixture)
    runner = fixture.dispatcher._runner

    def revoke_then_run(request):
        fixture.runtime.revoke(ANALYST, "DEMO-BUSINESS", "DEMO-DSR", "start")
        runner(request)

    monkeypatch.setattr(fixture.dispatcher, "_runner", revoke_then_run)
    result = fixture.dispatch_one()
    assert result.status == "acknowledged"
    saved = status(fixture, run)
    assert saved.lifecycle == "blocked" and saved.reason_code == "access_revoked"
    assert not fixture.source.reads


def test_runner_error_revokes_session_credential_and_recovery_uses_fresh_one(
    tmp_path, monkeypatch, caplog, capsys
):
    import eva_force.fixture as composition

    clock = Clock()
    fixture = demo_fixture(tmp_path / "db", clock=clock)
    run = admit(fixture)
    issued = []
    original = fixture.worker_credential

    def capture(attempt):
        token = original(attempt)
        issued.append(token)
        return token

    def broken(*_args):
        raise RuntimeError(CANARY)

    monkeypatch.setattr(fixture, "worker_credential", capture)
    execute = composition.execute
    monkeypatch.setattr(composition, "execute", broken)
    result = fixture.dispatch_one()
    assert result.status == "acknowledged" and status(fixture, run).result is None
    with pytest.raises(InvalidCredential):
        fixture.tokens.verify(issued[0].get_secret_value())
    monkeypatch.setattr(composition, "execute", execute)
    clock.advance(fixture.runtime.profile.lease_seconds + 1)
    fixture.dispatch_one()
    assert len(issued) == 2 and issued[0] != issued[1]
    assert status(fixture, run).result.amount == "97.50" and len(fixture.source.reads) == 1
    captured = capsys.readouterr()
    assert CANARY not in caplog.text + captured.out + captured.err + result.model_dump_json()


def test_launch_is_not_an_http_capability(tmp_path):
    from fastapi.testclient import TestClient

    fixture = demo_fixture(tmp_path / "db")
    run = admit(fixture)
    for app in (fixture.app, fixture.worker_app):
        with TestClient(app) as client:
            for route in ("/v1/launches", f"/private/v1/runs/{run}/launch"):
                assert client.post(route, json={}).status_code == 404
    assert fixture.store.count("worker_launches") == 0 and not fixture.source.reads


def test_schema_six_migration_preserves_original_run_and_can_launch_new_run(tmp_path):
    path = tmp_path / "db"
    fixture = demo_fixture(path)
    prior = admit(fixture)
    fixture.run_one_pending()
    with fixture.store.transaction() as c:
        old = [tuple(r) for r in c.execute("SELECT * FROM audit_events ORDER BY event_id")]
        c.execute("DROP TABLE worker_launches")
        c.execute("DELETE FROM schema_version WHERE version=7")
    reopened = Fixture(path)
    with reopened.store.transaction() as c:
        assert [tuple(r) for r in c.execute("SELECT * FROM audit_events ORDER BY event_id")] == old
    current = admit(reopened, key="new")
    assert reopened.dispatch_one().status == "acknowledged"
    assert (
        status(reopened, prior).result.amount == status(reopened, current).result.amount == "97.50"
    )
    assert len(reopened.source.reads) == 1
