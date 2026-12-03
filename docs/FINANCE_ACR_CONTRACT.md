# ACR business implementation contract

2026-11-16. User authorized A0–A4 implementation with A5 verification. Baseline 43db824. This is a synthetic engineering contract, not Finance policy. Original C03–C06/C08/C10–C12 decisions remain owner gates; no new approvals were found. Preserve original workflow finance-acr-review and all databases/builds. Expanded workflow identity: finance-acr-business-v1, explicitly separate from legacy adoption. SDK/runtime will be 0.9.0; Desk 0.3.0.

## Frozen boundaries

Studio owns authoritative business case state, generations, disposition claims and downstream simulation in its trusted database. Desk is a session-authorized consumer; it must not implement a second source of truth. All protected transitions check current case generation in Studio, including direct SDK decisions/publication and disposition consumption. Exact historical replay may acknowledge an old outcome, never reinstate it as current. Reads never submit. Case material update invalidates old eligibility immediately at successful durable update, even if replacement submission later fails. Software release change alone does not invalidate business facts.

Dossiers are submitted explicitly as synthetic source snapshots. A case update uses expected_generation (0 for create), request_key and dossier; compare-and-set rejects competing writers. Identical request replay resolves its original update before evaluating the current generation. Material content digest change increments generation; identical content is a no-op. Case key is team + acr_id. Source revisions may increase, never go backwards; changed facts at same revision must still invalidate the prior generation. Completed historical dispositions stay visible but cease being authoritative after material update.

New runs use immutable generated input {generation: integer, dossier: object}, verified against the registered case before admission. Registering a case never submits. Trusted admission records case binding; every review/publish/claim checks generation, source freshness, independent reviewer and current permission. There must be no path using a modified workflow or caller-selected policy to escape those checks. Runtime and domain owners agree exact detection and artifact digest pinning before edits.

The trusted consume/claim endpoint verifies exact completed reviewed result and stores a unique local handoff within the same transaction as current-generation eligibility; Desk caches/displays that claim rather than claiming atomicity across two databases. Retrying a saved claim returns historical evidence with current eligibility separately.

## Domain interface and demonstration-only policy

Domain owner exports from studio_lab/finance_domain.py: input_fields(), result_fields(), example_dossier(now_iso=None), evaluate(dossier), validate_freshness(dossier, now_iso), POLICY and POLICY_DIGEST. Runtime may call these functions only for explicitly allowlisted versioned business operations; no arbitrary imports/eval. Domain owner exports workflow(), operations(), make_bundle() from examples/finance_review/business.py. Domain function failures are bounded ValueError/domain error codes, never raw document/error dumps.

Dossier has at most 12 fields: acr_id, revision, agreement_id, division, source_as_of, effective_on, opa_status, policy_id, documents, changes, coverage_complete. Documents are bounded objects {id,text}; changes contain {id,kind,current,requested,pc1,preferred,currency,unit,document_id}. Decimal strings are required for values; null represents missing, never zero. Root and nested schemas must remain within existing SDK bounds (64 nodes, 4 nested levels, 12 properties). Domain owner finalizes exact schemas and communicates them before consumers bind.

The first illustrative policy is named demo-machine-v1, division DEMO, currency USD, unit each. It is explicitly fictional. Bounded document grammar must cite source document and line, require exact agreement with structured changes and refuse ambiguity. Demonstration change kinds machine_price and simple_add: no OPA -> compare requested against both PC1 and Preferred; in-flight OPA + machine_price -> proposed return without price comparison; in-flight OPA + simple_add -> comparison allowed. Any mixed failing line proposes return. Missing/conflicting/unsupported facts block. Return and route are proposals subject to independent review, not automatic business actions. Values, OPA meanings and routing labels do not represent Ecolab policy.

Demo arithmetic: requested minus current, exact decimal, round half-even to 2 places; requested >= both reference values passes. Independent oracle base current 100.00, requested 120.00, PC1 110.00, Preferred 115.00 -> delta 20.00 and continue. Requested 105.00 -> delta 5.00 and return. Explicit 0.00 is not missing. Demo source freshness: age 0–1800 seconds inclusive, coverage_complete true; future data blocked. Review expiry remains separate. Only one source snapshot is supported; conflicting document/fact statements block instead of pretending independent multi-source reconciliation.

Result retains 12-or-fewer top-level fields including identity, recommendation continue|return, policy identity/digest, line findings/citations/calculations, route draft, note, source_as_of and synthetic true. Domain owner chooses nesting within schema bounds. Routing uses clearly fictional DEMO-ZCAF labels and role names, never actual approvers. Assessment reject terminates without disposition. Business disagreement requires an explicit replacement source/proposal with reason and fresh review; no in-place packet editing.

## Public interfaces

Runtime API prefix /api/finance; all requests use existing session/CSRF/current permission infrastructure. Return JSON objects with bounded fields. Runtime owner defines Pydantic request/response models and sends lead exact schemas for Python/TS wrappers and API docs.

- GET /cases -> {cases:[case summaries]}
- PUT /cases/{acr_id} body {dossier,expected_generation,request_key} -> case snapshot
- GET /cases/{acr_id} -> case snapshot including dossier, generation, current run/disposition metadata, history and policy disclaimer
- POST /runs/{run_id}/consume body {request_key} -> verified local handoff with current boolean
- POST /cases/{acr_id}/events body {event_id,sequence,revision,status,source_time,request_key} -> simulated downstream snapshot; explicit legal transitions, duplicate/conflict/gap handling
- GET /cases/{acr_id}/events?cursor=...&limit=... -> bounded durable event page; explicit retention/cursor expiry and snapshot reconciliation
- POST /cases/{acr_id}/assignment body {assignee,expected_generation,request_key} -> case snapshot, supervisor-only
- GET /policy -> demo policy + unresolved Finance decision references + eligible fixture role labels

Existing SDK submit/get/review/events methods handle workflow runs. New Python FinanceClient(client) and TS FinanceClient(client) expose these business endpoints using the same authenticated transport. Lead implements wrappers after runtime confirms shapes. Desk exposes /desk/business/... equivalents with existing identity/CSRF checks and durable request intent for uncertain writes. Desk may accept the new workflow contract as a separate explicit workspace mode, never adopt it into a legacy contract store. Backend owner sends UI exact route/types early.

A3/A4 follow A2: status simulator uses source sequence plus immutable event IDs; conflict/gaps cannot silently advance. Retain bounded events and require explicit snapshot reconciliation after expiry. Roles are illustrative fixture mappings (author specialist, reviewer independent COE, observer Controls; supervisor separately provisioned fixture) with current permissions and division eligibility. Assignment, age and disposition mix are deterministic; no invented business SLA or risk score. Unconfigured SLA/risk show not configured.

Integrated A3 contract: retain the last100 case events, ordered by consecutive
sequence. Cursor scope binds team, case and stream namespace with an authenticated
opaque token; it survives server restart. Expired cursors return410
finance_cursor_expired. Explicit reconciliation reads the current snapshot before
restarting at retained events. Duplicate identity with identical body acknowledges
the original event. Deduplication identities remain durable beyond page retention;
production retention/deletion policy remains unresolved. Conflicting duplicates, gaps, backward source time and invalid
transitions reject. Reports carry revision, generation, source_time, received_at
and current. A prior-generation report cannot represent current posting state,
including after same-revision material changes. An older report within the active
generation is historical once a later report is accepted.

Case update/assignment replay retains original generation/dossier/outcome, while
recomputing source freshness and disposition/downstream current eligibility at
observation time. SDKs validate bounded nested responses; a malformed successful
write acknowledgement remains unknown with its original request key. Claims also
validate against the immutable release, completed run and exact approved packet.
Read-only validation failures after a write cannot imply that write was rejected.

## Exclusive ownership

Lead: docs/FINANCE_ACR_*.md (except scope review), packages/, project scripts, build scripts, manifests/versioning, integration, commits.
Runtime agent: studio_lab/ EXCEPT finance_domain.py; tests/test_finance_business_runtime.py; tests/test_finance_business_controls.py.
Domain agent: studio_lab/finance_domain.py; examples/finance_review/business.py and business bundle; tests/test_finance_business_domain.py; examples/finance_review/BUSINESS.md.
Desk agent: apps/finance-review-desk/backend/ (excluding pyproject version metadata owned by lead), backend/tests/.
UI agent: Desk frontend source/tests/README; studio-ui source/tests; UX-CONTRACT.md. Sole styles/tokens/primitives owner.
Verification agent: scripts/finance_business_check.py, tests/test_finance_business_consumer.py, docs/finance-rehearsal/, provenance/finance-acr-business/consumer-*.

Workers do not commit or edit other owners' files. Coordinate interface changes with lead. No processes started without ownership/port checks. No network downloads, live integrations, persistence or user database changes. A5 tests and independent Astra review gate claims; Finance acceptance remains unmeasured.
