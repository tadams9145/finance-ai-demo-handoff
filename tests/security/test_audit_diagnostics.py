"""Mandatory audit atomicity and local, allowlisted diagnostics under failures."""

import json
from contextlib import contextmanager

import pytest
from support import acr_body, api, claimed, dsr_body, read_request, submit, view

from eva_force.contracts.operations import CapabilityDenied
from eva_force.fixture import demo_fixture, demo_source
from eva_force.trusted.audit import AuditEvent
from eva_force.trusted.diagnostics import MemorySink, export_batch
from eva_force.trusted.store import Store
from qualification.diagnostics import demonstrate

CANARY = "PRIVATE_AUDIT_SECRET_CANARY"


@pytest.mark.parametrize("workflow,amount,count", [("dsr", "97.50", 6), ("acr", "12.00", 7)])
def test_structured_events_link_run_release_and_receipt(tmp_path, workflow, amount, count):
    fixture = demo_fixture(tmp_path / "db")
    run = submit(fixture, acr_body() if workflow == "acr" else dsr_body())
    fixture.run_one_pending()
    with fixture.store.transaction() as connection:
        records = [
            AuditEvent.model_validate_json(row[0])
            for row in connection.execute("SELECT audit_json FROM audit_events ORDER BY event_id")
        ]
    assert len(records) == fixture.store.count("events") == count
    assert all(
        str(event.run_id) == run and event.profile_digest == fixture.runtime.profile.digest()
        for event in records
    )
    published = next(event for event in records if event.code == "published")
    assert published.receipt_ref and published.invocation_id and published.lease_epoch == 1
    assert view(fixture, run)["result"]["amount"] == amount
    sink = MemorySink()
    first = export_batch(fixture.store, sink, limit=2)
    while first.has_more:
        first = export_batch(fixture.store, sink, after=first.after, limit=2)
    assert first.status == "ok" and len(sink.events) == count
    assert export_batch(fixture.store, sink).status == "ok"
    assert len(sink.events) == count and len(fixture.source.reads) == 1


@pytest.mark.parametrize("stage", ["admission", "dispatch", "publication"])
def test_mandatory_structured_audit_failure_rolls_back_effect(tmp_path, stage):
    fixture = demo_fixture(tmp_path / "db")
    if stage != "admission":
        run, capability = claimed(fixture)
        if stage == "publication":
            capability.calculate(capability.read(read_request()))
    with fixture.store.transaction() as connection:
        connection.execute(
            "CREATE TRIGGER fail_audit BEFORE INSERT ON audit_events BEGIN SELECT RAISE(ABORT,'PRIVATE_AUDIT_SECRET_CANARY'); END"
        )
    if stage == "admission":
        with api(fixture) as client:
            response = client.post(
                "/v1/runs", json=dsr_body(), headers={"Idempotency-Key": "fault"}
            )
        assert response.status_code == 503 and CANARY not in response.text
        assert fixture.store.count("runs") == fixture.store.count("events") == 0
    else:
        with pytest.raises(CapabilityDenied) as error:
            capability.read(read_request()) if stage == "dispatch" else capability.publish()
        assert CANARY not in str(error.value) and error.value.__context__ is None
        assert fixture.store.count("results") == 0
    assert len(fixture.source.reads) == int(stage == "publication")
    with fixture.store.transaction() as connection:
        connection.execute("DROP TRIGGER fail_audit")
    if stage == "admission":
        run = submit(fixture)
        fixture.run_one_pending()
    elif stage == "dispatch":
        capability.calculate(capability.read(read_request()))
        capability.publish()
    else:
        capability.publish()
    assert view(fixture, run)["result"]["amount"] == "97.50"


@pytest.mark.parametrize("lost_ack", [False, True])
def test_sink_failure_and_explicit_retry_preserve_business_and_deduplicate(
    tmp_path, lost_ack, caplog, capsys
):
    fixture = demo_fixture(tmp_path / "db")
    run = submit(fixture)
    fixture.run_one_pending()

    class Sink(MemorySink):
        fail = True

        def write(self, event):
            if self.fail:
                if lost_ack:
                    super().write(event)
                raise RuntimeError(CANARY)
            super().write(event)

    sink = Sink()
    failed = export_batch(fixture.store, sink)
    assert failed.status == "sink_unavailable" and failed.after == failed.delivered == 0
    assert view(fixture, run)["result"]["amount"] == "97.50"
    sink.fail = False
    done = export_batch(fixture.store, sink, after=failed.after)
    assert done.status == "ok" and len(sink.events) == 6
    assert len(fixture.source.reads) == fixture.store.count("results") == 1
    captured = capsys.readouterr()
    assert CANARY not in failed.model_dump_json() + caplog.text + captured.out + captured.err


def test_projection_excludes_sensitive_values_and_corrupt_records_stop_export(tmp_path, caplog):
    source = demo_source()
    key = next(key for key in source.records if key[1] == "DEMO-DSR")
    source.records[key] = source.records[key].model_copy(
        update={"locator": CANARY, "loader_id": CANARY}
    )
    fixture = demo_fixture(tmp_path / "db", source=source)
    body = dsr_body()
    body["adjustment"]["revision"] = CANARY
    submit(fixture, body, key=CANARY)
    fixture.run_one_pending()
    sink = MemorySink()
    assert export_batch(fixture.store, sink).status == "ok"
    output = "".join(event.model_dump_json() for event in sink.events.values())
    assert CANARY not in output + caplog.text
    for excluded in (
        "97.50",
        "100.00",
        "fixture-reader",
        "analyst-1",
        "DEMO-DSR",
        "release_id",
        "receipt_ref",
        "invocation_id",
    ):
        assert excluded not in output
    with fixture.store.transaction() as connection:
        connection.execute(
            "UPDATE audit_events SET audit_json=? WHERE event_id=1",
            (json.dumps({"private": CANARY}),),
        )
    denied = export_batch(fixture.store, MemorySink())
    assert denied.status == "invalid_record" and denied.after == 0
    assert CANARY not in denied.model_dump_json() + caplog.text


def test_missing_new_audit_is_not_mislabeled_legacy(tmp_path):
    fixture = demo_fixture(tmp_path / "db")
    submit(fixture)
    with fixture.store.transaction() as connection:
        connection.execute("DELETE FROM audit_events")
    result = export_batch(fixture.store, MemorySink())
    assert result.status == "invalid_record" and result.legacy_skipped == 0


def test_v4_migration_keeps_old_events_and_marks_legacy_gaps(tmp_path):
    path = tmp_path / "old.sqlite"
    fixture = demo_fixture(path)
    run = submit(fixture)
    fixture.run_one_pending()
    # Reproduce the v4 schema with a real retained run and its original event rows.
    with fixture.store.transaction() as connection:
        connection.execute("DROP TABLE audit_events")
        connection.execute("DROP TABLE audit_migration")
        connection.execute("DROP TABLE worker_launches")
        connection.execute("DELETE FROM schema_version WHERE version>=5")
    store = Store(path)
    result = export_batch(store, MemorySink())
    assert result.status == "ok" and result.legacy_skipped == 6 and result.delivered == 0
    assert Store(path).count("events") == 6
    assert view(fixture, run)["result"]["amount"] == "97.50"


def test_source_transaction_exit_failure_prevents_sink_call(tmp_path, monkeypatch):
    fixture = demo_fixture(tmp_path / "db")
    submit(fixture)
    transaction = fixture.store.transaction

    @contextmanager
    def fail_on_exit():
        with transaction() as connection:
            yield connection
            raise RuntimeError(CANARY)

    monkeypatch.setattr(fixture.store, "transaction", fail_on_exit)
    sink = MemorySink()
    result = export_batch(fixture.store, sink)
    assert result.status == "source_unavailable" and not sink.events
    assert CANARY not in result.model_dump_json()


def test_partial_export_retries_only_unacknowledged_rows(tmp_path):
    fixture = demo_fixture(tmp_path / "db")
    submit(fixture)
    fixture.run_one_pending()

    class Sink(MemorySink):
        fail = True

        def write(self, event):
            if self.fail and len(self.events) == 2:
                raise RuntimeError(CANARY)
            super().write(event)

    sink = Sink()
    partial = export_batch(fixture.store, sink)
    assert partial.status == "sink_unavailable" and partial.delivered == partial.after == 2
    sink.fail = False
    done = export_batch(fixture.store, sink, after=partial.after)
    assert done.status == "ok" and done.delivered == 4 and len(sink.events) == 6


def test_review_audit_failure_rolls_back_decision_and_redacts_reason(tmp_path):
    from eva_force.fixture import REVIEWER

    fixture = demo_fixture(tmp_path / "db")
    run = submit(fixture, acr_body())
    fixture.run_one_pending()
    with api(fixture, REVIEWER) as client:
        packet = client.get(f"/v1/proposals/{run}/review-packets/1").json()
        body = {
            "packetVersion": 1,
            "servedDigest": packet["servedDigest"],
            "action": "approve",
            "reason": CANARY,
            "idempotencyKey": CANARY,
        }
        with fixture.store.transaction() as connection:
            connection.execute(
                "CREATE TRIGGER fail_audit BEFORE INSERT ON audit_events "
                "BEGIN SELECT RAISE(ABORT,'PRIVATE_AUDIT_SECRET_CANARY'); END"
            )
        response = client.post(f"/v1/proposals/{run}/decisions", json=body)
        assert response.status_code == 503 and CANARY not in response.text
        assert fixture.store.count("decisions") == 0
        with fixture.store.transaction() as connection:
            connection.execute("DROP TRIGGER fail_audit")
    assert view(fixture, run)["approvalState"] == "pending"
    with api(fixture, REVIEWER) as client:
        assert client.post(f"/v1/proposals/{run}/decisions", json=body).status_code == 200
    sink = MemorySink()
    assert export_batch(fixture.store, sink).status == "ok"
    assert any(event.code == "review_approved" for event in sink.events.values())
    assert CANARY not in "".join(event.model_dump_json() for event in sink.events.values())
    assert len(fixture.source.reads) == fixture.store.count("decisions") == 1


def test_source_failure_is_bounded_and_sink_is_not_called(tmp_path, monkeypatch):
    fixture = demo_fixture(tmp_path / "db")

    def fail():
        raise RuntimeError(CANARY)

    monkeypatch.setattr(fixture.store, "transaction", fail)
    sink = MemorySink()
    result = export_batch(fixture.store, sink)
    assert result.status == "source_unavailable" and not sink.events
    assert CANARY not in result.model_dump_json()


@pytest.mark.parametrize("scenario", ["dsr", "acr"])
@pytest.mark.parametrize("fail_sink", [False, True])
def test_diagnostics_demo_is_offline_and_business_completes(scenario, fail_sink):
    result = demonstrate(scenario, fail_sink=fail_sink)
    assert result["lifecycle"] == "completed" and result["sourceReads"] == 1
    assert result["approvalState"] == ("pending" if scenario == "acr" else "not_required")
    assert result["export"]["status"] == ("sink_unavailable" if fail_sink else "ok")
    assert "SYNTHETIC_SINK_PRIVATE_ERROR" not in json.dumps(result)


@pytest.mark.parametrize("bounds", [{"limit": 0}, {"limit": 101}, {"after": -1}, {"after": True}])
def test_export_rejects_unbounded_requests(tmp_path, bounds):
    with pytest.raises(ValueError, match="invalid_export_bounds"):
        export_batch(demo_fixture(tmp_path / "db").store, MemorySink(), **bounds)
