"""Independent offline probes of audit faults, record bindings, and export retry."""

import json
import sqlite3
from contextlib import closing, contextmanager

import pytest
from fastapi.testclient import TestClient
from pydantic import TypeAdapter
from support import Clock, acr_body, dsr_body, read_request

from eva_force.contracts.operations import CapabilityDenied, EvidenceInvalid
from eva_force.contracts.types import Start
from eva_force.fixture import ANALYST, Fixture, demo_fixture
from eva_force.trusted.diagnostics import MemorySink, export_batch

CANARY = "INDEPENDENT_AUDIT_CANARY"
PRIVATE_HEX = "e3" * 32


def admit(fixture, body=None, *, key="independent"):
    with fixture.public_session(ANALYST) as client:
        return client.start(TypeAdapter(Start).validate_python(body or dsr_body()), key).run_id


def claim(fixture, run_id):
    attempt = fixture.runtime.claim_attempt()
    assert attempt is not None and attempt.run_id == run_id
    return attempt


def saved(fixture, run_id):
    with fixture.public_session(ANALYST) as client:
        return client.status(run_id)


def audit_fault(fixture, code, *, ignore=False):
    assert code in {
        "accepted",
        "claimed",
        "evidence_retained",
        "review_pending",
        "cancelled",
        "insufficient_evidence",
    }
    action = "IGNORE" if ignore else "ABORT,'INDEPENDENT_AUDIT_CANARY'"
    with fixture.store.transaction() as connection:
        connection.execute(
            "CREATE TRIGGER fail_audit BEFORE INSERT ON audit_events "
            f"WHEN (SELECT code FROM events WHERE id=NEW.event_id)='{code}' "
            f"BEGIN SELECT RAISE({action}); END"
        )


def clear_fault(fixture):
    with fixture.store.transaction() as connection:
        connection.execute("DROP TRIGGER fail_audit")


def test_ignored_audit_insert_rolls_back_authenticated_admission(tmp_path):
    fixture = demo_fixture(tmp_path / "fixture.sqlite")
    audit_fault(fixture, "accepted", ignore=True)
    headers = {**fixture.public_headers(ANALYST), "Idempotency-Key": CANARY}
    with TestClient(fixture.app) as client:
        reply = client.post("/v1/runs", headers=headers, json=dsr_body())
    assert (reply.status_code, reply.json()) == (503, {"detail": "store_unavailable"})
    assert all(
        fixture.store.count(table) == 0
        for table in ("runs", "dispatch_intents", "events", "audit_events")
    )
    assert not fixture.source.reads
    clear_fault(fixture)
    admit(fixture, key=CANARY)
    assert fixture.store.count("runs") == fixture.store.count("audit_events") == 1


def test_claim_audit_failure_restores_dispatch_and_attempt_budget(tmp_path):
    fixture = demo_fixture(tmp_path / "fixture.sqlite")
    run_id = admit(fixture)
    audit_fault(fixture, "claimed")
    with pytest.raises(sqlite3.Error, match="audit_unavailable") as error:
        fixture.runtime.claim_attempt()
    assert error.value.__cause__ is None and error.value.__context__ is None
    assert saved(fixture, run_id).lifecycle == "accepted"
    assert fixture.store.count("app_claims") == 0
    assert fixture.store.count("audit_events") == fixture.store.count("events") == 1
    assert not fixture.source.reads
    clear_fault(fixture)
    assert claim(fixture, run_id).epoch == 1


def test_receipt_audit_failure_retains_only_dispatch_and_reopens_with_hold(tmp_path, caplog):
    clock = Clock()
    path = tmp_path / "fixture.sqlite"
    fixture = demo_fixture(path, clock=clock)
    run_id = admit(fixture)
    attempt = claim(fixture, run_id)
    audit_fault(fixture, "evidence_retained")
    with fixture.worker_session(attempt) as worker:
        with pytest.raises(CapabilityDenied) as error:
            worker.read(read_request())
    assert CANARY not in str(error.value) + caplog.text
    assert error.value.__context__ is None
    assert len(fixture.source.reads) == 1
    assert fixture.store.count("receipts") == fixture.store.count("results") == 0
    assert fixture.store.count("audit_events") == fixture.store.count("events") == 3
    clear_fault(fixture)
    clock.now = attempt.expires_at
    reopened = Fixture(path, clock=clock, source=fixture.source)
    assert not reopened.run_one_pending()
    view = saved(reopened, run_id)
    assert view.lifecycle == "blocked" and view.reason_code == "outcome_unknown"
    assert view.result is None and not view.evidence_refs
    assert len(reopened.source.reads) == 1


def test_second_acr_publish_audit_failure_rolls_back_both_events(tmp_path):
    fixture = demo_fixture(tmp_path / "fixture.sqlite")
    run_id = admit(fixture, acr_body())
    attempt = claim(fixture, run_id)
    read = read_request().model_copy(update={"operation": "acr.read.v1"})
    with fixture.worker_session(attempt) as worker:
        worker.calculate(worker.read(read))
        audit_fault(fixture, "review_pending")
        with pytest.raises(CapabilityDenied):
            worker.publish()
        assert fixture.store.count("results") == fixture.store.count("review_packets") == 0
        assert fixture.store.count("audit_events") == fixture.store.count("events") == 5
        assert saved(fixture, run_id).lifecycle == "running"
        clear_fault(fixture)
        worker.publish()
    assert saved(fixture, run_id).approval_state == "pending"
    assert fixture.store.count("audit_events") == fixture.store.count("events") == 7
    assert len(fixture.source.reads) == fixture.store.count("review_packets") == 1


def test_cancel_audit_failure_does_not_close_pending_run(tmp_path):
    fixture = demo_fixture(tmp_path / "fixture.sqlite")
    run_id = admit(fixture)
    audit_fault(fixture, "cancelled")
    headers = fixture.public_headers(ANALYST)
    with TestClient(fixture.app) as client:
        url = f"/v1/runs/{run_id}/cancel"
        failed = client.post(url, headers=headers)
        assert (failed.status_code, failed.json()) == (503, {"detail": "store_unavailable"})
        assert saved(fixture, run_id).lifecycle == "accepted"
        clear_fault(fixture)
        assert client.post(url, headers=headers).json()["lifecycle"] == "cancelled"
    assert not fixture.run_one_pending() and not fixture.source.reads
    assert fixture.store.count("audit_events") == fixture.store.count("events") == 2


def test_failed_source_cannot_commit_terminal_invocation_without_block_audit(tmp_path, monkeypatch):
    fixture = demo_fixture(tmp_path / "fixture.sqlite")
    run_id = admit(fixture)
    attempt = claim(fixture, run_id)

    def unavailable(*_args):
        raise EvidenceInvalid(CANARY)

    monkeypatch.setattr(fixture.source, "read", unavailable)
    audit_fault(fixture, "insufficient_evidence")
    with fixture.worker_session(attempt) as worker:
        with pytest.raises(CapabilityDenied) as error:
            worker.read(read_request())
    assert CANARY not in str(error.value) and error.value.__context__ is None
    with fixture.store.transaction() as connection:
        states = connection.execute("SELECT state FROM invocations").fetchall()
    assert [row[0] for row in states] == ["dispatched"]
    assert saved(fixture, run_id).lifecycle == "running"
    assert fixture.store.count("audit_events") == fixture.store.count("events") == 3


@pytest.mark.parametrize(
    "failure,reason,state",
    [
        (EvidenceInvalid, "insufficient_evidence", "definitively_failed"),
        (RuntimeError, "outcome_unknown", "outcome_unknown"),
    ],
)
def test_source_failure_audit_and_projection_do_not_retain_private_error(
    tmp_path, monkeypatch, caplog, capsys, failure, reason, state
):
    fixture = demo_fixture(tmp_path / "fixture.sqlite")
    run_id = admit(fixture, key=PRIVATE_HEX)
    attempt = claim(fixture, run_id)
    calls = []

    def unavailable(*args):
        calls.append(args)
        raise failure(CANARY)

    monkeypatch.setattr(fixture.source, "read", unavailable)
    with fixture.worker_session(attempt) as worker:
        with pytest.raises(CapabilityDenied) as error:
            worker.read(read_request())
    with fixture.store.transaction() as connection:
        audit_rows = [row[0] for row in connection.execute("SELECT audit_json FROM audit_events")]
        invocation = connection.execute("SELECT id,state,receipt_id FROM invocations").fetchone()
    assert invocation["state"] == state and invocation["receipt_id"] is None
    terminal = json.loads(audit_rows[-1])
    assert terminal["code"] == reason and terminal["outcome"] == "withheld"
    assert terminal["invocation_id"] == invocation["id"] and terminal["receipt_ref"] is None
    assert len(audit_rows) == 4 and len(calls) == 1
    view = saved(fixture, run_id)
    assert view.lifecycle == "blocked" and view.reason_code == reason and view.result is None
    assert not fixture.run_one_pending() and len(calls) == 1
    sink = MemorySink()
    report = export_batch(fixture.store, sink)
    assert report.status == "ok" and report.delivered == 4
    captured = capsys.readouterr()
    observed = "".join(
        audit_rows
        + [event.model_dump_json() for event in sink.events.values()]
        + [str(error.value), caplog.text, captured.out, captured.err]
    )
    assert CANARY not in observed and PRIVATE_HEX not in observed


@pytest.mark.parametrize(
    "corruption",
    [
        "duplicate_key",
        "profile",
        "workflow",
        "release",
        "actor",
        "outcome",
        "missing_version",
        "duplicate_id",
        "noncanonical_id",
    ],
)
def test_corruption_stops_at_unacknowledged_record(tmp_path, caplog, capsys, corruption):
    fixture = demo_fixture(tmp_path / "fixture.sqlite")
    admit(fixture, key=PRIVATE_HEX)
    assert fixture.run_one_pending()
    sink = MemorySink()
    acknowledged = export_batch(fixture.store, sink, limit=1)
    assert acknowledged.status == "ok" and acknowledged.after == acknowledged.delivered == 1
    with fixture.store.transaction() as connection:
        original, second = [
            json.loads(row[0])
            for row in connection.execute(
                "SELECT audit_json FROM audit_events ORDER BY event_id LIMIT 2"
            )
        ]
        if corruption == "profile":
            second["profile_digest"] = PRIVATE_HEX
        if corruption == "workflow":
            second["workflow"] = "acr"
        if corruption == "release":
            second["release_id"] = CANARY
        if corruption == "actor":
            second["actor_category"] = "reviewer"
        if corruption == "outcome":
            second["outcome"] = "review_decision"
        if corruption == "missing_version":
            del second["schema_version"]
        if corruption == "duplicate_id":
            second["audit_id"] = original["audit_id"]
        if corruption == "noncanonical_id":
            second["audit_id"] = original["audit_id"].replace("-", "")
        corrupted_json = json.dumps(second)
        if corruption == "duplicate_key":
            corrupted_json = f'{{"release_id":"{CANARY}",{corrupted_json[1:]}'
        connection.execute(
            "UPDATE audit_events SET audit_json=? WHERE event_id=2", (corrupted_json,)
        )
    rejected = export_batch(fixture.store, sink, after=acknowledged.after, limit=1)
    captured = capsys.readouterr()
    rendered = rejected.model_dump_json() + "".join(
        event.model_dump_json() for event in sink.events.values()
    )
    observed = rendered + caplog.text + captured.out + captured.err
    assert PRIVATE_HEX not in observed and CANARY not in observed
    assert rejected.status == "invalid_record"
    assert rejected.after == acknowledged.after and rejected.delivered == 0 and rejected.has_more
    assert len(sink.events) == 1


def test_corrupt_legacy_boundary_returns_fixed_status(tmp_path, caplog, capsys):
    fixture = demo_fixture(tmp_path / "fixture.sqlite")
    admit(fixture)
    with fixture.store.transaction() as connection:
        connection.execute("UPDATE audit_migration SET legacy_event_id=?", (CANARY,))
        connection.execute("DELETE FROM audit_events WHERE event_id=1")
    sink = MemorySink()
    failed = export_batch(fixture.store, sink)
    captured = capsys.readouterr()
    assert failed.status in {"source_unavailable", "invalid_record"}
    assert failed.after == failed.delivered == failed.legacy_skipped == 0 and not sink.events
    assert CANARY not in failed.model_dump_json() + caplog.text + captured.out + captured.err


def test_v4_legacy_prefix_partial_lost_ack_and_retry_after_reopen(tmp_path):
    path = tmp_path / "fixture.sqlite"
    fixture = demo_fixture(path)
    prior = admit(fixture, key="legacy")
    assert fixture.run_one_pending()
    with fixture.store.transaction() as connection:
        connection.execute("DROP TABLE audit_events")
        connection.execute("DROP TABLE audit_migration")
        connection.execute("DROP TABLE worker_launches")
        connection.execute("DELETE FROM schema_version WHERE version>=5")
    fixture = Fixture(path)
    current = admit(fixture, key="structured")
    assert fixture.run_one_pending()

    class LostAckSink(MemorySink):
        def write(self, event):
            super().write(event)
            if event.code == "claimed":
                raise RuntimeError(CANARY)

    sink = LostAckSink()
    legacy = export_batch(fixture.store, sink, limit=5)
    assert (legacy.status, legacy.after, legacy.delivered, legacy.legacy_skipped) == ("ok", 5, 0, 5)
    assert legacy.has_more and not sink.events
    partial = export_batch(fixture.store, sink, after=legacy.after, limit=3)
    assert (partial.status, partial.after, partial.delivered, partial.legacy_skipped) == (
        "sink_unavailable",
        7,
        1,
        1,
    )
    assert partial.has_more and len(sink.events) == 2
    retry = MemorySink()
    for event in sink.events.values():
        retry.write(event)
    reopened = Fixture(path)
    done = export_batch(reopened.store, retry, after=partial.after)
    assert (done.status, done.after, done.delivered, done.legacy_skipped) == ("ok", 12, 5, 0)
    assert not done.has_more and len(retry.events) == 6
    assert {str(event.run_id) for event in retry.events.values()} == {current}
    assert saved(reopened, prior).result.amount == saved(reopened, current).result.amount == "97.50"
    assert not reopened.source.reads


def test_v5_migration_keeps_existing_audit_ids_and_export_uses_index(tmp_path, monkeypatch):
    path = tmp_path / "fixture.sqlite"
    fixture = demo_fixture(path)
    run_id = admit(fixture)
    assert fixture.run_one_pending()
    with fixture.store.transaction() as connection:
        connection.execute("DROP INDEX audit_identity")
        connection.execute("DROP TABLE worker_launches")
        connection.execute("DELETE FROM schema_version WHERE version>=6")
        old_ids = [
            json.loads(row[0])["audit_id"]
            for row in connection.execute("SELECT audit_json FROM audit_events ORDER BY event_id")
        ]

    migrated = Fixture(path)
    statements = []
    original = migrated.store.transaction

    @contextmanager
    def instrument():
        with original() as connection:
            connection.set_trace_callback(statements.append)
            yield connection

    monkeypatch.setattr(migrated.store, "transaction", instrument)
    sink = MemorySink()
    first = export_batch(migrated.store, sink, limit=1)
    assert first.status == "ok" and first.after == 1 and first.has_more
    lookups = [
        sql
        for sql in statements
        if sql.startswith("SELECT event_id FROM audit_events") and sql.endswith("LIMIT 2")
    ]
    assert len(lookups) == 1
    with original() as connection:
        version = connection.execute("SELECT MAX(version) FROM schema_version").fetchone()[0]
        plan = connection.execute(f"EXPLAIN QUERY PLAN {lookups[0]}").fetchall()
    assert version >= 6 and any("SEARCH" in row[3] and "audit_identity" in row[3] for row in plan)
    done = export_batch(migrated.store, sink, after=first.after)
    assert done.status == "ok" and done.delivered == 5 and not done.has_more
    assert [str(audit_id) for audit_id in sink.events] == old_ids
    assert saved(migrated, run_id).result.amount == "97.50" and not migrated.source.reads


def test_sink_runs_after_source_transaction_and_conflicting_identity_is_rejected(tmp_path):
    path = tmp_path / "fixture.sqlite"
    fixture = demo_fixture(path)
    admit(fixture)
    assert fixture.run_one_pending()

    class StoreCheckingSink(MemorySink):
        def write(self, event):
            with closing(sqlite3.connect(path, timeout=0)) as connection:
                connection.execute("BEGIN IMMEDIATE")
                assert connection.execute("SELECT COUNT(*) FROM results").fetchone()[0] == 1
                connection.rollback()
            super().write(event)

    sink = StoreCheckingSink()
    assert export_batch(fixture.store, sink).delivered == 6
    event = next(iter(sink.events.values()))
    sink.write(event)
    with pytest.raises(ValueError, match="audit_identity_conflict"):
        sink.write(event.model_copy(update={"code": "claimed"}))
    assert len(sink.events) == 6 and sink.events[event.audit_id] == event
