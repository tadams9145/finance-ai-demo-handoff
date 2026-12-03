"""Local native-LangGraph bundle rehearsal using the public SDK and API only."""

import argparse
import json
from collections.abc import Callable
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from typing import Any, cast
from uuid import uuid4

from eva_workflow_sdk import Client, FinanceClient, Scenario, WorkflowBundle
from eva_workflow_sdk.client import Transport
from eva_workflow_sdk.contracts import comparison_key, digest
from eva_workflow_sdk.models import RunView

ReviewHook = Callable[[Scenario, RunView, Client, Client, Callable[[], bool]], dict[str, Any]]


def publish_test_bundle(
    client: Client, bundle: WorkflowBundle, *, approver: Client, activator: Client
) -> str:
    workflow = bundle.content.workflow
    existing = next((d for d in client.workflows() if d["spec"]["id"] == workflow.id), None)
    if existing:
        # Built-in fixture only. Never silently replace a different workflow.
        if digest(existing["spec"]) != digest(workflow):
            raise ValueError("Use a unique workflow ID in the test bundle.")
        catalog = {entry["operation"]["id"]: entry["operation"] for entry in client.catalog()}
        if any(
            op.id not in catalog or digest(catalog[op.id]) != digest(op)
            for op in bundle.content.operations
        ):
            raise ValueError("The bundled operation differs from the built-in fixture.")
        draft = existing
    else:
        draft = client.import_bundle(bundle)
    for op in bundle.content.operations:
        approver.approve(op.id)
    release = client.publish(workflow.id, draft["revision"])["id"]
    activator.activate(release)
    return release


def run_bundle_tests(bundle: WorkflowBundle, *, review: ReviewHook | None = None) -> dict[str, Any]:
    from fastapi.testclient import TestClient

    from . import pricing_demo
    from .api import create_app
    from .finance import DEMO_WORKFLOW_ID, WORKFLOW_IDS
    from .row_auth import disposable_store_key
    from .runtime import Studio

    reviewer_code = token_urlsafe(24)
    access = {
        "explicit-offline-test-author": ("lab", "author"),
        "explicit-offline-test-approver": ("lab", "approver"),
        "explicit-offline-test-publisher": ("lab", "publisher"),
    }
    if review:
        access[reviewer_code] = ("lab", "reviewer")
    reports = []
    with TemporaryDirectory(prefix="eva-bundle-test-") as directory:
        service = Studio(
            Path(directory) / "runs.sqlite",
            key_provider=disposable_store_key(),
            _case_rehearsal=True,
        )
        try:
            with (
                TestClient(create_app(service, fixture_access=access)) as transport,
                TestClient(transport.app) as rt,
            ):
                client = Client(cast(Transport, transport))
                client.sign_in_fixture("explicit-offline-test-author")
                reviewer = Client(cast(Transport, rt))
                if review:
                    reviewer.sign_in_fixture(reviewer_code)
                workflow = bundle.content.workflow
                with TestClient(transport.app) as at, TestClient(transport.app) as pt:
                    approver, activator = Client(at), Client(pt)
                    approver.sign_in_fixture("explicit-offline-test-approver")
                    activator.sign_in_fixture("explicit-offline-test-publisher")
                    release = publish_test_bundle(
                        client, bundle, approver=approver, activator=activator
                    )
                business = FinanceClient(client) if workflow.id in WORKFLOW_IDS else None
                demo = workflow.id == DEMO_WORKFLOW_ID
                case_generations: dict[str, int] = {}
                for case in bundle.content.tests:
                    publish_node = None
                    inputs = case.inputs
                    if business is not None:
                        if demo:
                            # The demo runs under the real clock with a recaptured source time.
                            inputs = pricing_demo.refresh_test_input(inputs, service.clock())
                        dossier = inputs["dossier"]
                        source_time = str(dossier["source_as_of"])

                        def scenario_clock(value: str = source_time) -> str:
                            return value

                        if not demo:
                            service.clock = scenario_clock
                        acr_id = dossier["acr_id"]
                        registered = business.update_case(
                            acr_id,
                            dossier,
                            expected_generation=case_generations.get(acr_id, 0),
                            request_key=uuid4().hex,
                            reason="Apply the next synthetic bundle scenario.",
                        )
                        case_generations[acr_id] = registered["generation"]
                    if any(n.kind == "review" for n in workflow.nodes):
                        run = client.submit_run(release, inputs, uuid4().hex)
                        service.work_next()
                        run = client.get_run(run.id)
                    else:
                        run = client.start_run(release, inputs)
                    good = run.status == case.status
                    if case.status == "blocked":
                        good = (
                            good
                            and run.result is None
                            and run.reason is not None
                            and run.reason.code == case.reason
                        )
                    elif case.status == "awaiting_review":
                        good = (
                            good
                            and run.result is None
                            and run.approval is not None
                            and run.approval.status == "pending"
                        )
                    else:
                        good = (
                            good
                            and run.result is not None
                            and all(
                                key in run.result.fields
                                and comparison_key(run.result.fields[key]) == comparison_key(value)
                                for key, value in case.expected_fields.items()
                            )
                        )
                        if run.result:
                            receipt = client.get_evidence(run.id, run.result.receipt_id)
                            good = good and digest(receipt.payload) == digest(run.result.fields)
                            publish_node = receipt.node_id
                    report = {"name": case.name, "passed": bool(good), "status": run.status}
                    if review is not None and good and run.status == "awaiting_review":
                        report.update(review(case, run, reviewer, client, service.work_next))
                    if publish_node is not None:
                        report["publish_node"] = publish_node
                    reports.append(report)
        finally:
            service.close()
    return {
        "mode": "synthetic/offline",
        "workflow": bundle.content.workflow.id,
        "passed": bool(reports) and all(r["passed"] for r in reports),
        "cases": reports,
        "case_count": len(reports),
        "digest": bundle.digest,
    }


def main(argv: list[str] | None = None) -> int:
    from .offline import install_guard

    attempts = install_guard()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    args = parser.parse_args(argv)
    try:
        report = run_bundle_tests(WorkflowBundle.load(args.bundle.read_bytes()))
        report["forbidden_attempts"] = len(attempts)
        print(json.dumps(report, indent=2))
        return 0 if report["passed"] and not attempts else 1
    except Exception:
        print(
            json.dumps(
                {"passed": False, "code": "rehearsal_failed", "forbidden_attempts": len(attempts)}
            )
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
