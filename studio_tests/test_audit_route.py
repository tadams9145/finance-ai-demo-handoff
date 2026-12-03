"""The security audit is readable, newest first, by anyone with read access to the workspace."""

from contextlib import ExitStack

from fastapi.testclient import TestClient

from studio_lab import governance
from studio_tests.test_release_suspension import supplier_release, workspace


def test_audit_lists_governance_actions_newest_first(tmp_path):
    with ExitStack() as stack:
        space = workspace(tmp_path, stack, "audit")
        release_id, _ = supplier_release(space)
        space["release-owner"].client.activate(release_id)
        space["release-owner"].client.quarantine(release_id)

        response = space["requester"].get("/api/audit")
        assert response.status_code == 200, response.text
        records = response.json()
        assert all(set(r) == {"actor", "action", "target", "digest", "time"} for r in records)
        recent = [(r["action"], r["actor"]) for r in records[:5]]
        assert recent[:3] == [
            ("quarantine", "release-owner"),
            ("activate", "release-owner"),
            ("publish", "developer"),
        ]
        assert set(recent[3:]) == {("approve", "release-owner")}
        assert {r["target"] for r in records[:3]} == {release_id}
        assert records[3]["target"] != records[4]["target"]

        limited = space["reviewer"].get("/api/audit?limit=2")
        assert limited.json() == records[:2]
        assert len(space["reviewer"].get("/api/audit?limit=100").json()) == len(records)
        for bad in ("0", "101", "many"):
            refused = space["reviewer"].get(f"/api/audit?limit={bad}")
            assert (refused.status_code, refused.json()["code"]) == (422, "invalid_request")

        space.studio.put("principal", "nobody", "lab", {"enabled": True, "permissions": []})
        app = space["reviewer"].http.app
        nobody = stack.enter_context(TestClient(app))
        token, _ = app.state.sessions.mint("lab", "nobody")
        nobody.cookies.set("studio_session", token)
        denied = nobody.get("/api/audit")
        assert (denied.status_code, denied.json()["code"]) == (403, "permission_denied")


def test_audit_is_scoped_to_the_callers_workspace(tmp_path):
    with ExitStack() as stack:
        space = workspace(tmp_path, stack, "scoped")
        release_id, _ = supplier_release(space)
        governance.audit(space.studio, "other", "publisher", "activate", "rel_other", "0" * 64)
        space.studio.db.commit()
        targets = {r["target"] for r in space["requester"].get("/api/audit").json()}
        assert "rel_other" not in targets and release_id in targets


def test_audit_returns_exactly_the_newest_records_up_to_the_limit(tmp_path):
    with ExitStack() as stack:
        space = workspace(tmp_path, stack, "many")
        existing = len(space.studio.items("security_audit", "lab", 1000))
        with space.studio.lock, space.studio.db:
            for number in range(120):
                governance.audit(
                    space.studio,
                    "lab",
                    "release-owner",
                    "quarantine",
                    f"rel_{number:024x}",
                    f"{number:064x}",
                )
        newest = [f"rel_{number:024x}" for number in reversed(range(120))]
        assert existing + 120 > 100

        default = space["reviewer"].get("/api/audit").json()
        assert [r["target"] for r in default] == newest[:50]
        widest = space["reviewer"].get("/api/audit?limit=100").json()
        assert [r["target"] for r in widest] == newest[:100]
        assert widest[:50] == default
