"""Deterministic local review rehearsals across the public SDK and Studio API."""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from typing import Any
from uuid import uuid4

from eva_workflow_sdk import (
    Client,
    DecisionRequest,
    ReviewRecord,
    StudioRequestError,
    WorkflowBundle,
)
from eva_workflow_sdk.client import Transport
from eva_workflow_sdk.contracts import comparison_key, digest
from eva_workflow_sdk.models import RunView
from eva_workflow_sdk.testkit import ReviewCase, ReviewSuite
from fastapi.testclient import TestClient

from .api import create_app
from .developer import publish_test_bundle, run_bundle_tests
from .runtime import Studio


@contextmanager
def _workspace(path: Path) -> Iterator[tuple[Studio, Client, Client, TestClient]]:
    studio = Studio(path)
    code = token_urlsafe(24)
    try:
        app = create_app(studio, fixture_access={code: ("lab", "reviewer")})
        with TestClient(app) as author, TestClient(app) as reviewer:
            reviewer_client = Client(reviewer)
            reviewer_client.sign_in_fixture(code)
            yield studio, Client(author), reviewer_client, reviewer
    finally:
        studio.close()


class _LostDecisionResponse:
    def __init__(self, transport: Transport):
        self.transport = transport

    def request(self, method: str, url: str, **kwargs: Any) -> Any:
        response = self.transport.request(method, url, **kwargs)
        if method == "POST" and url.endswith("/decisions"):
            raise OSError("Simulated lost decision response.")
        return response


def _final_outcome(client: Client, run: RunView, packet: ReviewRecord, case: ReviewCase) -> bool:
    if run.approval is None or run.approval.review_id != packet.packet.id:
        return False
    if case.exercise == "stale_evidence":
        return (
            run.status == "blocked"
            and run.approval.status == "approved"
            and run.result is None
            and run.reason is not None
            and run.reason.code == "review_evidence_stale"
        )
    if case.exercise == "reject":
        return run.status == "rejected" and run.approval.status == "rejected" and run.result is None
    if (
        run.status != "completed"
        or run.approval.status != "approved"
        or run.result is None
        or run.result.review != "approved"
    ):
        return False
    fields = run.result.fields
    receipt = client.get_evidence(run.id, run.result.receipt_id)
    return digest(receipt.payload) == digest(fields) == digest(packet.packet.fields) and all(
        field in fields and comparison_key(fields[field]) == comparison_key(value)
        for field, value in case.expected_fields.items()
    )


def _exercise(bundle: WorkflowBundle, case: ReviewCase, path: Path) -> tuple[bool, str]:
    with _workspace(path) as (studio, author, reviewer, transport):
        release = publish_test_bundle(author, bundle)
        run_key = uuid4().hex
        run = author.submit_run(release, case.inputs, run_key)
        studio.work_next()
        run = author.get_run(run.id)
        if run.status != "awaiting_review" or run.approval is None or run.result is not None:
            return False, run.status
        packet = reviewer.get_review(run.approval.review_id)
        if packet.status != "pending" or packet.packet.run_id != run.id:
            return False, "invalid_review_packet"
        decision = DecisionRequest(
            packet_digest=packet.packet_digest,
            decision="reject" if case.exercise == "reject" else "approve",
            reason="Reviewed the synthetic fixture during offline rehearsal.",
            idempotency_key=uuid4().hex,
        )
        if case.exercise == "lost_response":
            reviewer.transport = _LostDecisionResponse(transport)
            try:
                reviewer.decide_review(packet.packet.id, decision)
            except StudioRequestError as error:
                if error.request_key != decision.idempotency_key:
                    return False, "missing_decision_key"
            else:
                return False, "response_was_not_lost"
            finally:
                reviewer.transport = transport
            observed = reviewer.get_review(packet.packet.id)
            if observed.status != "approved" or observed.decision is None:
                return False, "decision_not_durable"
        recorded = reviewer.decide_review(packet.packet.id, decision)
        if recorded.decision is None or (case.exercise == "lost_response" and recorded != observed):
            return False, "decision_replay_mismatch"
        if case.exercise == "stale_evidence":
            if not packet.packet.receipt_digests:
                return False, "no_evidence_to_expire"
            timestamp = datetime.fromisoformat(packet.packet.created_at) + timedelta(
                seconds=packet.packet.evidence_max_age_seconds + 1
            )
            studio.clock = timestamp.isoformat
        if case.exercise != "restart":
            studio.work_next()
            final = author.get_run(run.id)
            return _final_outcome(author, final, packet, case), final.status
    with _workspace(path) as (restarted, author, reviewer, _):
        replay = author.submit_run(release, case.inputs, run_key)
        if replay.id != run.id or reviewer.get_review(packet.packet.id) != recorded:
            return False, "restart_replay_mismatch"
        restarted.work_next()
        final = author.get_run(run.id)
        return _final_outcome(author, final, packet, case), final.status


def run_rehearsal(bundle: WorkflowBundle, suite: ReviewSuite | None) -> dict[str, Any]:
    report = run_bundle_tests(bundle)
    with TemporaryDirectory(prefix="eva-review-rehearsal-") as directory:
        cases = []
        for case in suite.cases if suite else []:
            try:
                passed, status = _exercise(bundle, case, Path(directory) / f"{case.name}.sqlite")
            except (StudioRequestError, ValueError, OSError):
                passed, status = False, "review_rehearsal_failed"
            cases.append(
                {"name": case.name, "exercise": case.exercise, "passed": passed, "status": status}
            )
    report["review_cases"] = cases
    report["review_case_count"] = len(cases)
    combined = report["cases"] + cases
    report["passed"] = bool(combined) and all(case["passed"] for case in combined)
    return report
