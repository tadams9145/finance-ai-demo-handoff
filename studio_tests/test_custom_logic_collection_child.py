"""Verify independent approval of one pinned procurement child from two callers."""

from eva_workflow_sdk import ReleaseContract
from fastapi.testclient import TestClient
from test_custom_logic_runtime import (
    checked,
    identity,
    publish_rule,
    publish_workflow,
    read,
    save_rule,
    save_workflow,
    submit,
)

from examples.custom_logic.collection_examples import (
    collection_parent,
    completeness_definition,
    procurement_definition,
    procurement_workflow,
)
from studio_lab.api import create_app
from studio_lab.runtime import Studio


def qualify(author, rule, extra_case=None):
    saved = checked(save_rule(author, rule, workflow=None))
    cases = rule["cases"] if extra_case is None else [*rule["cases"], extra_case]
    report = checked(
        author.post(
            f"/api/logic/definitions/{rule['id']}/test",
            json={"revision": saved["revision"], "digest": saved["digest"], "cases": cases},
        )
    )
    assert report["passed"]
    assert len(report["cases"]) == len(cases)
    return checked(publish_rule(author, saved))


def drain(worker):
    for _ in range(12):
        if not worker.work_next():
            return
    raise AssertionError("The synthetic workflow queue did not settle.")


def test_document_example_uses_metadata_and_independent_expected_outcomes(tmp_path):
    worker = Studio(tmp_path / "documents.sqlite")
    try:
        app = create_app(worker)
        with TestClient(app) as author:
            identity(app, author)
            rule = completeness_definition()
            unseen = {
                "id": "unseen-inspection-documents",
                "inputs": {
                    "packet_type": "inspection",
                    "attachments": [
                        {"document_id": "photo", "filename": "not-an-inspection-result.pdf"},
                        {"document_id": "other", "filename": "site-map.pdf"},
                        {"document_id": "signoff", "filename": "approval.pdf"},
                    ],
                },
                "expect": {
                    "kind": "output",
                    "outputs": {
                        "missing": ["site-map"],
                        "reason": "required_documents_missing",
                    },
                },
            }
            frozen = qualify(author, rule, unseen)
            assert frozen["version"] == 1
            assert frozen["definition"]["references"]["requirements"]["version"] == 1
    finally:
        worker.close()


def test_two_callers_reuse_same_pinned_collection_child_and_review_unseen_totals(tmp_path):
    worker = Studio(tmp_path / "collection-children.sqlite")
    try:
        app = create_app(worker)
        with TestClient(app) as author, TestClient(app) as reviewer:
            identity(app, author)
            identity(app, reviewer, "reviewer")
            frozen = qualify(author, procurement_definition())
            child_spec = procurement_workflow(frozen)
            checked(save_workflow(author, child_spec))
            child = checked(publish_workflow(author, child_spec["id"]))
            assert child["version"] == 1
            assert child["material"]["spec"]["logic_definitions"] == {frozen["digest"]: frozen}

            scenarios = [
                (
                    "purchase-intake",
                    {
                        "lines": [
                            {"line_id": "q7", "currency": "EUR", "amount": "0.015"},
                            {"line_id": "q8", "currency": "CAD", "amount": "4.004"},
                            {"line_id": "q9", "currency": "EUR", "amount": "2.225"},
                        ]
                    },
                    {
                        "rounded": [
                            {"line_id": "q7", "currency": "EUR", "amount": "0.02"},
                            {"line_id": "q8", "currency": "CAD", "amount": "4.00"},
                            {"line_id": "q9", "currency": "EUR", "amount": "2.22"},
                        ],
                        "totals": [
                            {"currency": "EUR", "amount": "2.24"},
                            {"currency": "CAD", "amount": "4.0"},
                        ],
                    },
                ),
                (
                    "purchase-recheck",
                    {
                        "lines": [
                            {"line_id": "r0", "currency": "USD", "amount": "-1.225"},
                            {"line_id": "r1", "currency": "USD", "amount": "0.004"},
                        ]
                    },
                    {
                        "rounded": [
                            {"line_id": "r0", "currency": "USD", "amount": "-1.22"},
                            {"line_id": "r1", "currency": "USD", "amount": "0.00"},
                        ],
                        "totals": [{"currency": "USD", "amount": "-1.22"}],
                    },
                ),
            ]
            runs = []
            for identifier, inputs, expected in scenarios:
                checked(save_workflow(author, collection_parent(child, identifier)))
                caller = checked(publish_workflow(author, identifier))
                contract = ReleaseContract.load(
                    author.get(f"/api/releases/{caller['id']}/contract").content
                )
                manifest = contract.manifest("0.10.0")
                assert manifest["child_digests"] == {child["id"]: child["digest"]}
                assert manifest["logic_digests"][frozen["digest"]]["version"] == 1
                run = submit(author, caller, inputs, f"unseen-{identifier}")
                runs.append((caller, run, inputs, expected))

            drain(worker)
            child_runs = set()
            for caller, run, inputs, expected in runs:
                assert read(author, run)["status"] == "recovering"
                children = f"/api/runs/{run['id']}/children"
                (pointer,) = checked(author.get(children))
                assert pointer["release_digest"] == child["digest"]
                assert pointer["run_id"] != run["id"] and pointer["run_id"] not in child_runs
                child_runs.add(pointer["run_id"])
                paused = read(reviewer, {"id": pointer["run_id"]})
                assert paused["status"] == "awaiting_review"
                assert paused["release_id"] == child["id"]
                approval = paused["approval"]
                review_url = f"/api/reviews/{approval['review_id']}"
                review = checked(reviewer.get(review_url))
                assert review["packet"]["fields"] == expected
                assert review["packet"]["run_id"] == pointer["run_id"]
                assert review["packet"]["release_digest"] == child["digest"]
                decision = {
                    "decision": "approve",
                    "packet_digest": approval["packet_digest"],
                    "reason": "Checked the source lines and exact decimal totals.",
                    "idempotency_key": f"approve-{caller['workflow_id']}",
                }
                assert author.post(f"{review_url}/decisions", json=decision).status_code == 403
                reviewed = checked(reviewer.post(f"{review_url}/decisions", json=decision))
                assert reviewed["status"] == "approved"
                drain(worker)

                result = read(author, run)
                assert result["status"] == "completed"
                assert result["result"]["fields"] == expected
                finished_child = read(author, {"id": pointer["run_id"]})
                assert finished_child["result"]["fields"] == expected
                assert finished_child["result"]["review"] == "approved"
                receipt_id = result["receipts"]["call"]
                receipt = checked(author.get(f"/api/runs/{run['id']}/evidence/{receipt_id}"))
                assert receipt["child"]["run_id"] == pointer["run_id"]
                assert receipt["child"]["release_digest"] == child["digest"]
                replay = submit(author, caller, inputs, f"unseen-{caller['workflow_id']}")
                assert replay["id"] == run["id"]
                assert len(checked(author.get(children))) == 1
    finally:
        worker.close()
