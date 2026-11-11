"""Adversarial inspection checks through in-process HTTP and the public SDK."""

from datetime import timedelta
from itertools import count
from traceback import TracebackException

import pytest
from fastapi.testclient import TestClient
from pydantic import TypeAdapter

from eva_force.contracts.types import ACRStart, Start
from eva_force.fixture import ANALYST, DEMO_TIME, demo_fixture
from eva_force.sdk.client import PublicAPIError, PublicClient, TransportResponse

CANARY = "FORGED_INSPECTION_RESPONSE_CANARY"


class CapturedResponse:
    """Return a recorded JSON envelope for a different request or with a bad page."""

    def __init__(self, payload):
        self.payload = payload
        self.calls = 0

    def request(self, method, path, **kwargs):
        self.calls += 1
        return TransportResponse(200, self.payload)


def complete_acr(fixture, key):
    request = TypeAdapter(Start).validate_python(
        {
            "workflow": "acr",
            "scope": "DEMO-BUSINESS",
            "period": "2026-10-01",
            "changeType": "pricing",
            "agreementSelection": "A",
        }
    )
    assert isinstance(request, ACRStart)
    with fixture.public_session(ANALYST) as client:
        admission = client.start(request, key)
    assert fixture.run_one_pending()
    with fixture.public_session(ANALYST) as client:
        return client.status(admission.run_id)


def assert_rejects_response(transport, call):
    with pytest.raises(PublicAPIError) as error:
        call(PublicClient(transport))
    assert (error.value.status_code, error.value.code) == (502, "invalid_response")
    assert error.value.__context__ is None and error.value.__cause__ is None
    trace = "".join(TracebackException.from_exception(error.value, capture_locals=True).format())
    assert CANARY not in trace
    assert transport.calls == 1


@pytest.mark.parametrize("swap", ["run", "receipt"])
def test_sdk_rejects_valid_evidence_for_another_run_or_receipt(tmp_path, swap):
    fixture = demo_fixture(tmp_path / "db")
    first = complete_acr(fixture, "first")
    second = complete_acr(fixture, "second")
    with fixture.public_session(ANALYST) as client:
        evidence = client.evidence(second.run_id, second.evidence_refs[0])
    transport = CapturedResponse(evidence.model_dump(mode="json", by_alias=True))
    run_id = first.run_id if swap == "run" else second.run_id
    receipt_ref = second.evidence_refs[0] if swap == "run" else first.evidence_refs[0]
    assert_rejects_response(transport, lambda client: client.evidence(run_id, receipt_ref))


@pytest.mark.parametrize("swap", ["run", "cursor", "noncontiguous", "limit", "short", "empty"])
def test_sdk_rejects_wrong_run_or_incoherent_history_page(tmp_path, swap):
    fixture = demo_fixture(tmp_path / "db")
    view = complete_acr(fixture, "first")
    with fixture.public_session(ANALYST) as client:
        page = client.history(view.run_id, after=1, limit=2)
    payload = page.model_dump(mode="json", by_alias=True)
    if swap == "run":
        payload["runId"] = CANARY
    elif swap == "cursor":
        payload["nextAfter"] = 1
    elif swap == "noncontiguous":
        payload["steps"][0]["sequence"] = 3
    elif swap == "limit":
        payload["steps"].append({**payload["steps"][1], "sequence": 4})
        payload["nextAfter"] = 4
    elif swap == "short":
        payload["steps"].pop()
        payload["nextAfter"] = 2
    else:
        payload["steps"] = []
    transport = CapturedResponse(payload)
    assert_rejects_response(transport, lambda client: client.history(view.run_id, after=1, limit=2))


def test_evidence_rejects_plausible_but_corrupted_capture_time(tmp_path):
    fixture = demo_fixture(tmp_path / "db")
    view = complete_acr(fixture, "first")
    receipt_ref = view.evidence_refs[0]
    with fixture.public_session(ANALYST) as client:
        assert client.evidence(view.run_id, receipt_ref).age_at_capture_seconds == 7200
    with fixture.store.transaction() as connection:
        connection.execute(
            "UPDATE receipts SET captured_at=? WHERE id=?",
            ("2026-10-03T12:00:00+00:00", receipt_ref),
        )
    with TestClient(fixture.app) as client:
        response = client.get(
            f"/v1/runs/{view.run_id}/evidence/{receipt_ref}",
            headers=fixture.public_headers(ANALYST),
        )
    assert (response.status_code, response.json()) == (503, {"detail": "inspection_unavailable"})
    assert len(fixture.source.reads) == 1


@pytest.mark.parametrize("method", ["status", "cancel"])
@pytest.mark.parametrize("swap", ["run", "result"])
def test_sdk_rejects_swapped_run_view_used_by_handoff(tmp_path, method, swap):
    fixture = demo_fixture(tmp_path / "db")
    view = complete_acr(fixture, "first")
    payload = view.model_dump(mode="json", by_alias=True)
    target = payload if swap == "run" else payload["result"]
    target["runId"] = CANARY
    transport = CapturedResponse(payload)
    assert_rejects_response(transport, lambda client: getattr(client, method)(view.run_id))


def test_history_does_not_authorize_from_corrupted_run_subject(tmp_path):
    fixture = demo_fixture(tmp_path / "db")
    view = complete_acr(fixture, "first")
    fixture.runtime.revoke(ANALYST, "DEMO-BUSINESS", "A", "view")
    route = f"/v1/runs/{view.run_id}/history"
    with TestClient(fixture.app) as client:
        headers = fixture.public_headers(ANALYST)
        assert client.get(route, headers=headers).status_code == 403
        with fixture.store.transaction() as connection:
            connection.execute(
                "UPDATE runs SET start_json=json_set(start_json, '$.agreement_selection', 'B') "
                "WHERE id=?",
                (view.run_id,),
            )
        response = client.get(route, headers=headers)
    assert response.status_code in (403, 503)
    assert "steps" not in response.json()


@pytest.mark.parametrize(
    "fault", [None, "unknown_event", "lost_retention_event", "malformed_event"]
)
def test_receipt_capture_interval_and_unknown_history_metadata(tmp_path, fault):
    ticks = count()
    fixture = demo_fixture(
        tmp_path / "db",
        clock=lambda: DEMO_TIME + timedelta(milliseconds=next(ticks)),
    )
    view = complete_acr(fixture, "capture-interval")
    receipt_ref = view.evidence_refs[0]
    with fixture.public_session(ANALYST) as client:
        receipt = client.evidence(view.run_id, receipt_ref)
        history = client.history(view.run_id)
    times = {step.code: step.recorded_at for step in history.steps}
    assert times["read_dispatched"] < receipt.captured_at < times["evidence_retained"]
    if fault is not None:
        with fixture.store.transaction() as connection:
            if fault == "unknown_event":
                connection.execute(
                    "INSERT INTO events(run_id,code,at) VALUES(?,?,?)",
                    (view.run_id, CANARY, fixture.runtime.clock().isoformat()),
                )
            elif fault == "lost_retention_event":
                connection.execute(
                    "DELETE FROM audit_events WHERE event_id IN "
                    "(SELECT id FROM events WHERE run_id=? AND code='evidence_retained')",
                    (view.run_id,),
                )
                connection.execute(
                    "DELETE FROM events WHERE run_id=? AND code='evidence_retained'",
                    (view.run_id,),
                )
            else:
                connection.execute(
                    "UPDATE events SET at=? WHERE run_id=? AND code='evidence_retained'",
                    (CANARY, view.run_id),
                )
    with TestClient(fixture.app) as client:
        headers = fixture.public_headers(ANALYST)
        response = client.get(f"/v1/runs/{view.run_id}/evidence/{receipt_ref}", headers=headers)
        page = client.get(f"/v1/runs/{view.run_id}/history", headers=headers)
    if fault in ("lost_retention_event", "malformed_event"):
        assert (response.status_code, response.json()) == (
            503,
            {"detail": "inspection_unavailable"},
        )
    else:
        assert response.status_code == 200 and response.json()["integrity"] == "verified"
    if fault == "malformed_event":
        assert (page.status_code, page.json()) == (503, {"detail": "inspection_unavailable"})
    elif fault == "unknown_event":
        assert page.status_code == 200 and page.json()["steps"][-1]["code"] == "unavailable"
    assert CANARY not in response.text + page.text
    assert len(fixture.source.reads) == 1
