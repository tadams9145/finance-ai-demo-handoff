"""A release name does not grant itself qualification or revive older authority."""

import pytest
from support import api, claimed, dsr_body, read_request, submit, view

from eva_force.contracts.operations import CapabilityDenied
from eva_force.contracts.types import Principal
from eva_force.fixture import Fixture, demo_fixture


def test_unknown_release_requires_explicit_qualification(tmp_path):
    path = tmp_path / "db"
    fixture = demo_fixture(path)
    new_profile = fixture.runtime.profile.model_copy(update={"release_id": "unqualified-v2"})
    reopened = Fixture(path, profile=new_profile)
    with api(reopened) as client:
        response = client.post(
            "/v1/runs", json=dsr_body(), headers={"Idempotency-Key": "new-release"}
        )
        assert response.status_code == 403
    assert reopened.store.count("runs") == 0
    assert reopened.source.reads == []
    reopened.runtime.activate(new_profile)
    run_id = submit(reopened, key="new-release")
    assert reopened.run_one_pending()
    assert view(reopened, run_id)["result"]["amount"] == "97.50"


def test_same_release_id_cannot_qualify_different_configuration(tmp_path):
    fixture = demo_fixture(tmp_path / "db")
    original = fixture.runtime.profile
    changed = original.model_copy(update={"max_age_seconds": original.max_age_seconds + 1})
    with pytest.raises(CapabilityDenied):
        fixture.runtime.activate(changed)
    fixture.runtime.profile = changed
    with api(fixture) as client:
        response = client.post("/v1/runs", json=dsr_body(), headers={"Idempotency-Key": "drift"})
        assert response.status_code == 403
    assert fixture.store.count("runs") == 0
    assert fixture.source.reads == []


def test_current_release_does_not_bypass_prior_release_quarantine_on_replay(tmp_path):
    path = tmp_path / "db"
    fixture = demo_fixture(path)
    run_id = submit(fixture)
    fixture.run_one_pending()
    new_profile = fixture.runtime.profile.model_copy(update={"release_id": "qualified-v2"})
    fixture.runtime.activate(new_profile)
    reopened = Fixture(path, profile=new_profile)
    assert submit(reopened) == run_id
    reopened.runtime.quarantine_release("fixture-v1")
    with api(reopened) as client:
        response = client.post("/v1/runs", json=dsr_body(), headers={"Idempotency-Key": "case-1"})
        assert response.status_code == 403
        assert client.get(f"/v1/runs/{run_id}").status_code == 403
    fresh = submit(reopened, key="fresh-v2")
    assert reopened.run_one_pending()
    assert view(reopened, fresh)["result"]["amount"] == "97.50"
    assert len(reopened.source.reads) == 1


def test_correction_fences_original_worker_and_links_new_result(tmp_path):
    fixture = demo_fixture(tmp_path / "db")
    original, capability = claimed(fixture)
    reference = capability.read(read_request())
    body = dsr_body()
    body["adjustment"]["amount"] = "-1.00"
    body["supersedesRunId"] = original
    correction = submit(fixture, body, "correction")
    with pytest.raises(CapabilityDenied):
        capability.calculate(reference)
    assert fixture.run_one_pending()
    report = view(fixture, correction)
    assert report["result"]["amount"] == "99.00"
    assert report["supersedesRunId"] == original
    assert view(fixture, original)["result"] is None
    assert fixture.store.count("results") == 1


@pytest.mark.parametrize("fault", ["period", "owner"])
def test_correction_cannot_rebind_period_or_other_users_run(tmp_path, fault):
    fixture = demo_fixture(tmp_path / "db")
    original = submit(fixture)
    body = {**dsr_body(), "supersedesRunId": original}
    principal = None
    if fault == "period":
        body["period"] = "2026-09-30"
    else:
        principal = Principal(app="DEMO", user="other-analyst")
        for permission in ("view", "start"):
            fixture.runtime.grant(principal, "DEMO-BUSINESS", "DEMO-DSR", permission)
    with api(fixture, principal) as client:
        response = client.post("/v1/runs", json=body, headers={"Idempotency-Key": "correction"})
        assert response.status_code == 403
    assert fixture.store.count("runs") == 1
    assert fixture.source.reads == []
