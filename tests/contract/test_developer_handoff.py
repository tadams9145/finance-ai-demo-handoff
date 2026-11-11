"""Keep the developer's read-only inspection queries aligned with the real fixture ledger."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from eva_force.fixture import demo_profile
from qualification.demo import demonstrate


@pytest.mark.parametrize(
    "scenario,amount,approval",
    [
        ("dsr", "97.50", "not_required"),
        ("acr", "12.00", "pending"),
        ("dsr-stale", None, "not_required"),
    ],
)
def test_sdk_only_handoff_traces_result_and_diagnoses_block(
    tmp_path, capsys, scenario, amount, approval
):
    demonstrate(scenario, tmp_path / "demo.sqlite", inspect=True)
    rendered, reads = capsys.readouterr().out.rstrip().rsplit("\n", 1)
    trace = json.loads(rendered)
    run, history = trace["run"], trace["history"]
    (receipt,) = trace["evidence"]
    assert reads == "Synthetic source reads: 1"
    assert run["runId"] == history["runId"] == receipt["runId"]
    assert run["evidenceRefs"] == [receipt["receiptRef"]]
    assert receipt["invocationId"] and receipt["sourceExecutionId"]
    assert run["approvalState"] == history["approvalState"] == approval
    if amount is not None:
        assert run["result"]["amount"] == amount and receipt["usedByResult"]
        assert "published" in [step["code"] for step in history["steps"]]
    else:
        assert run["result"] is None and not receipt["usedByResult"]
        assert history["reason"]["code"] == "stale_source"
        assert receipt["ageAtCaptureSeconds"] == 93600 > receipt["maxSourceAgeSeconds"]


@pytest.mark.parametrize(
    ("scenario", "inspection"),
    [("dsr", "trace_report.sql"), ("dsr-stale", "diagnose_block.sql")],
)
def test_inspect_retained_demo(tmp_path, capsys, scenario, inspection):
    database = tmp_path / "case.sqlite"
    demonstrate(scenario, database)
    rendered, reads = capsys.readouterr().out.rstrip().rsplit("\n", 1)
    public = json.loads(rendered)
    assert reads == "Synthetic source reads: 1"

    # A mistaken rerun into this path must preserve the earlier evidence.
    with pytest.raises(FileExistsError):
        demonstrate("acr", database)

    query = (Path(__file__).resolve().parents[2] / "qualification" / inspection).read_text()
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        (record,) = db.execute(query).fetchall()
    assert public["runId"] == record["run_id"]
    assert public["evidenceRefs"] == [record["receipt_id"]]
    assert record["operation"] == "dsr.read.v1"
    if scenario == "dsr":
        assert record["amount"] == public["result"]["amount"] == "97.50"
        assert record["currency"] == public["result"]["currency"] == "USD"
        assert record["invocation_state"] == "succeeded" and record["fixture_execution_id"]
        assert record["source_identity"] == "fixture-reader"
    else:
        assert public["lifecycle"] == record["lifecycle"] == "blocked"
        assert public["reasonCode"] == record["reason_code"] == "stale_source"
        assert public["businessOutcome"] == record["business_outcome"] == "insufficient_evidence"
        profile = demo_profile()
        assert record["profile_digest"] == profile.digest()
        assert record["age_at_capture_seconds"] == 26 * 3600 > profile.max_age_seconds
        assert record["retained_receipts"] == 1
        assert public["result"] is None and record["published_results"] == 0
