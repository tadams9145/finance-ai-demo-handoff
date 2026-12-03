# Reusable developer foundation · milestone 1

**Current developer increment:** [SDK05_HANDOFF.md](SDK05_HANDOFF.md) describes SDK
0.5, the optional developer runtime, current packages and verification.

**Earlier pilot:** [PILOT_HANDOFF.md](PILOT_HANDOFF.md) records SDK 0.4.1 and its
offline evidence. Versioned 0.4.0 and 0.4.1 artifacts remain available for reproducing
those snapshots.

**Current extension:** SDK 0.4.0 and human review are described in
[MILESTONE2B_HANDOFF.md](MILESTONE2B_HANDOFF.md). The authoring contracts below remain
valid. Durable execution is covered by [MILESTONE2_HANDOFF.md](MILESTONE2_HANDOFF.md);
use 0.4.0 artifacts for new approval states and reviewer decisions.

This handoff is for the separate `eva-workflow-studio-lab` experiment. The original
`eva-force-backend-fixture` and its copied 105-file baseline are preserved. Everything
here uses fictional data, local fixtures and scripted AI. No external model, cloud
service, source write, telemetry upload or credential lookup is enabled.

## What a team receives

- `artifacts/sdk/eva_workflow_sdk-0.4.0-py3-none-any.whl`: installable Python SDK.
- `artifacts/sdk/eva_workflow_sdk-0.4.0.tar.gz`: matching SDK source distribution.
- `artifacts/sdk/eva-workflow-client-0.4.0.tgz`: dependency-free TypeScript client.
- `examples/supplier_review/`: a separately authored procurement example and application consumers.
- `examples/service_brief.bundle.json`: the existing service workflow packaged with its tests.
- `START_STUDIO.md`: visual builder setup and the original service-brief walkthrough.

The SDK owns the Python wire models and graph validator. Studio imports those same
modules. The UI and TypeScript package share their TypeScript type declarations;
the service runs the authoritative Python validation for both. All execution uses
the existing native LangGraph compiler and trusted receipt boundary.

Python authoring and validation do not import Studio, LangGraph, FastAPI, or a cloud
SDK. Execution requires a Studio service or the local runtime rehearsal described
below. The TypeScript client supplies typed integration methods; Python supplies
the local authoring validator, digest verification, compatibility check and CLI.

## Offline setup

Use Python 3.12 and the existing Node 24 installation. From
`/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab`:

```sh
uv sync --offline --frozen --extra trusted
uv pip install --python .venv/bin/python --offline --no-deps -e packages/eva-workflow-sdk
npm --prefix studio-ui ci --offline --ignore-scripts --no-audit --no-fund
```

The extra install is intentional: the preserved original `pyproject.toml` and lock
file remain unchanged. Repeat the SDK install after an exact `uv sync`, which can
remove separately installed packages. Normal `uv run` retains the installed SDK.
This workstation has the required caches. A new workstation needs an approved
package preparation step before these offline commands can succeed.

To consume only the Python SDK in another project, install its wheel into that
project's environment using `uv pip install --offline --python <python-path>
<wheel-path>`. Its only runtime dependency is the pinned Pydantic version. For
TypeScript, run `npm install --offline --ignore-scripts --no-audit --no-fund
<tarball-path>` in the consumer project. No registry publishing is involved.

## Rehearse without opening a port

```sh
uv run --offline --frozen --extra trusted python scripts/studio_demo.py
uv run --offline --frozen --extra trusted python scripts/foundation_demo.py
uv run --offline --frozen --extra trusted python -m studio_lab.developer examples/service_brief.bundle.json
uv run --offline --frozen --extra trusted python -m studio_lab.developer examples/supplier_review/workflow.bundle.json
```

The service workflow has urgent, routine and stale cases. The procurement workflow
has standard and manual review routes, a stale source and an unknown source. Both
successful supplier cases save a review-pending packet. `credit_limit` and `budget`
remain exact decimal strings. Stale/unknown cases publish no result.

The foundation demo registers a connector pack through the SDK, explicitly approves
the synthetic fixtures, saves a typed workflow, and invokes the separately authored
`consumer.py`. It traces result → supplier receipt and verifies request replay.
The developer runner imports and approves fixtures in a disposable workspace,
checks expected fields and blocked reasons, then removes that workspace. It returns
nonzero for a failed or empty test suite. Diagnostics include case names and status,
not actual/expected payloads. These are structural and deterministic fixture tests,
not model-quality evaluations or business acceptance.

These commands guard IP networking, DNS and child processes. A caught forbidden
attempt still fails the rehearsal. Application code inside the runtime accesses
its own temporary database; developers trace evidence through the SDK/API only.

## Build a workflow as another team

Read `examples/supplier_review/build_bundle.py`. It imports only public SDK types:
`Workflow`, `Node`, `Edge`, `Binding`, `FieldSpec`, `ValueSchema`, `Operation`,
`FixtureCase`, `ConnectorPack`, `Scenario`, and `WorkflowBundle`.

1. Give each new operation a unique immutable ID such as `supplier.lookup.v2`.
2. Declare its input/output fields and synthetic cases. A case has either a declared
   response or a bounded `stale_source` / `fixture_unavailable` failure.
3. Define nodes and edges. Bind nested properties with a separate `path` list:
   `Binding(source="lookup", field="profile", path=["region"])`. Dots in an actual
   field name stay literal; path segments are never evaluated as expressions.
4. Create a bundle with exactly the operations used by the workflow and meaningful
   scenarios. `WorkflowBundle.build(...)` validates the graph and adds its digest.
5. Register the `ConnectorPack` and save the workflow through `Client`, or import
   the portable bundle. Both paths create draft operations. Approval is separate.

The procurement example demonstrates a reusable extension without editing Studio
internals. A connector pack is an atomic registration batch; immutable operation
IDs are the runtime registry keys. This milestone's extension interface is
**data-only synthetic fixtures**. It does not load arbitrary Python, execute SQL,
follow URLs, resolve remote schemas or install plugins. Live adapter implementations
and enterprise connector permissions belong to a later milestone.

Generate a new copy without overwriting the delivered example:

```sh
uv run --offline --frozen --extra trusted python examples/supplier_review/build_bundle.py /tmp/supplier-review-new.bundle.json
uv run --offline --frozen --extra trusted eva-workflow validate /tmp/supplier-review-new.bundle.json
```

`eva-workflow validate BUNDLE` validates without executing. `eva-workflow pack
CONTENT_JSON NEW_BUNDLE` packages the `{workflow, operations, tests}` content.
`eva-workflow compare BEFORE_OPERATION AFTER_OPERATION` reports conservative wire
compatibility and returns exit 2 for a breaking contract. Changed content under an
existing operation ID always requires a new ID; compatibility never authorizes a
release or proves equivalent business behavior. Output files must be new.

## Visual import and round trip

Build and start a fresh, temporary workspace in a foreground terminal:

```sh
npm --prefix studio-ui run build
uv run --offline --frozen --extra trusted python -m studio_lab.server --port 8788
```

Open `http://127.0.0.1:8788`. Keep the terminal open. Stop with Ctrl-C when finished;
the temporary workspace is then removed. Do not reuse a port serving someone's
workspace. No background service or operating-system persistence is needed.

1. Open **API & SDK → Import workflow**. Paste `workflow.bundle.json`, choose
   **Check import**, then **Import as new workflow**. The original service workflow
   remains available. Imports never overwrite existing workflow IDs or change an
   existing operation version. A matching existing operation keeps its current status.
2. In **Builder**, try **Check workflow** before approving the new operations.
   Publication is refused. Use **Approve fixture** for each imported operation.
   This is explicit local demo approval, not enterprise separation of duties.
3. Select **Read review policy**. Its `region` mapping should read
   **Read supplier profile → profile.region**. Choose it again and save the draft.
4. Run the example inputs. Inspect the nested profile and decimal strings. Expand
   **Input provenance** and trace `lookup.profile.name` to `supplier.lookup.v1`.
5. Change `supplier_id` to `SUP-02` for the manual route, then `SUP-STALE` for a
   blocked source. The latter returns `stale_source` with no saved result.
6. Save changes before **Export workflow bundle**. The bundle includes operation
   fixtures and its test scenarios. Validate and run the exported bundle with the
   commands above. Renaming or changing mappings preserves tests, so tests can
   reveal a changed outcome rather than silently updating expected values.

Import also accepts plain workflow JSON when its operations already exist and are
approved. Rich schema authoring happens in the SDK or JSON; the editor displays
contracts and edits mappings, names, connections and result fields. The endpoint
dialog remains a shortcut for scalar synthetic contracts. Exporting a workflow JSON
alone does not include its operations or tests.

## Application integration

`examples/supplier_review/consumer.py` accepts a transport, published release ID,
supplier ID and stable request key. It uses typed `start_run`, `get_run`, and
`get_evidence` methods. Dictionary-returning `run`, `inspect`, and `evidence` remain
available for the first demo. `studio_lab.sdk` remains a compatibility import.

The caller supplies transport lifecycle, cookies and timeouts. There is no ambient
credential lookup, implicit retry, redirect following or default external URL.
On an uncertain run response, retain `StudioRequestError.request_key`, check history,
and explicitly replay the same release and inputs with the same key.

### Trace a result and diagnose a blocked run

With a fresh loopback server on port 8788 and `httpx` installed in the calling
application, publish the service workflow and follow its receipts through the SDK:

```python
import httpx
from eva_workflow_sdk import Client

with httpx.Client(base_url="http://127.0.0.1:8788", trust_env=False, timeout=15) as transport:
    studio = Client(transport)
    draft = next(d for d in studio.workflows() if d["spec"]["id"] == "service-brief")
    release = studio.publish("service-brief", draft["revision"])
    run = studio.start_run(release["id"], {"case_id": "CASE-1042"})
    assert run.result is not None and run.result.review == "pending"
    result = studio.get_evidence(run.id, run.result.receipt_id)
    model_ref = result.lineage["summary"].receipt_id
    assert model_ref is not None
    model = studio.get_evidence(run.id, model_ref)
    source_ref = model.lineage["description"].receipt_id
    assert source_ref is not None
    source = studio.get_evidence(run.id, source_ref)
    assert (result.operation_id, model.operation_id, source.operation_id) == (
        "publish", "model.summary.v1", "case.lookup.v1"
    )
    for receipt in (result, model, source):
        print(receipt.id, receipt.invocation_id, receipt.content_digest)

    stale = studio.start_run(release["id"], {"case_id": "CASE-STALE"})
    assert stale.status == "blocked" and stale.result is None
    assert stale.reason is not None and stale.reason.code == "stale_source"
    print(stale.reason.message)  # 26 hours old against a 24-hour limit
```

The TypeScript consumer uses the installed `@eva/workflow-client`, an explicitly
validated loopback address and a 15-second transport timeout. It imports a bundle
into a fresh workspace, approves its fixtures, publishes, runs, traces evidence and
replays the request. TypeScript run calls require an explicit request key. Its
`StudioRequestError.requestKey` preserves that key on an ambiguous failure.

To verify the built artifacts in disposable consumer projects, with a fresh
loopback Studio already running:

```sh
uv run --offline --frozen --extra trusted python scripts/sdk_package_check.py --loopback http://127.0.0.1:8788
```

This check installs the wheel for standalone Python authoring and uses the installed
TypeScript tarball for the live loopback run. Omit `--loopback` to install and check
both packages without a listener. The verifier starts local package tools with their
offline flags. The guarded in-process demos exercise the runtime separately.

## Contract and scope limits

- Schema v1 remains supported. V2 adds nested objects, bounded arrays, optional and
  nullable fields, enums, ISO dates and decimal strings. Unknown fields are rejected.
- JSON numbers such as `1` and `1.0` compare equally in number enums, fixture inputs,
  scenario expectations and request replays. Keep one fixture per equivalent input.
  Integer fields still require integers. Exact decimal strings preserve their digits.
- Objects are closed, arrays have at most 50 items, nesting is at most four levels,
  strings at most 2,000 characters, payloads 16 KB, and API requests 64 KB. Bundle JSON
  is bounded too; the enclosing import request must fit the API limit. Arrays map
  as whole values; array indexing and arbitrary transformation expressions are absent.
- Graphs remain acyclic with at most 20 nodes. Sources must precede their consumers
  on every path. Optional values cannot feed required inputs. AI drafts cannot drive
  operation arguments or conditions, including at execution.
- The bundle hash detects changed content; it is not a publisher signature. Imports
  do not carry approval, team identity, credentials, run IDs or executable code.
- A published release pins its workflow and operations. Draft edits do not alter it;
  revoked or changed operation contracts prevent new execution.
- Local sessions remain synthetic identity. Durable local recovery is available via
  the durable submission contract; cancellation, real models/connectors,
  enterprise roles and production operation remain future work. No production or Finance acceptance is claimed.
- SDK 0.4.0 is a developer preview qualified on Python 3.12 / Node 24 here. Pin the
  package version; later breaking changes require migration notes and compatibility
  testing. Published operation IDs must never be repurposed.

## Verification and rebuild

```sh
uv run --offline --frozen --extra trusted pytest -q studio_tests
uv run --offline --frozen --extra trusted mypy studio_lab packages/eva-workflow-sdk/src
uv run --offline --frozen --extra trusted ruff check studio_lab studio_tests scripts packages/eva-workflow-sdk/src examples/supplier_review
studio-ui/node_modules/.bin/tsc -p packages/eva-workflow-client/tsconfig.json
node --test packages/eva-workflow-client/client.test.mjs
uv build --offline --out-dir artifacts/sdk packages/eva-workflow-sdk
```

From `packages/eva-workflow-client`, package the compiled client with
`npm pack --offline --ignore-scripts --pack-destination ../../artifacts/sdk`.

Run `scripts/studio_browser_check.mjs` and `scripts/foundation_browser_check.mjs`
against separate fresh temporary workspaces using `STUDIO_BROWSER_PORT=8788` and
`STUDIO_BROWSER_EXECUTABLE` pointing to installed Chrome. Neither downloads a browser.
The foundation test needs the supplier workflow absent so it can verify import and
approval behavior. Stop each temporary server after its rehearsal.

Recheck DSR, ACR, release inputs and preservation using the commands in
`START_STUDIO.md`. See `SDK_VERIFICATION.md` and `provenance/milestone1/` for the
initial implementation checks. `SDK_INDEPENDENT_REVIEW.md` records the later
handoff-only rehearsal, review findings, fixes and independent checks.
