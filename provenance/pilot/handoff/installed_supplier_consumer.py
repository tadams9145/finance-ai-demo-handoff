"""Installed SDK consumer exercising the supplier team's application over public API only."""
import importlib.util
import json
from pathlib import Path
import socket
import sys
from types import SimpleNamespace

socket.has_ipv6 = False
attempts = []

def guard(event, args):
    if event.startswith('socket.') or event in {'subprocess.Popen', 'os.system', 'os.exec', 'os.posix_spawn', 'os.fork', 'os.forkpty'}:
        attempts.append(event)
        raise RuntimeError('Consumer permits only caller-owned JSON-lines transport.')

sys.addaudithook(guard)
from eva_workflow_sdk import Client, WorkflowBundle, __version__
assert importlib.util.find_spec('studio_lab') is None
assert importlib.util.find_spec('langgraph') is None
assert importlib.util.find_spec('fastapi') is None
root = Path(__file__).resolve().parents[3]
module_spec = importlib.util.spec_from_file_location('supplier_application', root / 'examples/supplier_approval/consumer.py')
application_module = importlib.util.module_from_spec(module_spec)
module_spec.loader.exec_module(application_module)
codes = json.loads(sys.stdin.readline())

class Transport:
    def request(self, method, url, **kwargs):
        print(json.dumps({'request': {'method': method, 'url': url, 'kwargs': kwargs}}), flush=True)
        response = json.loads(sys.stdin.readline())
        return SimpleNamespace(status_code=response['status'], json=lambda: response['body'])

client = Client(Transport())
client.sign_in_fixture(codes['author'])
app = application_module.SupplierApproval(client)
bundle = WorkflowBundle.load((root / 'examples/supplier_approval/workflow.bundle.json').read_bytes())
release = app.install_demo(bundle)
runs = app.submit(release)
for identifier in runs.values():
    client.wait_for_run(identifier, interval=0.01)
approve, reject = app.packet(runs['approve']), app.packet(runs['reject'])
client.sign_in_fixture(codes['reviewer'])
app.decide(approve, 'approve')
app.decide(reject, 'reject')
client.wait_for_run(runs['approve'], interval=0.01)
client.wait_for_run(runs['reject'], interval=0.01)
report = app.report(runs)
client.sign_in_fixture(codes['author'])
assert app.submit(release) == runs
assert not attempts
report.update(version=__version__, mode='synthetic/offline installed SDK application over JSON-lines public API transport', sdk_only_consumer=True, no_database_access=True, submission_replay=True, forbidden_attempts=len(attempts))
print(json.dumps({'report': report}), flush=True)
