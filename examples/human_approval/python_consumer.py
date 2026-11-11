"""API-only approval handoff. Supply the reviewer fixture code through stdin or the masked prompt."""

import json
import socket
import sys
from typing import Any, cast
from urllib.parse import urlsplit

address = sys.argv[1]
url = urlsplit(address)
if (
    url.scheme != "http"
    or url.hostname != "127.0.0.1"
    or not url.port
    or url.path not in ("", "/")
    or url.query
    or url.fragment
    or url.username
    or url.password
):
    raise ValueError("Use an explicit loopback address.")
socket.has_ipv6 = False
attempts: list[str] = []
connects: list[tuple[str, int]] = []


def audit(event: str, arguments: tuple[Any, ...]) -> None:
    if event == "socket.connect":
        destination = arguments[1]
        if destination == ("127.0.0.1", url.port):
            connects.append(destination)
            return
    elif event == "socket.getaddrinfo" and arguments[:2] == ("127.0.0.1", url.port):
        return
    elif event not in {
        "socket.connect",
        "socket.getaddrinfo",
        "socket.bind",
        "socket.sendto",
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
        return
    attempts.append(event)
    raise RuntimeError("This consumer permits only its explicit loopback server.")


sys.addaudithook(audit)
import httpx  # noqa: E402 - install the offline boundary before transport imports
from eva_workflow_sdk import Client, DecisionRequest  # noqa: E402
from eva_workflow_sdk.client import Transport  # noqa: E402

# Never accept fixture access codes in command-line arguments or print them.
if sys.stdin.isatty():
    import getpass

    access_code = getpass.getpass("Reviewer fixture access code from the server terminal: ")
else:
    access_code = sys.stdin.readline().strip()

with httpx.Client(base_url=address, timeout=15, trust_env=False) as transport:
    client = Client(cast(Transport, transport))
    draft = next(d for d in client.workflows() if d["spec"]["id"] == "service-review")
    release = client.publish(draft["spec"]["id"], draft["revision"])
    pending = client.submit_run(release["id"], {"case_id": "CASE-1042"}, "python-approval-001")
    run = client.wait_for_run(pending.id)
    assert run.approval is not None
    packet = client.get_review(run.approval.review_id)
    rejecting = client.submit_run(release["id"], {"case_id": "CASE-1043"}, "python-rejection-001")
    rejecting = client.wait_for_run(rejecting.id)
    assert rejecting.approval is not None
    rejection_packet = client.get_review(rejecting.approval.review_id)
    stale = client.submit_run(release["id"], {"case_id": "CASE-STALE"}, "python-review-stale-001")
    blocked = client.wait_for_run(stale.id)
    assert blocked.status == "blocked" and blocked.reason and blocked.reason.code == "stale_source"
    assert blocked.result is None and blocked.approval is None
    client.sign_in_fixture(access_code)
    decision = DecisionRequest(
        packet_digest=packet.packet_digest,
        decision="approve",
        reason="Reviewed the synthetic proposal and receipt lineage.",
        idempotency_key="python-review-decision-001",
    )
    recorded = client.decide_review(packet.packet.id, decision)
    assert recorded.decision is not None
    assert client.decide_review(packet.packet.id, decision) == recorded
    client.decide_review(
        rejection_packet.packet.id,
        DecisionRequest(
            packet_digest=rejection_packet.packet_digest,
            decision="reject",
            reason="The synthetic proposal needs revision.",
            idempotency_key="python-reject-decision-001",
        ),
    )
    finished = client.wait_for_run(run.id)
    rejected = client.wait_for_run(rejecting.id)
    assert (
        finished.status == "completed" and finished.result and finished.result.review == "approved"
    )
    assert finished.result.fields == packet.packet.fields
    assert rejected.status == "rejected" and rejected.result is None
    saved = client.get_evidence(finished.id, finished.result.receipt_id)
    draft_id = saved.lineage["summary"].receipt_id
    assert draft_id is not None
    model = client.get_evidence(finished.id, draft_id)
    source_id = model.lineage["description"].receipt_id
    assert source_id is not None
    source = client.get_evidence(finished.id, source_id)
    review_receipt = client.get_evidence(finished.id, finished.receipts["review"])
    assert review_receipt.payload["decision_id"] == recorded.decision.id
    assert source.operation_id == "case.lookup.v1"
assert not attempts
print(
    json.dumps(
        {
            "mode": "synthetic/loopback",
            "approved_run": finished.id,
            "status": finished.status,
            "review_id": packet.packet.id,
            "decision_id": recorded.decision.id,
            "receipt_trace": [saved.id, model.id, source.id, review_receipt.id],
            "rejected_run": rejected.id,
            "rejected_status": rejected.status,
            "blocked_run": blocked.id,
            "blocked_reason": blocked.reason.code,
            "decision_replay": True,
            "forbidden_attempts": len(attempts),
            "loopback_connects": len(connects),
        },
        indent=2,
    )
)
