# Milestone 2A: durable execution and safe recovery

**Historical milestone 2A contract:** [Milestone 2B](MILESTONE2B_HANDOFF.md) extends this with SDK 0.4.0, human approval and durable continuation. Use that handoff for current approval workflows; the restrictions below describe the earlier slice.

This is the first part of milestone 2 in the separate `eva-workflow-studio-lab`
experiment. SDK 0.3.0 adds durable submission, status polling and recovery for local
synthetic workflows. The original `eva-force-backend-fixture`, its copied baseline,
and the financial DSR/ACR implementation remain unchanged.

Human approval/resume, cancellation, enterprise roles and identity, live connectors,
external models and distributed deployment remain later work. A saved result still
has **review pending**. This milestone does not establish production readiness or
Finance acceptance.

## Setup and run

From `/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab`:

```sh
uv sync --offline --frozen --extra trusted
uv pip install --python .venv/bin/python --offline --no-deps -e packages/eva-workflow-sdk
npm --prefix studio-ui ci --offline --ignore-scripts --no-audit --no-fund
npm --prefix studio-ui run build
uv run --offline --frozen --extra trusted python -m studio_lab.server --port 8788 --database milestone2-demo.sqlite
```

Open `http://127.0.0.1:8788` in Chrome. Use an available port and a new synthetic
workspace file for your first rehearsal. The server stays in the foreground and
binds only to loopback. Keep the terminal open; stop with Ctrl-C. The worker is a
thread owned by that same process and stops with it. There is no OS service,
detached process or worker endpoint.

**Retain the database to test restart recovery.** Omitting `--database` creates a
temporary workspace that is removed on normal shutdown. A new process must open
the same database and use compatible workflow/runtime contracts to resume its runs.
Sessions are deliberately ephemeral: reload Chrome or construct a new SDK client
after a restart. Run IDs, releases, receipts and request keys remain in the database.
Do not delete the sibling lock file while the runtime is open.

The preserved root dependency files are unchanged. Repeat the editable SDK install
after an exact `uv sync`. All dependencies must already be cached; no command here
downloads packages. The optional native `langgraph-checkpoint-sqlite` distribution
was absent from this workstation's cache, so this milestone adds no dependency on it.

## Visual rehearsal

1. Open the service workflow and choose **Queue durable run** in the run panel.
   This saves/publishes as needed and returns an accepted run. The existing
   **Publish & run / Run workflow** action retains its synchronous behavior.
2. Observe queued/running/completed or blocked status. **Execution events** shows
   submission, worker starts, recovery and safe retry events with UTC timestamps.
   **Refresh run status** is available in both the builder and history inspector.
3. Leave the page and reopen the run from **Run history**. Inspect the saved result
   and source receipts as in `SDK_HANDOFF.md`.
4. Choose the stale service input and queue it. It blocks with `stale_source`, no
   result, and a retained diagnostic; it does not automatically retry.
5. For a visible queue, start the server with the additional `--no-worker` flag.
   Queue a run, note its ID, stop with Ctrl-C, and restart without that flag using
   the same database. Reload Chrome. The same ID completes in history.

Polling is read-only and stops on failure or after a bounded interval. A stopped
poll does not cancel the accepted run. Reopen history or use Refresh run status.
A lost submission response retains the original request key in the open editor;
retrying that same version/input recovers the same run. After reloading the page,
check history before deliberately starting another run.

## Public API and SDK contracts

| Method | Behavior |
|---|---|
| `POST /api/submissions` | Validates a pinned release and inputs, atomically saves run + request key, and returns 202 without dispatching in the request. |
| `GET /api/runs/{id}` | Returns authoritative status, verified result/receipts and bounded execution metadata. |
| `GET /api/runs` | Up to 100 recent workspace-scoped summaries. |
| Existing evidence endpoint | Traces receipts without database access. |
| Existing `POST /api/runs` | Retains synchronous execution for existing demos and clients. |

Submission uses `{release_id, inputs, idempotency_key}`. Team, epoch, checkpoint,
retry settings and fault controls cannot be supplied. All mutations require the
existing local session/CSRF boundary. The service admits at most 100 unfinished
runs per workspace. A request key is scoped to the workspace and shared across
both submission methods; changed release/inputs under the same key are refused.

Durable states are `queued → running → completed | blocked`; after a safe restart,
`running → recovering → running`. Completed and blocked runs remain terminal.
The runtime never treats a repeated submission as permission to replay a blocked
operation. Approval, cancellation and public checkpoint editing are absent.

Run the Python rehearsal against your foreground server with its worker enabled.
Change the port in `base_url` if you chose another one. Keep the same key to
inspect the same run on a second invocation.

```sh
uv run --offline --frozen --extra trusted python - <<'PY'
import httpx
from eva_workflow_sdk import Client

with httpx.Client(base_url="http://127.0.0.1:8788", trust_env=False, timeout=15) as transport:
    client = Client(transport)
    draft = next(item for item in client.workflows() if item["spec"]["id"] == "service-brief")
    release = client.publish("service-brief", revision=draft["revision"])
    accepted = client.submit_run(release["id"], {"case_id": "CASE-1042"}, key="handoff-urgent-001")
    run = client.wait_for_run(accepted.id, timeout=30)
    assert run.result and run.result.review == "pending"
    saved = client.get_evidence(run.id, run.result.receipt_id)
    model_ref = saved.lineage["summary"].receipt_id
    assert model_ref is not None
    model = client.get_evidence(run.id, model_ref)
    source_ref = model.lineage["description"].receipt_id
    assert source_ref is not None
    source = client.get_evidence(run.id, source_ref)
    assert (saved.operation_id, model.operation_id, source.operation_id) == (
        "publish", "model.summary.v1", "case.lookup.v1"
    )
    print(run.id, run.status, run.result.review)
    for receipt in (saved, model, source):
        print(receipt.operation_id, receipt.id, receipt.invocation_id, receipt.content_digest)

    accepted = client.submit_run(release["id"], {"case_id": "CASE-STALE"}, key="handoff-stale-001")
    stale = client.wait_for_run(accepted.id, timeout=30)
    assert stale.status == "blocked" and stale.result is None
    assert stale.reason and stale.reason.code == "stale_source"
    print(stale.id, stale.reason.code, stale.reason.message)
PY
```

On an ambiguous submission failure, `StudioRequestError.request_key` retains the
key. Explicitly replay the same release, inputs and key; do not generate a new key.
On a `StudioWaitTimeout`, pass its `run_id` to `client.get_run` to inspect the
same accepted run. The wait method never submits work, retries a failed HTTP request or cancels a run.
Polling timeouts are checked between requests; the caller's transport owns each
request timeout and lifecycle.

TypeScript supplies equivalent `submitRun(releaseId, inputs, requestKey)`,
`waitForRun(runId, timeoutMs, intervalMs)` and `inspect(runId)` methods.
`StudioWaitTimeout.runId` and `StudioRequestError.requestKey` preserve identity.
`examples/supplier_review/typescript-consumer.mjs` uses durable execution through
the installed package. Python recomputes receipt content hashes; TypeScript checks
response shape and reported integrity, as in milestone 1.

In-process `create_app` intentionally does not spawn a worker. Deterministic test
hosts explicitly call `service.work_next()`; the foreground server owns the
worker loop. Public SDK consumers do not need or receive that internal method.

## Recovery rules

| Failure window | Result |
|---|---|
| Accepted, before claim/dispatch | The saved queue survives restart. |
| Checkpoint saved before the next dispatch | Native LangGraph resumes from that checkpoint. |
| Receipt committed, next graph checkpoint not saved | Reuse that receipt and its branch outcome; do not invoke the completed step again. |
| Operation started, receipt not committed | Block as `outcome_unknown`. No automatic replay, even if a fixture probably returned successfully. |
| Result committed, final checkpoint not saved | Keep the completed run and its one result; do not publish again. |
| Explicit trusted transient failure known to have had no effect | Native retry policy permits up to three step attempts, counted durably. |
| Unknown exception/timeout | Block; never infer safe retry from an exception name. |
| Repeated process interruptions | At most three worker attempts per run; further recovery blocks. |
| Revoked/changed operation, corrupted receipt/checkpoint or obsolete worker | Refuse new execution/publication and retain evidence for inspection. |

`RetryableFixtureError` is an internal trusted-fixture signal. It cannot be selected
in an imported operation or API request. No live adapter is qualified to use it.
Retries and restarts preserve stored digests and exact decimal strings.

The runtime rechecks the pinned release, operation approval and contract content
before recovery, fences duplicate callbacks while an invocation is active, and
rechecks approval before receipt commit and publication. Only the built-in
fixture diagnoses surface from dispatch. Unexpected adapter exceptions and
uncommitted outcomes use bounded reason codes and messages. An unreadable run
record retains its bounded integrity error on inspection. An unreadable historical
record can also make the recent history list return that error. Healthy runs
remain dispatchable and inspectable by ID. Rows with known pending status and
rows whose JSON cannot be read still count toward queue capacity. Synthetic fixture
freshness rules remain their existing rules; live source freshness across downtime
and real external side-effect reconciliation need separate qualification.

## Implementation boundary

LangGraph owns traversal, conditional edges, checkpoint creation/resumption and
bounded retries. Graph channels contain only `run_id` and `outcome`, plus framework
control markers. Source payloads and authority remain in the trusted receipt store.

`studio_lab/checkpoints.py` implements the installed native `BaseCheckpointSaver`
interface over the already-owned SQLite database. It is a narrow, synchronous,
JSON-only storage adapter for this sequential acyclic compiler. It does not load
pickle, invoke object revivers, accept public thread IDs or enable time travel,
subgraphs, delta channels or arbitrary checkpoint edits. It stores native pending
writes while discarding exception-text writes. It is not a general replacement for
the native SQLite/PostgreSQL packages; qualify a standard production backend later.

Receipts and run transitions commit atomically. Graph checkpoints commit separately;
the trusted step callback reconciles a lagging checkpoint through the committed
receipt. Every step and checkpoint write checks the current internal worker epoch.
A file owner lock permits one runtime process per database, with thread-safe claims.
This is local restart recovery, not distributed leases, failover or an exactly-once
guarantee for external services. Checksums detect inconsistency, not privileged
administrator tampering.

## Failure rehearsal and verification

```sh
uv run --offline --frozen --extra trusted python scripts/recovery_demo.py
uv run --offline --frozen --extra trusted pytest -q studio_tests
studio-ui/node_modules/.bin/tsc -p packages/eva-workflow-client/tsconfig.json
node --test packages/eva-workflow-client/client.test.mjs
uv run --offline --frozen --extra trusted python scripts/foundation_demo.py
uv run --offline --frozen --extra trusted python scripts/studio_demo.py
uv run --offline --frozen --extra trusted python -m studio_lab.developer examples/service_brief.bundle.json
uv run --offline --frozen --extra trusted python -m studio_lab.developer examples/supplier_review/workflow.bundle.json
```

The recovery demo runs five real process-exit scenarios: source receipt gap, branch
gap, uncertain outcome, publication gap and supplier receipt gap. It stops children
with deliberate exit code 73 at fixed private test seams, then starts fresh
interpreters against the same temporary databases. It verifies unchanged run and
receipt IDs, one committed result, explicit request replay and blocked uncertainty.
The supervisor launches bounded child interpreters; every child installs the
IP/DNS/process audit guard before application imports. Inspection uses the SDK/API
only. Temporary workspaces are removed after the rehearsal.

Browser verification uses installed Chrome and loopback only:

```sh
STUDIO_BROWSER_EXECUTABLE='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' \
  node scripts/durable_browser_check.mjs
```

This script owns foreground child servers on port 8789, stops each normally and
checks the port closes. It needs that port free (or set `STUDIO_BROWSER_PORT`). It
serves `provenance/milestone2/ui`, the reviewed build. To regenerate that build:
`npm --prefix studio-ui run build -- --outDir ../provenance/milestone2/ui`.
Use `STUDIO_BROWSER_UI_DIR` for an alternate build and
`STUDIO_BROWSER_OUTPUT_DIR` to preserve earlier reports and screenshots.
Run the two earlier browser scripts against separate fresh workspaces, not in
parallel against the same catalog.

## Packages and compatibility

- `artifacts/sdk/eva_workflow_sdk-0.3.0-py3-none-any.whl`
- `artifacts/sdk/eva_workflow_sdk-0.3.0.tar.gz`
- `artifacts/sdk/eva-workflow-client-0.3.0.tgz`

Use the offline installation commands in `SDK_HANDOFF.md` with these versions.
With a fresh normal server already running, verify installed package consumption:

```sh
uv run --offline --frozen --extra trusted python scripts/sdk_package_check.py --loopback http://127.0.0.1:8788
```

The Python wheel authors/validates without Studio or LangGraph. Its separate
installed consumer (`examples/service_durable_consumer.py`) adds cached httpx as
the caller-owned transport and verifies a durable service run, three receipts,
replay and a stale block. The installed TypeScript tarball submits, waits, traces
and replays a durable supplier run. The
original Python service/supplier consumers still verify synchronous compatibility.
SDK 0.3 keeps the existing wire authoring schemas and workflow bundles. Upgrade
clients before reading durable runs: strict 0.2 clients do not understand the new
states and execution metadata. Old synchronous records remain readable, and old
interrupted runs without recovery metadata remain blocked. Back up a stopped
synthetic workspace before upgrading; downgrading a 0.3 workspace is unsupported.
No existing user database was upgraded by this implementation task.

Run DSR, ACR, stale DSR, the 489-test financial baseline, release verification and
preservation using `START_STUDIO.md`. See [MILESTONE2_VERIFICATION.md](MILESTONE2_VERIFICATION.md)
for the initial implementation results and [MILESTONE2_INDEPENDENT_REVIEW.md](MILESTONE2_INDEPENDENT_REVIEW.md)
for the independent rehearsal, findings and follow-up evidence.
