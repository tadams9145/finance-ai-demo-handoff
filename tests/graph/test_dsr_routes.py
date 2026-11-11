"""Exercise each intake/calculation pairing through the HTTP and worker entries."""

from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from eva_force.contracts.operations import SourceRecord
from eva_force.fixture import (
    ANALYST,
    DEMO_REPORT,
    DEMO_SCOPE,
    DEMO_SOURCE_TIME,
    demo_fixture,
    demo_profile,
    demo_source,
)
from eva_force.trusted.rules import SQL_RULE

TYPED = {"kind": "typed", "schemaVersion": 1, "revision": "1", "amount": "0.00", "currency": "USD"}
LOADED = {
    "kind": "loader",
    "approvedSourceId": "fixture-loader",
    "locator": "batch-1",
    "revision": "r1",
}


def report(adjustment: dict[str, object]) -> dict[str, object]:
    return {
        "workflow": "dsr",
        "reportId": DEMO_REPORT,
        "period": "2026-10-01",
        "timezone": "UTC",
        "scope": DEMO_SCOPE,
        "adjustment": adjustment,
    }


@pytest.mark.parametrize(
    ("adjustment", "sql", "record_change", "expected"),
    [
        (TYPED, False, {}, "100.00"),
        (LOADED, False, {}, "97.50"),
        (LOADED, True, {"base_amount": None, "adjustment_amount": None}, "61.24"),
        (TYPED, True, {}, None),
        (LOADED, False, {"adjustment_amount": None}, None),
        (LOADED, False, {"adjustment_revision": "other"}, None),
        (LOADED, False, {"adjustment_effective_at": DEMO_SOURCE_TIME - timedelta(hours=2)}, None),
        (LOADED, True, {"calculation_version": "different"}, None),
        (TYPED, False, {"base_amount": None}, None),
        (TYPED, False, {"complete": False}, None),
        (TYPED, False, {"truncated": True}, None),
        (TYPED, False, {"currency": "EUR"}, None),
        (TYPED, False, {"grain": "agreement-period"}, None),
        (TYPED, False, {"effective_identity": "other-user"}, None),
        (TYPED, False, {"source_as_of": DEMO_SOURCE_TIME - timedelta(days=2)}, None),
        (TYPED, False, {"source_as_of": DEMO_SOURCE_TIME + timedelta(days=2)}, None),
    ],
)
def test_dsr_route(
    tmp_path: Path,
    adjustment: dict[str, object],
    sql: bool,
    record_change: dict[str, object],
    expected: str | None,
) -> None:
    source = demo_source()
    key = next(key for key in source.records if key[1] == DEMO_REPORT)
    attrs = dict(
        source.records[key].model_dump(),
        adjustment_amount="-2.50",
        adjustment_revision="r1",
        loader_id="fixture-loader",
        locator="batch-1",
        adjustment_effective_at=DEMO_SOURCE_TIME,
        calculation_version=SQL_RULE,
        retained_total="61.24",
    )
    source.records[key] = SourceRecord.model_validate(attrs | record_change)
    profile = demo_profile()
    if sql:
        profile = profile.model_copy(update={"authority": "retained_sql", "rule_version": SQL_RULE})
    fixture = demo_fixture(tmp_path / "ledger", source=source, profile=profile)
    fixture.app.dependency_overrides[fixture.principal] = lambda: ANALYST
    with TestClient(fixture.app) as client:
        admitted = client.post(
            "/v1/runs", json=report(adjustment), headers={"Idempotency-Key": "first"}
        )
        if admitted.status_code in (403, 422) and expected is None:
            assert not source.reads
            return
        assert admitted.status_code == 202
        fixture.run_one_pending()
        result = client.get(admitted.json()["statusUrl"]).json()
        if expected is None:
            assert result["result"] is None
            assert result["businessOutcome"] == "insufficient_evidence"
        else:
            assert result["result"]["amount"] == expected
            assert result["businessOutcome"] == "validated_result"
        assert len(source.reads) == 1


def test_missing_adjustment_and_explicit_correction(tmp_path: Path) -> None:
    fixture = demo_fixture(tmp_path / "ledger")
    fixture.app.dependency_overrides[fixture.principal] = lambda: ANALYST
    with TestClient(fixture.app) as client:
        body = report(TYPED)
        missing = {k: v for k, v in body.items() if k != "adjustment"}
        assert (
            client.post(
                "/v1/runs", json=missing, headers={"Idempotency-Key": "missing"}
            ).status_code
            == 422
        )
        first = client.post("/v1/runs", json=body, headers={"Idempotency-Key": "first"}).json()
        assert fixture.run_one_pending()
        correction = report(dict(TYPED, amount="2.01", revision="2"))
        correction["supersedesRunId"] = first["runId"]
        response = client.post(
            "/v1/runs", json=correction, headers={"Idempotency-Key": "corrected"}
        )
        assert response.status_code == 202
        assert fixture.run_one_pending()
        second = client.get(response.json()["statusUrl"]).json()
        assert second["supersedesRunId"] == first["runId"]
        assert second["result"]["amount"] == "102.01"
        assert client.get(first["statusUrl"]).json()["result"]["amount"] == "100.00"
        assert len(fixture.source.reads) == 2


def test_decimal_context_cannot_round_away_cents(tmp_path: Path) -> None:
    from decimal import localcontext

    fixture = demo_fixture(tmp_path / "ledger")
    fixture.app.dependency_overrides[fixture.principal] = lambda: ANALYST
    with TestClient(fixture.app) as client:
        submission = client.post(
            "/v1/runs",
            json=report(dict(TYPED, amount="0.03")),
            headers={"Idempotency-Key": "ambient-precision"},
        )
        with localcontext() as context:
            context.prec = 2
            assert fixture.run_one_pending()
        assert client.get(submission.json()["statusUrl"]).json()["result"]["amount"] == "100.03"


@pytest.mark.parametrize(
    ("source_time", "accepted"),
    [
        ("2026-10-01T00:30:00+01:00", False),
        ("2026-09-30T23:30:00-01:00", True),
    ],
)
def test_report_cutoff_uses_profile_timezone(
    tmp_path: Path, source_time: str, accepted: bool
) -> None:
    from datetime import UTC, datetime

    source = demo_source()
    key = next(key for key in source.records if key[1] == DEMO_REPORT)
    source.records[key] = source.records[key].model_copy(
        update={"source_as_of": datetime.fromisoformat(source_time)}
    )
    fixture = demo_fixture(
        tmp_path / "ledger", source=source, clock=lambda: datetime(2026, 10, 1, 0, 45, tzinfo=UTC)
    )
    fixture.app.dependency_overrides[fixture.principal] = lambda: ANALYST
    with TestClient(fixture.app) as client:
        admitted = client.post(
            "/v1/runs", json=report(TYPED), headers={"Idempotency-Key": "cutoff"}
        )
        assert fixture.run_one_pending()
        result = client.get(admitted.json()["statusUrl"]).json()
        if accepted:
            assert result["result"]["amount"] == "100.00"
        else:
            assert result["result"] is None and result["reasonCode"] == "stale_source"
