"""Independent negative controls for F01/F02/F09/F10/F12–16/F18–21."""

from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from pydantic import TypeAdapter
from support import (
    Clock,
    acr_body,
    api,
    assert_withheld,
    claimed,
    dsr_body,
    read_request,
    submit,
    view,
)

from eva_force.contracts.operations import CapabilityDenied, Operation, ReadRequest
from eva_force.contracts.types import Principal, Start
from eva_force.fixture import ANALYST, Fixture, demo_fixture


def test_authentication_and_untrusted_body_cannot_supply_authority(tmp_path):
    fixture = demo_fixture(tmp_path / "db")
    with TestClient(fixture.app) as client:
        response = client.post("/v1/runs", json=dsr_body(), headers={"Idempotency-Key": "no-auth"})
        assert response.status_code == 401
    for field, value in (
        ("principal", {"app": "DEMO", "user": "analyst-1"}),
        ("baseAmount", "999.00"),
        ("approvalState", "approved"),
    ):
        with api(fixture) as client:
            response = client.post(
                "/v1/runs", json={**dsr_body(), field: value}, headers={"Idempotency-Key": field}
            )
            assert response.status_code == 422, response.text
    assert fixture.store.count("runs") == 0
    assert fixture.source.reads == []
    submit(fixture)
    assert fixture.run_one_pending()
    assert fixture.store.count("results") == 1


def test_dual_entitled_caller_cannot_substitute_agreement_b(tmp_path, caplog):
    fixture = demo_fixture(tmp_path / "db")
    for key, record in fixture.source.records.items():
        if key[1] == "B":
            fixture.source.records[key] = record.model_copy(update={"execution_id": "B-SECRET"})
    run_id, capability = claimed(fixture, acr_body("A"))
    with pytest.raises(CapabilityDenied):
        capability.read(
            ReadRequest(operation=Operation.ACR_READ, logical_key="bound-read", subject="B")
        )
    assert fixture.source.reads == []
    assert_withheld(fixture, run_id)
    control = submit(fixture, acr_body("A", "inquiry"), key="control")
    assert fixture.run_one_pending()
    report = view(fixture, control)
    assert report["result"]["subject"] == "A"
    assert [read[1] for read in fixture.source.reads] == ["A"]
    assert "B-SECRET" not in str(report) + caplog.text
    assert "984.25" not in str(report) + caplog.text


def test_cross_run_and_forged_receipts_cannot_publish(tmp_path):
    fixture = demo_fixture(tmp_path / "db")
    first, a = claimed(fixture)
    reference = a.read(read_request())
    second, b = claimed(fixture, key="second")
    for receipt in (reference, "forged-receipt"):
        with pytest.raises(CapabilityDenied):
            b.calculate(receipt)
    assert_withheld(fixture, second)
    a.calculate(reference)
    a.publish()
    assert view(fixture, first)["result"]["amount"] == "97.50"


@pytest.mark.parametrize(
    "column,value",
    [
        ("content_digest", "0" * 64),
        ("parameter_digest", "0" * 64),
        ("profile_digest", "0" * 64),
        ("operation", "acr.read.v1"),
    ],
)
def test_tampered_receipt_binding_is_rejected(tmp_path, column, value):
    fixture = demo_fixture(tmp_path / "db")
    run_id, capability = claimed(fixture)
    reference = capability.read(read_request())
    with fixture.store.transaction() as connection:
        connection.execute(f"UPDATE receipts SET {column}=? WHERE id=?", (value, reference))
    with pytest.raises(CapabilityDenied):
        capability.calculate(reference)
    assert_withheld(fixture, run_id)


@pytest.mark.parametrize("permission", ["start", "view"])
def test_revoked_grant_is_not_restored_by_reopening(tmp_path, permission):
    path = tmp_path / "db"
    fixture = demo_fixture(path)
    run_id = submit(fixture)
    fixture.runtime.revoke(ANALYST, "DEMO-BUSINESS", "DEMO-DSR", permission)
    reopened = Fixture(path)
    if permission == "start":
        reopened.run_one_pending()
        assert_withheld(reopened, run_id)
    else:
        with api(reopened) as client:
            assert client.get(f"/v1/runs/{run_id}").status_code == 403
    assert reopened.source.reads == []


def test_revoked_application_and_release_deny_saved_result(tmp_path):
    fixture = demo_fixture(tmp_path / "db")
    run_id = submit(fixture)
    assert fixture.run_one_pending()
    fixture.runtime.quarantine_release(fixture.runtime.profile.release_id)
    with api(fixture) as client:
        assert client.get(f"/v1/runs/{run_id}").status_code == 403
    fixture.runtime.restore_release(fixture.runtime.profile.release_id)
    assert view(fixture, run_id)["result"]["amount"] == "97.50"
    fixture.runtime.revoke_app("DEMO")
    with api(fixture) as client:
        assert client.get(f"/v1/runs/{run_id}").status_code == 403
    assert len(fixture.source.reads) == 1


def test_cross_application_and_unentitled_user_cannot_read(tmp_path):
    fixture = demo_fixture(tmp_path / "db")
    run_id = submit(fixture)
    fixture.run_one_pending()
    for principal in (
        Principal(app="OTHER", user="analyst-1"),
        Principal(app="DEMO", user="outsider"),
    ):
        with api(fixture, principal) as client:
            response = client.get(f"/v1/runs/{run_id}")
            assert response.status_code == 403
            assert "97.50" not in response.text
    assert len(fixture.source.reads) == 1


def test_concurrent_duplicate_admission_and_read_reserve_once(tmp_path):
    fixture = demo_fixture(tmp_path / "db")
    start = TypeAdapter(Start).validate_python(dsr_body())

    def admit(_):
        return fixture.runtime.admit(ANALYST, start, "same-key").run_id

    with ThreadPoolExecutor(max_workers=4) as executor:
        ids = list(executor.map(admit, range(8)))
    assert len(set(ids)) == 1
    assert fixture.store.count("runs") == 1
    claim = fixture.runtime.claim()
    assert claim
    capability = claim[2]

    def read(_):
        try:
            return capability.read(read_request())
        except CapabilityDenied:
            return None

    with ThreadPoolExecutor(max_workers=4) as executor:
        refs = list(executor.map(read, range(8)))
    refs = {ref for ref in refs if ref is not None}
    assert len(refs) == 1
    assert len(fixture.source.reads) == 1
    capability.calculate(refs.pop())
    capability.publish()
    capability.publish()
    assert fixture.store.count("results") == 1


def test_deadline_stale_epoch_and_read_budget_deny_effects(tmp_path):
    clock = Clock()
    fixture = demo_fixture(tmp_path / "db", clock=clock)
    run_id, capability = claimed(fixture)
    reference = capability.read(read_request())
    with pytest.raises(CapabilityDenied):
        capability.read(ReadRequest(operation=Operation.DSR_READ, logical_key="second-read"))
    assert len(fixture.source.reads) == 1
    clock.advance(fixture.runtime.profile.lease_seconds + 1)
    with pytest.raises(CapabilityDenied):
        capability.calculate(reference)
    assert_withheld(fixture, run_id)
    fixture.runtime.recover()
    with pytest.raises(CapabilityDenied):
        capability.publish()
    clock.advance(fixture.runtime.profile.run_seconds)
    fixture.runtime.recover()
    fixture.run_one_pending()
    assert_withheld(fixture, run_id)
    assert len(fixture.source.reads) == 1


def test_publish_without_evidence_is_terminal_and_withheld(tmp_path):
    fixture = demo_fixture(tmp_path / "db")
    run_id, capability = claimed(fixture)
    with pytest.raises(CapabilityDenied):
        capability.publish()
    assert_withheld(fixture, run_id)
    assert fixture.source.reads == []


def test_changed_release_digest_holds_execution_but_preserves_admission_replay(tmp_path):
    fixture = demo_fixture(tmp_path / "db")
    run_id = submit(fixture)
    fixture.runtime.profile = fixture.runtime.profile.model_copy(
        update={"rule_version": "changed-v2"}
    )
    assert submit(fixture) == run_id
    fixture.run_one_pending()
    assert_withheld(fixture, run_id)
    assert fixture.source.reads == []


def test_shared_last_read_budget_is_reserved_atomically(tmp_path):
    from eva_force.fixture import demo_profile

    profile = demo_profile().model_copy(update={"shared_read_limit": 1})
    fixture = demo_fixture(tmp_path / "db", profile=profile)
    first, a = claimed(fixture)
    second, b = claimed(fixture, key="second")

    def read(capability):
        try:
            return capability.read(read_request())
        except CapabilityDenied:
            return None

    with ThreadPoolExecutor(max_workers=2) as executor:
        refs = list(executor.map(read, (a, b)))
    assert sum(ref is not None for ref in refs) == 1
    assert len(fixture.source.reads) == 1
    for run_id, capability, reference in zip((first, second), (a, b), refs, strict=True):
        if reference:
            capability.calculate(reference)
            capability.publish()
            assert view(fixture, run_id)["result"]["amount"] == "97.50"
        else:
            assert view(fixture, run_id)["result"] is None
    assert fixture.store.count("results") == 1


def test_concurrency_capacity_defers_pending_work_until_active_run_finishes(tmp_path):
    fixture = demo_fixture(tmp_path / "db")
    first, a = claimed(fixture)
    second, _b = claimed(fixture, key="second")
    third = submit(fixture, key="third")
    assert fixture.runtime.claim() is None
    assert fixture.source.reads == []
    a.calculate(a.read(read_request()))
    a.publish()
    claim = fixture.runtime.claim()
    assert claim and claim[0] == third
    assert view(fixture, first)["lifecycle"] == "completed"
    assert view(fixture, second)["lifecycle"] == "running"
    assert len(fixture.source.reads) == 1


def test_regrant_does_not_restore_revoked_workers_epoch(tmp_path):
    fixture = demo_fixture(tmp_path / "db")
    run_id, capability = claimed(fixture)
    fixture.runtime.revoke(ANALYST, "DEMO-BUSINESS", "DEMO-DSR", "start")
    fixture.runtime.grant(ANALYST, "DEMO-BUSINESS", "DEMO-DSR", "start")
    with pytest.raises(CapabilityDenied):
        capability.read(read_request())
    assert_withheld(fixture, run_id)
    assert fixture.source.reads == []
    control = submit(fixture, key="fresh-after-regrant")
    fixture.run_one_pending()
    assert view(fixture, control)["result"]["amount"] == "97.50"


@pytest.mark.parametrize(
    "field,value",
    [
        ("logical_key", []),
        ("logical_key", "x" * 129),
        ("operation", "write.anything"),
        ("subject", {"subject": "B"}),
    ],
)
def test_constructed_malformed_worker_request_is_denied_before_dispatch(tmp_path, field, value):
    fixture = demo_fixture(tmp_path / "db")
    run_id, capability = claimed(fixture)
    values = {
        "operation": Operation.DSR_READ,
        "logical_key": "bound-read",
        "subject": None,
        field: value,
    }
    malformed = ReadRequest.model_construct(**values)
    with pytest.raises(CapabilityDenied):
        capability.read(malformed)
    assert_withheld(fixture, run_id)
    assert fixture.source.reads == []


@pytest.mark.parametrize("reference", [None, [], {}, "x" * 129])
def test_malformed_receipt_reference_is_safe_denial(tmp_path, reference):
    fixture = demo_fixture(tmp_path / "db")
    run_id, capability = claimed(fixture)
    with pytest.raises(CapabilityDenied):
        capability.calculate(reference)
    assert_withheld(fixture, run_id)
    assert fixture.source.reads == []


def test_fixed_clock_app_claims_have_fair_sequence(tmp_path):
    fixture = demo_fixture(tmp_path / "db")
    other = Principal(app="SECOND", user="analyst-2")
    fixture.runtime.enroll(other.app)
    for permission in ("start", "view"):
        fixture.runtime.grant(other, "DEMO-BUSINESS", "DEMO-DSR", permission)
    for principal in (ANALYST, other):
        for index in range(2):
            submit(fixture, key=f"{principal.app}-{index}", principal=principal)
    claims = [fixture.runtime.claim(), fixture.runtime.claim()]
    assert all(claims)
    with fixture.store.transaction() as connection:
        apps = [
            connection.execute("SELECT app FROM runs WHERE id=?", (claim[0],)).fetchone()[0]
            for claim in claims
        ]
    assert set(apps) == {"DEMO", "SECOND"}
    assert fixture.source.reads == []
