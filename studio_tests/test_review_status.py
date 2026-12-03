"""Review status reports when a request must be decided, and whether a decision would be accepted.

Every expectation is checked against what the decision route actually does at the same clock.
"""

from contextlib import ExitStack
from datetime import timedelta

from studio_lab import finance, pricing_demo
from studio_lab.finance_models import CaseUpdate
from studio_tests.pricing_fixtures import qualify_pricing_draft
from studio_tests.test_release_suspension import (
    START,
    Workspace,
    decision,
    supplier_release,
    waiting_review,
    workspace,
)

# Refusal codes the decision route may return for each blocker.
REFUSALS = {
    "not_pending": {"review_conflict", "review_not_waiting"},
    "release_inactive": {"release_inactive"},
    "review_expired": {"review_expired"},
    "evidence_stale": {"review_evidence_stale", "stale_source"},
}


def at(seconds: float) -> str:
    return (START + timedelta(seconds=seconds)).isoformat()


def status(space: Workspace, review_id: str, role: str = "reviewer") -> dict:
    response = space[role].get(f"/api/review-status/{review_id}")
    assert response.status_code == 200, response.text
    return response.json()


def agrees(
    space: Workspace,
    review_id: str,
    blocker: str | None,
    *,
    also: set[str] = frozenset(),
    choice: str = "approve",
) -> dict:
    """Read the status, then submit a decision at the same clock and compare the outcomes."""
    entry = status(space, review_id)
    assert entry["checked_at"] == space.clock()
    assert entry["blocker"] == blocker, entry
    assert entry["can_decide"] is (blocker is None)
    assert status(space, review_id, "requester") == entry
    response = space["reviewer"].post(
        f"/api/reviews/{review_id}/decisions",
        decision(space, review_id, choice, key=f"decide-{review_id[-12:]}-{choice}").model_dump(
            mode="json"
        ),
    )
    if entry["can_decide"]:
        assert response.status_code == 200, response.text
    else:
        assert response.status_code == 409, response.text
        assert response.json()["code"] in REFUSALS[blocker] | also
    return entry


def test_supplier_review_status_matches_decide_at_every_clock_value(tmp_path):
    with ExitStack() as stack:
        space = workspace(tmp_path, stack, "supplier-status")
        release_id, inputs = supplier_release(space)
        space["release-owner"].client.activate(release_id)
        # Source data was observed at 0 and may be 3,600 seconds old when approved.
        # Packets created at 600 expire at 4,200.
        space.clock.at(600)
        reviews = {
            name: waiting_review(space, release_id, inputs, f"supplier-{name}-01")[1]
            for name in ("fresh", "edge", "stale", "expired", "suspended")
        }
        first = status(space, reviews["fresh"])
        assert first["status"] == "pending" and first["release_status"] == "active"
        assert first["expires_at"] == at(4200)
        assert first["evidence_valid_until"] == at(3600)
        assert first["decide_by"] == at(3600)

        space.clock.at(1000)
        space["release-owner"].client.quarantine(release_id)
        entry = agrees(space, reviews["suspended"], "release_inactive")
        assert entry["release_status"] == "quarantined"
        assert entry["decide_by"] == at(3600)
        space["release-owner"].client.restore(release_id)
        assert status(space, reviews["suspended"])["release_status"] == "published"
        agrees(space, reviews["suspended"], "release_inactive")
        space["release-owner"].client.activate(release_id)

        agrees(space, reviews["fresh"], None)
        decided = agrees(space, reviews["fresh"], "not_pending", choice="reject")
        assert decided["status"] == "approved" and decided["decide_by"] is None

        space.clock.at(3600)
        agrees(space, reviews["edge"], None)

        space.clock.at(3601)
        stale = agrees(space, reviews["stale"], "evidence_stale")
        assert stale["status"] == "pending" and stale["decide_by"] == at(3600)

        space.clock.at(4200)
        agrees(space, reviews["expired"], "review_expired")
        agrees(space, reviews["suspended"], "review_expired")

        # Once the worker marks the reviews expired they are no longer pending.
        while space.studio.work_next():
            pass
        swept = agrees(space, reviews["expired"], "not_pending")
        assert swept["status"] == "expired" and swept["decide_by"] is None
        assert swept["evidence_valid_until"] == at(3600)


def pricing_release(space: Workspace) -> str:
    spec = pricing_demo.workflow()
    space["analyst"].client.save(spec, 0)
    qualify_pricing_draft(space.studio, 1)
    release = space["analyst"].client.publish(spec.id, 1)
    space["release-owner"].client.activate(release["id"])
    return release["id"]


def pricing_review(space: Workspace, release_id: str, acr_id: str) -> str:
    inputs = pricing_demo.fresh_input(space.clock(), acr_id=acr_id)
    finance.update_case(
        space.studio,
        "lab",
        "requester",
        acr_id,
        CaseUpdate(dossier=inputs["dossier"], expected_generation=0, request_key=f"src-{acr_id}"),
    )
    return waiting_review(space, release_id, inputs, f"run-{acr_id}")[1]


def test_pricing_review_status_matches_decide_at_every_clock_value(tmp_path):
    with ExitStack() as stack:
        space = workspace(tmp_path, stack, "pricing-status")
        release_id = pricing_release(space)
        reviews = {
            name: pricing_review(space, release_id, f"ACR-{number:04d}")
            for number, name in enumerate(("fresh", "edge", "stale", "expired", "suspended"))
        }
        first = status(space, reviews["fresh"])
        assert first["expires_at"] == at(3600)
        assert first["evidence_valid_until"] == at(1800)
        assert first["decide_by"] == at(1800)

        space.clock.at(600)
        space["release-owner"].client.quarantine(release_id)
        agrees(space, reviews["suspended"], "release_inactive")
        space["release-owner"].client.restore(release_id)
        space["release-owner"].client.activate(release_id)

        agrees(space, reviews["fresh"], None)
        agrees(space, reviews["fresh"], "not_pending", choice="reject")

        space.clock.at(1800)
        agrees(space, reviews["edge"], None)

        space.clock.at(1801)
        agrees(space, reviews["stale"], "evidence_stale")

        # Past expiry the evidence is also stale; the pricing check reports that first.
        space.clock.at(3600)
        agrees(space, reviews["expired"], "review_expired", also={"stale_source"})


def test_single_status_uses_the_review_route_access(tmp_path):
    with ExitStack() as stack:
        space = workspace(tmp_path, stack, "access")
        supplier_id, inputs = supplier_release(space)
        space["release-owner"].client.activate(supplier_id)
        _, supplier_review = waiting_review(space, supplier_id, inputs, "access-supplier-01")
        pricing_id = pricing_release(space)
        priced = pricing_review(space, pricing_id, "ACR-0100")

        studio = space.studio
        studio.put("principal", "outsider", "lab", {"enabled": True, "permissions": ["read"]})
        studio.put("principal", "nobody", "lab", {"enabled": True, "permissions": []})
        app = space["reviewer"].http.app
        for subject in ("outsider", "nobody", "reviewer", "requester", "developer"):
            http = stack.enter_context(type(space["reviewer"].http)(app))
            token, _ = app.state.sessions.mint("lab", subject)
            http.cookies.set("studio_session", token)
            for review_id in (supplier_review, priced):
                packet = http.get(f"/api/reviews/{review_id}")
                entry = http.get(f"/api/review-status/{review_id}")
                assert entry.status_code == packet.status_code, (subject, entry.text)
                if packet.status_code != 200:
                    assert entry.json()["code"] == packet.json()["code"]
                else:
                    assert entry.json()["review_id"] == review_id
                    assert entry.json()["run_id"] == packet.json()["packet"]["run_id"]
            listed = http.get("/api/review-status")
            inbox = http.get("/api/reviews")
            assert listed.status_code == inbox.status_code
            if inbox.status_code == 200:
                assert [e["review_id"] for e in listed.json()] == [
                    r["packet"]["id"] for r in inbox.json()
                ]
        # Without the Finance grant the pricing review is refused and left out of the list.
        outsider = stack.enter_context(type(space["reviewer"].http)(app))
        token, _ = app.state.sessions.mint("lab", "outsider")
        outsider.cookies.set("studio_session", token)
        refused = outsider.get(f"/api/review-status/{priced}")
        assert refused.status_code == 403
        assert priced not in {e["review_id"] for e in outsider.get("/api/review-status").json()}
        assert supplier_review in {
            e["review_id"] for e in outsider.get("/api/review-status").json()
        }
        nobody = stack.enter_context(type(space["reviewer"].http)(app))
        token, _ = app.state.sessions.mint("lab", "nobody")
        nobody.cookies.set("studio_session", token)
        denied = nobody.get(f"/api/review-status/{supplier_review}")
        assert (denied.status_code, denied.json()["code"]) == (403, "permission_denied")
