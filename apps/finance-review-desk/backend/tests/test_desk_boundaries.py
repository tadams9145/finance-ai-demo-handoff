"""Focused boundary and local transaction checks without network services."""

import json
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest
from eva_workflow_sdk import BoundWorkflow, Client, DecisionRequest, ReleaseContract
from eva_workflow_sdk.contracts import digest
from fastapi.testclient import TestClient
from finance_desk.app import create_app
from finance_desk.storage import Store
from finance_desk.web import DeskError

from examples.finance_review.catalog import operations, queue_records, workflow

_RELEASE_ID = "rel_" + "1" * 24
_COOKIE = "finance_desk_session"


def contract() -> ReleaseContract:
    material = {
        "spec": workflow().model_dump(),
        "team": "lab",
        "operations": {operation.id: operation.model_dump() for operation in operations()},
    }
    return ReleaseContract.model_validate(
        {
            "schema_version": 1,
            "release": {
                "id": _RELEASE_ID,
                "workflow_id": "finance-acr-review",
                "version": 1,
                "material": material,
                "digest": digest(material),
                "created_at": "2026-11-13T00:00:00+00:00",
            },
        }
    )


class Response:
    def __init__(self, body: dict[str, Any], status: int = 200):
        self.body = body
        self.status_code = status

    def json(self) -> dict[str, Any]:
        return self.body


class Transport:
    def __init__(self) -> None:
        self.csrf = "bootstrap"
        self.allowed = True
        self.permissions = ["read", "submit"]
        self.calls: list[tuple[str, str]] = []

    def request(
        self,
        method: str,
        url: str,
        *,
        json: Any,
        headers: dict[str, str],
        follow_redirects: bool,
    ) -> Response:
        assert not follow_redirects
        self.calls.append((method, url))
        if (method, url) == ("GET", "/api/session"):
            return Response(
                {
                    "subject": "author",
                    "team": "lab",
                    "csrf": self.csrf,
                    "permissions": self.permissions,
                }
            )
        if (method, url) == ("POST", "/api/session/identity"):
            assert headers["x-studio-csrf"] == self.csrf
            if json["access_code"] != "local_fixture_code":
                return Response(
                    {"code": "fixture_sign_in_denied", "message": json["access_code"]}, 403
                )
            self.csrf = "explicit_fixture_session"
            return Response({"csrf": self.csrf})
        assert (method, url) == ("GET", "/api/capabilities")
        if self.allowed:
            return Response({})
        return Response({"code": "permission_denied"}, 403)


@pytest.fixture
def browser(tmp_path: Path) -> Iterator[tuple[TestClient, list[Transport]]]:
    clients: list[Transport] = []
    release = contract()

    def client_factory() -> Client:
        transport = Transport()
        clients.append(transport)
        return Client(transport)

    app = create_app(
        client_factory=client_factory,
        bind_workflow=lambda client: BoundWorkflow(client, release),
        release_contract=release,
        queue_records=queue_records(),
        db_path=tmp_path / "desk.sqlite",
        origin="http://testserver",
    )
    with TestClient(app) as client:
        yield client, clients


def sign_in(browser: TestClient) -> dict[str, str]:
    csrf = browser.get("/desk/session").json()["csrf"]
    result = browser.post(
        "/desk/session/identity",
        json={"access_code": "local_fixture_code"},
        headers={"x-desk-csrf": csrf},
    )
    assert result.status_code == 200
    return {"x-desk-csrf": result.json()["csrf"]}


def test_unsigned_and_replaced_same_author_session_fail_closed(
    browser: tuple[TestClient, list[Transport]],
) -> None:
    client, transports = browser
    session = client.get("/desk/session")
    assert session.json()["authenticated"] is False
    assert "HttpOnly" in session.headers["set-cookie"]
    assert "SameSite=strict" in session.headers["set-cookie"]
    assert client.get("/desk/assessments").status_code == 401
    assert transports == []
    unsigned_cookie = client.cookies.get(_COOKIE)
    unsigned_csrf = session.json()["csrf"]
    signed_csrf = sign_in(client)["x-desk-csrf"]
    assert client.cookies.get(_COOKIE) != unsigned_cookie
    assert signed_csrf != unsigned_csrf
    assert client.get("/desk/assessments").status_code == 200

    # A replacement default author has the same team and subject as this signed-in author.
    transports[0].csrf = "another_default_author_csrf"
    expired = client.get("/desk/assessments")
    assert expired.status_code == 401
    assert expired.json()["error"]["code"] == "session_expired"
    assert transports[0].calls[-1] == ("GET", "/api/session")
    assert client.get("/desk/session").json()["authenticated"] is False


def test_live_authority_revocation_and_security_boundary(
    browser: tuple[TestClient, list[Transport]],
) -> None:
    client, transports = browser
    headers = sign_in(client)
    assert client.post("/desk/assessments", json={}).status_code == 422
    assert (
        client.post("/desk/assessments/x/replay", headers={"x-desk-csrf": "stale"}).json()["error"][
            "code"
        ]
        == "csrf_denied"
    )
    assert (
        client.get("/desk/assessments", headers={"Origin": "http://elsewhere.invalid"}).json()[
            "error"
        ]["code"]
        == "origin_denied"
    )
    for raw in (b'{"x":1,"x":2}', b'{"x":NaN}', b'{"x":1e999}', b'["fixture-secret"]'):
        response = client.post(
            "/desk/assessments",
            headers={**headers, "content-type": "application/json"},
            content=raw,
        )
        assert response.status_code == 422
        assert raw.decode() not in response.text
    response = client.post(
        "/desk/assessments",
        headers={**headers, "content-type": "application/json"},
        content=json.dumps({"data": "a" * 8192}),
    )
    assert response.status_code == 413
    transports[0].allowed = False
    assert client.get("/desk/assessments").status_code == 403
    assert client.get("/desk/session").json()["authenticated"] is False


def test_sign_in_denial_redacts_the_submitted_code(
    browser: tuple[TestClient, list[Transport]],
) -> None:
    client, _ = browser
    csrf = client.get("/desk/session").json()["csrf"]
    denied = client.post(
        "/desk/session/identity",
        headers={"x-desk-csrf": csrf},
        json={"access_code": "unverified_fixture_code"},
    )
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "fixture_sign_in_denied"
    assert "unverified_fixture_code" not in denied.text
    assert client.get("/desk/session").json()["authenticated"] is False


def test_uncertain_decision_blocks_new_key_after_restart(tmp_path: Path) -> None:
    path = tmp_path / "desk.sqlite"
    digest_value = "1" * 64
    store = Store(path, _RELEASE_ID, digest_value)
    row, created = store.prepare("lab", "author", "desk-original", {}, None)
    assert created
    original = DecisionRequest(
        packet_digest=digest_value,
        decision="approve",
        reason="Original",
        idempotency_key="desk-decision-original",
    )
    assert store.prepare_decision(row, "review", "reviewer", original)["intent_state"] == "prepared"
    store.decision_outcome(row["id"], original.idempotency_key, "unknown", {"code": "unverified"})
    reopened = Store(path, _RELEASE_ID, digest_value)
    changed = original.model_copy(update={"idempotency_key": "desk-decision-changed"})
    with pytest.raises(DeskError, match="Recover the original"):
        reopened.prepare_decision(row, "review", "reviewer", changed)
    recovered = reopened.prepare_decision(row, "review", "reviewer", original)
    assert (recovered["intent_state"], recovered["reason"]) == ("unknown", "Original")
    with pytest.raises(ValueError, match="pinned"):
        Store(path, _RELEASE_ID, "2" * 64)


def test_concurrent_handoffs_commit_once(tmp_path: Path) -> None:
    store = Store(tmp_path / "desk.sqlite", _RELEASE_ID, "1" * 64)
    row, _ = store.prepare("lab", "author", "desk-submit", {}, None)
    store.run_outcome(row, "accepted", None, "run")
    accepted = store.get("lab", row["id"])
    assert accepted is not None

    def save(value: int) -> None:
        store.save_handoff(accepted, {"value": value})

    with ThreadPoolExecutor(max_workers=4) as threads:
        list(threads.map(save, range(8)))
    first = store.view(accepted)["handoff"]
    assert 0 <= first["value"] < 8
    save(99)
    assert store.view(accepted)["handoff"] == first
