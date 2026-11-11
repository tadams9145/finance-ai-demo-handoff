"""Exercise the private HTTP boundary with synthetic credentials and no socket transport."""

import json
import logging
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from support import Clock, acr_body, dsr_body, submit, view

from eva_force.contracts.auth import CallerIdentity
from eva_force.contracts.operations import CapabilityDenied, ReadRequest
from eva_force.fixture import ANALYST, Fixture, InProcessTransport, demo_fixture
from eva_force.sdk.worker import WorkerClient


def worker_claim(fixture, *, key="private-case", body=None):
    with TestClient(fixture.app) as client:
        accepted = client.post(
            "/v1/runs",
            json=body or dsr_body(),
            headers={**fixture.public_headers(ANALYST), "Idempotency-Key": key},
        )
    assert accepted.status_code == 202
    run_id = accepted.json()["runId"]
    attempt = fixture.runtime.claim_attempt()
    assert attempt and attempt.run_id == run_id
    return attempt, fixture.worker_credential(attempt)


def authorization(token):
    return {"Authorization": f"Bearer {token.get_secret_value()}"}


def read_body(operation="dsr.read.v1", **extra):
    return {"operation": operation, "logicalKey": "bound-read", **extra}


def read(client, attempt, token, **extra):
    return client.post(
        f"/private/v1/runs/{attempt.run_id}/read",
        headers=authorization(token),
        json=read_body(**extra),
    )


@pytest.mark.parametrize(
    "workflow,amount,approval", [("dsr", "97.50", "not_required"), ("acr", "12.00", "pending")]
)
def test_private_worker_api_drives_existing_graphs(
    tmp_path, forbid_network, monkeypatch, workflow, amount, approval
):
    fixture = demo_fixture(tmp_path / "ledger.sqlite")
    paths = []
    original = InProcessTransport.request

    def observed(self, method, path, **kwargs):
        paths.append(path)
        return original(self, method, path, **kwargs)

    monkeypatch.setattr(InProcessTransport, "request", observed)
    with TestClient(fixture.app) as client:
        headers = fixture.public_headers(ANALYST)
        accepted = client.post(
            "/v1/runs",
            json=dsr_body() if workflow == "dsr" else acr_body(),
            headers={**headers, "Idempotency-Key": "http-worker"},
        )
        assert accepted.status_code == 202
        assert fixture.run_one_pending()
        saved = client.get(accepted.json()["statusUrl"], headers=headers)
    assert saved.status_code == 200
    assert saved.json()["result"]["amount"] == amount
    assert saved.json()["approvalState"] == approval
    prefix = f"/private/v1/runs/{accepted.json()['runId']}"
    assert paths == [f"{prefix}/{action}" for action in ("read", "calculate", "publish")]
    assert fixture.store.count("receipts") == fixture.store.count("results") == 1
    assert len(fixture.source.reads) == 1
    assert forbid_network == []


@pytest.mark.parametrize(
    "fault",
    [
        "missing",
        "forged",
        "tampered",
        "issuer",
        "audience",
        "kind",
        "expired",
        "not-yet-valid",
        "revoked",
        "duplicate",
        "oversized",
        "query-token",
    ],
)
def test_worker_authentication_denies_before_source_or_state_access(tmp_path, fault):
    fixture = demo_fixture(tmp_path / "db")
    attempt, valid = worker_claim(fixture)
    claims = fixture.tokens.verify(valid.get_secret_value())
    changes = {
        "issuer": {"issuer": "untrusted"},
        "audience": {"audience": "eva-public"},
        "kind": {"identity": CallerIdentity(principal=ANALYST)},
        "expired": {"expires_at": fixture.runtime.clock()},
        "not-yet-valid": {"not_before": fixture.runtime.clock() + timedelta(seconds=1)},
    }
    rejected = fixture.tokens.issue(claims.model_copy(update=changes.get(fault, {})))
    headers = authorization(rejected)
    path = f"/private/v1/runs/{attempt.run_id}/read"
    if fault in ("missing", "query-token"):
        headers = {}
    if fault == "forged":
        headers = {"Authorization": "Bearer fake-token"}
    if fault == "tampered":
        headers["Authorization"] += "x"
    if fault == "oversized":
        headers = {"Authorization": "Bearer " + "a" * 5000}
    if fault == "revoked":
        fixture.tokens.revoke(rejected)
    if fault == "duplicate":
        headers = [("Authorization", headers["Authorization"])] * 2
    if fault == "query-token":
        # Credentials in URLs must never grant authority. Use a nonsecret marker in the URL.
        path += "?access_token=fake-token"
    with TestClient(fixture.worker_app) as client:
        denied = client.post(path, json=read_body(), headers=headers)
        assert denied.status_code == 401
        assert denied.json() == {"detail": "authentication_required"}
        assert fixture.source.reads == []
        assert fixture.store.count("invocations") == fixture.store.count("results") == 0
        assert view(fixture, attempt.run_id)["lifecycle"] == "running"
        assert read(client, attempt, valid).status_code == 200
    assert len(fixture.source.reads) == 1


def test_worker_credential_cannot_target_a_different_or_unknown_run(tmp_path):
    fixture = demo_fixture(tmp_path / "db")
    first, first_token = worker_claim(fixture, key="first")
    second, second_token = worker_claim(fixture, key="second")
    with TestClient(fixture.worker_app) as client:
        for target in (second.run_id, "unknown-run"):
            denied = client.post(
                f"/private/v1/runs/{target}/read",
                json=read_body(),
                headers=authorization(first_token),
            )
            assert denied.status_code == 403
            assert denied.json() == {"detail": "access_denied"}
        assert fixture.source.reads == []
        assert view(fixture, second.run_id)["lifecycle"] == "running"
        assert read(client, first, first_token).status_code == 200
        assert read(client, second, second_token).status_code == 200


def test_worker_action_scope_cannot_be_widened_by_body_fields(tmp_path):
    fixture = demo_fixture(tmp_path / "db")
    attempt, full = worker_claim(fixture)
    claims = fixture.tokens.verify(full.get_secret_value())
    limited = fixture.tokens.issue(
        claims.model_copy(
            update={"identity": claims.identity.model_copy(update={"actions": ("read",)})}
        )
    )
    with TestClient(fixture.worker_app) as client:
        reference = read(client, attempt, limited).json()["receiptRef"]
        denied = client.post(
            f"/private/v1/runs/{attempt.run_id}/calculate",
            json={"receiptRef": reference},
            headers=authorization(limited),
        )
        assert denied.status_code == 403
        assert fixture.store.count("candidates") == 0
        for field, value in (
            ("actions", ["publish"]),
            ("epoch", attempt.epoch),
            ("principal", {"user": "admin"}),
            ("sql", "SELECT * FROM B"),
            ("runId", "other"),
            ("destination", "https://unapproved.invalid"),
        ):
            malformed = read(client, attempt, full, **{field: value})
            assert malformed.status_code == 422
            assert malformed.json() == {"detail": "invalid_request"}
        worker = WorkerClient(InProcessTransport(client), attempt.run_id, full)
        worker.calculate(reference)
        worker.publish()
    assert view(fixture, attempt.run_id)["result"]["amount"] == "97.50"
    assert len(fixture.source.reads) == 1


@pytest.mark.parametrize("action", ["calculate", "publish"])
def test_out_of_phase_worker_operation_is_denied_by_runtime(tmp_path, action):
    fixture = demo_fixture(tmp_path / "db")
    attempt, token = worker_claim(fixture)
    with TestClient(fixture.worker_app) as client:
        response = client.post(
            f"/private/v1/runs/{attempt.run_id}/{action}",
            headers=authorization(token),
            json={"receiptRef": "forged"} if action == "calculate" else {},
        )
    assert response.status_code == 403
    report = view(fixture, attempt.run_id)
    assert report["lifecycle"] == "blocked" and report["result"] is None
    assert fixture.source.reads == []
    control = submit(fixture, key="permitted")
    assert fixture.run_one_pending()
    assert view(fixture, control)["result"]["amount"] == "97.50"


def test_acr_substituted_agreement_is_blocked_before_dispatch(tmp_path):
    fixture = demo_fixture(tmp_path / "db")
    attempt, token = worker_claim(fixture, body=acr_body())
    with TestClient(fixture.worker_app) as client:
        response = read(client, attempt, token, operation="acr.read.v1", subject="B")
    assert response.status_code == 403
    assert fixture.source.reads == []
    assert view(fixture, attempt.run_id)["result"] is None
    assert fixture.store.count("decisions") == 0
    control = submit(fixture, body=acr_body(), key="allowed-A")
    assert fixture.run_one_pending()
    assert view(fixture, control)["result"]["subject"] == "A"
    assert [item[1] for item in fixture.source.reads] == ["A"]


def test_cross_run_receipt_fails_and_legitimate_replays_reuse_saved_effects(tmp_path):
    fixture = demo_fixture(tmp_path / "db")
    first, first_token = worker_claim(fixture, key="first")
    second, second_token = worker_claim(fixture, key="second")
    with TestClient(fixture.worker_app) as client:
        a = WorkerClient(InProcessTransport(client), first.run_id, first_token)
        b = WorkerClient(InProcessTransport(client), second.run_id, second_token)
        request = ReadRequest(operation="dsr.read.v1", logical_key="bound-read")
        receipt = a.read(request)
        assert a.read(request) == receipt
        with pytest.raises(CapabilityDenied):
            b.calculate(receipt)
        a.calculate(receipt)
        a.calculate(receipt)
        a.publish()
        a.publish()
    assert view(fixture, second.run_id)["result"] is None
    assert view(fixture, first.run_id)["events"].count("calculated") == 1
    assert fixture.store.count("receipts") == fixture.store.count("results") == 1
    assert len(fixture.source.reads) == 1


def test_runtime_fences_stale_epoch_even_with_unexpired_credential(tmp_path):
    clock = Clock()
    fixture = demo_fixture(tmp_path / "db", clock=clock)
    attempt, token = worker_claim(fixture)
    claims = fixture.tokens.verify(token.get_secret_value())
    extended = fixture.tokens.issue(
        claims.model_copy(update={"expires_at": clock() + timedelta(hours=1)})
    )
    clock.advance(fixture.runtime.profile.lease_seconds + 1)
    replacement = fixture.runtime.claim_attempt()
    assert (
        replacement and replacement.run_id == attempt.run_id and replacement.epoch > attempt.epoch
    )
    with TestClient(fixture.worker_app) as client:
        assert read(client, attempt, extended).status_code == 403
        assert fixture.source.reads == []
        assert view(fixture, attempt.run_id)["lifecycle"] == "running"
    with fixture.worker_session(replacement) as worker:
        worker.calculate(
            worker.read(ReadRequest(operation="dsr.read.v1", logical_key="bound-read"))
        )
        worker.publish()
    assert view(fixture, attempt.run_id)["result"]["amount"] == "97.50"


@pytest.mark.parametrize("change", ["grant", "application", "release", "cancel"])
def test_current_authority_overrides_previously_issued_worker_token(tmp_path, change):
    fixture = demo_fixture(tmp_path / "db")
    attempt, token = worker_claim(fixture)
    if change == "grant":
        fixture.runtime.revoke(ANALYST, "DEMO-BUSINESS", "DEMO-DSR", "start")
        fixture.runtime.grant(ANALYST, "DEMO-BUSINESS", "DEMO-DSR", "start")
    elif change == "application":
        fixture.runtime.revoke_app(ANALYST.app)
        fixture.runtime.enroll(ANALYST.app)
    elif change == "release":
        fixture.runtime.quarantine_release(fixture.runtime.profile.release_id)
        fixture.runtime.restore_release(fixture.runtime.profile.release_id)
    else:
        fixture.runtime.cancel(ANALYST, attempt.run_id)
    with TestClient(fixture.worker_app) as client:
        assert read(client, attempt, token).status_code == 403
    assert fixture.source.reads == []
    control = submit(fixture, key="new-authorized-run")
    assert fixture.run_one_pending()
    assert view(fixture, control)["result"]["amount"] == "97.50"


def test_worker_credentials_cannot_reach_public_review_admin_or_issuer_routes(tmp_path):
    fixture = demo_fixture(tmp_path / "db")
    attempt, token = worker_claim(fixture)
    with TestClient(fixture.worker_app) as private, TestClient(fixture.app) as public:
        for path in (
            "/v1/runs",
            f"/v1/proposals/{attempt.run_id}/decisions",
            "/admin/releases",
            "/tokens",
            "/proxy",
            "/openapi.json",
        ):
            assert private.post(path, json={}, headers=authorization(token)).status_code == 404
        assert (
            public.post(
                f"/private/v1/runs/{attempt.run_id}/read",
                json=read_body(),
                headers=authorization(token),
            ).status_code
            == 404
        )
        headers = {**fixture.public_headers(ANALYST), **authorization(token)}
        assert public.get(f"/v1/runs/{attempt.run_id}", headers=headers).status_code == 401
        assert read(private, attempt, token).status_code == 200
    assert fixture.store.count("decisions") == 0


def test_reopening_fixture_drops_session_credentials_and_preserves_durable_fencing(tmp_path):
    clock = Clock()
    path = tmp_path / "db"
    fixture = demo_fixture(path, clock=clock)
    attempt, token = worker_claim(fixture)
    reopened = Fixture(path, clock=clock)
    with TestClient(reopened.worker_app) as client:
        assert read(client, attempt, token).status_code == 401
    assert reopened.store.count("runs") == 1
    assert reopened.source.reads == []
    clock.advance(reopened.runtime.profile.lease_seconds + 1)
    assert reopened.run_one_pending()
    assert view(reopened, attempt.run_id)["result"]["amount"] == "97.50"


def test_worker_session_revokes_credential_when_execution_scope_ends(tmp_path, monkeypatch):
    fixture = demo_fixture(tmp_path / "db")
    attempt, _ = worker_claim(fixture)
    issued = []
    original = fixture.worker_credential

    def capture(claim):
        token = original(claim)
        issued.append(token)
        return token

    monkeypatch.setattr(fixture, "worker_credential", capture)
    with pytest.raises(RuntimeError), fixture.worker_session(attempt):
        raise RuntimeError("synthetic worker failure")
    with TestClient(fixture.worker_app) as client:
        assert read(client, attempt, issued[0]).status_code == 401


def test_lost_http_reply_does_not_trigger_a_second_source_read(tmp_path):
    fixture = demo_fixture(tmp_path / "db")
    attempt, token = worker_claim(fixture)
    with TestClient(fixture.worker_app) as client:
        direct = InProcessTransport(client)

        class LostReply:
            calls = 0

            def request(self, *args, **kwargs):
                self.calls += 1
                direct.request(*args, **kwargs)
                raise TimeoutError("synthetic lost reply")

        lossy = LostReply()
        worker = WorkerClient(lossy, attempt.run_id, token)
        request = ReadRequest(operation="dsr.read.v1", logical_key="bound-read")
        with pytest.raises(CapabilityDenied, match="transport_unavailable"):
            worker.read(request)
        assert lossy.calls == len(fixture.source.reads) == 1
        recovered = WorkerClient(direct, attempt.run_id, token)
        recovered.calculate(recovered.read(request))
        recovered.publish()
    assert fixture.store.count("results") == fixture.store.count("receipts") == 1
    assert len(fixture.source.reads) == 1


@pytest.mark.parametrize("failure", ["connector", "store", "response"])
def test_private_failures_do_not_leak_credentials_or_source_payloads(
    tmp_path, caplog, capsys, monkeypatch, failure
):
    caplog.set_level(logging.DEBUG)
    fixture = demo_fixture(tmp_path / "db")
    attempt, token = worker_claim(fixture)
    canary = "PRIVATE_SOURCE_FAILURE_CANARY"

    def broken(*_args):
        raise RuntimeError(canary)

    if failure == "connector":
        monkeypatch.setattr(fixture.runtime.source, "read", broken)
    elif failure == "store":
        monkeypatch.setattr(fixture.runtime, "read", broken)
    else:
        monkeypatch.setattr(fixture.runtime, "read", lambda *_args: {"private": canary})
    with TestClient(fixture.worker_app) as client:
        response = read(client, attempt, token)
    assert response.status_code == (403 if failure == "connector" else 503)
    captured = capsys.readouterr()
    observed = (
        response.text
        + caplog.text
        + captured.out
        + captured.err
        + json.dumps([record.__dict__ for record in caplog.records], default=repr)
    )
    assert canary not in observed
    assert token.get_secret_value() not in observed
    assert fixture.store.count("results") == 0
