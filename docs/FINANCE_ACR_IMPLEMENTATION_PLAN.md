# Finance ACR business workflow implementation plan

Date: 16 November 2026

Status: implementation authorized. This document preserves the planned scope;
see FINANCE_ACR_PROGRESS.md and the final verification handoff for actual qualification.

Baseline inspected: `43db824` — Desk 0.2.0, SDK/runtime 0.8.1

Scope authority: [cross-session coverage review](FINANCE_SCOPE_COVERAGE_REVIEW_2026-11-16.md)

## 1. Outcome and scope

Deliver one complete, explicitly bounded offline ACR scenario through the visual workflow builder and an externally installed Finance Desk consumer. Include source freshness, material-change supersession, actual per-change evaluation, independent review, and an actionable local route or return handoff. Then extend correction/resubmission, downstream status simulation, and role-specific work management.

The first delivery comprises A0–A2 and their A5 verification gates. It is a complete local assessment-to-handoff journey for the selected scenario, not the complete Springboard/SAP process or all ACR change types. A3–A4 are subsequent increments. DSR remains a separate workflow and application track.

All initial behavior is synthetic and offline. No live Springboard, SAP, Snowflake, Azure model, identity, hosting, webhook, telemetry export or distributed-worker implementation is included. Springboard draft write-back remains an open decision and disabled. Final SAP posting remains Springboard-owned; EVA may eventually observe its status but does not execute or trigger posting in this scope.

Missing business behavior must be implemented even while source adapters remain synthetic. Replacing canned responses with live API calls would not supply change interpretation, OPA logic, calculations, routing or supersession.

## 2. Baseline reconciliation and preservation

Reusable foundations:

- Immutable release contracts and generated Python/TypeScript clients; explicit generation, compatibility checks and release adoption.
- Native LangGraph condition nodes, durable execution and independent exact-packet review.
- Server-owned permissions, required reasons, evidence receipts, original-key recovery, event cursors and local handoff deduplication.
- Desk queue/details/review/evidence UI, run inspector, packaged external consumer projects, foreground launcher and rehearsal materials.

Confirmed gaps:

- `examples/finance_review/catalog.py` supplies exact-match Finance responses, not a per-change rules engine.
- `studio_lab/reviews.py` checks receipt capture age and packet expiry, not general business-source watermark freshness.
- `apps/finance-review-desk/backend/finance_desk/service.py` records reassessment lineage without invalidating the predecessor's review.
- Assessment rejection publishes no disposition. Approving a proposed business return is a separate action.
- Existing handoffs explicitly report `springboard_status: not_connected` and omit routing and external progress.

Recorded verification includes 532 Python tests, 12 original and 12 evolution installed-consumer scenario groups, cross-language checks, static checks and builds. Later browser evidence establishes startup, sign-in and rendering only. These are historical results, not rerun for this plan. Full live approval/recovery, accessibility, viewport coverage, human usability and Finance acceptance remain unqualified. Original PM diagrams/emails were not independently re-read; their business scope is taken from the review's restatement and local execution/decision documents.

Preserve the original `src/eva_force/` implementation, `../eva-force-backend-fixture`, all existing databases, current draft, accepted builds, original generated clients and historical evidence. Earlier backend capabilities are reference material, not proof they exist in Studio. Do not repurpose the existing v1/v2 demonstration releases for this expanded contract.

## 3. Finance decision gates

Use the existing C01–C12 register in `../EVA Force – Sprint Team/04-decisions-and-evidence.md`; do not establish a competing policy register. Its open status is dated evidence, so reconcile newer owner decisions before assuming they remain unresolved. Record scope, accountable approver, answer, limits, date and evidence there when authorized. No outreach or policy approval is implied by this plan.

| Gate | Required decision | Existing IDs / accountable role | Blocks |
| --- | --- | --- | --- |
| G1 Scenario | Division, change family, representative documents, required facts, independently specified outputs and acceptance owner | C03, C06; Finance SME and workstream lead | Business-complete A2 claim |
| G2 Evaluation | OPA/simple-add meanings; PC1/Preferred semantics; applicability, currencies, units, precision, rounding, effective dates, missing-versus-zero, mixed-line outcomes and ZCAF matrix | C03, C05; Finance policy/governance owner | Rule and routing behavior |
| G3 Evidence | Source-of-truth assignments, coverage, watermark/cutoff, timezone, permitted skew, freshness and material-change definitions | C03, C08; Finance/data owner | Freshness and supersession policy |
| G4 Decisions | Business Yes/No versus assessment endorsement; disagreement handling; reviewer eligibility; invalidation timing; authority of already-approved dispositions | C04, C05, C10; process/governance/IAM owners | Review and authoritative disposition |
| G5 Downstream | Status transitions, correlation, manual handoff acknowledgement, reconciliation; draft write-back remains unresolved | C04, C08, C11; Springboard/process owner | A3 status semantics |
| G6 Work management | Assignment, SLA clocks, escalation, risk definitions, evidence access/retention and acceptance rubric | C05, C06, C10–C12; operations, Finance and security owners | A4 and final acceptance |

Policy-independent engineering can proceed after implementation authorization: schemas, versioning, validation, transactional controls and boundary tests. Synthetic policy values may be introduced only as explicit demonstration configuration with independently specified expected answers, never as inferred Finance rules. Unknown required policy must produce a clear unsupported/not-configured outcome rather than a guessed recommendation. Keep technical completion, synthetic scenario qualification and Finance acceptance separate.

## 4. Milestones

### A0 — Freeze the selected scenario and shared contract

**Priority:** P0. **Requirements:** ACR-01, ACR-03–10, ACR-12–16, ACR-20; CTRL-02–03, CTRL-05, CTRL-10, CTRL-15.

**Reuse:** Existing decision register, typed schemas, release contracts, review packet format and stakeholder packet.

**Changes:**

1. Select one division/change family with Finance. Prefer a representative scenario exercising OPA, a financial comparison and an actionable route/return, without prescribing business rules.
2. Define a fictional dossier with stable change-line IDs, current/requested values, effective period, document references/citations, agreement facts and source revisions.
3. Define the independently expected findings, calculations, route fields, specialist note and required corrections for the base case and variants.
4. Freeze schemas and ownership before parallel implementation. Distinguish workflow release, evaluator artifact, policy version/digest, source snapshot, case generation, assessment and decision identities.
5. Decide the expanded workflow's versioned identity and explicit migration/coexistence path. Do not bypass existing breaking-change refusal to adopt a richer incompatible contract.

**Acceptance:** Each required field and proposed business outcome maps to a source, review requirement ID and owner decision. A case without required evidence/policy is blocked explicitly. Expected answers are not generated by the evaluator under test.

**Dependencies/decisions:** G1–G4. Exit with a reviewable contract and case corpus; unresolved policy remains visible.

### A1 — Source freshness and authoritative supersession

**Priority:** P1, required before accepting A2. **Requirements:** ACR-01, ACR-09, ACR-14–15; CTRL-01–09.

**Reuse:** Trusted review transactions, immutable receipts, durable admission/decision intents, release pins, explicit replay and current authorization.

**Changes:**

1. Bind source business time, collection time, revision, coverage and content digest to the assessment. Keep packet creation and publication timestamps separate.
2. Evaluate source age, cutoff, skew, completeness and conflicts using the pinned policy and a controllable test clock. A new receipt cannot make old source facts fresh.
3. Introduce an authoritative case generation/current-assessment record and durable supersession reason/event. Preserve old records and exact historical outcomes.
4. Enforce eligibility at decision, publication and handoff consumption, including direct Studio/public SDK requests. UI hiding and Desk-only validation are insufficient.
5. Place the authoritative generation check and protected transition in a common trusted transaction boundary. Do not assume transactions across Desk and Studio databases are atomic. Define idempotent coordination/reconciliation before implementation where both stores participate.
6. Specify behavior when replacement admission is unknown or fails, and when a material change is discovered before replacement succeeds. This depends on G4; do not infer invalidation from a UI click.
7. Preserve historical decision acknowledgements on exact replay while separately reporting that a disposition is no longer current. Supersession is not execution cancellation.

**Acceptance:** Freshly captured old data, future timestamps, cutoff equality, missing coverage, source conflicts, concurrent replacements, approval-versus-invalidation race, obsolete direct-API decisions, restart and unknown acknowledgement. No stale generation may become the current disposition. A release change alone does not invalidate unchanged business facts.

**Dependencies/decisions:** A0 schemas; G3–G4, including treatment of approved-but-unconsumed and already-consumed dispositions.

### A2 — Complete the selected offline ACR assessment-to-handoff journey

**Priority:** P1. **Requirements:** ACR-03–14, ACR-16, ACR-20; CTRL-02, CTRL-05–06, CTRL-10–12.

**Reuse:** Visual condition nodes and bindings, approved operation catalog, generated clients, exact-packet review, run inspector and local handoff storage.

**Changes:**

1. Add structured intake and a bounded interpreter for the selected synthetic document format. Cite document digest and relevant location for each extracted change; expose ambiguity and unsupported formats. This is not general OCR or arbitrary-document understanding.
2. Add versioned, allowlisted local evaluator operations. Pin implementation and policy identity to the release; validate operation availability in external packages. No arbitrary uploaded code, dynamic code evaluation, free-form SQL or remote model calls.
3. Compute per-line comparisons using decimal strings with explicit currency/unit/scale and the approved rounding contract. Report applicability, inputs, result, policy reference and source citations. Account for every requested line.
4. Build an explicit OPA branch in the visual graph. Return structured per-change findings, summary, specialist note, route/action/change type and agreed ZCAF routing, or a business return draft with requested corrections.
5. Distinguish assessment endorsement from business disposition. Rejecting an assessment continues to mean no approved result. A disputed or edited recommendation becomes a new immutable proposal through the agreed review path; it cannot mutate an approved packet.
6. Publish and consume exactly the reviewed proposal, subject to A1's current eligibility check. Label the handoff as local and disconnected.
7. Add UI for change lines, citations, calculations, freshness, supersession, current disposition and explicit review actions. Preserve entered text and focus across refreshes/errors.

**Acceptance:** Valid route; proposed business return; rejected assessment without disposition; OPA alternatives; unsupported/ambiguous change; missing agreement/price/routing; currency/unit mismatch; decimal boundary; mixed lines; missing versus zero; same-person and wrong-scope denial; tampered packet; stale or superseded approval refusal. Source mutation changes calculated results as independently expected, proving evaluation is not keyed to a fixture ID.

**Dependencies/decisions:** A0, A1 and G1–G4. Qualification is restricted to the selected change family, document format and policy corpus.

### A3 — Correction/resubmission and downstream status simulation

**Priority:** P2. **Requirements:** ACR-02, ACR-14, ACR-16, ACR-18; CTRL-04, CTRL-07, CTRL-09. Preserve ACR-17 and CTRL-13 exclusions.

**Reuse:** Event cursor/checkpoint/deduplication, explicit reconciliation, lineage, durable intents and local handoffs.

**Changes:** Introduce a separate local Springboard simulator with case/revision correlation, source-event identity, ordered status history and manual handoff acknowledgement. Model submission, external approval/rejection, requested correction, resubmission and externally reported SAP posting success/failure/unknown states. The simulator is an adapter boundary, not a live webhook or posting implementation.

**Event contract:** Define stream scope and sequence, cursor retention/expiry, duplicate identity, conflicting duplicate behavior, gap detection and snapshot reconciliation. Keep receipt time distinct from source-event time. Do not regress case state merely because an older event arrives later. Corrections use explicit revision/state transitions.

**Acceptance:** Return → corrected revision → reassessment → route → simulated approval → simulated posting report; duplicate/out-of-order/gapped events; expired cursor; interrupted checkpoint; unknown handoff acknowledgement; posting failure/unknown; conflicting terminal reports; old-revision events; unauthorized access. Never display an inferred success as confirmed or dispatch a new business action while reconciling an unknown outcome.

**Dependencies/decisions:** A2 and G5. Five-minute polling and draft write-back are not implicitly adopted policies. No action calls Springboard or SAP.

### A4 — Role-specific work management and additional change families

**Priority:** P3. **Requirements:** ACR-19–20; CTRL-05–06; selected remaining ACR-03–14 cases.

**Reuse:** Queue, review inbox, saved dispositions, detail views and server-owned permissions.

**Changes:** Add assignment and role/division/approval-level eligibility, current versus historical disposition views, ageing, approval progress and owner-defined metrics. Add further document/change families one independently specified case corpus at a time. Separate operational run status from business case status.

**Acceptance:** Wrong-role/division/level denial including direct APIs; reassignment history; revoked eligibility; explicit SLA start/pause/resume boundaries; current disposition not confused with a newer rejected assessment; mixed valid/invalid changes follow the configured policy; keyboard and narrow-layout access to all actions.

**Dependencies/decisions:** A1–A3 and G6. No invented risk score, escalation, SLA threshold or business role mapping.

### A5 — Continuous verification, independent review and acceptance

**Priority:** Required gate for every increment, not work postponed until A4. **Requirements:** CTRL-15 and regression coverage for CTRL-01–12 plus each implemented ACR requirement.

**Reuse:** Existing contract/unit suites, installed-consumer harnesses, Python/TS parity checks, release evolution, manifests, UI checks and rehearsal packet.

**Changes and exit evidence:**

- Focused tests for each changed boundary; strict typing, formatting, static checks and isolated builds. Preserve existing assertions and failed-attempt evidence.
- Server/Python/TypeScript schema parity for nested changes, money, timestamps, optional/missing/null values and output validation. Test exact generated examples.
- Package-only disposable external consumers using the exact shipped wheels, TypeScript artifacts, generated modules and compiled UI; no repository imports or registry downloads.
- Rehearse old/new workflow coexistence, explicit migration/adoption, old review/history access, original-key unknown-outcome recovery, event reconnect and local handoff uniqueness. Do not equate submission idempotency with exactly-once application effects.
- Live loopback journey on the actual build: independent identities, route, business return, assessment rejection, material change while review is open, supersession denial, restart, recovery and later A3 status reconciliation.
- Desktop, laptop and narrow inspection; keyboard/focus, overflow, loading/error states and accessibility checks. Record viewport/browser/build and distinguish automated results from manual observations. Resolve or explicitly retain the existing Desk static-audit parser gap.
- Record source/build/package hashes, test commands, results, limitations and screenshots in a new evidence directory. Do not overwrite accepted builds or historical reports.
- Independent GPT-6 Astra review at high reasoning effort of code, generated projects and evidence; reviewer reports findings without competing edits. Resolve confirmed findings and obtain focused re-review. If unavailable, report the limitation and any explicit model substitution.
- Finance-owner walkthrough against independent expected answers; first-time developer/human usability timing only when an actual participant performs it. Blank feedback remains unmeasured.

**Dependencies/decisions:** The increment under test; G1/G6 for Finance acceptance and evidence handling. An environment-blocked required check leaves that criterion unqualified, even if implementation is complete.

## 5. First vertical slice and minimum case matrix

Implement one coherent journey before broadening the corpus:

1. In a disposable workspace, import/author the expanded scenario in Studio and inspect all branch bindings. Publish only after later implementation authorization, using a new immutable contract; leave the user's original draft alone.
2. Generate Python and TypeScript consumers from that release, install packaged artifacts outside the repository and submit the fictional dossier with a persisted request intent/key.
3. Inspect extracted changes, source evidence, freshness, OPA outcome, calculations and exact proposed disposition. Pause and reopen without resubmission.
4. Have an eligible independent fixture identity approve the packet; consume one exact local handoff. Repeat consumption safely.
5. Exercise approved return and rejected-assessment variants separately.
6. Change material source facts while an old review is pending. Enforce the chosen invalidation policy through both Desk and direct SDK; complete a new linked assessment without erasing history.
7. Restart around uncertain submission/decision acknowledgement and recover with original keys. Confirm publication/adoption changes do not rewrite existing pins.

| Case ID | Test family | Requirements | Required evidence |
| --- | --- | --- | --- |
| F01 | Independent known-answer route and per-line arithmetic | ACR-03–10, ACR-13, ACR-16 | Expected versus actual values, rule/source references, exact handoff |
| F02 | Business return versus assessment rejection | ACR-11–14 | Separate outcomes; rejection has no disposition |
| F03 | OPA branch alternatives | ACR-05–07 | Owner-specified branch truth table and graph execution |
| F04 | Missing, ambiguous, unsupported or conflicting facts | ACR-04–08; CTRL-02–05 | Explicit blocked/needs-information outcomes; no fabricated values |
| F05 | Source time versus capture time; cutoff/skew boundaries | CTRL-03 | Controlled-clock tests and source timestamps |
| F06 | Supersession and decision/publication/consume races | ACR-15; CTRL-06–09 | Trusted transaction/direct API results; history retained |
| F07 | Identity, revocation and exact packet binding | ACR-11, ACR-20; CTRL-01, CTRL-06 | Allowed/denied checks and tamper tests |
| F08 | Restart, unknown acknowledgement and duplicate consumption | CTRL-07–10 | Original keys, one local handoff, no resubmission on reads |
| F09 | Expanded-contract coexistence and retained old releases | CTRL-08, CTRL-10 | Installed consumer migration/refusal tests and manifest hashes |
| F10 | External status simulation and correction lifecycle | ACR-02, ACR-14, ACR-18 | A3 event ordering, deduplication, expiry and reconciliation evidence |
| F11 | Assignment, metrics and role views | ACR-19–20 | A4 policy-bound state and authorization tests |
| F12 | Real UI journey and owner rehearsal | CTRL-15 | Automated/manual/blocked/unmeasured results separately recorded |

F01–F09 and the relevant F12 checks gate the first delivery. F10 and F11 gate A3 and A4 respectively. Completing selected cases does not mark an entire broad review requirement covered outside the demonstrated scope.

## 6. Proposed implementation orchestration

No agents are started by this planning task. On later implementation authorization, use the following non-overlapping ownership, respecting available concurrency. The lead plus five Sol workers uses six slots; run the independent reviewer after integration. Reconfirm applicable instructions and actual tool/model availability first.

| Owner | Exclusive implementation area | Responsibility |
| --- | --- | --- |
| Engineering lead | Shared contract/progress/handoff, package manifests/versions, `packages/`, `apps/finance-review-desk/project/`, build scripts | Interface/schema coordination, SDK changes, packaging, compatibility, integration and local commits |
| GPT-6.1 Sol: runtime controls | `studio_lab/`; dedicated new runtime-control test files | Authoritative generation, source-policy enforcement, evaluator dispatch boundary and direct-API controls |
| GPT-6.1 Sol: Finance domain | `examples/finance_review/`; dedicated new domain test files | Structured dossiers, deterministic evaluator/policy artifacts, workflow branches and expected-case mapping |
| GPT-6.1 Sol: Desk lifecycle | `apps/finance-review-desk/backend/` and backend tests | Intent/lifecycle orchestration, storage migration, local handoff, later status simulator and application API |
| GPT-6.1 Sol: UI | Desk frontend, `studio-ui/src/`, Studio UI tests, `UX-CONTRACT.md` | All interface changes; sole owner of shared UI primitives, tokens and global styles |
| GPT-6.1 Sol: consumer verification | New consumer harness/test files, new evidence directory, `docs/finance-rehearsal/` | Independent expected-answer checks, exact packaged projects, cross-language and scenario verification |
| GPT-6 Astra: independent reviewer | Read-only | Review actual integrated code/artifacts/evidence; report findings and focused re-review |

Before agents edit, the lead assigns exact new filenames and resolves any overlap with existing tests. Workers do not commit, change another owner's files, or independently revise public interfaces. Cross-boundary changes go through the lead. UI owner reads maintained design guidance before editing. Reviewer does not implement competing fixes.

Sequence: baseline/preflight → A0 contract → A1 trusted control interfaces → parallel domain/Desk/UI work → first integrated A2 slice → package/verify/review → milestone delivery → A3 → A4. Verification work starts with the contract and continues throughout. Keep a durable progress log with decisions, changed files, checks, ownership, blockers and next dependency.

## 7. Compatibility, packaging and execution boundaries

- Select a new versioned workflow/consumer contract for incompatible structured inputs/outputs. Existing adoption checks must continue rejecting incompatible contracts. Document migration explicitly; do not reinterpret old eight-field results as new rich dispositions.
- Keep old clients/releases executable under their original semantics and visibly identify legacy assessments. Do not claim new freshness or supersession guarantees retroactively for old records without a defined migration policy. Any legacy result's eligibility for the new current-case view must be explicit.
- Decide SDK version changes after interface review; do not predeclare 0.8.1 sufficient or upgrade dependencies unnecessarily. Use locally available dependencies/assets only.
- Test migrations on disposable copies and earlier packaged versions. Do not migrate user databases during engineering verification. Document backward-reader limitations and rollback via preserved copies; do not promise down-migration.
- Inspect current port ownership immediately before any later authorized live test. Use only task-owned foreground processes on verified unused loopback ports. Historical PIDs/ports are not ownership proof.
- Do not restart/stop existing services, reload the open draft, use launchd/login items/cron/detachment, or bypass workstation restrictions. Stop test processes normally and verify their ports close.
- No push, deployment, external publication, live integration or stakeholder messaging is included. Local milestone commits are part of the proposed execution sequence after implementation authorization; this drafting task does not commit anything.

## 8. Separate DSR track and deferred expansion

DSR-D0 addresses DSR-01 with its own governed report/adjustment contract, independent expected result and source evidence. Reuse SDK execution, receipts, release binding and recovery; preserve and compare the older DSR example without assuming its financial formula is approved or its controls are inherited by Studio.

Dependencies: C03/C06–C08 select report, population/period, authoritative source, adjustment semantics, currency/rounding, cutoff, missing/zero behavior and acceptance owner. Synthetic acceptance covers valid adjustment, absent versus explicit zero, scope/period mismatch, stale source, correction/restatement, restart and exact traceability. Do not impose ACR's human-review policy on every DSR report.

DSR-02–07 require a separate prioritization of F1–F5, calendar/targets, mappings/reconciliation, actuals, projections, report package/audience and human review points. Source arrival versus reporting deadline must be explicit. No report distribution or posting is implied. NEXT-01–08 (SG&A, OTC-R, CAF, P&L and other opportunities) remain uncommitted expansion candidates.

## 9. Delivery status and completion rules

At each increment report four separate statuses: implementation, automated verification, observed UI qualification, and Finance acceptance. Include commit hashes, working-tree state, exact package/evidence paths, requirement coverage limited to the tested scenario, unresolved decisions and blocked criteria. A passing technical review is not Finance acceptance.

Planned commit boundaries: A0 contract/corpus; A1 controls and regression evidence; A2 integrated scenario/package; A3 status simulation; A4 work management. Each executable increment receives A5 verification and independent review appropriate to its changes. Do not mark a milestone fully qualified with required checks outstanding.

Current status: this plan is drafted only. No application implementation, workflow publication, migration, test execution, service change or Finance acceptance occurred while preparing it.
