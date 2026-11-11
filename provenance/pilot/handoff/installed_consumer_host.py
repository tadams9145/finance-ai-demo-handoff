"""Host-only disposable runtime; consumer receives only the public API transport."""
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root))
code = secrets.token_urlsafe(24)
author_code = secrets.token_urlsafe(24)
supplier = sys.argv[1] == '--supplier'
command = ['node', sys.argv[2]] if sys.argv[1] == '--typescript' else [sys.argv[1], '-I', '-B', str(Path(__file__).with_name('installed_consumer.py'))]
if supplier:
    command = [sys.argv[2], '-I', '-B', str(Path(__file__).with_name('installed_supplier_consumer.py'))]
consumer = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'})
from studio_lab.offline import install_guard
attempts = install_guard()
from fastapi.testclient import TestClient
from studio_lab.api import create_app
from studio_lab.fixtures import review_template
from studio_lab.runtime import Studio
assert consumer.stdin and consumer.stdout and consumer.stderr
report = None
count = 0
try:
    with tempfile.TemporaryDirectory(prefix='eva-installed-handoff-') as temp:
        service = Studio(Path(temp) / 'studio.sqlite')
        try:
            service.save('lab', review_template(), 0)
            with TestClient(create_app(service, fixture_access={code: ('lab', 'reviewer'), author_code: ('lab', 'author')})) as transport:
                consumer.stdin.write((json.dumps({'author': author_code, 'reviewer': code}) if supplier else code) + '\n'); consumer.stdin.flush()
                for line in consumer.stdout:
                    message = json.loads(line)
                    if 'report' in message:
                        report = message['report']; continue
                    request = message['request']
                    response = transport.request(request['method'], request['url'], **request['kwargs'])
                    count += 1
                    service.work_next()
                    consumer.stdin.write(json.dumps({'status': response.status_code, 'body': response.json()}) + '\n'); consumer.stdin.flush()
        finally:
            service.close()
    consumer.stdin.close()
    error = consumer.stderr.read()
    result = consumer.wait(timeout=20)
    if result or report is None:
        raise RuntimeError(f'Installed SDK consumer failed with exit {result}: {error}')
    assert not attempts
    report['public_api_requests'] = count
    report['host_forbidden_attempts'] = len(attempts)
    print(json.dumps(report, indent=2))
finally:
    if consumer.poll() is None:
        consumer.terminate(); consumer.wait(timeout=10)
