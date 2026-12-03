"""Synthetic gateway and caller authentication must precede current business authorization."""

import json
import logging
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from support import Clock, acr_body, dsr_body

from eva_force.contracts.auth import (
    PUBLIC_AUDIENCE,
    WORKER_AUDIENCE,
    GatewayIdentity,
    WorkerIdentity,
)
from eva_force.contracts.types import Principal
from eva_force.fixture import ANALYST, REVIEWER, demo_fixture
from eva_force.trusted.api import create_app
from eva_force.trusted.auth import GATEWAY_HEADER


@pytest.mark.parametrize(
    "fault",
    [
        "missing-caller",
        "missing-gateway",
        "forged-gateway",
        "forwarded-user-only",
        "gateway-audience",
        "gateway-name",
        "caller-audience",
        "caller-kind",
        "issuer",
        "expired",
        "future",
        "revoked",
        "duplicate-caller",
        "duplicate-gateway",
    ],
)
def test_public_authentication_cannot_be_supplied_by_forwarded_headers(tmp_path, fault):
    fixture = demo_fixture(tmp_path / "db")
    valid = fixture.public_headers(ANALYST)
    headers = {**valid, "Idempotency-Key": "auth-case"}
    caller = fixture.tokens.verify(valid["Authorization"].split(" ", 1)[1])
    gateway = fixture.tokens.verify(valid[GATEWAY_HEADER].split(" ", 1)[1])
    target, claims, changes = "Authorization", caller, {}
    if fault == "missing-caller":
        headers.pop("Authorization")
    elif fault == "missing-gateway":
        headers.pop(GATEWAY_HEADER)
    elif fault == "forged-gateway":
        headers[GATEWAY_HEADER] = "Bearer forged"
    elif fault == "forwarded-user-only":
        headers = {
            "X-Forwarded-User": ANALYST.user,
            "X-Forwarded-App": ANALYST.app,
            "Idempotency-Key": "spoof",
        }
    elif fault == "gateway-audience":
        target, claims, changes = GATEWAY_HEADER, gateway, {"audience": PUBLIC_AUDIENCE}
    elif fault == "gateway-name":
        target, claims, changes = (
            GATEWAY_HEADER,
            gateway,
            {"identity": GatewayIdentity(gateway_id="unapproved-gateway")},
        )
    elif fault == "caller-audience":
        changes = {"audience": WORKER_AUDIENCE}
    elif fault == "caller-kind":
        changes = {"identity": WorkerIdentity(run_id="fake", epoch=1, actions=("read",))}
    elif fault == "issuer":
        changes = {"issuer": "untrusted"}
    elif fault == "expired":
        changes = {"expires_at": fixture.runtime.clock()}
    elif fault == "future":
        changes = {"not_before": fixture.runtime.clock() + timedelta(seconds=1)}
    elif fault == "revoked":
        fixture.tokens.revoke(SecretStr(headers["Authorization"].split(" ", 1)[1]))
    if changes:
        token = fixture.tokens.issue(claims.model_copy(update=changes))
        headers[target] = f"Bearer {token.get_secret_value()}"
    if fault.startswith("duplicate-"):
        name = "Authorization" if fault == "duplicate-caller" else GATEWAY_HEADER
        headers = [*headers.items(), (name, headers[name])]
    with TestClient(fixture.app) as client:
        denied = client.post("/v1/runs", json=dsr_body(), headers=headers)
        assert denied.status_code == 401
        assert denied.json() == {"detail": "authentication_required"}
        assert fixture.store.count("runs") == 0
        assert fixture.source.reads == []
        control = client.post(
            "/v1/runs",
            json=dsr_body(),
            headers={**fixture.public_headers(ANALYST), "Idempotency-Key": "control"},
        )
        assert control.status_code == 202


def test_valid_credentials_do_not_override_current_caller_or_reviewer_grants(tmp_path):
    fixture = demo_fixture(tmp_path / "db")
    with TestClient(fixture.app) as client:
        headers = fixture.public_headers(ANALYST)
        accepted = client.post(
            "/v1/runs", json=acr_body(), headers={**headers, "Idempotency-Key": "review"}
        )
        assert accepted.status_code == 202
        assert fixture.run_one_pending()
        run_id = accepted.json()["runId"]
        packet_path = f"/v1/proposals/{run_id}/review-packets/1"
        packet = client.get(packet_path, headers=fixture.public_headers(REVIEWER))
        assert packet.status_code == 200
        spoofed = {
            **headers,
            "X-Forwarded-User": REVIEWER.user,
            "X-Forwarded-App": REVIEWER.app,
            "X-Role": "reviewer",
        }
        assert client.get(packet_path, headers=spoofed).status_code == 403
        for principal in (
            Principal(app="OTHER", user=ANALYST.user),
            Principal(app="DEMO", user="outsider"),
        ):
            assert (
                client.get(
                    accepted.json()["statusUrl"], headers=fixture.public_headers(principal)
                ).status_code
                == 403
            )
        fixture.runtime.revoke(ANALYST, "DEMO-BUSINESS", "A", "view")
        assert client.get(accepted.json()["statusUrl"], headers=headers).status_code == 403
        assert fixture.store.count("decisions") == 0
        assert len(fixture.source.reads) == 1


def test_real_time_checks_apply_to_each_public_request(tmp_path):
    clock = Clock()
    fixture = demo_fixture(tmp_path / "db", clock=clock)
    headers = fixture.public_headers(ANALYST)
    with TestClient(fixture.app) as client:
        accepted = client.post(
            "/v1/runs", json=dsr_body(), headers={**headers, "Idempotency-Key": "time"}
        )
        assert accepted.status_code == 202
        assert fixture.run_one_pending()
        clock.advance(300)
        assert client.get(accepted.json()["statusUrl"], headers=headers).status_code == 401
        assert (
            client.get(
                accepted.json()["statusUrl"], headers=fixture.public_headers(ANALYST)
            ).status_code
            == 200
        )
    assert len(fixture.source.reads) == 1


def test_public_api_without_a_verifier_does_not_trust_headers(tmp_path):
    fixture = demo_fixture(tmp_path / "db")
    with TestClient(create_app(fixture.runtime)) as client:
        response = client.post(
            "/v1/runs",
            json=dsr_body(),
            headers={**fixture.public_headers(ANALYST), "Idempotency-Key": "no-verifier"},
        )
    assert response.status_code == 401
    assert fixture.store.count("runs") == 0


def test_authenticated_reviewer_decides_only_the_packet_they_received(tmp_path):
    fixture = demo_fixture(tmp_path / "db")
    analyst = fixture.public_headers(ANALYST)
    reviewer = fixture.public_headers(REVIEWER)
    with TestClient(fixture.app) as client:
        accepted = client.post(
            "/v1/runs", json=acr_body(), headers={**analyst, "Idempotency-Key": "review-case"}
        )
        assert accepted.status_code == 202
        assert fixture.run_one_pending()
        run_id = accepted.json()["runId"]
        packet = client.get(f"/v1/proposals/{run_id}/review-packets/1", headers=reviewer)
        assert packet.status_code == 200
        decision = {
            "packetVersion": 1,
            "servedDigest": packet.json()["servedDigest"],
            "action": "approve",
            "reason": "Synthetic exact packet",
            "idempotencyKey": "decision",
        }
        path = f"/v1/proposals/{run_id}/decisions"
        assert client.post(path, json=decision, headers=analyst).status_code == 403
        valid = client.post(path, json=decision, headers=reviewer)
        assert valid.status_code == 200
        assert valid.json()["approvalState"] == "approved"
        assert client.post(path, json=decision, headers=reviewer).json()["existing"]
    assert fixture.store.count("decisions") == 1
    assert len(fixture.source.reads) == 1


@pytest.mark.parametrize("surface", ["public", "worker"])
def test_verifier_outage_fails_closed_without_disclosing_credentials(
    tmp_path, caplog, capsys, surface
):
    caplog.set_level(logging.DEBUG)
    fixture = demo_fixture(tmp_path / "db")
    canary = "PRIVATE_AUTH_ERROR_CANARY"

    class FailedVerifier:
        def verify(self, token):
            raise RuntimeError(f"{canary}:{token}")

    fixture.authentication.verifier = FailedVerifier()
    app = fixture.app if surface == "public" else fixture.worker_app
    headers = {
        "Authorization": "Bearer synthetic-credential-canary",
        GATEWAY_HEADER: "Bearer synthetic-gateway-canary",
        "Idempotency-Key": "outage",
    }
    path = "/v1/runs" if surface == "public" else "/private/v1/runs/unknown/read"
    with TestClient(app) as client:
        response = client.post(
            path,
            headers=headers,
            json=dsr_body()
            if surface == "public"
            else {"operation": "dsr.read.v1", "logicalKey": "one"},
        )
    assert response.status_code == 503
    assert response.json() == {"detail": "authentication_unavailable"}
    captured = capsys.readouterr()
    observed = (
        response.text
        + caplog.text
        + captured.out
        + captured.err
        + json.dumps([record.__dict__ for record in caplog.records], default=repr)
    )
    for marker in (canary, "synthetic-credential-canary", "synthetic-gateway-canary"):
        assert marker not in observed
    assert fixture.store.count("runs") == 0 and fixture.source.reads == []
