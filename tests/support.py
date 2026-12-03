"""Instrumentation assertions shared by disconnected acceptance tests."""

import json
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

from fastapi.testclient import TestClient


class Clock:
    def __init__(self):
        self.now = instant("2026-10-02T12:00:00Z")

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += timedelta(seconds=seconds)


def dsr_body():
    return json.loads((Path(__file__).parent / "fixtures/dsr_example.json").read_text())


def acr_body(subject="A", change_type="pricing"):
    return {
        "workflow": "acr",
        "scope": "DEMO-BUSINESS",
        "period": "2026-10-01",
        "agreementSelection": subject,
        "changeType": change_type,
    }


@contextmanager
def api(fixture, principal=None, **kwargs):
    from eva_force.fixture import ANALYST

    fixture.app.dependency_overrides[fixture.principal] = lambda: principal or ANALYST
    with TestClient(fixture.app, **kwargs) as client:
        yield client


def submit(fixture, body=None, key="case-1", principal=None):
    with api(fixture, principal) as client:
        response = client.post(
            "/v1/runs", json=body or dsr_body(), headers={"Idempotency-Key": key}
        )
    assert response.status_code == 202, response.text
    return response.json()["runId"]


def view(fixture, run_id, principal=None):
    with api(fixture, principal) as client:
        response = client.get(f"/v1/runs/{run_id}")
    assert response.status_code == 200, response.text
    return response.json()


def claimed(fixture, body=None, key="case-1"):
    run_id = submit(fixture, body, key)
    claim = fixture.runtime.claim()
    assert claim and claim[0] == run_id
    return run_id, claim[2]


def read_request(**changes):
    from eva_force.contracts.operations import Operation, ReadRequest

    return ReadRequest(operation=Operation.DSR_READ, logical_key="bound-read", **changes)


def assert_withheld(fixture, run_id):
    report = view(fixture, run_id)
    assert report["result"] is None, report
    assert report["businessOutcome"] != "validated_result", report
    assert fixture.store.count("results") == 0
    return report


def instant(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def read_count(*fixtures):
    return sum(len(fixture.source.reads) for fixture in fixtures)


def assert_no_source_effect_capabilities(source):
    # A read-only fixture does not possess a callable mutation capability.
    for name in ("write", "insert", "update", "delete", "execute", "post", "mutate"):
        assert not callable(getattr(source, name, None)), name
