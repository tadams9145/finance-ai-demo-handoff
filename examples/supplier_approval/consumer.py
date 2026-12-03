"""Supplier team's SDK-only application. The caller owns transport and fixture identities."""

import argparse
import json
import socket
import sys
from pathlib import Path
from typing import Any, Literal, cast
from urllib.parse import urlsplit

from eva_workflow_sdk import Client, DecisionRequest, ReviewRecord, WorkflowBundle
from eva_workflow_sdk.client import Transport


class SupplierApproval:
    """Use only public SDK methods; no runtime, worker or database access."""

    def __init__(self, client: Client):
        self.client = client

    def install_demo(self, bundle: WorkflowBundle, *, approver: Client, activator: Client) -> str:
        """Explicit local fixture setup, performed by the synthetic author."""
        identifier = bundle.content.workflow.id
        drafts = [d for d in self.client.workflows() if d["spec"]["id"] == identifier]
        if drafts:
            if self.client.export_bundle(identifier).digest != bundle.digest:
                raise ValueError("Existing supplier workflow differs; use a fresh demo workspace.")
            draft = drafts[0]
        else:
            draft = self.client.import_bundle(bundle)
        for operation in bundle.content.operations:
            approver.approve(operation.id)
        release = cast(str, self.client.publish(identifier, draft["revision"])["id"])
        activator.activate(release)
        return release

    def submit(self, release_id: str) -> dict[str, str]:
        """Stable keys recover these same three runs when this demo is repeated."""
        return {
            outcome: self.client.submit_run(
                release_id,
                {
                    "supplier_id": supplier,
                    "request": {"needed_by": "2027-02-01", "budget": "250.00"},
                },
                key=f"supplier-approval-{outcome}-001",
            ).id
            for outcome, supplier in (
                ("approve", "SUP-01"),
                ("reject", "SUP-02"),
                ("stale", "SUP-STALE"),
            )
        }

    def packet(self, run_id: str) -> ReviewRecord:
        run = self.client.get_run(run_id)
        if run.approval is None:
            raise ValueError("This supplier run has no review packet.")
        packet = self.client.get_review(run.approval.review_id)
        if packet.packet.run_id != run.id:
            raise ValueError("Supplier review does not match the requested run.")
        # Inspect every source through the permitted evidence API before deciding.
        for receipt_id in packet.packet.receipt_digests:
            self.client.get_evidence(run.id, receipt_id)
        return packet

    def decide(self, packet: ReviewRecord, action: Literal["approve", "reject"]) -> ReviewRecord:
        request = DecisionRequest(
            packet_digest=packet.packet_digest,
            decision=action,
            reason=(
                "Reviewed the fictional supplier profile, regional checklist and exact request."
                if action == "approve"
                else "The fictional supplier request needs revised terms."
            ),
            idempotency_key=f"supplier-decision-{action}-001",
        )
        result = self.client.decide_review(packet.packet.id, request)
        # An explicit identical replay must return the same recorded decision.
        assert self.client.decide_review(packet.packet.id, request) == result
        return result

    def report(self, run_ids: dict[str, str]) -> dict[str, Any]:
        approved = self.client.get_run(run_ids["approve"])
        rejected = self.client.get_run(run_ids["reject"])
        stale = self.client.get_run(run_ids["stale"])
        packet = self.packet(approved.id)
        assert approved.status == "completed" and approved.result is not None
        assert approved.result.review == "approved"
        assert approved.result.fields == packet.packet.fields
        assert approved.result.fields["budget"] == "250.00"
        assert approved.result.fields["profile"]["credit_limit"] == "1250.00"
        assert rejected.status == "rejected" and rejected.result is None
        assert stale.status == "blocked" and stale.result is None and stale.approval is None
        assert stale.reason and stale.reason.code == "stale_source"
        result = self.client.get_evidence(approved.id, approved.result.receipt_id)
        supplier_ref = result.lineage["supplier"].receipt_id
        policy_ref = result.lineage["checklist"].receipt_id
        assert supplier_ref and policy_ref
        supplier = self.client.get_evidence(approved.id, supplier_ref)
        policy = self.client.get_evidence(approved.id, policy_ref)
        assert supplier.operation_id == "supplier.lookup.v1"
        assert policy.operation_id == "supplier.policy.v1"
        assert policy.lineage["region"].receipt_id == supplier.id
        assert result.lineage["supplier"].path == ["name"]
        review = self.client.get_evidence(approved.id, approved.receipts["review"])
        assert packet.decision is not None and review.payload["decision_id"] == packet.decision.id
        return {
            "passed": True,
            "approved_run": approved.id,
            "approved_status": approved.status,
            "review_id": packet.packet.id,
            "decision_id": packet.decision.id,
            "exact_reviewed_fields": True,
            "exact_decimal_strings": True,
            "rejected_run": rejected.id,
            "rejected_status": rejected.status,
            "stale_run": stale.id,
            "stale_reason": stale.reason.code,
            "receipt_trace": [result.id, supplier.id, policy.id, review.id],
            "decision_replay": True,
        }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("loopback", help="Explicit http://127.0.0.1:PORT")
    parser.add_argument("bundle", type=Path)
    args = parser.parse_args()
    address = urlsplit(args.loopback)
    if (
        address.scheme != "http"
        or address.hostname != "127.0.0.1"
        or not address.port
        or address.path not in ("", "/")
        or address.query
        or address.fragment
        or address.username
        or address.password
    ):
        raise ValueError("Use an explicit loopback address.")
    socket.has_ipv6 = False
    attempts: list[str] = []

    def audit(event: str, arguments: tuple[Any, ...]) -> None:
        if event == "socket.connect" and arguments[1] == ("127.0.0.1", address.port):
            return
        if event == "socket.getaddrinfo" and arguments[:2] == ("127.0.0.1", address.port):
            return
        if event in {
            "socket.connect",
            "socket.bind",
            "socket.sendto",
            "socket.getaddrinfo",
            "socket.gethostbyname",
            "socket.gethostbyaddr",
            "socket.getnameinfo",
            "subprocess.Popen",
            "os.system",
            "os.exec",
            "os.posix_spawn",
            "os.fork",
            "os.forkpty",
        }:
            attempts.append(event)
            raise RuntimeError("The supplier consumer permits only its explicit loopback server.")

    sys.addaudithook(audit)
    import httpx

    def code(role: str) -> str:
        if sys.stdin.isatty():
            import getpass

            return getpass.getpass(f"{role} fixture access code from the server terminal: ")
        return sys.stdin.readline().strip()

    author_code, reviewer_code = code("Author"), code("Reviewer")
    bundle = WorkflowBundle.load(args.bundle.read_bytes())
    with httpx.Client(base_url=args.loopback, timeout=15, trust_env=False) as transport:
        client = Client(cast(Transport, transport))
        client.sign_in_fixture(author_code)
        application = SupplierApproval(client)
        release = application.install_demo(bundle)
        runs = application.submit(release)
        for identifier in runs.values():
            client.wait_for_run(identifier)
        approve, reject = application.packet(runs["approve"]), application.packet(runs["reject"])
        client.sign_in_fixture(reviewer_code)
        application.decide(approve, "approve")
        application.decide(reject, "reject")
        client.wait_for_run(runs["approve"])
        client.wait_for_run(runs["reject"])
        report = application.report(runs)
        client.sign_in_fixture(author_code)
        assert application.submit(release) == runs
        report.update(
            mode="synthetic/loopback", submission_replay=True, forbidden_attempts=len(attempts)
        )
        assert not attempts
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
