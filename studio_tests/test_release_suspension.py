"""A release owner suspends and restores a version through the HTTP API and the public SDK."""

from contextlib import ExitStack
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import pytest
from eva_workflow_sdk import Client, DecisionRequest, StudioRequestError
from fastapi.testclient import TestClient

from examples.supplier_approval.build_bundle import make_bundle
from studio_lab.api import create_app
from studio_lab.demo_identities import seed_demo
from studio_lab.runtime import Studio

ROLES = ("developer", "analyst", "release-owner", "requester", "reviewer")
START = datetime(2026, 12, 3, 15, 0, tzinfo=UTC)


class Clock:
    """A settable server clock for one test."""

    def __init__(self) -> None:
        self.now = START

    def __call__(self) -> str:
        return self.now.isoformat()

    def at(self, seconds: float) -> None:
        self.now = START + timedelta(seconds=seconds)


@dataclass
class Role:
    client: Client
    http: TestClient

    def post(self, path: str, body: object = None):
        return self.http.post(path, json=body, headers={"x-studio-csrf": self.client.csrf or ""})

    def get(self, path: str):
        return self.http.get(path)


@dataclass
class Workspace:
    studio: Studio
    clock: Clock
    roles: dict[str, Role]

    def __getitem__(self, role: str) -> Role:
        return self.roles[role]


def workspace(tmp_path, stack: ExitStack, name: str = "workspace") -> Workspace:
    studio = Studio(tmp_path / f"{name}.sqlite")
    stack.callback(studio.close)
    clock = Clock()
    studio.clock = clock
    seed_demo(studio, "lab")
    codes = {role: f"synthetic-{role}-access-code" for role in ROLES}
    app = create_app(studio, fixture_access={code: ("lab", role) for role, code in codes.items()})
    roles = {}
    for role, code in codes.items():
        http = stack.enter_context(TestClient(app))
        client = Client(http)
        client.sign_in_fixture(code)
        roles[role] = Role(client, http)
    return Workspace(studio, clock, roles)


def supplier_release(space: Workspace, *, builder: str = "developer") -> tuple[str, dict]:
    """Import, approve and publish the supplier example; return its release and inputs."""
    bundle = make_bundle()
    workflow = bundle.content.workflow
    draft = space[builder].client.import_bundle(bundle)
    for operation in bundle.content.operations:
        space["release-owner"].client.approve(operation.id)
    release = space[builder].client.publish(workflow.id, draft["revision"])
    return release["id"], dict(workflow.example_input)


def waiting_review(space: Workspace, release_id: str, inputs: dict, key: str) -> tuple[str, str]:
    """Submit as the requester and run the worker until the review pauses the run."""
    run = space["requester"].client.submit_run(release_id, inputs, key=key)
    while space.studio.work_next():
        pass
    view = space.studio.view("lab", run.id)
    assert view["status"] == "awaiting_review", view["reason"]
    return run.id, view["approval"]["review_id"]


def decision(space: Workspace, review_id: str, choice: str = "approve", key: str = "decision-0001"):
    packet = space["reviewer"].client.get_review(review_id)
    return DecisionRequest(
        packet_digest=packet.packet_digest,
        decision=choice,
        reason="Checked the synthetic supplier evidence.",
        idempotency_key=key,
    )


def statuses(space: Workspace) -> dict[str, str]:
    listed = space["requester"].get("/api/releases")
    assert listed.status_code == 200, listed.text
    return {item["id"]: item["status"] for item in listed.json()}


def test_release_owner_suspends_and_restores_a_version(tmp_path):
    with ExitStack() as stack:
        space = workspace(tmp_path, stack)
        release_id, inputs = supplier_release(space)
        assert statuses(space)[release_id] == "published"
        space["release-owner"].client.activate(release_id)
        assert statuses(space)[release_id] == "active"

        accepted = space["requester"].client.submit_run(release_id, inputs, key="before-0001")
        run_id, review_id = waiting_review(space, release_id, inputs, "waiting-0001")
        before = space.studio.get("review", review_id, "lab")

        for role in ("analyst", "requester", "reviewer", "developer"):
            refused = space[role].post(f"/api/releases/{release_id}/quarantine")
            assert (refused.status_code, refused.json()["code"]) == (403, "permission_denied")
            with pytest.raises(StudioRequestError) as sdk_refused:
                space[role].client.quarantine(release_id)
            assert sdk_refused.value.code == "permission_denied"
            assert sdk_refused.value.outcome == "rejected"
        assert statuses(space)[release_id] == "active"

        suspended = space["release-owner"].client.quarantine(release_id)
        assert suspended["status"] == "quarantined"
        assert suspended["changed_by"] == "release-owner"
        assert statuses(space)[release_id] == "quarantined"
        governance = space["requester"].get(f"/api/releases/{release_id}/governance").json()
        assert governance["status"] == "quarantined"

        again = space["release-owner"].post(f"/api/releases/{release_id}/quarantine")
        assert (again.status_code, again.json()["code"]) == (409, "release_state")

        # A new request is refused before anything is written.
        runs_before = {run["id"] for run in space.studio.items("run", "lab")}
        with pytest.raises(StudioRequestError) as refused:
            space["requester"].client.submit_run(release_id, inputs, key="after-0001")
        assert (refused.value.code, refused.value.status_code) == ("release_inactive", 409)
        assert refused.value.outcome == "rejected"
        assert {run["id"] for run in space.studio.items("run", "lab")} == runs_before

        # A retry of a request accepted before suspension returns its saved run.
        retried = space["requester"].client.submit_run(release_id, inputs, key="before-0001")
        assert retried.id == accepted.id
        assert {run["id"] for run in space.studio.items("run", "lab")} == runs_before

        # The reviewer cannot decide while the version is suspended, and nothing is recorded.
        response = space["reviewer"].post(
            f"/api/reviews/{review_id}/decisions",
            decision(space, review_id).model_dump(mode="json"),
        )
        assert (response.status_code, response.json()["code"]) == (409, "release_inactive")
        assert space.studio.get("review", review_id, "lab") == before
        assert space.studio.view("lab", run_id)["status"] == "awaiting_review"

        # Past runs and their evidence stay readable.
        view = space["requester"].client.get_run(run_id)
        assert view.id == run_id
        for receipt_id in space.studio.get("run", run_id, "lab")["receipts"].values():
            evidence = space["requester"].get(f"/api/runs/{run_id}/evidence/{receipt_id}")
            assert evidence.status_code == 200, evidence.text
        assert space["reviewer"].client.get_review(review_id).status == "pending"

        for role in ("analyst", "requester", "reviewer", "developer"):
            refused = space[role].post(f"/api/releases/{release_id}/restore")
            assert (refused.status_code, refused.json()["code"]) == (403, "permission_denied")
        restored = space["release-owner"].client.restore(release_id)
        assert restored["status"] == "published"
        assert statuses(space)[release_id] == "published"
        again = space["release-owner"].post(f"/api/releases/{release_id}/restore")
        assert (again.status_code, again.json()["code"]) == (409, "release_state")

        # Restored is not active: it runs again only after an independent activation.
        with pytest.raises(StudioRequestError) as still_inactive:
            space["requester"].client.submit_run(release_id, inputs, key="restored-0001")
        assert still_inactive.value.code == "release_inactive"
        with pytest.raises(StudioRequestError) as author_refused:
            space["developer"].client.activate(release_id)
        assert author_refused.value.code == "permission_denied"
        space["release-owner"].client.activate(release_id)
        assert statuses(space)[release_id] == "active"
        resumed = space["requester"].client.submit_run(release_id, inputs, key="restored-0001")
        assert resumed.id not in runs_before


def test_release_owner_who_authored_a_version_cannot_activate_it_after_restore(tmp_path):
    with ExitStack() as stack:
        space = workspace(tmp_path, stack, "author-owner")
        release_id, _ = supplier_release(space)
        space["release-owner"].client.activate(release_id)
        space["release-owner"].client.quarantine(release_id)
        space["release-owner"].client.restore(release_id)
        record = space.studio.get("release_governance", release_id, "lab")
        record["authors"] = [*record["authors"], "release-owner"]
        space.studio.put("release_governance", release_id, "lab", record)

        refused = space["release-owner"].post(f"/api/releases/{release_id}/activate")
        assert (refused.status_code, refused.json()["code"]) == (
            403,
            "independent_activator_required",
        )
        assert statuses(space)[release_id] == "published"


def test_release_list_items_carry_only_the_added_status(tmp_path):
    with ExitStack() as stack:
        space = workspace(tmp_path, stack, "list")
        release_id, _ = supplier_release(space)
        (item,) = [
            i for i in space["requester"].get("/api/releases").json() if i["id"] == release_id
        ]
        assert set(item) == {"id", "workflow_id", "version", "digest", "created_at", "status"}


def test_identical_replay_of_a_recorded_decision_still_returns_it_after_suspension(tmp_path):
    with ExitStack() as stack:
        space = workspace(tmp_path, stack, "replay")
        release_id, inputs = supplier_release(space)
        space["release-owner"].client.activate(release_id)
        _, review_id = waiting_review(space, release_id, inputs, "replay-0001")
        request = decision(space, review_id)
        recorded = space["reviewer"].client.decide_review(review_id, request)
        space["release-owner"].client.quarantine(release_id)

        replayed = space["reviewer"].client.decide_review(review_id, request)
        assert replayed == recorded
        other = request.model_copy(update={"decision": "reject"})
        conflict = space["reviewer"].post(
            f"/api/reviews/{review_id}/decisions", other.model_dump(mode="json")
        )
        assert (conflict.status_code, conflict.json()["code"]) == (409, "review_conflict")


def test_api_description_covers_suspension_status_and_audit_routes(tmp_path):
    studio = Studio(tmp_path / "description.sqlite")
    try:
        rows = {
            (row["method"], row["path"]): row
            for row in create_app(studio).openapi()["x-eva-schema-audit"]["operations"]
        }
    finally:
        studio.close()
    expected = {
        ("POST", "/api/releases/{release_id}/quarantine"): "release_state",
        ("POST", "/api/releases/{release_id}/restore"): "release_state",
        ("GET", "/api/releases"): "status",
        ("GET", "/api/review-status"): "GET /api/reviews",
        ("GET", "/api/review-status/{review_id}"): "blocker",
        ("GET", "/api/audit"): "newest first",
        ("POST", "/api/reviews/{review_id}/decisions"): "release_inactive",
        ("POST", "/api/submissions"): "release_inactive",
    }
    for key, phrase in expected.items():
        row = rows[key]
        assert any(phrase in note for note in row["notes"]), (key, row["notes"])
    for key in list(expected)[:6]:
        assert rows[key]["response"] == "typed"
