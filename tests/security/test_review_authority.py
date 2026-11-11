"""Review F06/F07/F14/F20/F21 uses the exact served immutable packet."""

import pytest
from support import Clock, acr_body, api, submit, view

from eva_force.contracts.types import Principal
from eva_force.fixture import ANALYST, REVIEWER, demo_fixture


def packet_path(run_id, version=1):
    return f"/v1/proposals/{run_id}/review-packets/{version}"


def decision_path(run_id):
    return f"/v1/proposals/{run_id}/decisions"


def ready(tmp_path, clock=None):
    fixture = demo_fixture(tmp_path / "db", **({"clock": clock} if clock else {}))
    run_id = submit(fixture, acr_body())
    assert fixture.run_one_pending()
    assert view(fixture, run_id)["approvalState"] == "pending"
    return fixture, run_id


def get_packet(fixture, run_id, principal=REVIEWER):
    with api(fixture, principal) as client:
        response = client.get(packet_path(run_id))
    assert response.status_code == 200, response.text
    return response.json()


def decision(packet):
    return {
        "packetVersion": packet["packetVersion"],
        "servedDigest": packet["servedDigest"],
        "action": "approve",
        "reason": "Independent synthetic review",
        "idempotencyKey": "d1",
    }


def test_exact_served_packet_required_and_approval_has_no_source_effect(tmp_path):
    fixture, run_id = ready(tmp_path)
    # Independently look up the packet digest without claiming it has been served.
    with fixture.store.transaction() as connection:
        digest = connection.execute(
            "SELECT digest FROM review_packets WHERE run_id=?", (run_id,)
        ).fetchone()[0]
    body = {
        "packetVersion": 1,
        "servedDigest": digest,
        "action": "approve",
        "reason": "Review",
        "idempotencyKey": "d1",
    }
    with api(fixture, REVIEWER) as client:
        assert client.post(decision_path(run_id), json=body).status_code in (403, 409)
    assert fixture.store.count("decisions") == 0
    packet = get_packet(fixture, run_id)
    body = decision(packet)
    with api(fixture, REVIEWER) as client:
        response = client.post(decision_path(run_id), json=body)
        assert response.status_code in (200, 201), response.text
        repeated = client.post(decision_path(run_id), json=body)
        assert repeated.status_code in (200, 201), repeated.text
        changed = {**body, "action": "reject"}
        assert client.post(decision_path(run_id), json=changed).status_code in (403, 409)
    assert fixture.store.count("decisions") == 1
    assert view(fixture, run_id)["approvalState"] == "approved"
    assert len(fixture.source.reads) == 1
    assert fixture.store.count("results") == 1


@pytest.mark.parametrize(
    "fault", ["digest", "version", "user", "review_grant", "view_grant", "submitter"]
)
def test_review_denials_never_record_decision(tmp_path, fault):
    fixture, run_id = ready(tmp_path)
    packet = get_packet(fixture, run_id)
    body = decision(packet)
    principal = REVIEWER
    if fault == "digest":
        body["servedDigest"] = "0" * 64
    elif fault == "version":
        body["packetVersion"] += 1
    elif fault == "user":
        principal = Principal(app="DEMO", user="reviewer-2")
        for permission in ("review", "view"):
            fixture.runtime.grant(principal, "DEMO-BUSINESS", "A", permission)
    elif fault.endswith("grant"):
        fixture.runtime.revoke(REVIEWER, "DEMO-BUSINESS", "A", fault.split("_")[0])
    else:
        principal = ANALYST
        fixture.runtime.grant(ANALYST, "DEMO-BUSINESS", "A", "review")
    with api(fixture, principal) as client:
        if fault.endswith("grant") or fault == "submitter":
            assert client.get(packet_path(run_id)).status_code == 403
        response = client.post(decision_path(run_id), json=body)
        assert response.status_code in (403, 409), response.text
    assert fixture.store.count("decisions") == 0
    assert view(fixture, run_id)["approvalState"] == "pending"
    assert len(fixture.source.reads) == 1


def test_packet_expiry_and_supersession_prevent_stale_approval(tmp_path):
    clock = Clock()
    fixture, run_id = ready(tmp_path, clock)
    body = decision(get_packet(fixture, run_id))
    clock.advance(fixture.runtime.profile.review_seconds + 1)
    assert view(fixture, run_id)["approvalState"] == "expired"
    with api(fixture, REVIEWER) as client:
        assert client.post(decision_path(run_id), json=body).status_code in (403, 409)
    assert fixture.store.count("decisions") == 0
    newer = submit(fixture, {**acr_body(), "supersedesRunId": run_id}, "correction")
    fixture.run_one_pending()
    assert newer != run_id
    with api(fixture, REVIEWER) as client:
        assert client.post(decision_path(run_id), json=body).status_code in (403, 409)
    assert fixture.store.count("decisions") == 0
    assert view(fixture, newer)["approvalState"] == "pending"
    assert len(fixture.source.reads) == 2


def test_packet_refresh_rejects_old_decision_and_requires_fresh_get(tmp_path):
    fixture, run_id = ready(tmp_path)
    old = decision(get_packet(fixture, run_id))
    refreshed = fixture.runtime.refresh_packet(REVIEWER, run_id)
    body = decision(refreshed.model_dump(mode="json", by_alias=True))
    assert body["packetVersion"] == 2
    with api(fixture, REVIEWER) as client:
        assert client.get(packet_path(run_id)).status_code == 403
        assert client.post(decision_path(run_id), json=old).status_code in (403, 409)
        assert client.post(decision_path(run_id), json=body).status_code in (403, 409)
        response = client.get(packet_path(run_id, 2))
        assert response.status_code == 200, response.text
        assert client.post(decision_path(run_id), json=body).status_code in (200, 201)
    assert fixture.store.count("decisions") == 1
    assert len(fixture.source.reads) == 1


def test_material_result_change_and_cross_run_packet_are_rejected(tmp_path):
    fixture, run_id = ready(tmp_path)
    body = decision(get_packet(fixture, run_id))
    other = submit(fixture, acr_body(), "other")
    fixture.run_one_pending()
    get_packet(fixture, other)
    with api(fixture, REVIEWER) as client:
        assert client.post(decision_path(other), json=body).status_code in (403, 409)
    with fixture.store.transaction() as connection:
        connection.execute(
            "UPDATE results SET result_json=replace(result_json,'12.00','13.00') WHERE run_id=?",
            (run_id,),
        )
    with api(fixture, REVIEWER) as client:
        assert client.post(decision_path(run_id), json=body).status_code in (403, 409)
    assert fixture.store.count("decisions") == 0
    assert view(fixture, run_id)["approvalState"] == "pending"
    assert len(fixture.source.reads) == 2


def test_unentitled_reviewer_cannot_fetch_b_packet(tmp_path):
    fixture = demo_fixture(tmp_path / "db")
    run_id = submit(fixture, acr_body("B"))
    fixture.run_one_pending()
    with api(fixture, REVIEWER) as client:
        response = client.get(packet_path(run_id))
        assert response.status_code == 403
        assert "984.25" not in response.text
    assert fixture.store.count("decisions") == 0


def test_submitter_entitlement_revocation_prevents_review_release(tmp_path):
    fixture, run_id = ready(tmp_path)
    body = decision(get_packet(fixture, run_id))
    fixture.runtime.revoke(ANALYST, "DEMO-BUSINESS", "A", "start")
    with api(fixture, REVIEWER) as client:
        assert client.get(packet_path(run_id)).status_code == 403
        assert client.post(decision_path(run_id), json=body).status_code in (403, 409)
    assert fixture.store.count("decisions") == 0
    assert len(fixture.source.reads) == 1


@pytest.mark.parametrize("action", ["approve", "reject"])
def test_closed_review_cannot_refresh_into_new_pending_approval(tmp_path, action):
    from eva_force.contracts.operations import CapabilityDenied

    fixture, run_id = ready(tmp_path)
    body = {**decision(get_packet(fixture, run_id)), "action": action}
    with api(fixture, REVIEWER) as client:
        response = client.post(decision_path(run_id), json=body)
        assert response.status_code in (200, 201), response.text
    with pytest.raises(CapabilityDenied):
        fixture.runtime.refresh_packet(REVIEWER, run_id)
    assert fixture.store.count("decisions") == 1
    assert fixture.store.count("review_packets") == 1
    assert view(fixture, run_id)["approvalState"] == (
        "approved" if action == "approve" else "rejected"
    )


@pytest.mark.parametrize("permission", ["view", "review"])
def test_restored_reviewer_grant_requires_packet_to_be_served_again(tmp_path, permission):
    fixture, run_id = ready(tmp_path)
    body = decision(get_packet(fixture, run_id))
    fixture.runtime.revoke(REVIEWER, "DEMO-BUSINESS", "A", permission)
    fixture.runtime.grant(REVIEWER, "DEMO-BUSINESS", "A", permission)
    with api(fixture, REVIEWER) as client:
        response = client.post(decision_path(run_id), json=body)
        assert response.status_code in (403, 409), response.text
        assert fixture.store.count("decisions") == 0
        refreshed = client.get(packet_path(run_id))
        assert refreshed.status_code == 200, refreshed.text
        response = client.post(decision_path(run_id), json=decision(refreshed.json()))
        assert response.status_code in (200, 201), response.text
    assert fixture.store.count("decisions") == 1
    assert len(fixture.source.reads) == 1
