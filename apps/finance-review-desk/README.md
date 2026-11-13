# ACR Finance Review Desk

A realistic, synthetic consumer of a published EVA Studio workflow. An analyst confirms an ACR revision and agreement, submits an assessment, and returns to the saved run. A separate COE reviewer approves or rejects the exact proposed packet with a reason. The analyst saves an approved packet as a repeat-safe local handoff. A `return` recommendation may be approved; rejecting the assessment publishes nothing.

All names, agreement facts and guideline decisions are fictional fixtures. This is not validated Finance policy. Springboard and SAP are **not connected**. A COE disposition is not final Springboard approval or an SAP posting. DSR, cloud connectors, enterprise identity and production hosting are outside this application.

## Run the packaged project outside this repository

The delivered `project/` directory contains local wheels, the installed dependency closure, compiled frontend assets, a fresh Studio seed database, the immutable release contract and generated Python/TypeScript clients. It needs Python 3.12 on the platform recorded in `project-manifest.json` (this build: macOS arm64). No npm build, registry access or repository imports are needed to run it.

Copy the entire project to a new directory. From that directory, prepare a fresh environment and workspace:

```sh
python3.12 bootstrap.py --environment .venv --workspace workspace
```

Inspect port ownership before starting anything (`lsof -nP -iTCP -sTCP:LISTEN`). Use verified unused loopback ports. In one foreground terminal:

```sh
.venv/bin/python studio.py --database workspace/studio.sqlite --port 8843
```

The Studio host prints process-scoped synthetic author/reviewer/observer codes. In a second foreground terminal:

```sh
.venv/bin/python serve.py --studio-origin http://127.0.0.1:8843 --database workspace/desk.sqlite --port 8844
```

Open Studio at `http://127.0.0.1:8843/` and Finance Desk at `http://127.0.0.1:8844/`. Enter the author's code in the Desk to assess a request; sign in separately with the reviewer code to decide, then return as author to save the local handoff. Credentials remain in memory. Stop both foreground processes with Ctrl-C and verify their ports close. The local host is a development adapter, not production hosting.

The current managed environment blocked loopback/automated browser qualification; the user deferred that gate. Startup instructions are provided for an environment permitting loopback, and must not be described as a passed HTTP/browser rehearsal. See the delivery verification report for the exact executed checks.

## Author the workflow in Studio

The seed includes the visually editable `finance-acr-review` workflow and three approved synthetic catalog operations. Open it in Studio to inspect every mapping, fixture, review policy and publication. Alternatively use **New workflow**, declare the typed inputs `acr_id` (string), `revision` (integer), `agreement_id` (string), and add lookup → agreement facts → guideline assessment → independent review → Save result. Map all eight assessment output fields identically into the review and Save result steps. Save, validate, test and explicitly publish. The supplied `workflow.bundle.json` is an importable starting point for another workspace; imported operations require explicit approval.

Studio's typed input editor supports deliberate schema/example changes and reports conflicts. Published releases remain immutable. Changing the draft cannot change an existing consumer's execution contract.

To adopt a new release, copy its exact release ID from Studio's integration workbench and generate into a new directory:

```sh
.venv/bin/python prepare.py --origin http://127.0.0.1:8843 --release rel_REPLACE_WITH_ACTUAL_ID --output adopted-release
```

Supply a current fixture code on standard input when prompted by the host workflow (the command reads one line without putting the code in its arguments). Breaking consumer schemas are refused. Changed behavior requires an explicit `--acknowledge-behavior-change` after review and rehearsal. Then run `serve.py` with `--generated adopted-release` and a new application database when making an incompatible migration. Existing assessments retain their release binding and are never silently rebound.

## Recovery and approval semantics

- Opening or refreshing saved work only reads; it never resubmits or invokes source operations.
- The app stores request intent before dispatch and the accepted run ID after acknowledgement. An uncertain acknowledgement retains the original payload and key. **Replay original request** is explicit and restricted to the original submitter.
- Decisions retain their own original key and exact packet digest/reason. Unknown decision acknowledgements require explicit recovery with the same request; they do not authorize a conflicting decision.
- Reassessment creates a new intent linked to its predecessor. It preserves history.
- An observation timeout or closing a view does not cancel execution.
- Stale sources, stale evidence, expired reviews, permission failures and mismatched packets block completion. Reviewer permissions and independent review are enforced by Studio.
- Saving a local handoff verifies the approved, completed, exact published packet, then atomically inserts one handoff per run. This local uniqueness rule is separate from submission idempotency; neither promises exactly-once external side effects.
- Event pulling is explicit, bounded and ordered. Durable event IDs deduplicate delivery; cursor and recorded events commit together. Cursor expiry requires explicit snapshot reconciliation. Operational traces are distinct from evidence receipts.

## Development

Source is included under `source/` in the delivered project. The backend depends on the packaged public SDK, FastAPI and HTTPX; it imports no Studio runtime internals. The generated module is checked against the immutable contract before loading. Browser assets are bundled from locally available React, Radix and Lucide dependencies. No remote fonts, CDN dependencies or automatic telemetry are used.

In the source repository, lead-owned scripts build new isolated Studio/Desk UI directories, `scripts/build_sdk.py` packages SDK/runtime artifacts, and `scripts/build_finance_desk.py` creates the independent project with source/build/package SHA-256 manifests. Existing artifacts and user databases are preserved.
