# ACR Finance Review Desk — implementation contract

Status: implementation in progress, 2026-11-13. Baseline `b5d11cd`; SDK and local runtime 0.8.0. This is a synthetic, offline consumer of a workflow authored in EVA Studio. It is not Finance-approved policy, a production approval system, or a Springboard/SAP integration. DSR is a later application.

## Ownership

| Owner | Exclusive implementation paths |
| --- | --- |
| Lead | This contract, progress/handoff, package/build manifests, packaging and integration scripts, generated artifacts |
| Finance runtime | `examples/finance_review/`, `tests/test_finance_workflow.py` |
| Consumer backend | `apps/finance-review-desk/backend/finance_desk/`, `apps/finance-review-desk/backend/tests/`, backend README |
| Consumer UI | `apps/finance-review-desk/frontend/src/`, frontend README |
| Studio authoring | `studio-ui/src/`, `studio-ui/tests/`, `UX-CONTRACT.md`, new authoring checks |
| Consumer verification | `scripts/finance_consumer_check.py`, `tests/test_finance_consumer_journey.py`, finance verification evidence |

The Studio agent alone changes existing shared UI primitives, tokens and global Studio styles. Consumer UI is independently packaged and uses its own styles. Agents propose cross-boundary edits to the lead. No agent commits. Do not modify `../eva-force-backend-fixture`, existing databases, accepted builds or previous evidence.

## Workflow and business meaning

The canvas uses three ordinary approved synthetic-fixture catalog operations, followed by one independent review and an exact-match publish:

1. `finance.acr.lookup.v1`: read the explicitly confirmed ACR ID, revision and agreement.
2. `finance.agreement.facts.v1`: read synthetic agreement facts for that lookup.
3. `finance.guidelines.assess.v1`: produce a versioned deterministic fixture assessment.
4. Review the exact proposed output packet. Independent reviewer and a reason are required.
5. On approval, publish exactly the reviewed bindings. Rejection terminates without a result.

Workflow ID `finance-acr-review`; required inputs `acr_id: string`, `revision: integer`, `agreement_id: string`. Output fields: `acr_id: string`, `revision: integer`, `agreement_id: string`, `recommendation: string enum(continue,return)`, `guideline_version: string`, `findings: array<string>`, `source_as_of: string`, `synthetic: boolean`. All are required. Lookup and assessment fixture cases must tie the exact identity/revision/agreement together. Unknown/mismatched inputs fail closed. Fixtures cover continue, return, stale source and missing agreement. No real source queries or financial calculation is claimed.

Approving a `return` recommendation saves a valid COE disposition asking for changes. Rejecting the assessment approves nothing. Neither action grants final Springboard approval or posts to SAP. Every business screen and saved handoff labels these boundaries.

`examples/finance_review/catalog.py` exports `operations()`, `workflow()`, `queue_records()`; the latter returns fictional queue data with `acr_id`, `revision`, `agreement_id`, `customer`, `title`, `source_as_of`, `scenario`. Catalog/workflow models use the public SDK; installation goes through Studio public client authoring APIs. A checked bundle is importable in Studio and generated clients are built only from its immutable published release.

## Consumer application

Python FastAPI backend, React/TypeScript frontend. The delivered project is independent of this repository, installs local packaged SDK/runtime artifacts, and contains a generated Python client plus its immutable release contract. No browser credentials, remote assets, registry downloads or telemetry. The backend consumes public SDK APIs only; Studio imports are confined to the external test/host harness.

The backend entry point is `finance_desk.app.create_app(*, client_factory, bind_workflow, release_contract, queue_records, db_path, origin=None)`. It accepts a session-scoped SDK client factory, generated workflow binder, immutable contract, queue data, and a SQLite path. The live CLI reads an explicit loopback Studio origin and generated contract/module. Every session has an independent upstream identity and client. Fixture codes stay in process memory, never SQLite or browser storage; display access codes only through the explicit host bootstrap mechanism. Read current server-owned identity and permissions before exposing local records. Scope local records by upstream team; intent replay is restricted to its original subject. Revoke/expired identity must not fall back to an anonymous author. Same-origin checks, CSRF, bounded bodies, redacted errors and HttpOnly cookies protect local APIs.

### Stable application API

Prefix `/desk`. Responses are JSON; errors use `{error:{code,message,outcome?}}`. Mutations use `x-desk-csrf`. Credentials are entered through `POST /desk/session/identity` with `{access_code}`. `GET /desk/session` returns `{authenticated, subject, team, permissions, csrf, synthetic:true}` (nullable subject/team until explicit sign-in).

| Route | Behavior |
| --- | --- |
| GET `/acrs` | `{acrs:[...]}` fictional queue records; no workflow execution |
| GET `/assessments` | `{assessments:[...]}` local summaries, scoped to current server-authorized team |
| POST `/assessments` | `{acr_id,revision,agreement_id,request_key,supersedes?}`; validate, persist intent, then submit |
| GET `/assessments/{id}` | Reopen/read saved run only; no submission or source invocation |
| POST `/assessments/{id}/replay` | Explicit replay of exact stored inputs and original key, by original subject |
| GET `/assessments/{id}/evidence` | Verified evidence/read diagnostics only |
| POST `/assessments/{id}/decisions` | `{packet_digest,decision,reason,request_key}`; persist exact decision intent; server independently authorizes |
| POST `/assessments/{id}/consume` | Verify completed approved exact result; atomically save one local handoff per run |
| POST `/assessments/{id}/events` | Explicit bounded pull, atomic event deduplication and cursor checkpoint |
| POST `/assessments/{id}/reconcile-events` | Explicit cursor-expiry reconciliation against current run, then checkpoint |

Assessment JSON: `id`, `request_key`, `inputs`, `subject`, `team`, `intent_state` (`prepared`, `accepted`, `unknown`, `not_sent`, `denied`), `run_id` nullable, `created_at`, `supersedes` nullable, `run` nullable (public SDK RunView JSON), `review` nullable (public SDK ReviewRecord JSON), `handoff` nullable, `error` nullable, `events` metadata. Backend and UI owners may refine additive fields together and record changes here through the lead. No renamed routes without coordination.

The local handoff contains the exact validated result fields, run ID, immutable release ID/digest, review packet digest, decision string and full `review_decision` record (including reviewer, reason and time), publication receipt ID, and saved-at time. It is explicitly a local COE record with `springboard_status: not_connected`. Request idempotency alone does not provide exactly-once application effects: the application transaction and unique run constraint make its local handoff repeat-safe.

Unknown acknowledgement remains unknown until explicit replay/reconciliation. Original request and decision keys survive restart. Viewing, refreshing or reopening never submits. Observation cancellation/timeout never cancels execution. Reassessment is a new explicit intent linked to the earlier assessment, not mutation of history. Repeated event pages are deduplicated; cursors are scoped to a run/release; expiry requires explicit snapshot reconciliation. Evidence receipts and operational traces remain distinct.

## Visual authoring

Add a New workflow flow and a typed input/example editor to Studio. Use existing components and design contract. New workflow saves using revision 0 and normal server validation. Do not publish implicitly. Editing inputs must preserve other draft data, expose binding/example conflicts, and avoid silent cascading deletion. Support bounded scalar and nested schemas through a usable typed control plus advanced schema JSON where appropriate. Invalid intermediate text remains editable; apply/save is deliberate. Example values validate against the declared schema. The Finance bundle is an optional starting point; every step and mapping is editable in the existing visual builder.

## Acceptance and isolation

Meaningful unit, contract and installed-consumer checks cover continue, return, reject, same-person denial, stale/expired evidence, missing agreement, permissions, changed replay payload, restart, uncertain acceptance, exact approved packet, handoff duplicates, events reconnect/order/dedup/expiry and redaction. Strict typing, formatting, existing workflow assertions, isolated builds and package/source hashes are required. Test the actual delivered generated module and compiled frontend assets. No tests are weakened to pass.

The user explicitly deferred the environment-blocked loopback HTTP/automated browser qualification. Preserve that gap; do not repeatedly attempt bypasses. In-process ASGI checks are not HTTP transport or browser qualification. Native screenshots/keyboard/axe/viewport checks count only if actually observed on this build. A first-time human rehearsal remains unmeasured. Ports 8820/8822 and any user-owned services remain untouched; do not start a server without inspecting ownership. All new output goes to isolated directories.
