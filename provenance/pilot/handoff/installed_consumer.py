"""Installed SDK-only caller. JSON lines carry API requests through a host-owned transport."""
import importlib.util
import json
import socket
import sys
from types import SimpleNamespace

socket.has_ipv6 = False
attempts = []

def guard(event, args):
    if event.startswith('socket.') or event in {'subprocess.Popen', 'os.system', 'os.exec', 'os.posix_spawn', 'os.fork', 'os.forkpty'}:
        attempts.append(event)
        raise RuntimeError('Consumer permits only its caller-owned JSON-lines transport.')

sys.addaudithook(guard)
from eva_workflow_sdk import Client, DecisionRequest, StudioRequestError, __version__
assert importlib.util.find_spec('studio_lab') is None
assert importlib.util.find_spec('langgraph') is None
assert importlib.util.find_spec('fastapi') is None
code = sys.stdin.readline().strip()

class Transport:
    def request(self, method, url, **kwargs):
        print(json.dumps({'request': {'method': method, 'url': url, 'kwargs': kwargs}}), flush=True)
        response = json.loads(sys.stdin.readline())
        return SimpleNamespace(status_code=response['status'], json=lambda: response['body'])

client = Client(Transport())
draft = next(d for d in client.workflows() if d['spec']['id'] == 'service-review')
release = client.publish(draft['spec']['id'], draft['revision'])
pending = client.submit_run(release['id'], {'case_id': 'CASE-1042'}, 'installed-approval-001')
run = client.wait_for_run(pending.id, interval=0.01)
packet = client.get_review(run.approval.review_id)
assert run.status == 'awaiting_review' and run.result is None
request = DecisionRequest(packet_digest=packet.packet_digest, decision='approve', reason='Reviewed the synthetic proposal and evidence.', idempotency_key='installed-decision-001')
try:
    client.decide_review(packet.packet.id, request)
except StudioRequestError as error:
    assert error.status_code == 403
else:
    raise AssertionError('Author was allowed to decide')
rejecting = client.submit_run(release['id'], {'case_id': 'CASE-1043'}, 'installed-rejection-001')
rejecting = client.wait_for_run(rejecting.id, interval=0.01)
rejection_packet = client.get_review(rejecting.approval.review_id)
stale = client.submit_run(release['id'], {'case_id': 'CASE-STALE'}, 'installed-stale-001')
stale = client.wait_for_run(stale.id, interval=0.01)
assert stale.status == 'blocked' and stale.reason.code == 'stale_source' and stale.result is None
client.sign_in_fixture(code)
decided = client.decide_review(packet.packet.id, request)
assert client.decide_review(packet.packet.id, request) == decided
client.decide_review(rejection_packet.packet.id, DecisionRequest(packet_digest=rejection_packet.packet_digest, decision='reject', reason='Synthetic proposal needs revision.', idempotency_key='installed-reject-001'))
finished = client.wait_for_run(run.id, interval=0.01)
rejected = client.wait_for_run(rejecting.id, interval=0.01)
assert finished.status == 'completed' and finished.result.review == 'approved'
assert finished.result.fields == packet.packet.fields
assert rejected.status == 'rejected' and rejected.result is None
saved = client.get_evidence(finished.id, finished.result.receipt_id)
model = client.get_evidence(finished.id, saved.lineage['summary'].receipt_id)
source = client.get_evidence(finished.id, model.lineage['description'].receipt_id)
review = client.get_evidence(finished.id, finished.receipts['review'])
assert source.operation_id == 'case.lookup.v1'
assert review.payload['decision_id'] == decided.decision.id
assert not attempts
print(json.dumps({'report': {'version': __version__, 'mode': 'synthetic/offline JSON-lines caller transport to in-process API', 'sdk_only_consumer': True, 'no_database_access': True, 'author_decision_denied': True, 'approved_status': finished.status, 'rejected_status': rejected.status, 'blocked_reason': stale.reason.code, 'decision_replay': True, 'approved_run': finished.id, 'review_id': packet.packet.id, 'receipt_trace': [saved.id, model.id, source.id, review.id], 'forbidden_attempts': len(attempts)}}), flush=True)
