"""The documented launch rehearsal stays offline and reports recoverability truthfully."""

import json

import pytest

from qualification.dispatch import demonstrate


@pytest.mark.parametrize("workflow", ["dsr", "acr"])
@pytest.mark.parametrize(
    "case",
    ["success", "rejected", "delayed", "expired", "lost-ack", "unknown-launch", "source-unknown"],
)
def test_rehearsal_outcomes(workflow, case):
    result = demonstrate(workflow, case)
    assert result["sourceReads"] == 1
    saved = result["run"]
    if case == "source-unknown":
        assert saved["lifecycle"] == "blocked" and saved["reasonCode"] == "outcome_unknown"
        assert saved["result"] is None
    else:
        assert saved["lifecycle"] == "completed"
        assert saved["result"]["amount"] == ("97.50" if workflow == "dsr" else "12.00")
        assert saved["approvalState"] == ("not_required" if workflow == "dsr" else "pending")
    if case in ("delayed", "lost-ack"):
        assert result["duplicateDelivery"] == "duplicate"
    if case == "expired":
        assert result["delayedDelivery"] == "denied"
    if case in ("rejected", "expired", "unknown-launch", "source-unknown", "lost-ack"):
        assert result["attempts"][1]["status"] == "idle"
    launch_ids = {a["launch"]["launchId"] for a in result["attempts"] if a["launch"]}
    assert all(link["launchId"] in launch_ids for link in result["auditLinks"])
    assert all(link["runId"] == saved["runId"] for link in result["auditLinks"])
    rendered = json.dumps(result)
    assert "synthetic_private" not in rendered and "Bearer" not in rendered


def test_retained_rehearsal_refuses_overwrite(tmp_path):
    path = tmp_path / "case.sqlite"
    demonstrate("dsr", "lost-ack", path)
    before = path.read_bytes()
    with pytest.raises(FileExistsError):
        demonstrate("dsr", path=path)
    assert path.read_bytes() == before
