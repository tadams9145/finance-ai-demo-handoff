"""Authenticated inspection must never widen evidence access or redispatch a source read."""

from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr, TypeAdapter
from support import Clock, acr_body, dsr_body

from eva_force.contracts.types import Principal, Start
from eva_force.fixture import ANALYST, Fixture, demo_fixture, demo_source
from eva_force.sdk.client import PublicAPIError
from eva_force.trusted import inspection
from eva_force.trusted.auth import GATEWAY_HEADER

CANARY = "PRIVATE_EVIDENCE_CANARY"


def finished(fixture, body=None, key="inspection"):
    with fixture.public_session(ANALYST) as client:
        admitted = client.start(TypeAdapter(Start).validate_python(body or dsr_body()), key)
    assert fixture.run_one_pending()
    with fixture.public_session(ANALYST) as client:
        return client.status(admitted.run_id)


def route(view, kind):
    suffix = f"evidence/{view.evidence_refs[0]}" if kind == "evidence" else "history"
    return f"/v1/runs/{view.run_id}/{suffix}"


@pytest.mark.parametrize(
    "workflow,amount,approval", [("dsr", "97.50", "not_required"), ("acr", "12.00", "pending")]
)
def test_sdk_traces_saved_result_and_history_after_reopen(tmp_path, workflow, amount, approval):
    path = tmp_path / "db"
    fixture = demo_fixture(path)
    view = finished(fixture, acr_body() if workflow == "acr" else None)
    reopened = Fixture(path)
    with reopened.public_session(ANALYST) as client:
        saved = client.status(view.run_id)
        receipt = client.evidence(view.run_id, saved.evidence_refs[0])
        first = client.history(view.run_id, limit=2)
        steps = list(first.steps)
        after = first.next_after
        while after is not None:
            page = client.history(view.run_id, after=after, limit=2)
            steps.extend(page.steps)
            after = page.next_after
    assert saved.result.amount == amount and saved.approval_state == approval
    assert receipt.run_id == saved.run_id and receipt.receipt_ref == saved.evidence_refs[0]
    assert receipt.used_by_result and receipt.integrity == "verified"
    assert receipt.invocation_state == "succeeded" and receipt.source_execution_id
    assert receipt.operation == f"{workflow}.read.v1"
    assert receipt.age_at_capture_seconds == 7200 and receipt.max_source_age_seconds == 86400
    assert [step.sequence for step in steps] == list(range(1, len(steps) + 1))
    assert [step.code for step in steps[:6]] == [
        "accepted",
        "claimed",
        "read_dispatched",
        "evidence_retained",
        "calculated",
        "published",
    ]
    assert "Validated result saved" in steps[5].description
    assert len(fixture.source.reads) == 1 and not reopened.source.reads
    assert fixture.store.count("results") == fixture.store.count("receipts") == 1


def test_blocked_evidence_is_inspectable_without_claiming_financial_validation(tmp_path):
    clock = Clock()
    clock.advance(86400)
    fixture = demo_fixture(tmp_path / "db", clock=clock)
    view = finished(fixture)
    with fixture.public_session(ANALYST) as client:
        evidence = client.evidence(view.run_id, view.evidence_refs[0])
        history = client.history(view.run_id)
    assert view.result is None and history.lifecycle == "blocked"
    assert history.reason.code == history.steps[-1].code == "stale_source"
    assert "age" in history.reason.description
    assert evidence.integrity == "verified" and not evidence.used_by_result
    assert evidence.age_at_capture_seconds == 93600 > evidence.max_source_age_seconds
    assert fixture.store.count("results") == 0 and len(fixture.source.reads) == 1


@pytest.mark.parametrize("kind", ["evidence", "history"])
def test_inspection_authenticates_and_has_no_shared_cache(tmp_path, kind):
    fixture = demo_fixture(tmp_path / "db")
    view = finished(fixture)
    with TestClient(fixture.app) as client:
        denied = client.get(route(view, kind))
        good = client.get(route(view, kind), headers=fixture.public_headers(ANALYST))
    assert denied.status_code == 401 and good.status_code == 200
    for response in (denied, good):
        assert response.headers["cache-control"] == "no-store"
        assert "Authorization" in response.headers["vary"]
        assert "etag" not in response.headers


@pytest.mark.parametrize("kind", ["evidence", "history"])
@pytest.mark.parametrize(
    "actor", [Principal(app="OTHER", user=ANALYST.user), Principal(app="DEMO", user="outsider")]
)
def test_other_application_and_ungranted_user_cannot_inspect(tmp_path, kind, actor):
    fixture = demo_fixture(tmp_path / "db")
    view = finished(fixture)
    fixture.runtime.enroll(actor.app)
    if actor.app != ANALYST.app:
        fixture.runtime.grant(actor, "DEMO-BUSINESS", "DEMO-DSR", "view")
    with TestClient(fixture.app) as client:
        denied = client.get(route(view, kind), headers=fixture.public_headers(actor))
        absent = client.get(
            route(view, kind).replace(view.run_id, "missing"), headers=fixture.public_headers(actor)
        )
    assert (
        (denied.status_code, denied.json())
        == (absent.status_code, absent.json())
        == (403, {"detail": "access_denied"})
    )
    assert len(fixture.source.reads) == 1


def test_wrong_run_and_missing_receipt_have_identical_denial(tmp_path):
    fixture = demo_fixture(tmp_path / "db")
    first = finished(fixture)
    second = finished(fixture, key="second")
    with TestClient(fixture.app) as client:
        headers = fixture.public_headers(ANALYST)
        wrong = client.get(
            route(first, "evidence").replace(first.evidence_refs[0], second.evidence_refs[0]),
            headers=headers,
        )
        absent = client.get(
            route(first, "evidence").replace(first.evidence_refs[0], "missing"), headers=headers
        )
    assert (
        (wrong.status_code, wrong.json())
        == (absent.status_code, absent.json())
        == (403, {"detail": "access_denied"})
    )
    assert len(fixture.source.reads) == 2


@pytest.mark.parametrize("kind", ["evidence", "history"])
@pytest.mark.parametrize("authority", ["view", "app", "release", "caller", "gateway"])
def test_saved_inspection_rechecks_authority_even_with_cache_headers(tmp_path, kind, authority):
    fixture = demo_fixture(tmp_path / "db")
    view = finished(fixture)
    headers = fixture.public_headers(ANALYST)
    with TestClient(fixture.app) as client:
        assert client.get(route(view, kind), headers=headers).status_code == 200
        if authority == "view":
            fixture.runtime.revoke(ANALYST, "DEMO-BUSINESS", "DEMO-DSR", "view")
        elif authority == "app":
            fixture.runtime.revoke_app(ANALYST.app)
        elif authority == "release":
            fixture.runtime.quarantine_release(fixture.runtime.profile.release_id)
        else:
            header = "Authorization" if authority == "caller" else GATEWAY_HEADER
            fixture.tokens.revoke(SecretStr(headers[header].split(" ", 1)[1]))
        denied = client.get(
            route(view, kind),
            headers={
                **headers,
                "If-None-Match": "*",
                "If-Modified-Since": "Fri, 02 Oct 2026 12:00:00 GMT",
            },
        )
    assert denied.status_code == (401 if authority in ("caller", "gateway") else 403)
    assert denied.headers["cache-control"] == "no-store"
    assert "sourceExecutionId" not in denied.text and "steps" not in denied.text
    assert len(fixture.source.reads) == 1


@pytest.mark.parametrize("kind", ["evidence", "history"])
@pytest.mark.parametrize("authority", ["caller", "grant"])
def test_revocation_after_authentication_wins_before_inspection_transaction(
    tmp_path, monkeypatch, kind, authority
):
    fixture = demo_fixture(tmp_path / "db")
    view = finished(fixture)
    headers = fixture.public_headers(ANALYST)
    entered, proceed = Event(), Event()
    original = getattr(fixture.runtime, kind)

    def paused(*args, **kwargs):
        entered.set()
        assert proceed.wait(5)
        return original(*args, **kwargs)

    monkeypatch.setattr(fixture.runtime, kind, paused)
    with TestClient(fixture.app) as client, ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(client.get, route(view, kind), headers=headers)
        try:
            assert entered.wait(5)
            if authority == "caller":
                fixture.tokens.revoke(SecretStr(headers["Authorization"].split(" ", 1)[1]))
            else:
                fixture.runtime.revoke(ANALYST, "DEMO-BUSINESS", "DEMO-DSR", "view")
        finally:
            proceed.set()
        response = pending.result(timeout=5)
    assert response.status_code == (401 if authority == "caller" else 403)
    assert "sourceExecutionId" not in response.text and "steps" not in response.text


@pytest.mark.parametrize(
    "tamper",
    ["content", "binding", "operation", "invocation", "ownership", "result_link", "timestamp"],
)
def test_corrupted_evidence_fails_closed_without_leaking_or_requerying(tmp_path, tamper, caplog):
    fixture = demo_fixture(tmp_path / "db")
    view = finished(fixture)
    with fixture.store.transaction() as connection:
        if tamper == "content":
            connection.execute("UPDATE receipts SET record_json=?", (CANARY,))
        elif tamper == "binding":
            connection.execute("UPDATE receipts SET parameter_digest=?", ("0" * 64,))
        elif tamper == "operation":
            connection.execute("UPDATE receipts SET operation='acr.read.v1'")
        elif tamper == "invocation":
            connection.execute("UPDATE invocations SET state='outcome_unknown'")
        elif tamper == "ownership":
            connection.execute("UPDATE receipts SET invocation_id='other'")
        elif tamper == "result_link":
            connection.execute("UPDATE results SET receipt_id='other'")
        else:
            connection.execute("UPDATE receipts SET captured_at=?", (CANARY,))
    with TestClient(fixture.app) as client:
        response = client.get(route(view, "evidence"), headers=fixture.public_headers(ANALYST))
    assert (response.status_code, response.json()) == (503, {"detail": "inspection_unavailable"})
    assert CANARY not in response.text + caplog.text
    assert len(fixture.source.reads) == 1 and fixture.store.count("results") == 1


def test_permitted_metadata_excludes_raw_records_identities_and_unknown_event_text(tmp_path):
    source = demo_source()
    key = next(key for key in source.records if key[1] == "DEMO-DSR")
    source.records[key] = source.records[key].model_copy(
        update={"locator": CANARY, "loader_id": CANARY}
    )
    fixture = demo_fixture(tmp_path / "db", source=source)
    view = finished(fixture)
    with fixture.store.transaction() as connection:
        connection.execute(
            "INSERT INTO events(run_id,code,at) VALUES(?,?,?)",
            (view.run_id, CANARY, "2026-10-02T12:00:00Z"),
        )
        connection.execute("UPDATE runs SET reason_code=? WHERE id=?", (CANARY, view.run_id))
    with fixture.public_session(ANALYST) as client:
        evidence = client.evidence(view.run_id, view.evidence_refs[0]).model_dump_json()
        history = client.history(view.run_id)
    assert CANARY not in evidence + history.model_dump_json()
    for excluded in (
        "base_amount",
        "locator",
        "loader_id",
        "effective_identity",
        "record_json",
        "Authorization",
    ):
        assert excluded not in evidence
    assert history.steps[-1].code == history.reason.code == "unavailable"


@pytest.mark.parametrize("kind", ["evidence", "history"])
def test_store_failure_returns_bounded_error(tmp_path, monkeypatch, kind, caplog):
    fixture = demo_fixture(tmp_path / "db")
    view = finished(fixture)

    def unavailable(*args, **kwargs):
        raise RuntimeError(CANARY)

    monkeypatch.setattr(fixture.store, "transaction", unavailable)
    with TestClient(fixture.app) as client:
        response = client.get(route(view, kind), headers=fixture.public_headers(ANALYST))
    assert response.status_code == 503 and CANARY not in response.text + caplog.text


@pytest.mark.parametrize("kind", ["evidence", "history"])
def test_expiry_after_projection_withholds_the_response(tmp_path, monkeypatch, kind):
    clock = Clock()
    fixture = demo_fixture(tmp_path / "db", clock=clock)
    view = finished(fixture)
    name = "_evidence" if kind == "evidence" else "RunHistory"
    original = getattr(inspection, name)

    def expires_before_transaction_finishes(*args, **kwargs):
        result = original(*args, **kwargs)
        clock.advance(300)
        return result

    monkeypatch.setattr(inspection, name, expires_before_transaction_finishes)
    with TestClient(fixture.app) as client:
        response = client.get(route(view, kind), headers=fixture.public_headers(ANALYST))
    assert response.status_code == 401
    assert "sourceExecutionId" not in response.text and "steps" not in response.text


def test_receipt_for_mismatched_source_scope_is_not_disclosed(tmp_path):
    source = demo_source()
    key = next(key for key in source.records if key[1] == "DEMO-DSR")
    source.records[key] = source.records[key].model_copy(update={"subject": CANARY})
    fixture = demo_fixture(tmp_path / "db", source=source)
    view = finished(fixture)
    assert view.result is None
    with TestClient(fixture.app) as client:
        response = client.get(route(view, "evidence"), headers=fixture.public_headers(ANALYST))
    assert response.status_code == 503 and CANARY not in response.text


def test_history_keeps_run_local_sequences_and_checks_every_page(tmp_path):
    fixture = demo_fixture(tmp_path / "db")
    first = finished(fixture)
    second = finished(fixture, key="second")
    with fixture.public_session(ANALYST) as client:
        first_page = client.history(second.run_id, limit=1)
        assert first_page.steps[0].sequence == 1
        assert client.history(first.run_id, after=500).steps == ()
        fixture.runtime.revoke(ANALYST, "DEMO-BUSINESS", "DEMO-DSR", "view")
        with pytest.raises(PublicAPIError, match="access_denied"):
            client.history(second.run_id, after=first_page.next_after)


@pytest.mark.parametrize(
    "query", ["limit=0", "limit=101", "after=-1", "after=1000001", "limit=oops"]
)
def test_history_pagination_is_bounded(tmp_path, query):
    fixture = demo_fixture(tmp_path / "db")
    view = finished(fixture)
    with TestClient(fixture.app) as client:
        response = client.get(
            route(view, "history") + "?" + query, headers=fixture.public_headers(ANALYST)
        )
    assert response.status_code == 422 and response.json() == {"detail": "invalid_request"}


def test_worker_credential_cannot_read_public_evidence_or_history(tmp_path):
    fixture = demo_fixture(tmp_path / "db")
    with fixture.public_session(ANALYST) as client:
        admission = client.start(TypeAdapter(Start).validate_python(dsr_body()), "worker")
    attempt = fixture.runtime.claim_attempt()
    token = fixture.worker_credential(attempt)
    headers = {
        **fixture.public_headers(ANALYST),
        "Authorization": f"Bearer {token.get_secret_value()}",
    }
    with TestClient(fixture.app) as public, TestClient(fixture.worker_app) as private:
        for suffix in ("history", "evidence/receipt"):
            assert (
                public.get(f"/v1/runs/{admission.run_id}/{suffix}", headers=headers).status_code
                == 401
            )
            assert (
                private.get(
                    f"/private/v1/runs/{admission.run_id}/{suffix}", headers=headers
                ).status_code
                == 404
            )
    assert not fixture.source.reads
