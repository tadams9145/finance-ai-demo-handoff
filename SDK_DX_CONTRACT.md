# Developer experience shared contract

Accepted implementation contract, 12 November 2026. Scope: M0–M3 of
SDK_DEVELOPER_EXPERIENCE_PLAN.md, explicitly authorized by the task. Synthetic,
offline only. Existing 0.5 interfaces remain available. Python 3.12 / Node 24
are the qualified runtimes (Node package minimum remains 22).

## Ownership and delivery gates

Lead: this contract, package metadata/version/build scripts, integration and commits.
Python: SDK Python modules except release_contract.py, event_models.py and integration.py;
Python-owned tests named test_dx_python*. TypeScript: packages/eva-workflow-client/src
and *dx*.test.mjs. Runtime: studio_lab, SDK release_contract.py/event_models.py,
test_dx_runtime*. Studio: studio-ui/src, UX-CONTRACT.md and scripts/dx_ui*. Consumer:
SDK integration.py, templates/integration, scripts/dx_consumer*, test_dx_consumer*.
No agent edits another owner's files without explicit coordination. No agent commits.
All agents read workstation instructions and relevant existing handoffs.

M1 ships first, version 0.6.0. M2 version 0.7.0; M3 version 0.8.0.
Implement each after the preceding integrated gate; preserve artifacts per milestone.
First settle a packaged human-review vertical slice before finishing the workbench.
Human usability targets remain unmeasured without an unfamiliar human participant.

## Immutable release contract v1 (M1)

GET /api/releases/{release_id}/contract uses existing session/read/team authorization.
Return {schema_version: 1, release: <existing full ReleaseResponse>} with no draft
lookup. ReleaseResponse contains id, workflow_id, version, digest, material, created_at.
material is the existing {spec, operations, team}; recompute its existing digest.
Operations are the immutable definitions already pinned in material, not the catalog.
This envelope is capped at 5 MiB compact canonical JSON and strictly validated (ASCII escaping can expand the individually bounded operation registrations). Ordinary request/bundle limits remain unchanged. Unsupported versions fail closed.
Manifest: schema_version, workflow_id, release_id, release_digest, release_version,
operation_digests (ID to digest of full Operation), generator_version.
No hash is an authorization or approval signature. Generated clients retain complete
release-contract.json, a consumer-lock.json manifest, named input/output types and
branch-specific runtime validation resolved from the pinned workflow bindings.
The shared Python ReleaseContract model provides load/dumps, manifest(generator_version),
and bundle() returning validated BundleContent for reusing code generation without mutable drafts or the legacy bundle transport cap.

Python get_release_contract(id) / TypeScript getReleaseContract(id) read the envelope.
Python generate_client(contract, language) returns a generated Python/TypeScript module.
Generated modules export manifest, bind(client); binding submits through the existing
Client.submit_run / submitRun only. Python submit(inputs, request_key=...), TS
submit(inputs, {requestKey}); reopen(run_id)/reopen(runId) creates a read-only handle.
Handle id, inspect(), observe(options) and trace() preserve run/release identity.
Inspection returns a validated snapshot; observe returns explicit outcome with state,
run, fields (only completed), approved boolean. Required review must match recorded
approval; legacy completed/pending is explicitly unapproved. No new retry/cancel API.
Validation uses existing FieldSpec/check_payload semantics, including closed objects,
16KB payload limits, format/bounds and branch output exactness. Reject snapshots from
another release even if structurally valid. Mutable caller inputs are snapshotted.
Errors retain StudioRequestError outcome and original replay keys. Reopening never
submits. Timeout/cancellation stop observation only. No SDK-owned application storage.

CLI: generate-client CONTRACT --language python|typescript --output NEW_FILE;
inspect RUN_ID --origin LOOPBACK [--json] [--diagnostics NEW_FILE]. Identity is supplied
explicitly (stdin or explicit option; never ambient discovery). Redacted diagnostics
allowlist bounded IDs/status/step/receipt/reason-code/next-action, omit payloads,
credentials, arbitrary reason/exception text, environment and trace payloads.

## Complete projects and workbench (M1)

Shared generate_integration_project(contract, language) returns a path-to-text mapping;
write_integration_project additionally writes a new/empty directory. Server read-only
GET /api/releases/{id}/integration?language=python|typescript returns {files, manifest}.
Generators are pure, offline, do not launch processes, and never include credentials.
Projects contain exact generated module/contract/lock, synthetic inputs, submit/inspect
entrypoints, tests, dependencies pinned to the delivered SDK, README and backend recipe.
Store request intent (release, inputs, key) before dispatch, persist accepted run ID,
map unknown outcomes and allow only explicit identical replay. Concurrent identical
business requests converge; duplicate downstream effects have their own durable key.
Document crash boundaries and that submission idempotency is not exactly-once effects.
Studio explicit published-release selection displays version/digest; downloads these
same generated files. Input editing never submits. Explicit submit and response viewer
retain text and uncertain intent. Keep existing snippets compatible and test exact text.
Hash routes #/workflows/ID, #/runs/ID?step=ID, #/reviews/ID have centralized validation,
normal permission checks and Back/Forward. Preserve draft and review-reason state.

## Compatibility, simulation and docs (M2)

Release comparison separates wire incompatibility from behavioral review requirements.
compare_releases/compareReleases returns schema_version, status, changes[{kind, code, path, remediation}]. Report versioned machine-readable compatible/breaking/review_required plus field paths
and bounded remediation; CLI exit 0 compatible, 2 breaking, 3 behavioral review needed,
1 invalid/error. Changed workflow identity is incompatible. No automatic lock upgrade.
Offline docs generated from actual OpenAPI, bundled searchable HTML with local JS/CSS;
request/response schema audit and drift tests identify any incomplete legacy schemas.
GET /api/capabilities is authenticated/read-scoped and returns schema_version1, runtime_version, mode offline, workflow_schema_versions, release_contract_versions and event_envelope_versions. Doctor remains read-only; offline readiness default, explicit --origin/--release live
checks opt-in with deadlines. Never start servers, discover codes or mutate config.
Deterministic simulation adds malformed ack, pre/post-dispatch timeout, expiry,
unavailable operation, branches; all fault injection is test-only, not API settings.

## Events and optional tracing (M3)

GET /api/runs/{id}/events?cursor=OPAQUE&limit=1..100; read/team authorization as snapshots.
Envelope schema_version=1; events each have event_id, run_id, release_id, release_digest,
sequence, time, type, status; page has next_cursor, has_more. Strict increasing per-run
sequence, stable IDs, no global ordering. Events atomically persist with run transitions.
Keep latest 1000 events per run; opaque cursor bound to workspace/run and position.
Missing cursor begins earliest retained; expired cursor returns HTTP 410 cursor_expired;
invalid/cross-run cursors rejected. On expiry consumer explicitly reads current snapshot
and restarts from retained boundary; no silent loss or automatic business replay.
Historical runs may start with a marked reconciled snapshot, never invented past events.
SDK bounded page iterators leave cursor persistence and effect dedup to application. Save next_cursor only after processing the entire page, atomically with demonstrated application effects; a partial page must replay and deduplicate on restart.
Local simulator injects duplicate/out-of-order/disconnect events without network delivery.
No production webhooks. Tests cover restart, independent consumers, scope, gaps and expiry.
Optional tracing is a callback plus lazy OpenTelemetry adapter using caller-supplied
tracer; no new mandatory dependency, exporter, provider setup or ambient export. Safe IDs,
status and bounded durations only. Hook failure cannot fail/repeat/approve business work.
Operational spans are never evidence receipts.

### M3 wire details settled at the M2 gate

EventPage has schema_version1, run_id, release_id, release_digest, events, next_cursor (always a string), has_more. Every event matches page identity; bound handles check the page release even when empty.
Event IDs match evt_[a-f0-9]{24}; sequences are positive safe integers and time
uses the existing strict offset-aware release timestamp. Types: submitted, worker_started,
recovery_queued, retry_scheduled, review_waiting, review_decided, review_rejected,
completed, blocked, reconciled. Each page is contiguous and ascending. Cursors
are unpadded base64url up to128characters, signed with a durable workspace key
over team/run/sequence. Empty pages retain the last position. Invalid or cross-run
cursors return422 invalid_cursor; positions before earliest-retained minus1
return410 cursor_expired. Authorization precedes cursor parsing.

Python get_run_events/event_pages and TypeScript getRunEvents/eventPages expose
bounded page reads; handles additionally enforce pinned release identity. No
implicit polling, resubmission, checkpoint storage or reconciliation. Reconcile
by explicitly reading the current snapshot, then restarting at retained events.
Preserve independent consumer checkpoints and event-ID deduplication. Optional
instrumentation is opt-in, failure-isolated and never includes payloads, codes,
reasons or cursor tokens. Caller-provided OpenTelemetry tracers may receive safe
metadata through an adapter; the SDK never creates a provider or exporter.
