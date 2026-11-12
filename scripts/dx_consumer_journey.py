"""Installed-environment side of the M1 consumer rehearsal."""

import json
import shutil
import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
from eva_workflow_sdk import Client, DecisionRequest, WorkflowBundle
from eva_workflow_sdk.integration import generate_integration_project, write_integration_project

PY_LOST_ACK = """
import json, os, sys
from pathlib import Path
from eva_workflow_sdk import Client, LoopbackTransport
from store import Store
from worker import execute
from workflow import bind

origin, key, mode = sys.argv[1:]
with LoopbackTransport(origin) as transport:
    class Wrapped:
        def request(self, method, url, **kwargs):
            response = transport.request(method, url, **kwargs)
            if method == 'POST' and url == '/api/submissions':
                assert response.status_code == 202
                if mode == 'crash':
                    os._exit(73)
                raise OSError('Simulated loss after server admission.')
            return response
    with Client(Wrapped()) as client:
        client.sign_in_fixture(sys.stdin.readline().strip())
        store = Store(Path('worker.sqlite'))
        try:
            inputs = json.loads(Path('example-input.json').read_text())
            print(json.dumps(execute(bind(client), store, 'submit', key, inputs)))
        finally:
            store.close()
"""

TS_LOST_ACK = """
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { Client, createLoopbackTransport } from '@eva/workflow-client';
import { Store } from './store.mjs';
import { execute } from './worker.mjs';
import { bind } from './workflow.ts';

const [origin, key, mode] = process.argv.slice(1);
const transport = createLoopbackTransport(origin);
const client = new Client(async (path, options) => {
  const response = await transport(path, options);
  if (options.method === 'POST' && path === '/api/submissions') {
    assert.equal(response.status, 202);
    if (mode === 'crash') process.exit(73);
    throw new Error('Simulated loss after server admission.');
  }
  return response;
});
const store = new Store('worker.sqlite');
try {
  await client.connect();
  await client.signInFixture(readFileSync(0, 'utf8').trim());
  const inputs = JSON.parse(readFileSync('example-input.json', 'utf8'));
  console.log(JSON.stringify(await execute(bind(client), store, 'submit', key, inputs)));
} finally {
  store.close();
  client.close();
  transport.close();
}
"""

PY_TRACE = """
import sys
from eva_workflow_sdk import Client
from workflow import bind

with Client.loopback(sys.argv[1]) as client:
    client.sign_in_fixture(sys.stdin.readline().strip())
    handle = bind(client).reopen(sys.argv[2])
    assert handle.inspect().status == 'completed'
    assert len(handle.trace().receipts) >= 2
"""

TS_TRACE = """
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { Client, createLoopbackTransport } from '@eva/workflow-client';
import { bind } from './workflow.ts';

const [origin, runId] = process.argv.slice(1);
const client = new Client(createLoopbackTransport(origin));
try {
  await client.connect();
  await client.signInFixture(readFileSync(0, 'utf8').trim());
  const handle = bind(client).reopen(runId);
  assert.equal((await handle.inspect()).status, 'completed');
  assert.ok((await handle.trace()).receipts.length >= 2);
} finally {
  client.close();
}
"""


PY_BRIDGE = """
import json, os, sys
from pathlib import Path
from eva_workflow_sdk import Client
from store import Store
from worker import execute
from workflow import bind

class Transport:
    def request(self, method, url, **kwargs):
        print(json.dumps(dict(method=method, url=url, body=kwargs['json'], headers=kwargs['headers'])), flush=True)
        response = json.loads(input())
        return type('Response', (), {'status_code': response['status'], 'json': lambda self: json.loads(response['text'])})()

def run():
    action, key, input_path, mode = sys.argv[1:]
    code = input()
    with Client(Transport()) as client:
        client.sign_in_fixture(code)
        workflow = bind(client)
        if action == 'trace':
            handle = workflow.reopen(key)
            assert handle.inspect().status == 'completed'
            assert len(handle.trace().receipts) >= 2
            return {}
        store = Store(Path('worker.sqlite'))
        try:
            inputs = json.loads(Path(input_path).read_text()) if input_path else None
            return execute(workflow, store, action, key, inputs)
        finally:
            store.close()

try:
    print(json.dumps({'result': run()}), flush=True)
except Exception:
    raise SystemExit(1) from None
"""

TS_BRIDGE = """
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createInterface } from 'node:readline';
import { Client } from '@eva/workflow-client';
import { Store } from './store.mjs';
import { execute } from './worker.mjs';
import { bind } from './workflow.ts';

const lines = createInterface({ input: process.stdin });
const reader = lines[Symbol.asyncIterator]();
const [action, key, inputPath] = process.argv.slice(2);
const client = new Client(async (url, options) => {
  console.log(JSON.stringify({ method: options.method, url, body: options.body ? JSON.parse(options.body) : null, headers: options.headers }));
  const { value } = await reader.next();
  const response = JSON.parse(value);
  return { status: response.status, text: async () => response.text, json: async () => JSON.parse(response.text) };
});
try {
  const { value: code } = await reader.next();
  await client.connect();
  await client.signInFixture(code);
  const workflow = bind(client);
  if (action === 'trace') {
    const handle = workflow.reopen(key);
    assert.equal((await handle.inspect()).status, 'completed');
    assert.ok((await handle.trace()).receipts.length >= 2);
    console.log(JSON.stringify({ result: {} }));
  } else {
    const store = new Store('worker.sqlite');
    try {
      const inputs = inputPath ? JSON.parse(readFileSync(inputPath, 'utf8')) : undefined;
      console.log(JSON.stringify({ result: await execute(workflow, store, action, key, inputs) }));
    } finally {
      store.close();
    }
  }
} catch {
  process.exitCode = 1;
} finally {
  client.close();
  lines.close();
  process.stdin.pause();
}
"""


def run_bridge(
    app, service, project, python, code, action, key, input_path="", *, mode="", expected=0
):
    from threading import Timer

    from fastapi.testclient import TestClient

    if python:
        launch = [sys.executable, "-c", PY_BRIDGE]
    else:
        launch = ["node", "--input-type=module", "-e", TS_BRIDGE, "--", "bridge"]
    result = None
    with (
        TestClient(app) as transport,
        subprocess.Popen(
            [*launch, action, key, input_path, mode],
            cwd=project,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
        ) as child,
    ):
        assert child.stdin is not None and child.stdout is not None
        watchdog = Timer(25, child.kill)
        watchdog.start()
        try:
            child.stdin.write(code + "\n")
            child.stdin.flush()
            for line in child.stdout:
                message = json.loads(line)
                if "result" in message:
                    assert code not in line
                    result = message["result"]
                    break
                method, url = message["method"], message["url"]
                assert url.startswith("/api/") and method in {"GET", "POST"}
                if method == "GET" and url.startswith("/api/runs/"):
                    service.work_next()
                response = transport.request(
                    method, url, json=message["body"], headers=message["headers"]
                )
                if mode and method == "POST" and url == "/api/submissions":
                    assert response.status_code == 202
                    if mode == "crash":
                        child.kill()
                        break
                    response_text = "malformed acknowledgement"
                else:
                    response_text = response.text
                child.stdin.write(
                    json.dumps({"status": response.status_code, "text": response_text}) + "\n"
                )
                child.stdin.flush()
            child.stdin.close()
            return_code = child.wait(timeout=5)
        finally:
            watchdog.cancel()
            if child.poll() is None:
                child.kill()
        if return_code != expected:
            raise RuntimeError(
                f"Installed {project.name} {action} failed with {return_code}. Child output withheld."
            )
    return result


def check_language(
    language, workspace, origin, author, reviewer, codes, package, tsc, app=None, service=None
):
    project = workspace.parent / language
    python = language == "python"
    executable = [sys.executable, "worker.py"] if python else ["node", "worker.mjs"]
    before = {run["id"] for run in author.history()}
    database = project / "worker.sqlite"

    def child(arguments, *, code=None, expected=0, label):
        process = subprocess.run(
            arguments,
            cwd=project,
            input=(code + "\n") if code else "",
            capture_output=True,
            text=True,
            timeout=25,
            check=False,
        )
        if process.returncode != expected or any(
            code in process.stdout or code in process.stderr for code in codes.values()
        ):
            raise RuntimeError(f"{language} {label} failed. Child output withheld.")
        return process.stdout

    def worker(action, key, input_path=None, *, expected=0):
        if app is not None:
            return run_bridge(
                app,
                service,
                project,
                python,
                codes["author"],
                action,
                key,
                input_path or "",
                expected=expected,
            )
        result = child(
            executable
            + ["--origin", origin, "--database", str(database), action, "--key", key]
            + (["--input", input_path] if input_path else []),
            code=codes["author"],
            expected=expected,
            label=action,
        )
        return json.loads(result) if expected == 0 else None

    def parallel(action, key, input_path=None):
        with ThreadPoolExecutor(max_workers=2) as pool:
            jobs = [pool.submit(worker, action, key, input_path) for _ in range(2)]
            return [job.result() for job in jobs]

    def decide(snapshot, decision):
        review_id = snapshot["review_id"]
        review = reviewer.get_review(review_id)
        assert review.status == "pending"
        reviewer.decide_review(
            review_id,
            DecisionRequest(
                packet_digest=review.packet_digest,
                decision=decision,
                reason="Packaged consumer fixture decision",
                idempotency_key=f"decision-{snapshot['request_key']}",
            ),
        )

    if python:
        child([sys.executable, "-m", "unittest", "test_worker"], label="generated tests")
    else:
        target = project / "node_modules/@eva/workflow-client"
        target.parent.mkdir(parents=True)
        shutil.copytree(package, target)
        child(["node", "--test", "worker.test.mjs"], label="generated tests")
        child(
            [
                tsc,
                "--strict",
                "--noEmit",
                "--target",
                "es2022",
                "--module",
                "nodenext",
                "workflow.ts",
            ],
            label="generated client typecheck",
        )

    key = f"{language}-approve"
    example = "example-input.json"
    assert all(
        item["state"] in {"awaiting_review", "unknown"} for item in parallel("submit", key, example)
    )
    paused = worker("inspect", key)
    assert paused["state"] == "awaiting_review" and paused["approved"] is False
    assert worker("consume", key)["effect_recorded"] is False
    assert worker("submit", key, example) == paused
    assert len({run["id"] for run in author.history()} - before) == 1
    decide(paused, "approve")
    completed = worker("inspect", key)
    assert completed["state"] == "completed" and completed["approved"] is True
    assert completed["run_id"] == paused["run_id"] and completed["effect_recorded"] is False
    consumed = parallel("consume", key)
    assert sorted(item["effect_recorded"] for item in consumed) == [False, True]
    assert all(item["run_id"] == paused["run_id"] for item in consumed)
    assert worker("consume", key)["effect_recorded"] is False
    trace = (
        [sys.executable, "-c", PY_TRACE]
        if python
        else ["node", "--input-type=module", "-e", TS_TRACE]
    )
    if app is not None:
        run_bridge(app, service, project, python, codes["author"], "trace", completed["run_id"])
    else:
        child(trace + [origin, completed["run_id"]], code=codes["author"], label="read-only trace")

    stale = "stale-input.json"
    (project / stale).write_text(json.dumps({"request_id": "REQ-STALE"}), encoding="utf-8")
    worker("submit", key, stale, expected=1)
    blocked_key = f"{language}-blocked"
    assert worker("submit", blocked_key, stale)["state"] == "blocked"
    assert worker("consume", blocked_key)["effect_recorded"] is False

    reject_key = f"{language}-reject"
    pending = worker("submit", reject_key, example)
    decide(pending, "reject")
    rejected = worker("consume", reject_key)
    assert rejected["state"] == "rejected" and rejected["effect_recorded"] is False

    lost_ack = (
        [sys.executable, "-c", PY_LOST_ACK]
        if python
        else ["node", "--input-type=module", "-e", TS_LOST_ACK]
    )
    for mode, expected in (("lost", 0), ("crash", 73)):
        recovery_key = f"{language}-{mode}"
        history = {run["id"] for run in author.history()}
        unknown = {"state": "unknown", "request_key": recovery_key}
        if app is not None:
            result = run_bridge(
                app,
                service,
                project,
                python,
                codes["author"],
                "submit",
                recovery_key,
                example,
                mode=mode,
                expected=0 if mode == "lost" else -9,
            )
        else:
            output = child(
                lost_ack + [origin, recovery_key, mode],
                code=codes["author"],
                expected=expected,
                label=mode,
            )
            result = json.loads(output) if mode == "lost" else None
        if mode == "lost":
            assert result == unknown
        assert worker("inspect", recovery_key) == unknown
        assert worker("submit", recovery_key, example) == unknown
        (admitted,) = {run["id"] for run in author.history()} - history
        recovered = worker("replay", recovery_key)
        assert recovered["state"] == "awaiting_review" and recovered["run_id"] == admitted
        assert worker("replay", recovery_key) == recovered
        assert {run["id"] for run in author.history()} - history == {admitted}

    with sqlite3.connect(database) as store:
        intents = store.execute("SELECT COUNT(run_id) FROM intents").fetchone()[0]
        effects = store.execute("SELECT run_id, fields FROM effects").fetchall()
    assert intents == len({run["id"] for run in author.history()} - before) == 5
    assert effects == [
        (completed["run_id"], '{"recommendation":"Send the synthetic quote for review."}')
    ]
    return {
        "admitted_runs": intents,
        "application_effects": len(effects),
        "scenarios": [
            "approve",
            "reject",
            "blocked",
            "lost_ack",
            "process_crash",
            "concurrent_submit",
            "concurrent_consume",
            "read_only_reopen",
            "trace",
        ],
    }


def exercise(
    origin,
    workspace,
    package,
    tsc,
    version,
    codes,
    transport,
    reviewer_transport,
    app=None,
    service=None,
):
    starter = WorkflowBundle.load((workspace / "workflow.bundle.json").read_bytes())
    workflow_id = starter.content.workflow.id
    with Client(transport) as author, Client(reviewer_transport) as reviewer:
        author.sign_in_fixture(codes["author"])
        reviewer.sign_in_fixture(codes["reviewer"])
        if app is not None:
            author.import_bundle(starter)
        draft = next(item for item in author.workflows() if item["spec"]["id"] == workflow_id)
        for operation in starter.content.operations:
            author.approve(operation.id)
        release_id = author.publish(workflow_id, draft["revision"])["id"]
        contract = author.get_release_contract(release_id)

        def download(language):
            response = transport.get(
                f"/api/releases/{release_id}/integration",
                params={"language": language},
                headers={"x-studio-csrf": author.csrf},
            )
            response.raise_for_status()
            return response.json()

        downloads = {language: download(language) for language in ("python", "typescript")}
        author.save(
            {**draft["spec"], "name": "Changed draft after consumer export"}, draft["revision"]
        )
        assert contract.dumps() == author.get_release_contract(release_id).dumps()

        reports = {}
        for language, exported in downloads.items():
            assert exported == download(language)
            assert exported["manifest"] == contract.manifest(version)
            assert exported["files"] == generate_integration_project(contract, language)
            project = workspace.parent / language
            assert write_integration_project(contract, language, project) == exported["files"]
            for path, text in exported["files"].items():
                assert (project / path).read_text(encoding="utf-8") == text
                assert all(code not in text for code in codes.values())
            reports[language] = check_language(
                language,
                workspace,
                origin,
                author,
                reviewer,
                codes,
                Path(package),
                tsc,
                app,
                service,
            )
        print(json.dumps({"immutable_exports": True, "projects": reports}))


def main() -> None:
    origin, studio_dir, package, tsc, version = sys.argv[1:]
    workspace = Path(studio_dir)
    codes = json.load(sys.stdin)
    if origin == "asgi":
        from secrets import token_urlsafe

        from fastapi.testclient import TestClient

        from studio_lab.api import create_app
        from studio_lab.runtime import Studio

        codes = {subject: token_urlsafe(24) for subject in ("author", "reviewer")}
        service = Studio(workspace / "studio.sqlite")
        try:
            app = create_app(
                service, fixture_access={code: ("lab", subject) for subject, code in codes.items()}
            )
            with TestClient(app) as author, TestClient(app) as reviewer:
                exercise(
                    origin, workspace, package, tsc, version, codes, author, reviewer, app, service
                )
        finally:
            service.close()
    else:
        with (
            httpx.Client(
                base_url=origin, trust_env=False, follow_redirects=False, timeout=5
            ) as author,
            httpx.Client(
                base_url=origin, trust_env=False, follow_redirects=False, timeout=5
            ) as reviewer,
        ):
            exercise(origin, workspace, package, tsc, version, codes, author, reviewer)


if __name__ == "__main__":
    main()
