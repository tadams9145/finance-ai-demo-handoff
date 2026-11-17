# EVA workflow developer runtime 0.10.0

Optional synthetic runtime for `eva-workflow test` and `eva-workflow dev`.
The wheel includes Studio and its locally built UI. The lightweight
`eva-workflow-sdk` remains independently installable without this package.

Install the matching local wheels with your approved offline dependency cache.
Then run `eva-workflow init my-workflow`, change to that directory, and run
`eva-workflow doctor` and `eva-workflow test`.

`eva-workflow dev --port 8822` starts a foreground Studio on `127.0.0.1`
with a temporary database. Ctrl-C stops it. Supply `--database new.sqlite` to
retain a fresh workspace; the starter command refuses existing database files.
The runtime prints process-local synthetic identity codes. Do not put these
codes into source control. Approvals remain explicit and independently authorized.

All connector operations use synthetic fixtures. This does not provide production
authentication, live cloud integrations, distributed workers or Windows support.
The qualified environment is Python 3.12 on macOS. No network is used by the test
command; dev serves only the explicit loopback port. Remote tracing export is disabled; SDK instrumentation is opt-in.

Maintainers build this distribution from the repository's `studio_lab` sources and
an isolated UI build with `scripts/build_sdk.py`. The staged source distribution
contains those sources and the UI and can be rebuilt independently. Do not build
this metadata-only directory directly.

The 0.6 runtime also serves immutable published release contracts and complete
Python/TypeScript integration projects. Studio’s integration workbench uses
these read-only exports. Generated workers persist application intent and run
IDs separately, pause for independent review, and deduplicate their example
result writes. Run inspection and direct links never resubmit execution.

Version 0.7 adds authenticated capability discovery, deterministic failure
rehearsals and a typed OpenAPI schema audit. The bundled `/api-docs/index.html`
reference is searchable without a network connection and includes the exact
OpenAPI JSON and completeness audit. Studio links to the same local reference.
Maintainers first build into a new UI directory, generate its `api-docs` with
`scripts/build_api_docs.py --output UI_DIRECTORY/api-docs`, and then package it.
Packaging rejects documentation drift. Doctor live checks are explicitly opted
into and read-only; they never start this runtime or discover identity codes.

Version 0.8 persists metadata-only run events in the same transaction as their
execution/review transitions. Each run retains the latest 1000 events with stable
IDs, per-run sequence and an opaque workspace/run-scoped resume cursor. Cursor
expiry is explicit (HTTP410); clients must read the snapshot and deliberately
restart at retained events. Historical runs expose a marked reconciled snapshot,
not invented history. Event reads require the same server-owned read permission
and team scope as run inspection. No webhook sender or distributed worker exists.

The optional SDK OpenTelemetry adapter accepts a caller-owned tracer. It does not
import or configure an exporter/provider, capture payloads or create evidence
receipts. Callback failures do not repeat or approve execution.

## Synthetic ACR business workspace (0.9)

The optional Finance case API coordinates versioned synthetic dossiers, current
case generations, independent review eligibility and verified local dispositions.
It is separate from immutable generated workflow clients. Use a generated client
for `finance-acr-business-v1` to validate/submit `{generation, dossier}` and inspect
its run; use `FinanceClient` with the same signed-in client for case updates,
consumption, assignment and downstream event simulation. Persist each mutation's
request key and exact body before dispatch; uncertainty requires explicit identical
replay. Reads never submit or reconcile automatically.

The earlier `finance-acr-review` contract remains supported separately. An expanded
business workspace is an explicit new workspace, not a breaking adoption into the
legacy Desk database. Demonstration policy and roles are fictional. No Springboard
write-back or SAP posting is performed. Final posting remains Springboard-owned.

## Local logic execution in 0.10

The runtime accepts workflow schema 4 and release contract 2 alongside earlier formats. Publishing checks the exact saved definition, expected cases, unique-match analysis and immutable pins. A retired evaluator prevents fresh computation while previously committed results, failed calculations and review packets remain inspectable. Authors can create reusable pure rules, call an exact child release and preview a bounded source import. The offline proposal fixture proposes one explicit literal change and leaves expectations for the author to maintain.

A workflow with a pure extension can use the signed-i32 WebAssembly profile when a local Node runtime is available. Its module has one function, no host imports or memory, and only a bounded list of arithmetic instructions. A synthetic service uses the separate local ledger and the original recorded intent key. Its unknown outcomes require explicit reconciliation. Node availability is advertised by the server's capabilities; reading release material and old receipts requires no execution helper. All dependencies and data in the rehearsal are local.
