# EVA Studio: local visual workflow experiment

**Current offline pilot:** start with [PILOT_HANDOFF.md](PILOT_HANDOFF.md) for SDK
0.4.1, both business examples, the demonstration and final acceptance evidence.
The milestone sections below retain the earlier development history.

This is a separate experimental copy of the EVA Force fixture. **Start here for the visual builder.** The root `README.md` and `qualification/` remain the preserved handoff for the original DSR/ACR implementation.

The demos use **React Flow**, shared **shadcn/ui** components, a versioned workflow definition, packaged **Python and TypeScript SDKs**, and real **LangGraph** execution. Azure Functions and Snowflake are synthetic operation contracts; AI output is scripted. No cloud service, database account, model, external endpoint, telemetry, or source write is connected.

**Milestone 1:** Start with [SDK_HANDOFF.md](SDK_HANDOFF.md) for portable bundles, typed contracts, the connector extension interface, the supplier-review example, and isolated consumer setup. [SDK_INDEPENDENT_REVIEW.md](SDK_INDEPENDENT_REVIEW.md) records the latest independent review and fixes; [SDK_VERIFICATION.md](SDK_VERIFICATION.md) retains the initial milestone verification. The original independent Studio review remains historical evidence for its earlier version.

**Milestone 2A:** [MILESTONE2_HANDOFF.md](MILESTONE2_HANDOFF.md) covers durable
submission, foreground execution, restart recovery, SDK 0.3 and failure rehearsals.
[MILESTONE2_INDEPENDENT_REVIEW.md](MILESTONE2_INDEPENDENT_REVIEW.md) records the
independent recovery/security review and fixes.
[MILESTONE2_VERIFICATION.md](MILESTONE2_VERIFICATION.md) retains the initial author-run results.

**Milestone 2B:** [MILESTONE2B_HANDOFF.md](MILESTONE2B_HANDOFF.md) adds human review, durable pause/continuation, synthetic reviewer permissions, and SDK 0.4.0. Use its separate UI build and `--review-fixtures` startup for the approval demo. [MILESTONE2B_VERIFICATION.md](MILESTONE2B_VERIFICATION.md) records author-run verification.

## Open the demo

From `/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab`:

```sh
uv sync --offline --frozen --extra trusted
uv pip install --python .venv/bin/python --offline --no-deps -e packages/eva-workflow-sdk
uv run --offline --frozen --extra trusted python -m studio_lab.server --port 8787
```

Open **http://127.0.0.1:8787**. Keep that terminal open. Press **Ctrl-C** to stop. The default database is temporary and removed when the server stops. To keep your own synthetic drafts and runs between sessions, use a new local file:

```sh
uv run --offline --frozen --extra trusted python -m studio_lab.server --port 8787 --database studio-demo.sqlite
```

The server binds to `127.0.0.1` and serves the build from `studio-ui/dist` by default. If the port is occupied, choose another port and use a fresh temporary workspace. Each persistent database has one Studio owner and a sibling `.lock` file. Keep that file in place while using the database. Studio resolves symbolic links to the same location and refuses hard-linked databases.

## Ten-minute developer rehearsal

1. Open **Service response brief**. Select **Read service case** on the canvas. In **Contract**, inspect its input and response schema; in **Configure**, inspect the `case_id` mapping.
2. Select **Publish & run** with the urgent case. The result is saved with **Review pending**. The AI summary is marked **AI draft**.
3. In the receipt inspector, expand **Input provenance**. Trace `summary` to `model.summary.v1`. Expand provenance again and trace `description` to `case.lookup.v1`. Receipt, invocation, release and content digests remain available through the API. No database access is needed.
4. Select **Routine case · direct result** and run again. The branch skips the scripted AI step.
5. Select **Stale case · safely blocked** and run. Expect `stale_source`, a 26-hour source against the fixed 24-hour limit, and no saved result. History preserves the earlier successful runs.
6. Use **Duplicate workflow** beside Save draft. In **API & SDK**, rename the copy and save it. Your original template remains separate. Saved workflows can be reopened from this view after saving the current draft.
7. Back in Builder, choose **Register endpoint**. Keep the example `region` request and `response_window` response. Give the operation a unique versioned ID. Save its draft, then select **Approve fixture** in the library. Approval here is an explicit local demo action, not enterprise separation of duties.
8. Add the new operation. Map `region` from **Read customer context → region**. In the connection form, connect Read customer context → your new step, then your new step → Needs priority response? Each connection replaces that source's existing exit. Select **Save brief for review**, add a result field, name it `response_window`, and map it from the new operation's `response_window`. Publish and run the urgent case again.
9. Add an unconnected Condition and select **Check workflow**. Publishing is refused with a readable issue. **Undo** restores the prior draft. Nodes can be moved with the mouse or focused and moved with arrow keys; connection forms provide an alternative to dragging handles.
10. Open **Run history**, select an older run, and inspect its receipts. **API & SDK** exports the editable workflow JSON and shows the equivalent SDK call pattern.

The browser retains unsaved work when an action fails. On a save conflict, your edits stay open and the other window's revision stays saved. Save your work before switching saved workflows. After a lost run response, check **Run history** first. In the same open editor, retry the same published version and input text to recover the original run. A successful response clears the retry key, so the next click starts a new run.

## Offline SDK rehearsal

```sh
uv run --offline --frozen --extra trusted python scripts/studio_demo.py
```

This uses in-process ASGI, not a network listener. It checks both branches, the blocked case, idempotency, and the result → model → source receipt trace. An audit guard fails on IP networking, DNS or child-process attempts, including attempts caught by application code. Add `--database new-rehearsal.sqlite` to retain the synthetic history. That option refuses to overwrite an existing file.

`studio_lab.sdk.Client` accepts an injected transport. The editor and SDK use the same `/api` authoring, publication, run and evidence routes. The SDK can list/register/approve operation contracts and save another workflow without changing the execution code. `studio_tests/test_studio.py` contains that second-workflow example.

Use the code below with an open loopback server. `StudioRequestError` exposes a bounded status code when the transport provides one. If a run response is lost, keep `error.request_key` and check history. To replay, pass that key with the same release and inputs.

```python
import httpx
from eva_workflow_sdk import Client, StudioRequestError

with httpx.Client(base_url="http://127.0.0.1:8787", trust_env=False, timeout=15) as transport:
    studio = Client(transport)
    draft = next(item for item in studio.workflows() if item["spec"]["id"] == "service-brief")
    release = studio.publish("service-brief", draft["revision"])
    inputs = {"case_id": "CASE-1042"}
    try:
        run = studio.run(release["id"], inputs)
    except StudioRequestError as error:
        print("Review run history before retrying.", error.request_key)
        raise
    if run["result"]:
        result = studio.evidence(run["id"], run["result"]["receipt_id"])
        print(result["content_digest"])
```

## Rebuild and verify

Python 3.12 and Node 24 were used. Dependency versions are locked. Package downloads were explicitly authorized for setup only. This workstation now has the required caches. No runtime download is performed.

```sh
uv sync --offline --frozen --extra trusted
uv pip install --python .venv/bin/python --offline --no-deps -e packages/eva-workflow-sdk
npm --prefix studio-ui ci --offline --ignore-scripts --no-audit --no-fund
uv run --offline --frozen --extra trusted python scripts/design_tokens.py
npm --prefix studio-ui run build
uv run --offline --frozen --extra trusted pytest -q studio_tests
uv run --offline --frozen --extra trusted mypy studio_lab
uv run --offline --frozen --extra trusted ruff check studio_lab studio_tests scripts
uv run --offline --frozen --extra trusted pytest -q tests
uv run --offline --frozen --extra trusted python qualification/demo.py dsr --inspect
uv run --offline --frozen --extra trusted python qualification/demo.py acr --inspect
uv run --offline --frozen --extra trusted python qualification/demo.py dsr-stale --inspect
uv run --offline --frozen --extra trusted python qualification/release.py
uv run --offline --frozen --extra trusted python scripts/verify_preservation.py
```

On a new workstation, an authorized package-setup step must populate the npm/uv caches before these offline commands can succeed. A browser binary must also already exist to run the browser rehearsal; it does not download one automatically.

Start a **fresh temporary** server in a separate foreground terminal. If port 8787 is already serving a workspace, run this separate build on 8788 from the experiment directory:

```sh
studio_review_ui="$(mktemp -d -t eva-studio-review-ui)"
npm --prefix studio-ui run build -- --outDir "$studio_review_ui"
uv run --offline --frozen --extra trusted python -m studio_lab.server --port 8788 --ui-directory "$studio_review_ui"
```

From another terminal, run the browser rehearsal against that same port:

```sh
STUDIO_BROWSER_PORT=8788 \
STUDIO_BROWSER_OUTPUT_DIR=provenance/rehearsal \
STUDIO_BROWSER_EXECUTABLE='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' \
node scripts/studio_browser_check.mjs
```

Use an installed Chromium path, or omit the executable variable if Playwright's matching browser is cached. The rehearsal checks editing, endpoint registration and approval, field mappings, branches, receipts, invalid graphs, lost responses, keyboard movement, dialogs, and a 390px layout. It blocks and records non-loopback page requests and runs local axe checks. Stop the server with Ctrl-C afterward, then remove the temporary build directory if desired.

## How it fits together

```mermaid
flowchart LR
    UI[React Flow + shadcn/ui] --> API[Local authoring and run API]
    SDK[Python SDK] --> API
    API --> DEF[Validated, versioned WorkflowSpec]
    DEF --> LG[Native LangGraph compiler]
    LG --> RT[Trusted local dispatch]
    RT --> FIX[Synthetic operation registry]
    RT --> DB[(Local versions, runs, receipts)]
    DB --> API
```

`studio_lab/contracts.py` defines a closed data language; `validation.py` checks graph topology, ports, declared types, source order on every branch, and AI-draft restrictions. `graph.py` uses native `StateGraph` and conditional edges. Graph state contains only the run ID and outcome. `runtime.py` resolves values from committed receipts, checks pinned operation contracts, and commits a receipt with its visible transition. Custom code is limited to authoring validation, authority, storage and the local adapter boundary; LangGraph owns traversal.

The operation catalog's endpoint labels are logical synthetic dispatch addresses, not callable external HTTP endpoints. There is no raw SQL, arbitrary code node, URL field, credential field or public step-execution route. Schema v1 remains supported; v2 adds bounded nested objects and arrays, enums, optional/nullable fields, dates and exact decimal strings. Graphs remain acyclic with up to 20 steps. Lists show up to 100 records. Publication freezes both the workflow and its operation definitions; existing versions do not follow draft edits.

## Boundaries and next implementation work

This is an experimental product slice, not a production SDK or a visual conversion of the financial workflows. The original DSR/ACR code is preserved and tested separately. Its authentication, audit, launch and recovery qualification does not automatically qualify this new generic runtime.

Local sessions use same-origin cookies and CSRF protection. They deliberately bootstrap a synthetic workspace and are **not real user identity or tenant onboarding**. The SQLite checksum checks detect accidental inconsistency; they are not signatures or protection against an administrator rewriting all records. The local server is a development host, not a production ASGI deployment. Unexpected failures are bounded. Legacy synchronous runs block on interruption; new durable submissions recover from safe checkpoints and block uncertain operation outcomes. See the milestone 2A and 2B handoffs for the separate contracts and limits. Human approval and continuation are implemented for the synthetic v3 review workflow.

Deferred work includes production identity and approval separation, actual Azure/Snowflake adapters, model configuration and evaluation, automated contract migrations, distributed dispatch recovery, production review assignment/quorum, automated layouts, and broader workflow templates. Typed SDKs, bounded nested schemas, conservative compatibility checks and a second team example are now present; their synthetic verification does not establish production readiness. Keep changes in this experiment until the team accepts its direction.

## Evidence and source preservation

See [STUDIO_INDEPENDENT_REVIEW.md](STUDIO_INDEPENDENT_REVIEW.md) for the independent rehearsal and follow-up fixes, [STUDIO_VERIFICATION.md](STUDIO_VERIFICATION.md) for the original verification, and [THIRD_PARTY.md](THIRD_PARTY.md) for component provenance.

- `provenance/original-snapshot.json` records SHA-256 hashes and the original dirty Git status. `original-source.zip` retains the 105-file source snapshot.
- All 105 copied original files remain byte-for-byte unchanged; new work is in `studio_lab/`, `studio-ui/`, `studio_tests/`, `scripts/`, and these new documents.
- `provenance/studio-tests.txt`, `studio-demo.json`, `browser-report.json`, `ui-build.txt`, and the browser screenshots record this experimental slice. `provenance/baseline-tests.txt` and `original-*.txt` describe the separate original fixture.
- `DESIGN.md` owns palette values, generated into `studio-ui/src/tokens.css`. `UX-CONTRACT.md` records interaction ownership and failure behavior.
- No source changes were made in `/Users/tyler.a.adams/Developer/ecolab/eva-force-backend-fixture`.
