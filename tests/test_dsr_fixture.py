"""Black-box T01 acceptance through public HTTP and fixture driver entry points."""

import json
from copy import deepcopy
from pathlib import Path

from fastapi.testclient import TestClient
from support import assert_no_source_effect_capabilities, instant, read_count


def test_dsr_returns_committed_fixture_result(tmp_path, forbid_network):
    # Imports stay inside the first test so missing feature behavior is an explicit red test.
    from eva_force.contracts.types import Principal
    from eva_force.fixture import Fixture, demo_fixture

    request = json.loads((Path(__file__).parent / "fixtures/dsr_example.json").read_text())
    database = tmp_path / "fixture.sqlite3"
    first = demo_fixture(database)
    first.app.dependency_overrides[first.principal] = lambda: Principal(
        app="DEMO", user="analyst-1"
    )
    headers = {"Idempotency-Key": "fixture-dsr-001"}
    with TestClient(first.app) as client:
        submitted = client.post("/v1/runs", json=request, headers=headers)
        assert submitted.status_code == 202, submitted.text
        run_id = submitted.json()["runId"]
        assert isinstance(run_id, str) and run_id
    assert database.is_file()
    assert read_count(first) == 0
    assert first.store.count("receipts") == 0
    assert first.store.count("results") == 0

    # Each store transaction closes its connection. Recompose from the same disk file;
    # plain Fixture must retain enrollment/grants instead of silently reseeding them.
    second = Fixture(database)
    second.app.dependency_overrides[second.principal] = lambda: Principal(
        app="DEMO", user="analyst-1"
    )
    assert second.run_one_pending() is True
    assert second.run_one_pending() is False
    assert read_count(first, second) == 1
    assert second.store.count("receipts") == 1
    assert second.store.count("results") == 1

    with TestClient(second.app) as client:
        response = client.get(f"/v1/runs/{run_id}")
        assert response.status_code == 200, response.text
        report = response.json()
        assert report["runId"] == run_id
        assert report["lifecycle"] == "completed"
        assert report["businessOutcome"] == "validated_result"
        assert report["approvalState"] == "not_required"
        result = report["result"]
        assert result["amount"] == "97.50"
        assert result["currency"] == "USD"
        assert result["adjustmentRevision"] == "1"
        assert result["ruleVersion"] == "DEMO-SUM-v1"
        assert instant(result["sourceAsOf"]) == instant("2026-10-02T10:00:00Z")
        assert instant(result["generatedAt"]) == instant("2026-10-02T12:00:00Z")
        assert isinstance(report["evidenceRefs"], list) and len(report["evidenceRefs"]) == 1
        assert isinstance(report["events"], list) and report["events"]

        repeated = client.post("/v1/runs", json=request, headers=headers)
        assert repeated.status_code == 202, repeated.text
        assert repeated.json()["runId"] == run_id
        assert second.run_one_pending() is False
        changed = deepcopy(request)
        changed["adjustment"]["amount"] = "-1.00"
        conflict = client.post("/v1/runs", json=changed, headers=headers)
        assert conflict.status_code == 409, conflict.text

        # Polling, reopening and reading recorded steps share the saved-run route.
        for _action in ("poll", "reopen", "read_steps"):
            saved = client.get(f"/v1/runs/{run_id}")
            assert saved.status_code == 200, saved.text
            assert saved.json() == report
        assert read_count(first, second) == 1
        assert second.store.count("receipts") == 1
        assert second.store.count("results") == 1
        second.revoke_viewer()
        denied = client.get(f"/v1/runs/{run_id}")
        assert denied.status_code == 403, denied.text

    assert read_count(first, second) == 1
    assert second.store.count("receipts") == 1
    assert second.store.count("results") == 1
    assert_no_source_effect_capabilities(first.source)
    assert_no_source_effect_capabilities(second.source)
    assert forbid_network == []  # Includes any swallowed DNS/model-network attempts.
