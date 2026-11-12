# EVA developer experience implementation plan

Status: Draft for review. No implementation authorized by this document.

Baseline: SDK 0.5.0, commit `5a37ea0`.

## Goal

A developer should be able to take a published EVA workflow, integrate it into
an application, handle human approval, and diagnose a failure using the supplied
tools and documentation. They should not need to understand EVA's internal
execution engine or recreate its workflow logic.

The first increment remains synthetic and offline. Production hosting, enterprise
identity, real cloud connectors, and distributed workers are separate projects.
All API names and commands below are proposed, not existing capabilities.

## Starting point

SDK 0.5 already supplies managed Python/TypeScript clients, Python async support,
starter projects, static type generation, workflow diffs, structured errors,
bounded observation, evidence tracing, and five review rehearsal scenarios.
Studio already offers copyable SDK examples and published-release selection.
The server exposes `/api/openapi.json`; interactive API documentation is disabled.

Build on those facilities. Do not introduce a second transport, validation engine,
review authority, or execution path with different behavior.

Existing automated Chrome acceptance is incomplete because the spawned Chrome
process aborts during macOS application registration. Targeted native Chrome
checks and installed SDK consumer checks passed. Preserve that distinction;
this plan does not treat the baseline as fully browser-qualified.

## Milestones and scope

| Milestone | Deliverables | Completion gate |
| --- | --- | --- |
| M0: Contract and verification baseline | Public API design, release-bound contract format, ownership, baseline checks | Contracts reviewed; verification gaps recorded |
| M1: SDK 0.6 integration experience | Generated workflow clients, integration projects, run inspector, direct navigation, consumer tests | A fresh consumer completes the full workflow lifecycle from packaged artifacts |
| M2: Testing and compatibility | Expanded simulation kit, release compatibility checks, offline API documentation, improved doctor | CI detects a breaking workflow update and reproduces supported failure scenarios |
| M3: Events and diagnostics | Resumable event feed, local delivery simulator, optional tracing | Reconnect, duplicate, ordering, and privacy assertions pass |
| Later production work | Webhook delivery service, framework expansion, enterprise identity and real connectors | Separate architecture and operational qualification |

Version numbers after SDK 0.6 remain provisional. Do not bundle all milestones
into one change. M1 is the recommended next implementation scope.

## M0 — Establish contracts and the verification baseline

1. Read workstation/repository instructions, `SDK05_HANDOFF.md`, SDK READMEs,
   `DESIGN.md`, `UX-CONTRACT.md`, and pilot verification guidance.
2. Record Git state, running ports, accepted artifacts, and historical manifests.
3. Define the release-bound contract and generated-client interface before
   parallel implementation begins.
4. Specify supported runtime versions, schema/version negotiation, error codes,
   output branches, approval semantics, and backward compatibility with SDK 0.5.
5. Identify an authorized browser-test environment. Do not repeatedly rerun an
   unchanged failing launch or weaken workstation controls. An environment block
   must remain an explicit incomplete verification item.

The key contract decision: generation must use the exact immutable published
definition and operation contracts. Exporting the current editable draft is not
sufficient. Add a permission-checked read endpoint for the release contract if
the existing endpoints cannot supply it completely.

The generated manifest must bind workflow ID, release ID, release digest, contract
schema version, operation contract identities, and generator version. Hashes
provide consistency, not authorization or approval signatures.

## M1 — SDK 0.6 integration experience

### A. Generate workflow-specific clients

Extend static code generation into Python and TypeScript modules containing:

- Named input/output declarations, including branch-specific output shapes.
- Runtime validation based on the same declared wire constraints as the server.
- A pinned release manifest and a recognizable generated-file header.
- Submission through the existing managed or injected client.
- A run handle supporting observation and reopening an existing run by ID.
- Explicit outcomes for completed, awaiting review, rejected, and blocked runs.
- Access to result fields, approval state, receipt IDs, and evidence helpers.

Proposed usage:

```ts
const workflow = serviceBrief.bind(client);
const run = await workflow.submit(inputs, { requestKey });
const outcome = await run.observe();
```

The caller persists the exact release, inputs, and request key before submission,
then the accepted run ID. The SDK does not silently write application data to
disk. Reopening a handle performs reads; it never creates another run.

Observation stops at a review pause or its configured deadline. An observation
timeout is not execution failure or cancellation. Completed-but-unapproved
results must remain distinguishable from approved results.

Keep existing generic clients and type-generation commands compatible. Avoid
new mandatory framework dependencies. If TypeScript validators are generated,
verify their semantics against server fixtures rather than trusting declarations.

Acceptance criteria:

- Invalid inputs fail before dispatch with field-specific diagnostics.
- Bounds, exact keys, nullable/optional values, decimal/date strings, nested data,
  and branch outputs behave consistently in Python and TypeScript.
- A valid-shaped response from a different release is rejected.
- Reopening a run after an application restart does not submit again.
- Lost acknowledgements preserve the original request key and unknown outcome.
- An approval-required consumer never processes an unapproved result as approved.

### B. Generate complete integration projects

Add **Integrate this workflow** to Studio's API & SDK workspace. Require an
explicit published release and show its version and digest before export.

The first release supports Python and TypeScript background-worker/CLI projects
using existing local dependencies. Include one backend integration recipe per
language without making frameworks dependencies of the core SDK. Broader
framework-specific scaffolds can follow verified demand.

Each exported project contains:

- Generated client, types, validators, and release manifest.
- Submit and inspect entry points with explicit loopback configuration.
- A disposable example store showing request intent and run-ID persistence.
- Application state mapping for waiting, completed, rejected, blocked, and unknown.
- Result-consumption code that checks required approval and validates fields.
- Sample synthetic inputs, tests, dependency versions, and a concise README.
- Configuration placeholders with no access codes or embedded credentials.

The example store must demonstrate safe handling of concurrent duplicate business
requests and a crash between submission and acknowledgement. Clearly document
that EVA submission idempotency does not make downstream application writes or
notifications exactly-once; the consumer must deduplicate those actions too.

Provide an input editor and response viewer in the workbench. Any action that
submits a run must be explicitly labeled; editing input is not submission.
Maintain entered data and unknown-outcome guidance when requests fail.

Acceptance criteria:

- Both downloaded projects run outside the repository using local packages only.
- Examples exercise submission, persistence, observation, review pause, reopening,
  approval, rejection, and result consumption.
- Repeated execution does not duplicate the demonstrated application-side effect.
- Exported files and displayed snippets are exercised by automated consumer tests.
- Changing the draft after publishing does not alter the generated release client.
- No network asset, package-registry lookup, or real integration is required.

### C. Add a developer run inspector and direct navigation

Add a proposed `eva-workflow inspect RUN_ID` command with explicit origin and
identity configuration, readable terminal output, and a stable JSON mode.

Display status, workflow/release, current or failed step, declared reason,
available receipt references, review state, and an appropriate next action.
Explain only facts supported by recorded execution evidence. Do not infer a
retry permission or diagnose a missing source field without evidence.

Add a redacted diagnostic export that omits credentials and input/result payloads
by default. Bound output size and evidence traversal; never include ambient
environment variables or arbitrary server exception text.

Introduce browser navigation for workflow, run, review, and selected step.
Prefer hash routes initially, such as `#/runs/RUN_ID?step=NODE_ID`, so the existing
static server does not need a catch-all route. Centralize parsing and validation.
Direct links still fetch records through normal permission checks.

Acceptance criteria:

- Links open the intended record on a fresh load; Back/Forward work correctly.
- Invalid, missing, or unauthorized IDs show useful states without data leakage.
- Navigation does not silently discard an edited draft or review reason.
- Inspection and diagnostic export never mutate execution state.
- Existing shared components, focus behavior, responsive layouts, and icon
  conventions remain coherent across the new workbench and inspector.

## M2 — Tests, contracts, and offline documentation

### Expanded simulation kit

Extend the existing review testkit with reusable consumer-facing fixtures and
controlled fault injection. Cover malformed acknowledgements, timeouts before
and after dispatch, expired reviews, unavailable operations, reconnects, and
multiple output branches. Add duplicate/out-of-order event cases when M3 exists.

Use deterministic synthetic fixtures and a controlled test clock where needed.
Test-only fault controls must not become writable production API settings.
Expose assertions for application outcomes as well as workflow outputs.

### Compatibility and CI tools

Extend bundle diff into a release-contract comparison. Separate incompatible
input/output changes from behavioral changes requiring review, such as a new
approval rule or changed branch condition. Do not claim semantic equivalence from
a matching schema.

Store a consumer lock manifest. Provide machine-readable reports and documented
exit codes so CI can block accidental adoption of incompatible releases.
Continue to pin exact releases; do not automatically follow the newest version.

### Offline documentation and doctor

Build locally bundled, searchable API documentation from the existing OpenAPI
contract. Audit endpoint request/response schemas and examples before treating
that specification as a complete generation source. Add schema-drift checks.

Expand `doctor` from installed-module readiness into explicit, read-only checks
for SDK/runtime compatibility, configured origin, authentication capability,
release availability, and contract consistency. Live checks are opt-in and bounded.
Do not silently start a service, discover credentials, or change configuration.

Acceptance criteria: consumer CI fails for a removed output or newly required
input, allows documented compatible changes, runs offline, and produces a useful
remediation message. Documentation examples match packaged behavior.

## M3 — Reliable events and optional observability

### Durable event feed

Define versioned event envelopes with stable event IDs, run/release identity,
per-run sequence, and an opaque resume cursor. Begin with bounded cursor-based
reads; add streaming only if it improves a measured use case.

Persist events atomically with execution transitions. Enforce identity-scoped
access on reads, define retention and expired-cursor behavior, and support
reconciliation against the current run snapshot. Consumers persist their cursor
and deduplicate processed events. Do not promise global ordering or exactly-once
application effects.

Add SDK iterators and a local delivery simulator. Test disconnect/reconnect,
duplicate delivery, stale events, cursor expiry, and independent consumers.

### Optional tracing

Add an optional OpenTelemetry adapter behind instrumentation hooks. Correlate
application requests with runs and steps; keep exporters opt-in. Default to
identifiers and bounded status metadata, with no payload capture or remote export.
Instrumentation failures must not fail, approve, or repeat business operations.
Execution evidence receipts and operational traces remain distinct concepts.

### Later webhook service

A real webhook delivery service requires a durable outbox, bounded retry policy,
delivery history, signature verification helpers, replay controls, destination
authorization, and protection against requests to unintended internal services.
It is runtime/platform work, not a thin SDK method. Prototype only against
synthetic local destinations; approve production delivery scope separately.

## Proposed implementation ownership

Activate these roles only when implementation is requested. Agree on contracts
before parallel edits; reviewers report findings rather than competing for files.

| Owner | Exclusive responsibility |
| --- | --- |
| Integration lead | Public contract design, version coordination, shared acceptance scripts, packaging, manifests, final integration |
| Python SDK engineer | Python generated clients, validators, run handles, CLI inspector, Python unit tests |
| TypeScript SDK engineer | TypeScript generated clients, validators, run handles, TypeScript unit tests |
| Runtime engineer | Release-contract reads, authorization, shared schemas, later event persistence/API and server tests |
| Studio engineer | Integration workbench, routing, UI primitives and global styles, frontend tests |
| Consumer verification engineer | Disposable application projects, cross-language parity, installed-package rehearsal and integration evidence |
| Independent reviewer | Read-only review of correctness, permissions, durability, contracts, examples, and evidence |

The lead owns shared files such as package build scripts and version manifests.
Runtime and SDK owners must coordinate contract changes before editing consumers.
Use the existing UI design contracts; this is an integration improvement, not a
new visual redesign.

## Verification and release procedure

1. Run focused unit/contract tests, strict typing, formatting, and static checks.
2. Build into a new isolated directory; do not overwrite SDK 0.5 artifacts.
3. Build and install packages into disposable projects outside the repository.
4. Run exact generated examples and consumer failure scenarios in both languages.
5. Inspect actual workbench screenshots at desktop, laptop, and narrow widths;
   check keyboard navigation, focus, overflow, empty/error states, and accessibility.
6. Run existing browser acceptance assertions unchanged in substance. Preserve
   permission, exact-proposal matching, stale/expired blocking, explicit retry,
   idempotency, and durable-restart coverage.
7. Conduct independent review, resolve confirmed findings, and rerun affected checks.
8. Record source/build/package hashes, preserved-file checks, and actual results.
   Mark environment-blocked checks incomplete; manual checks do not count as axe
   or full automated acceptance passes.
9. Stop task-owned test processes normally and verify their ports close. Do not
   stop or repoint existing previews, touch existing databases, or alter the
   original `eva-force-backend-fixture`.
10. Update handoffs and migration documentation; commit each completed milestone
    with its evidence. Do not label an incomplete milestone fully qualified.

## Product acceptance targets

These are proposed targets to measure, not current claims:

- A developer unfamiliar with EVA reaches a typed result in under 15 minutes
  from the supplied offline packages and guide, excluding environment setup.
- The developer handles review waiting and reopening without repository knowledge.
- A deliberately broken input is diagnosed in under five minutes with the inspector.
- Every generated example has an installed-consumer acceptance test.
- No test scenario produces duplicate demonstrated application effects or bypasses
  review, release binding, or server-owned permissions.

Use at least one developer unfamiliar with the implementation for the usability
rehearsal. Automated timing alone does not establish ease of use. Record their
points of confusion and correct the documentation or tool before expanding scope.

## Principal risks and responses

| Risk | Response |
| --- | --- |
| Generated validators drift from runtime semantics | Shared contract fixtures and cross-language negative tests |
| Generated client binds an editable draft or wrong release | Immutable release contract and verified manifest binding |
| Convenience helpers hide review waits or unknown outcomes | Explicit outcome types and retained run/request identity |
| Sample apps teach unsafe duplicate handling | Persist intent and run ID; test consumer-side deduplication |
| Deep links discard work or expose unauthorized records | Preserve edit state and enforce normal API authorization |
| Events become unreliable notifications | Atomic persistence, cursors, deduplication, reconciliation |
| Diagnostics expose payloads or grow core dependencies | Redaction by default and separate optional tooling packages |
| Browser environment prevents complete verification | Preserve blocker evidence; qualify only checks that actually ran |

## First implementation task

Complete M0 and then deliver one M1 vertical slice: generate a release-bound
client for the synthetic human-review workflow, submit it from a clean consumer,
reopen the run after a pause, consume an approved result, and inspect a rejected
run. Use that slice to settle the public interface before expanding the workbench
and project generators.
