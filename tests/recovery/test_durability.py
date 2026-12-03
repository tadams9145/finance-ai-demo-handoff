"""F08/F11/F13/F17/F18: durable intent, uncertain dispatch and atomic audit."""

import sqlite3

import pytest
from support import Clock, api, assert_withheld, claimed, dsr_body, read_request, submit, view

from eva_force.contracts.operations import CapabilityDenied, OutcomeUnknown
from eva_force.fixture import ANALYST, Fixture, demo_fixture, demo_source


class DispatchFault:
    def __init__(self, error):
        self.inner = demo_source()
        self.reads = self.inner.reads
        self.error = error

    def read(self, start, op, profile):
        self.inner.read(start, op, profile)
        raise self.error


class Crash(BaseException):
    pass


def trigger(fixture, table, when=""):
    with fixture.store.transaction() as connection:
        connection.execute(
            f"CREATE TRIGGER fixture_fault BEFORE INSERT ON {table} {when} "
            "BEGIN SELECT RAISE(ABORT,'synthetic_storage_fault'); END"
        )


def drop_trigger(fixture):
    with fixture.store.transaction() as connection:
        connection.execute("DROP TRIGGER fixture_fault")


def test_lost_ack_retry_returns_durable_original_run(tmp_path, monkeypatch):
    fixture = demo_fixture(tmp_path / "db")
    admit = fixture.runtime.admit

    def lose_ack(*args, **kwargs):
        admit(*args, **kwargs)
        raise sqlite3.OperationalError("synthetic_lost_ack")

    monkeypatch.setattr(fixture.runtime, "admit", lose_ack)
    with api(fixture) as client:
        response = client.post("/v1/runs", json=dsr_body(), headers={"Idempotency-Key": "lost-ack"})
        assert response.status_code == 503
    reopened = Fixture(tmp_path / "db")
    run_id = submit(reopened, key="lost-ack")
    assert reopened.store.count("runs") == 1
    assert reopened.run_one_pending()
    assert view(reopened, run_id)["result"]["amount"] == "97.50"
    assert len(reopened.source.reads) == 1


def test_audit_failure_rolls_back_admission_before_ack(tmp_path):
    fixture = demo_fixture(tmp_path / "db")
    trigger(fixture, "events")
    with api(fixture) as client:
        response = client.post(
            "/v1/runs", json=dsr_body(), headers={"Idempotency-Key": "audit-fault"}
        )
        assert response.status_code == 503
    assert fixture.store.count("runs") == 0
    assert fixture.store.count("dispatch_intents") == 0
    assert fixture.source.reads == []
    drop_trigger(fixture)
    submit(fixture, key="audit-fault")
    assert fixture.run_one_pending()


@pytest.mark.parametrize(
    "table,when",
    [
        ("results", ""),
        ("events", "WHEN NEW.code='published'"),
    ],
)
def test_publish_storage_or_audit_failure_never_exposes_partial_result(tmp_path, table, when):
    fixture = demo_fixture(tmp_path / "db")
    run_id, capability = claimed(fixture)
    capability.calculate(capability.read(read_request()))
    trigger(fixture, table, when)
    with pytest.raises(CapabilityDenied) as withheld:
        capability.publish()
    assert withheld.value.code == "store_unavailable"
    assert withheld.value.__context__ is None and withheld.value.__cause__ is None
    report = assert_withheld(fixture, run_id)
    assert "published" not in report["events"]
    drop_trigger(fixture)
    capability.publish()
    assert view(fixture, run_id)["result"]["amount"] == "97.50"
    assert fixture.store.count("results") == 1
    assert len(fixture.source.reads) == 1


@pytest.mark.parametrize("fault", ["unknown", "crash", "receipt_storage"])
def test_dispatched_without_retained_receipt_never_redispatches(tmp_path, fault):
    clock = Clock()
    source = (
        DispatchFault(OutcomeUnknown())
        if fault == "unknown"
        else (DispatchFault(Crash()) if fault == "crash" else demo_source())
    )
    fixture = demo_fixture(tmp_path / "db", source=source, clock=clock)
    run_id, capability = claimed(fixture)
    if fault == "receipt_storage":
        trigger(fixture, "receipts")
    with pytest.raises((CapabilityDenied, Crash)):
        capability.read(read_request())
    assert len(source.reads) == 1
    if fault == "receipt_storage":
        drop_trigger(fixture)
    clock.advance(fixture.runtime.profile.lease_seconds + 1)
    reopened = Fixture(tmp_path / "db", source=source, clock=clock)
    reopened.runtime.recover()
    reopened.run_one_pending()
    assert_withheld(reopened, run_id)
    assert len(source.reads) == 1
    assert reopened.store.count("receipts") == 0
    with reopened.store.transaction() as connection:
        state = connection.execute(
            "SELECT state FROM invocations WHERE run_id=?", (run_id,)
        ).fetchone()[0]
    assert state == "outcome_unknown"


def test_cancel_and_revocation_after_read_prevent_financial_commit(tmp_path):
    fixture = demo_fixture(tmp_path / "db")
    run_id, capability = claimed(fixture)
    reference = capability.read(read_request())
    fixture.runtime.cancel(ANALYST, run_id)
    with pytest.raises(CapabilityDenied):
        capability.calculate(reference)
    assert_withheld(fixture, run_id)
    assert view(fixture, run_id)["lifecycle"] == "cancelled"
    assert len(fixture.source.reads) == 1


def test_revocation_between_calculation_and_publication_denies_commit(tmp_path):
    fixture = demo_fixture(tmp_path / "db")
    run_id, capability = claimed(fixture)
    capability.calculate(capability.read(read_request()))
    fixture.runtime.revoke(ANALYST, "DEMO-BUSINESS", "DEMO-DSR", "start")
    with pytest.raises(CapabilityDenied):
        capability.publish()
    assert_withheld(fixture, run_id)
    assert len(fixture.source.reads) == 1


def test_recovered_lease_fences_old_worker_and_bounds_attempts(tmp_path):
    clock = Clock()
    fixture = demo_fixture(tmp_path / "db", clock=clock)
    run_id, old = claimed(fixture)
    clock.advance(fixture.runtime.profile.lease_seconds + 1)
    recovered = fixture.runtime.claim()
    assert recovered and recovered[0] == run_id
    with pytest.raises(CapabilityDenied):
        old.read(read_request())
    assert fixture.source.reads == []
    clock.advance(fixture.runtime.profile.lease_seconds + 1)
    assert fixture.runtime.claim() is None
    report = assert_withheld(fixture, run_id)
    assert report["lifecycle"] == "blocked"
    with fixture.store.transaction() as connection:
        attempts = connection.execute("SELECT attempts FROM runs WHERE id=?", (run_id,)).fetchone()[
            0
        ]
    assert attempts == fixture.runtime.profile.max_attempts


def test_run_deadline_prevents_first_source_dispatch(tmp_path):
    clock = Clock()
    fixture = demo_fixture(tmp_path / "db", clock=clock)
    run_id = submit(fixture)
    clock.advance(fixture.runtime.profile.run_seconds + 1)
    assert fixture.run_one_pending() is False
    assert_withheld(fixture, run_id)
    assert fixture.source.reads == []


def test_unclassified_source_timeout_is_safe_unknown_not_empty_success(tmp_path, caplog):
    source = DispatchFault(TimeoutError("B-SECRET 984.25 synthetic"))
    fixture = demo_fixture(tmp_path / "db", source=source)
    run_id = submit(fixture)
    fixture.run_one_pending()
    report = assert_withheld(fixture, run_id)
    assert report["reasonCode"] == "outcome_unknown"
    assert "B-SECRET" not in str(report) + caplog.text
    assert "984.25" not in str(report) + caplog.text
    assert len(source.reads) == 1
