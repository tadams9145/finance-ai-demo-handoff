# EVA Force synthetic backend

This checkout runs DSR and ACR end to end on synthetic data. FastAPI TestClient supplies public and private HTTP in process, SQLite stores authoritative state on disk, and a manually invoked LangGraph worker requests evidence, calculation and publication through its private API. The trusted Python backend owns authorization, money, immutable results and review decisions.

## Run locally

Use CPython 3.12.13 and uv 0.11.16. The package index is needed on a machine that lacks the locked dependencies. Application runs require no credentials. From the checkout root:

```sh
uv sync --frozen --extra trusted --group dev
uv run --frozen --extra trusted python qualification/demo.py dsr
uv run --frozen --extra trusted python qualification/demo.py acr
uv run --frozen --extra trusted pytest -q
uv run --frozen --extra trusted ruff format --check .
uv run --frozen --extra trusted ruff check .
uv run --frozen --extra trusted mypy
uv run --frozen --extra trusted python qualification/release.py
```

By default the demonstrations discard their temporary database after printing the saved view. To retain a specific run, trace its receipt and diagnose a blocked report, follow the [developer rehearsal](qualification/onboarding.md#run-both-demos-and-trace-the-dsr-result). DSR returns USD 97.50 from the fixture's USD 100.00 base and −2.50 adjustment. ACR confirms fictional agreement A, records USD 12.00, and leaves pricing review pending. The independent reviewer endpoint can decide the packet without any source write. Fixture business time and report generation time are separate fields.

## Rehearse a Finance comparison

Run either command from this checkout. Both use the same synthetic report request and compare the saved result to the expectation supplied on the command line. Redirect stdout to retain a Markdown evidence record.

```sh
uv run --offline --frozen --extra trusted python qualification/dsr_rehearsal.py --expected 97.50 --tolerance 0.00 > dsr-match.md
uv run --offline --frozen --extra trusted python qualification/dsr_rehearsal.py --expected 98.00 --tolerance 0.00 > dsr-hold.md
```

The first comparison should exit 0 with a match. The second deliberately sets the expected figure USD 0.50 above the saved result and should exit 1 with a hold. Both runs exercise the same source-read, saved-view and revocation controls. The expected figure and tolerance apply solely to this local USD example. Finance supplies both independently for a connected proof.

## Implementation

- `src/eva_force/fixture.py` composes the local API, explicit fixture enrollment, versioned manifest, fixed clock, fake source and worker. Plain `Fixture(path)` reopens state. `demo_fixture(path)` requires a fresh file.
- `contracts/` defines wire types, the approved operation IDs, query parameters and release profile. `sdk/` contains the public client and the much smaller worker interface.
- `trusted/` contains the public HTTP entry, SQLite transactions and migrations, broker, scoped access policy, rule versions, packet decisions and authorized text projection. `worker/` and `workflows/` contain the saver-free graph entry and DSR/ACR traversals.
- `qualification/evaluators/` exercises the Conversational projection against synthetic cases offline. The Analysis role asks for validation, NL-to-SQL selects an approved read ID, and the Evaluator runs outside both business graphs.

The worker archive includes only contracts, SDK, worker and workflows. The source ZIP and worker-only dependency installation are local packaging checks. Only TP02 in the approved environment can qualify the worker's actual identity and egress rules.

## Exercise authentication and the private worker API

Both demo commands now authenticate their public requests with separate synthetic caller and gateway credentials. The dispatcher claims a persisted lease and supplies the graph with `WorkerClient`, which calls a separate private FastAPI application through TestClient. The graph receives no direct runtime object. All traffic stays in process without listeners or outbound connections.

The private API exposes only `POST /private/v1/runs/{run_id}/read`, `/calculate` and `/publish`. Read requires the fixed `logicalKey` value `bound-read` and returns an opaque receipt reference. Calculate accepts that reference, and publish accepts an empty object. Both APIs reject duplicate JSON field names. Caller, reviewer, release-management and token-issuance routes are absent from the private application. Public routes never mount the private application.

The authentication contract checks issuer, audience, validity times and identity kind on every request. Worker credentials additionally bind the run, lease epoch and permitted actions. Public and private requests revalidate credentials at each database transaction and immediately before commit. The verifier serializes revocation with these short transactions; a credential that expires during one causes rollback. The runtime independently rechecks current grants, release, phase, deadline and lease. Repeated authorized calls use the existing invocation ledger. The SDK accepts plain validated response envelopes, performs no implicit retry or redirect, and keeps rejected response text out of errors, exception chains and traceback locals.

A committed invocation reservation authorizes that source dispatch. Revocation after reservation cannot undo dispatched work. If revocation wins before the receipt transaction commits, no receipt is retained or returned; the reservation remains for outcome diagnosis and recovery, not permission to retry. A receipt transaction that committed while authorized may finish its in-flight reply. The credential lock is never held during source work. `TokenVerifier.hold()` is part of this contract, and an adapter without it fails closed at the transaction boundary. A verifier cleanup failure after commit returns a bounded unavailable response; an explicit same-key replay consults the ledger without duplicating the effect.

`Fixture.public_headers(principal)` and `Fixture.worker_session(attempt)` are trusted test setup helpers. Synthetic credentials are random opaque values backed by an in-memory digest registry, and worker sessions revoke them before transport shutdown starts, including on failure. Reopening the fixture invalidates prior session credentials while retaining SQLite grants and lease history. The synthetic gateway header models a separately authenticated hop. It does not establish an Entra/APIM authentication scheme, TLS, physical worker isolation or a connected deployment. Existing runtime unit tests may still use explicit dependency overrides and direct capabilities. The new authentication tests and demos exercise verification without those overrides.

Run the focused offline checks with the locked environment:

```sh
uv run --offline --frozen --extra trusted pytest -q tests/security/test_worker_api.py tests/security/test_authentication.py tests/security/test_private_api_independent_review.py tests/contract/test_worker_client.py
uv run --offline --frozen --extra trusted python qualification/demo.py dsr
uv run --offline --frozen --extra trusted python qualification/demo.py acr
```

These checks cover forged/expired credentials, gateway spoofing, wrong audiences and runs, stale leases, revocation, scope substitution, packet authority, duplicate calls, lost replies and error leakage. The suite also rejects socket, DNS and child-process attempts. Production verification and route configuration remain the separate TP01/TP02 work described in the gate record.

## Worker launch and recovery

The explicit launch path uses `fixture.dispatch_one(launcher)`. A trusted dispatcher claims the existing run lease, durably reserves a launch, then calls the launch adapter once. `LaunchRequest` contains an opaque launch ID, run/workflow, epoch, expiry and the qualified release/profile binding. It contains no credentials, source data, URLs or executable commands. In the fixture, a separately supplied start callback checks that exact retained envelope and current authority, commits one worker-start authorization with audit, then opens a fresh private worker session. Session credentials are revoked on exit, including failure.

The launch adapter is a trusted platform-side interface; the worker continues to receive only its private API client. No launch or credential-issuance route is exposed on either HTTP application. `InProcessLauncher` provides success, rejection, delayed delivery, unknown delivery and lost-acknowledgment doubles. It creates no server, thread, queue or background service. Deliver a delayed job explicitly. The original `run_one_pending()` driver and existing demo outputs remain available for direct runtime regression checks.

Reservation and worker-start transactions acquire the SQLite write lock before checking the lease and check its expiry again immediately before commit. This prevents those transactions from committing an expired reservation or start authorization. Private worker operations still recheck their own credentials and leases. The adapter receives its own envelope copy; requests and acknowledgments must be exact declared model shapes, including fields added through validation-bypassing copy helpers. A lease claim alone never confirms worker execution.

```sh
uv run --offline --frozen --extra trusted python qualification/dispatch.py dsr
uv run --offline --frozen --extra trusted python qualification/dispatch.py acr
uv run --offline --frozen --extra trusted python qualification/dispatch.py dsr --case lost-ack
uv run --offline --frozen --extra trusted python qualification/dispatch.py dsr --case expired
uv run --offline --frozen --extra trusted python qualification/dispatch.py dsr --case source-unknown
uv run --offline --frozen --extra trusted pytest -q tests/security/test_worker_launch.py tests/contract/test_dispatch_rehearsal.py
```

Acknowledged delivery does not establish worker or business success. The start callback's `executed` means its runner returned; read saved run state to determine completion. A launch exception or lost acknowledgment is `outcome_unknown`, and never triggers immediate redelivery. Rejected launches also retain their lease until expiry. On explicit recovery, an expired attempt can be replaced only under the existing deadline/attempt limits and source-invocation ledger. The fresh epoch fences late workers. An unresolved source dispatch blocks the run; a saved completed result needs no replacement. A crash between claim and launch reservation consumes that lease but cannot dispatch a job. Schema 7 retains launch state; launch audit records carry an optional `launch_id`, preserving older audit records.

New launch audit records use the epoch of the referenced launch, including a late acknowledgment after another attempt has completed. They omit invocation/receipt references so a replacement worker's evidence cannot be attributed to an older launch. Existing consistent records remain readable without rewriting them. Diagnostics checks each launch reference against its retained run, epoch, workflow, release and profile; an inconsistent historical record stops export for investigation.

This is one authorized worker start per attempt, not remote exactly-once execution or image attestation. The release binding is the qualified fixture release/profile; a real launcher must separately qualify the reviewed artifact, identity, private capability handoff and network isolation. The existing LangGraph traversal is reused unchanged. These launch/lease decisions stay in trusted transactional code because graph state cannot authorize an external job or protected effect. Queue/outbox, scheduling and durable graph continuation remain conditional on an admitted workflow.

## Structured audit and offline diagnostics

Every new committed business event has a typed audit record in the same SQLite transaction. It binds the run, release/profile, lease epoch, bounded event code, time and available invocation/receipt references. Failed or silently skipped audit inserts roll back the protected change. A failed source invocation and its blocked-run audit commit together; if that transaction fails, the original dispatch remains unresolved. Audit rollback cannot undo a source read that was already dispatched; the existing uncertainty rules still apply. These are business-transition records, not a complete log of HTTP requests or authentication denials.

Diagnostics is a separate, manually invoked trusted-operator helper. It exports only a fixed metadata projection to a local in-memory sink; it is not exposed to public or worker clients. No exporter runs on the business path. Try both success and failure:

```sh
uv run --offline --frozen --extra trusted python qualification/diagnostics.py dsr
uv run --offline --frozen --extra trusted python qualification/diagnostics.py acr --fail-sink
uv run --offline --frozen --extra trusted pytest -q tests/security/test_audit_diagnostics.py
```

The first command reports export status `ok`. The second reports `sink_unavailable` while ACR remains completed with review pending and one source read. Exported records omit raw evidence, money, identities, request/review text, credentials, source locations and SQL. Diagnostic errors contain fixed status codes only.

`export_batch(store, sink, after=0, limit=100)` exports at most 100 events per batch, reads one additional row to check for more, and returns the last acknowledged or explicitly skipped legacy event ID. Retry explicitly with the returned `after`; a sink must deduplicate by `audit_id` because retention may succeed before acknowledgment is lost. `delivered` counts acknowledged writes, including deduplicated retries. The fixture `MemorySink` deduplicates only for its own lifetime and rejects an ID reused with different content. Source failures and malformed/missing new records stop export without advancing past the failure. Schema migration 5 preserves earlier events and reports missing pre-migration audit records as `legacy_skipped`, without fabricating backfilled evidence. Migration 6 adds an indexed identity lookup while preserving existing IDs and history.

Before calling the sink, export requires an explicit schema version, unique JSON fields, canonical and nonduplicated audit IDs, consistent code/actor/outcome, and workflow/release/profile agreement with the retained run. It also checks the retained request digest and rejects an epoch beyond the run's current epoch. These are consistency checks within trusted local storage. They cannot detect every plausible historical metadata edit, replacement with a new unique audit ID, or coordinated alteration of the ledger and migration marker. This local contract does not qualify remote telemetry, retention policy or tamper-proof storage.

## Evidence and handoff

Trace saved results and diagnose blocked runs through the authenticated SDK:

```sh
uv run --offline --frozen --extra trusted python qualification/demo.py dsr --inspect
uv run --offline --frozen --extra trusted python qualification/demo.py acr --inspect
uv run --offline --frozen --extra trusted python qualification/demo.py dsr-stale --inspect
uv run --offline --frozen --extra trusted pytest -q tests/security/test_evidence_api.py tests/contract/test_inspection_client.py tests/contract/test_developer_handoff.py
```

`PublicClient.evidence(run_id, receipt_ref)` retrieves permitted receipt/invocation metadata through `GET /v1/runs/{run_id}/evidence/{receipt_ref}`. `PublicClient.history(run_id, after=0, limit=50)` reads committed steps and a bounded explanation of the current reason. Both routes recheck current authentication and view grants, return `no-store` responses and keep raw evidence private. History pages contain at most 100 steps, with run-local sequence numbers and a `nextAfter` cursor. Inspection never repeats the source query. Receipt integrity is distinct from financial validation: the stale-source demo retains a verified receipt but has no result, and `usedByResult` is false.

The original demo output remains unchanged without `--inspect`. The [walk-through](qualification/onboarding.md) describes the new output, SDK calls, denied cases and optional operator SQL cross-checks.

The SDK matches evidence to the requested run and receipt, matches status/results to the requested run, and rejects history pages with unexpected sequences, limits or nonadvancing cursors. Read authorization checks the retained input digest before using its subject. Evidence `integrity: verified` refers to the source payload digest and invocation binding. Capture time is corroborated against the committed dispatch-to-retention interval, not independently authenticated to an exact instant; earlier records sampled those times separately.

The [task ledger](qualification/work-packages.md) covers T01–T12. [Verification](qualification/verification.md) records the local commands, review, compatibility choices and reproducibility limits. [Evidence gates and decision owners](qualification/gates.md) identifies the next steps for staged data, TP01, TP02, conditional TP03, release admission and Finance acceptance. The [developer walk-through](qualification/onboarding.md) includes a second application and recovery instructions. The DSR and ACR case definitions are under [scenarios](qualification/scenarios/).

## Custom rules in Studio

Authors can open **Calculate a value** or **Define a decision** from the workflow, edit formulas and unique-match decision tables, and test independent expected outputs or errors. Publishing freezes an exact rule version. Each caller explicitly selects its own version. The runtime can pause a release at independent review and publish the exact approved result.

The synthetic example runs Ticket intake and Ticket reassignment against a shared 60-minute policy, changes the fictional target to 45 minutes in intake alone, and includes a separate Division probe. Collection operations, pinned reference rows, reviewed child workflows, text import and the offline proposal fixture use the same release-bound data contracts. Extension calls distinguish restricted signed-i32 WebAssembly from a write to a local synthetic ledger.

See the [author and consumer walkthrough](examples/custom_logic/README.md), [wire and limits contract](docs/CUSTOM_LOGIC_CONTRACT.md), and [implementation and qualification record](docs/CUSTOM_LOGIC_PROGRESS.md).
