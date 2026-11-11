"""Independent probes of worker auth, effects and response handling."""

import sqlite3
from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager, contextmanager
from datetime import timedelta
from threading import Event
from traceback import TracebackException

import anyio
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from support import Clock, dsr_body

from eva_force.contracts.operations import CapabilityDenied, ReadRequest
from eva_force.contracts.worker import ReceiptReference
from eva_force.fixture import ANALYST, demo_fixture
from eva_force.sdk.client import TransportResponse
from eva_force.sdk.worker import WorkerClient
from eva_force.trusted.auth import GATEWAY_HEADER, AuthenticationFailure

READ = {"operation": "dsr.read.v1", "logicalKey": "bound-read"}
CANARY = "INDEPENDENT_RESPONSE_CANARY"


def claim(fixture, key="review"):
    headers = fixture.public_headers(ANALYST)
    with TestClient(fixture.app) as client:
        response = client.post(
            "/v1/runs", json=dsr_body(), headers={**headers, "Idempotency-Key": key}
        )
    assert response.status_code == 202, response.text
    attempt = fixture.runtime.claim_attempt()
    assert attempt is not None and attempt.run_id == response.json()["runId"]
    return attempt


def worker_headers(fixture, attempt):
    token = fixture.worker_credential(attempt)
    return token, {"Authorization": f"Bearer {token.get_secret_value()}"}


def private(attempt, action):
    return f"/private/v1/runs/{attempt.run_id}/{action}"


@pytest.mark.parametrize("authority", ["token-revoked", "token-expired", "grant-revoked"])
def test_lost_worker_authority_cannot_publish_after_authentication(
    tmp_path, monkeypatch, authority
):
    clock = Clock()
    fixture = demo_fixture(tmp_path / "db", clock=clock)
    attempt = claim(fixture)
    token, headers = worker_headers(fixture, attempt)
    if authority == "token-expired":
        claims = fixture.tokens.verify(token.get_secret_value())
        token = fixture.tokens.issue(
            claims.model_copy(update={"expires_at": clock() + timedelta(seconds=1)})
        )
        headers = {"Authorization": f"Bearer {token.get_secret_value()}"}
    entered, proceed = Event(), Event()
    original = fixture.runtime.publish

    def pause_after_auth(*args, **kwargs):
        entered.set()
        assert proceed.wait(5)
        return original(*args, **kwargs)

    with TestClient(fixture.worker_app) as client:
        receipt = client.post(private(attempt, "read"), json=READ, headers=headers)
        assert receipt.status_code == 200, receipt.text
        assert (
            client.post(
                private(attempt, "calculate"), json=receipt.json(), headers=headers
            ).status_code
            == 200
        )
        monkeypatch.setattr(fixture.runtime, "publish", pause_after_auth)
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending = pool.submit(
                client.post, private(attempt, "publish"), json={}, headers=headers
            )
            try:
                assert entered.wait(5)
                if authority == "token-revoked":
                    fixture.tokens.revoke(token)
                elif authority == "token-expired":
                    clock.advance(1)
                else:
                    fixture.runtime.revoke(ANALYST, "DEMO-BUSINESS", "DEMO-DSR", "start")
                    fixture.runtime.grant(ANALYST, "DEMO-BUSINESS", "DEMO-DSR", "start")
                if authority != "grant-revoked":
                    denied = client.post(private(attempt, "publish"), json={}, headers=headers)
                    assert denied.status_code == 401
            finally:
                proceed.set()
            response = pending.result(timeout=5)
    expected = 403 if authority == "grant-revoked" else 401
    assert (response.status_code, fixture.store.count("results")) == (expected, 0)


def test_private_body_rejects_duplicate_field_names_before_effect(tmp_path):
    fixture = demo_fixture(tmp_path / "db")
    attempt = claim(fixture)
    _, headers = worker_headers(fixture, attempt)
    with TestClient(fixture.worker_app) as client:
        response = client.post(
            private(attempt, "read"),
            headers={**headers, "Content-Type": "application/json"},
            content=b'{"operation":"acr.read.v1","operation":"dsr.read.v1","logicalKey":"bound-read"}',
        )
    assert (response.status_code, len(fixture.source.reads)) == (422, 0)


class Transport:
    def __init__(self, payload):
        self.payload = payload

    def request(self, *_args, **_kwargs):
        return TransportResponse(200, self.payload)


def test_sdk_does_not_accept_unvalidated_receipt_model():
    forged = ReceiptReference.model_construct(receipt_ref={"private": CANARY})
    worker = WorkerClient(Transport(forged), "run", SecretStr("review-token"))
    with pytest.raises(CapabilityDenied, match="invalid_response") as error:
        worker.read(ReadRequest(operation="dsr.read.v1", logical_key="bound-read"))
    assert error.value.__context__ is None


def test_sdk_bounds_exceptions_from_malformed_mapping():
    class UnreadablePayload(Mapping):
        def __getitem__(self, key):
            raise RuntimeError(CANARY)

        def __iter__(self):
            raise RuntimeError(CANARY)

        def __len__(self):
            raise RuntimeError(CANARY)

    worker = WorkerClient(Transport(UnreadablePayload()), "run", SecretStr("review-token"))
    with pytest.raises(CapabilityDenied, match="invalid_response") as error:
        worker.read(ReadRequest(operation="dsr.read.v1", logical_key="bound-read"))
    assert error.value.__context__ is None
    assert CANARY not in str(error.value)


def test_sdk_does_not_preserve_rejected_payload_in_traceback_locals():
    worker = WorkerClient(Transport({"receiptRef": {"private": CANARY}}), "run", SecretStr("token"))
    with pytest.raises(CapabilityDenied, match="invalid_response") as error:
        worker.read(ReadRequest(operation="dsr.read.v1", logical_key="bound-read"))
    traceback = TracebackException.from_exception(error.value, capture_locals=True)
    assert CANARY not in "".join(traceback.format())


def test_private_read_cannot_copy_live_bearer_to_durable_invocation(tmp_path):
    fixture = demo_fixture(tmp_path / "db")
    attempt = claim(fixture)
    token, headers = worker_headers(fixture, attempt)
    with TestClient(fixture.worker_app) as client:
        response = client.post(
            private(attempt, "read"),
            json={**READ, "logicalKey": token.get_secret_value()},
            headers=headers,
        )
    with fixture.store.transaction() as connection:
        persisted = connection.execute(
            "SELECT 1 FROM invocations WHERE logical_key=?", (token.get_secret_value(),)
        ).fetchone()
    assert persisted is None
    assert response.status_code == 422
    assert not fixture.source.reads


@pytest.mark.parametrize("authority", ["valid", "token-revoked", "grant-revoked"])
def test_inflight_private_read_respects_current_authority(tmp_path, monkeypatch, authority):
    fixture = demo_fixture(tmp_path / "db")
    attempt = claim(fixture)
    token, headers = worker_headers(fixture, attempt)
    dispatched, proceed, duplicate_joined = Event(), Event(), Event()
    original_source = fixture.source.read
    original_broker = fixture.runtime.broker.read

    def pause_source(*args, **kwargs):
        record = original_source(*args, **kwargs)
        dispatched.set()
        assert proceed.wait(5)
        return record

    def watch_join(*args, **kwargs):
        try:
            return original_broker(*args, **kwargs)
        except CapabilityDenied as error:
            if error.code == "invocation_pending":
                duplicate_joined.set()
            raise

    monkeypatch.setattr(fixture.source, "read", pause_source)
    monkeypatch.setattr(fixture.runtime.broker, "read", watch_join)
    with TestClient(fixture.worker_app) as client, ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(client.post, private(attempt, "read"), json=READ, headers=headers)
        second = None
        try:
            assert dispatched.wait(5)
            if authority == "valid":
                second = pool.submit(
                    client.post, private(attempt, "read"), json=READ, headers=headers
                )
                assert duplicate_joined.wait(5)
            elif authority == "token-revoked":
                fixture.tokens.revoke(token)
            else:
                fixture.runtime.revoke(ANALYST, "DEMO-BUSINESS", "DEMO-DSR", "start")
        finally:
            proceed.set()
        response = first.result(timeout=5)
        if second is not None:
            joined = second.result(timeout=5)
            assert (joined.status_code, joined.json()) == (200, response.json())
    expected_status = {"valid": 200, "token-revoked": 401, "grant-revoked": 403}[authority]
    assert (response.status_code, fixture.store.count("receipts")) == (
        expected_status,
        int(authority == "valid"),
    )
    assert fixture.store.count("invocations") == len(fixture.source.reads) == 1
    assert fixture.store.count("results") == 0


def test_worker_credential_is_revoked_before_session_transport_shutdown(tmp_path, monkeypatch):
    fixture = demo_fixture(tmp_path / "db")
    attempt = claim(fixture)
    token, headers = worker_headers(fixture, attempt)
    shutting_down, proceed = Event(), Event()

    @asynccontextmanager
    async def pause_shutdown(_app):
        try:
            yield
        finally:
            shutting_down.set()
            assert await anyio.to_thread.run_sync(proceed.wait, 5)

    def finish_worker_session():
        with fixture.worker_session(attempt):
            pass

    monkeypatch.setattr(fixture, "worker_credential", lambda _attempt: token)
    monkeypatch.setattr(fixture.worker_app.router, "lifespan_context", pause_shutdown)
    with ThreadPoolExecutor(max_workers=1) as pool:
        session = pool.submit(finish_worker_session)
        try:
            assert shutting_down.wait(5)
            client = TestClient(fixture.worker_app)
            try:
                response = client.post(private(attempt, "read"), json=READ, headers=headers)
            finally:
                client.close()
        finally:
            proceed.set()
        session.result(timeout=5)
    assert (response.status_code, len(fixture.source.reads)) == (401, 0)


@pytest.mark.parametrize("credential_header", ["Authorization", GATEWAY_HEADER])
def test_public_admission_rechecks_revoked_credentials(tmp_path, monkeypatch, credential_header):
    fixture = demo_fixture(tmp_path / "db")
    headers = {**fixture.public_headers(ANALYST), "Idempotency-Key": "pending-admission"}
    token = SecretStr(headers[credential_header].split(" ", 1)[1])
    authenticated, proceed = Event(), Event()
    original = fixture.runtime.admit

    def pause_after_auth(*args, **kwargs):
        authenticated.set()
        assert proceed.wait(5)
        return original(*args, **kwargs)

    monkeypatch.setattr(fixture.runtime, "admit", pause_after_auth)
    with TestClient(fixture.app) as client, ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(client.post, "/v1/runs", json=dsr_body(), headers=headers)
        try:
            assert authenticated.wait(5)
            fixture.tokens.revoke(token)
        finally:
            proceed.set()
        response = pending.result(timeout=5)
    assert (response.status_code, fixture.store.count("runs")) == (401, 0)


def test_worker_expiry_while_sqlite_commit_waits_for_reader(tmp_path, monkeypatch):
    clock = Clock()
    path = tmp_path / "db"
    fixture = demo_fixture(path, clock=clock)
    attempt = claim(fixture)
    token, headers = worker_headers(fixture, attempt)
    claims = fixture.tokens.verify(token.get_secret_value())
    token = fixture.tokens.issue(
        claims.model_copy(update={"expires_at": clock() + timedelta(seconds=1)})
    )
    headers = {"Authorization": f"Bearer {token.get_secret_value()}"}
    lock_wait_started = Event()
    connect = sqlite3.connect

    class ObservedConnection(sqlite3.Connection):
        def execute(self, sql, *args):
            if sql == "BEGIN EXCLUSIVE":
                lock_wait_started.set()
            return super().execute(sql, *args)

        def commit(self):
            lock_wait_started.set()
            return super().commit()

    with TestClient(fixture.worker_app) as client, ThreadPoolExecutor(max_workers=1) as pool:
        receipt = client.post(private(attempt, "read"), json=READ, headers=headers)
        assert receipt.status_code == 200
        calculated = client.post(
            private(attempt, "calculate"), json=receipt.json(), headers=headers
        )
        assert calculated.status_code == 200
        reader = connect(path, isolation_level=None)
        reader.execute("BEGIN")
        reader.execute("SELECT COUNT(*) FROM results").fetchone()
        monkeypatch.setattr(
            sqlite3,
            "connect",
            lambda *args, **kwargs: connect(*args, factory=ObservedConnection, **kwargs),
        )
        pending = pool.submit(client.post, private(attempt, "publish"), json={}, headers=headers)
        try:
            assert lock_wait_started.wait(5)
            assert not pending.done()
            clock.advance(1)
        finally:
            reader.close()
        response = pending.result(timeout=5)
    assert (response.status_code, fixture.store.count("results")) == (401, 0)


@pytest.mark.parametrize("suppress_guard_exception", [False, True])
def test_precommit_worker_expiry_rolls_back_inserted_result(
    tmp_path, monkeypatch, suppress_guard_exception
):
    clock = Clock()
    fixture = demo_fixture(tmp_path / "db", clock=clock)
    attempt = claim(fixture)
    token, _ = worker_headers(fixture, attempt)
    claims = fixture.tokens.verify(token.get_secret_value())
    token = fixture.tokens.issue(
        claims.model_copy(update={"expires_at": clock() + timedelta(seconds=1)})
    )
    headers = {"Authorization": f"Bearer {token.get_secret_value()}"}

    if suppress_guard_exception:

        class SuppressingVerifier:
            def verify(self, token):
                return fixture.tokens.verify(token)

            @contextmanager
            def hold(self):
                with fixture.tokens.hold():
                    try:
                        yield
                    except AuthenticationFailure:
                        pass

        fixture.authentication.verifier = SuppressingVerifier()

    original = fixture.runtime._event

    def expire_at_publish(connection, run_id, code, now):
        original(connection, run_id, code, now)
        if code == "published":
            assert connection.execute("SELECT COUNT(*) FROM results").fetchone()[0] == 1
            clock.advance(1)

    monkeypatch.setattr(fixture.runtime, "_event", expire_at_publish)
    with TestClient(fixture.worker_app) as client:
        receipt = client.post(private(attempt, "read"), json=READ, headers=headers)
        assert receipt.status_code == 200
        calculated = client.post(
            private(attempt, "calculate"), json=receipt.json(), headers=headers
        )
        assert calculated.status_code == 200
        response = client.post(private(attempt, "publish"), json={}, headers=headers)
    assert (response.status_code, fixture.store.count("results")) == (401, 0)


def test_public_verifier_hold_exit_fault_does_not_leak_canary(tmp_path, caplog):
    fixture = demo_fixture(tmp_path / "db")

    class CleanupFault:
        def verify(self, token):
            return fixture.tokens.verify(token)

        @contextmanager
        def hold(self):
            with fixture.tokens.hold():
                yield
            raise RuntimeError(CANARY)

    fixture.authentication.verifier = CleanupFault()
    headers = {**fixture.public_headers(ANALYST), "Idempotency-Key": "cleanup-fault"}
    with TestClient(fixture.app) as client:
        response = client.post("/v1/runs", json=dsr_body(), headers=headers)
        fixture.authentication.verifier = fixture.tokens
        replay = client.post("/v1/runs", json=dsr_body(), headers=headers)
    assert CANARY not in response.text + caplog.text
    assert (response.status_code, response.json()) == (
        503,
        {"detail": "authentication_unavailable"},
    )
    assert replay.status_code == 202 and replay.json()["existing"] is True
    assert fixture.store.count("runs") == 1


def test_worker_revocation_serializes_with_authorized_publication(tmp_path, monkeypatch):
    fixture = demo_fixture(tmp_path / "db")
    attempt = claim(fixture)
    token, headers = worker_headers(fixture, attempt)
    published, allow_commit, revoke_attempted, revoked = (Event() for _ in range(4))
    original = fixture.runtime._event

    def pause_before_commit(connection, run_id, code, now):
        original(connection, run_id, code, now)
        if code == "published":
            published.set()
            assert allow_commit.wait(5)

    def revoke():
        revoke_attempted.set()
        fixture.tokens.revoke(token)
        revoked.set()

    monkeypatch.setattr(fixture.runtime, "_event", pause_before_commit)
    with TestClient(fixture.worker_app) as client, ThreadPoolExecutor(max_workers=2) as pool:
        receipt = client.post(private(attempt, "read"), json=READ, headers=headers)
        assert receipt.status_code == 200
        calculated = client.post(
            private(attempt, "calculate"), json=receipt.json(), headers=headers
        )
        assert calculated.status_code == 200
        pending = pool.submit(client.post, private(attempt, "publish"), json={}, headers=headers)
        try:
            assert published.wait(5)
            revocation = pool.submit(revoke)
            assert revoke_attempted.wait(5)
            assert not revoked.wait(0.1)
        finally:
            allow_commit.set()
        assert pending.result(timeout=5).status_code == 200
        revocation.result(timeout=5)
        assert client.post(private(attempt, "publish"), json={}, headers=headers).status_code == 401
    assert fixture.store.count("results") == 1


def test_revocation_does_not_cross_concurrent_worker_request_scopes(tmp_path, monkeypatch):
    fixture = demo_fixture(tmp_path / "db")
    first, second = claim(fixture, "first"), claim(fixture, "second")
    first_token, first_headers = worker_headers(fixture, first)
    _, second_headers = worker_headers(fixture, second)
    entered, proceed = Event(), Event()
    original = fixture.runtime.read

    def pause_first(run_id, *args, **kwargs):
        if run_id == first.run_id:
            entered.set()
            assert proceed.wait(5)
        return original(run_id, *args, **kwargs)

    monkeypatch.setattr(fixture.runtime, "read", pause_first)
    with TestClient(fixture.worker_app) as client, ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(client.post, private(first, "read"), json=READ, headers=first_headers)
        try:
            assert entered.wait(5)
            fixture.tokens.revoke(first_token)
            receipt = client.post(private(second, "read"), json=READ, headers=second_headers)
            assert receipt.status_code == 200
        finally:
            proceed.set()
        assert pending.result(timeout=5).status_code == 401
    with fixture.store.transaction() as connection:
        owners = connection.execute("SELECT run_id FROM receipts").fetchall()
    assert [owner[0] for owner in owners] == [second.run_id]
    assert len(fixture.source.reads) == 1


@pytest.mark.parametrize("fault", ["hold-missing", "hold-entry", "clock-failure", "clock-naive"])
def test_public_auth_infrastructure_fault_is_bounded(tmp_path, caplog, fault):
    fixture = demo_fixture(tmp_path / "db")
    headers = {**fixture.public_headers(ANALYST), "Idempotency-Key": "infrastructure-fault"}

    class MissingHold:
        def verify(self, token):
            return fixture.tokens.verify(token)

    class BrokenHold(MissingHold):
        def hold(self):
            raise RuntimeError(CANARY)

    def broken_clock():
        raise RuntimeError(CANARY)

    if fault == "hold-missing":
        fixture.authentication.verifier = MissingHold()
    elif fault == "hold-entry":
        fixture.authentication.verifier = BrokenHold()
    elif fault == "clock-failure":
        fixture.authentication.clock = broken_clock
    else:
        fixture.authentication.clock = lambda: fixture.runtime.clock().replace(tzinfo=None)

    with TestClient(fixture.app) as client:
        response = client.post("/v1/runs", json=dsr_body(), headers=headers)
    assert (response.status_code, response.json()) == (
        503,
        {"detail": "authentication_unavailable"},
    )
    assert CANARY not in response.text + caplog.text
    assert fixture.store.count("runs") == 0


def test_public_final_guard_checks_both_credentials_at_one_effect_boundary(tmp_path):
    clock = Clock()
    fixture = demo_fixture(tmp_path / "db", clock=clock)
    headers = {**fixture.public_headers(ANALYST), "Idempotency-Key": "same-boundary"}
    caller = headers["Authorization"].split(" ", 1)[1]
    gateway = headers[GATEWAY_HEADER].split(" ", 1)[1]
    gateway_claims = fixture.tokens.verify(gateway)
    short_gateway = fixture.tokens.issue(
        gateway_claims.model_copy(update={"expires_at": clock() + timedelta(seconds=1)})
    )
    headers[GATEWAY_HEADER] = f"Bearer {short_gateway.get_secret_value()}"

    class DelayedCallerVerification:
        caller_checks = 0

        def hold(self):
            return fixture.tokens.hold()

        def verify(self, token):
            if token == caller:
                self.caller_checks += 1
                if self.caller_checks == 3:
                    clock.advance(1)
            return fixture.tokens.verify(token)

    fixture.authentication.verifier = DelayedCallerVerification()
    with TestClient(fixture.app) as client:
        response = client.post("/v1/runs", json=dsr_body(), headers=headers)
    assert (response.status_code, fixture.store.count("runs")) == (401, 0)
