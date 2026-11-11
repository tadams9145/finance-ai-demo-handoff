"""Worker error envelopes must not retain privileged exception chains."""

import pytest
from support import Clock, acr_body, api, claimed, read_request, view

from eva_force.contracts.operations import CapabilityDenied, EvidenceInvalid, Operation
from eva_force.fixture import demo_fixture

CANARY = "PRIVATE_PROVIDER_CANARY_91"


@pytest.mark.parametrize("failure", [ValueError, CapabilityDenied, EvidenceInvalid])
def test_connector_chain_is_removed_before_worker_receives_denial(tmp_path, failure):
    class PrivateFailure:
        def read(self, *_args):
            try:
                raise RuntimeError(CANARY)
            except RuntimeError as inner:
                raise failure(CANARY) from inner

    fixture = demo_fixture(tmp_path / "db", source=PrivateFailure())
    run_id, capability = claimed(fixture)
    with pytest.raises(CapabilityDenied) as denied:
        capability.read(read_request())
    assert denied.value.__context__ is None
    assert denied.value.__cause__ is None
    assert CANARY not in str(denied.value)
    assert CANARY not in str(view(fixture, run_id))


@pytest.mark.parametrize("operation", ["calculate", "publish"])
def test_worker_transition_denial_has_no_private_context(tmp_path, operation):
    fixture = demo_fixture(tmp_path / "db")
    _, capability = claimed(fixture)
    with pytest.raises(CapabilityDenied) as denied:
        if operation == "calculate":
            capability.calculate({"private": CANARY})
        else:
            capability.publish()
    assert denied.value.__context__ is None
    assert denied.value.__cause__ is None
    assert CANARY not in str(denied.value)


def test_calculation_replay_retains_one_business_audit_event(tmp_path):
    fixture = demo_fixture(tmp_path / "db")
    run_id, capability = claimed(fixture)
    reference = capability.read(read_request())
    capability.calculate(reference)
    capability.calculate(reference)
    capability.publish()
    report = view(fixture, run_id)
    assert report["events"].count("calculated") == 1
    assert report["result"]["amount"] == "97.50"
    assert len(fixture.source.reads) == 1


def test_receipt_uses_completion_time_and_validates_invocation_operation(tmp_path):
    clock = Clock()
    fixture = demo_fixture(tmp_path / "db", clock=clock)
    original = fixture.runtime.source

    class SlowRead:
        def read(self, *args):
            record = original.read(*args)
            clock.advance(3)
            return record

    fixture.runtime.source = SlowRead()
    _, capability = claimed(fixture)
    reference = capability.read(read_request())
    with fixture.store.transaction() as connection:
        receipt = connection.execute("SELECT * FROM receipts WHERE id=?", (reference,)).fetchone()
        assert receipt["captured_at"] == clock.now.isoformat()
        connection.execute(
            "UPDATE invocations SET operation=? WHERE id=?",
            (Operation.ACR_READ, receipt["invocation_id"]),
        )
    with pytest.raises(CapabilityDenied) as denied:
        capability.calculate(reference)
    assert denied.value.code == "evidence_invalid"
    assert denied.value.__context__ is None
    assert fixture.store.count("results") == 0


def test_unadmitted_document_reference_is_rejected_before_dispatch(tmp_path):
    fixture = demo_fixture(tmp_path / "db")
    with api(fixture) as client:
        denied = client.post(
            "/v1/runs",
            json={**acr_body(), "inputRef": CANARY},
            headers={"Idempotency-Key": "document-not-admitted"},
        )
    assert denied.status_code == 403
    assert denied.json() == {"detail": "document_route_unavailable"}
    assert fixture.store.count("runs") == 0
    assert fixture.source.reads == []
