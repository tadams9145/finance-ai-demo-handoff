"""Quiescent SQLite restore drill. A historical copy needs operator reconciliation."""

import sqlite3
from contextlib import closing
from pathlib import Path

from fastapi.testclient import TestClient

from eva_force.fixture import ANALYST, Fixture, demo_fixture


def test_quiescent_copy_restores_committed_evidence_and_enforces_current_revocation(
    tmp_path: Path,
) -> None:
    source = tmp_path / "snapshot-source"
    fixture = demo_fixture(source)
    fixture.app.dependency_overrides[fixture.principal] = lambda: ANALYST
    with TestClient(fixture.app) as client:
        body = (Path(__file__).resolve().parents[1] / "fixtures/dsr_example.json").read_bytes()
        submission = client.post(
            "/v1/runs",
            content=body,
            headers={"Content-Type": "application/json", "Idempotency-Key": "restore"},
        )
        assert submission.status_code == 202
        assert fixture.run_one_pending()
        url = submission.json()["statusUrl"]
        saved = client.get(url).json()
    target = tmp_path / "restored"
    with closing(sqlite3.connect(source)) as original, closing(sqlite3.connect(target)) as copy:
        original.backup(copy)
        assert copy.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert copy.execute("PRAGMA foreign_key_check").fetchall() == []
    # The source was quiescent at backup. Reapply revocations that occurred since the
    # snapshot while the restored service is still offline, before serving any caller.
    fixture.revoke_viewer()
    restored = Fixture(target)
    restored.revoke_viewer()
    restored.app.dependency_overrides[restored.principal] = lambda: ANALYST
    with TestClient(restored.app) as client:
        assert client.get(url).status_code == 403
        assert restored.store.count("results") == restored.store.count("receipts") == 1
        assert not restored.run_one_pending()
    with restored.store.transaction() as db:
        result = db.execute(
            "SELECT result_json FROM results WHERE run_id=?", (saved["runId"],)
        ).fetchone()
        from eva_force.contracts.types import ReportResult

        assert (
            ReportResult.model_validate_json(result[0]).model_dump(mode="json", by_alias=True)
            == saved["result"]
        )
    assert restored.source.reads == []
