# ACR Finance Review: original EVA Force scope coverage

Date: 16 November 2026  
Prepared for: Tyler Adams and the “Resume Verification Plan” session  
Classification: engineering review and proposed next steps; not Finance policy or acceptance  
Implementation: `/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab`  
Checkout HEAD observed when packaging this document: `43db8248bc7843c021faefdccfd6dac1901f3cfb`

## Finding

**The current workflow is one ACR review slice, not the complete ACR process or the complete EVA Force Finance scope.** It demonstrates implemented SDK capabilities: typed workflow contracts, durable execution, independent review, evidence inspection, repeat-safe local handoffs, and controlled release adoption. Its Finance assessment remains a set of fictional responses.

The implemented business path is:

**Confirm ACR/revision/agreement → retrieve fixture facts → retrieve fixture recommendation → independently approve/reject that assessment → save a local COE disposition.**

Three distinctions matter:

1. “Assess against synthetic guidelines” is not yet an ACR rules engine. The v1 fixture effectively distinguishes a supporting note being present or missing. V2 changes one canned recommendation; it adds no ACR business steps.
2. Approving an assessment is different from deciding the ACR’s business route. A reviewer can endorse the proposed `continue` or `return`, or reject the assessment. Rejecting does not create the original diagram’s return-to-sales-admin outcome.
3. “Saved disposition” is not a Springboard handoff or SAP completion. It is a verified local record explicitly marked `not_connected`.

Against the expressly limited Finance Desk/release-evolution contract, much of the intended local foundation is implemented. Against the original Finance business scope, substantial behavior remains. A polished builder, passing synthetic tests and a published release do not establish business completeness or approved Finance policy.

## Review scope and evidence limits

The review inspected `FINANCE_EVOLUTION_HANDOFF.md`, `FINANCE_DESK_CONTRACT.md`, the Finance catalog and generators, all three Finance JSON bundles, the Desk backend/frontend, relevant tests and original business sources. It also inspected the running builder at `http://127.0.0.1:8843/#/workflows/finance-acr-review` and the existing Desk at `http://127.0.0.1:8844/`.

The builder displayed the five-step v1 graph, four connections and an existing run awaiting independent review. The Desk displayed four fictional ACRs and active release v1. This was an inspection, not a new end-to-end run or proof of exact deployed-source equivalence.

No application code, original documentation, databases, workflow drafts or services were changed during the review. No run was submitted, approved, rejected or consumed; tests were not rerun. Creating this new document is the separately requested documentation action. Historical test results are cited as recorded evidence, not results reproduced by this review.

The original PM diagram and architecture emails were supplied in the originating conversation. Their relevant process and decisions are restated below so this document can stand alone. They are design context, not approval of unspecified rule thresholds, OPA terminology, approver levels or fixture values. Source files, generated designs, implementation evidence and Finance acceptance have different authority.

## Coverage definitions

| Status | Meaning |
| --- | --- |
| Covered | Implemented within the stated synthetic local scope. Does not imply connected proof, Finance approval or production qualification. |
| Partial | Some mechanics exist, but the original business requirement is not fully represented. |
| Missing | Required behavior is absent from this workflow/application. This can be an intentional limitation of the narrow demo while still being a gap against the broader business process. |
| Intentionally outside this phase | Explicitly deferred integration, another application, an external system responsibility or a historical/future use case. It must not be counted as delivered. |

This is a requirement-level comparison, not a percentage-complete calculation. Rows differ in size and business significance.

## Evidence index

Line numbers identify the inspected version and may shift after later edits. All links point to local sources; portable copies of this document retain the source names and descriptions even where the local paths are unavailable.

| Ref | Source and relevant location |
| --- | --- |
| W | [Finance catalog, schemas, fixtures and graph](/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab/examples/finance_review/catalog.py:88): fields 88–112; operations 115–188; graph 195–254; scenarios 257–291. |
| W1 | [v1 workflow bundle](/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab/examples/finance_review/workflow.bundle.json), [v2 bundle](/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab/examples/finance_review/workflow.v2.bundle.json), [breaking candidate](/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab/examples/finance_review/workflow.breaking.bundle.json). All retain the five-step business shape; the breaking candidate removes `guideline_version` from review/publication. |
| D | [Desk service](/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab/apps/finance-review-desk/backend/finance_desk/service.py:113): admission/reassessment 113–143; inspection 165–203; decisions 212–253; handoff 255–305; evidence/events 307–368. |
| A | [Desk API](/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab/apps/finance-review-desk/backend/finance_desk/app.py:118): startup queue 118–144; routes/permissions 211–303. |
| R | [Trusted review transactions](/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab/studio_lab/reviews.py:49): packet binding, freshness and live permissions 49–89; independent decisions 165–206. |
| T | [Finance workflow tests](/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab/tests/test_finance_workflow.py:47), [consumer journey](/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab/tests/test_finance_consumer_journey.py:414), [Desk boundary tests](/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab/apps/finance-review-desk/backend/tests/test_desk_boundaries.py:134). Test source was read, not executed in this review. |
| UI | [Desk details](/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab/apps/finance-review-desk/frontend/src/DeskDetails.tsx:106): findings/status, review 206–458, evidence 469–608, events 611–681, local handoff 684–774. [Queue](/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab/apps/finance-review-desk/frontend/src/Queue.tsx:21), [role/status presentation](/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab/apps/finance-review-desk/frontend/src/presentation.ts:33), [refresh and reassessment](/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab/apps/finance-review-desk/frontend/src/App.tsx:472). |
| E | [Release evolution](/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab/examples/finance_review/evolution.py:10), [delivery handoff](/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab/FINANCE_EVOLUTION_HANDOFF.md:5), [independent technical review](/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab/provenance/finance-evolution/INDEPENDENT_REVIEW.md:1). |
| C | [Finance Desk contract](/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab/FINANCE_DESK_CONTRACT.md:18): workflow meaning, local handoff and explicit exclusions. Its initial version/status header predates the 0.2.0 handoff. |
| G | [Native LangGraph graph compilation](/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab/studio_lab/graph.py:33). |
| B | [Original execution design](</Users/tyler.a.adams/Developer/ecolab/EVA Force – Sprint Team/WS3 Engineering/01-execution-design.md:20>): original contracts, DSR flow and ACR roles. [ACR team questions](</Users/tyler.a.adams/Developer/ecolab/EVA Force – Sprint Team/Finance and Data/ACR_Guardrail_Team_Questions.docx>) and [decision register](</Users/tyler.a.adams/Developer/ecolab/EVA Force – Sprint Team/04-decisions-and-evidence.md:14>) identify unresolved owner decisions. |
| S | [Sales Reporting Solution Architecture Options](</Users/tyler.a.adams/Developer/ecolab/ecolab_context_start_here/Sales Reporting Solution Architecture Options.pdf>), PDF pages 9–11: F1–F5 and 28 proposed steps. The document itself labels proposed classifications and points to validate. |
| K | [FP&A kickoff](</Users/tyler.a.adams/Developer/ecolab/ecolab_context_start_here/Ecolab Fin AI Transformation_FP&A Kick-Off_Live.pdf>), PDF pages 8–9: two pilots and foundation; page 14: broader DSR; page 25: Admin COE and CAF future uses. |
| N | [North Star Finance proposal](</Users/tyler.a.adams/Developer/ecolab/ecolab_context_start_here/Ecolab North Star Finance AI Transformation Proposal_09252026.pdf>), PDF pages 20–26: future reuse, dispute candidates, SG&A, invoice disputes and sales variance. These are historical/proposed scope, not blanket current commitments. |
| P | [Later live-preview smoke verification](/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab/provenance/finance-evolution/live-preview-20261116/VERIFICATION.md:3). |
| L | [Preserved DSR scenario](/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab/qualification/scenarios/dsr.md:1), [preserved ACR scenario](/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab/qualification/scenarios/acr.md:1), [original DSR graph](/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab/src/eva_force/workflows/dsr.py:19), [original ACR graph](/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab/src/eva_force/workflows/acr.py:18). |

## Original ACR process to compare against

The Commercial Finance diagram supplied in the originating conversation describes the following broader process:

1. A sales admin submits an ACR in Springboard.
2. A checker discovers new requests and approval/posting progress through the broker, with five-minute polling proposed and webhooks conditional on Springboard support. `acr.new`, `decision.made` and `acr.status` describe start, resume and visibility events.
3. Review reads notes and attachments, identifies the division and every requested change, and obtains authoritative agreement/pricing/OPA facts.
4. The OPA branch determines whether rules should run or the case should return because an OPA is in flight. The diagram distinguishes no OPA/simple-add cases from other changes. Finance must define these terms and cases precisely.
5. Each change is checked against versioned division guidelines, including pricing/machine rules and PC1/Preferred comparisons. Routing uses the relevant approval matrix/ZCAF levels.
6. Findings, a summary and a note are prepared; the case becomes Awaiting COE.
7. COE records a Yes/No business decision. The positive route prepares action/type/approval routing and a note; the negative route prepares a return reason.
8. The specialist enters the route/return/note in Springboard under the current read-only design. Draft write-back remains an open decision.
9. Springboard manages its approval chain. Rejection returns to the sales admin; correction/resubmission is reviewed again.
10. Springboard’s existing interface posts to SAP Vistex after final approval. EVA does not post. The surrounding experience tracks progress and outcomes.
11. The Command Centre provides role-specific visibility, assignment, SLA ageing, risk, disposition mix and live approval/status information.

Named roles include COE supervisor, COE specialist, sales admin, approvers and Controls. These roles are not equivalent to one generic reviewer permission. The exact business rule set, role eligibility, source-of-truth assignments and exception outcomes still need owner confirmation.

Session architecture direction also establishes Container Apps as the planned compute choice; separate worker identity and broker control; APIM as a complementary gateway; approved, versioned, parameterized Snowflake reads; and no initial Cortex Agent/free-form SQL path. These are design boundaries, not proof that Azure or source integrations are provisioned. Live authentication, source grants, regions, network controls, operating limits and cost measurements require separate qualification. Springboard draft write-back is unresolved; final SAP posting remains Springboard-owned.

## ACR business coverage matrix

| ID | Requirement | Coverage | Evidence and gap |
| --- | --- | --- | --- |
| ACR-01 | Confirm the exact ACR, revision and agreement before assessment | Covered | W 88–97, 140–170; T. Exact fixture matching; unknown or mismatched combinations block. |
| ACR-02 | Discover new Springboard submissions and changes through polling/events | Partial | A 118–144, 227–231. Static queue loaded at application startup. No modeled Springboard intake, polling checkpoint, webhook ingestion or duplicate-source-event lifecycle. |
| ACR-03 | Capture division, requested changes, affected lines, effective period and supporting context | Missing | W accepts only three identifiers. No structured change set, division, period or line-level request content. |
| ACR-04 | Read notes and attachments; identify every requested change | Missing | W agreement facts contain identifiers, a timestamp and `supporting_note: present/missing`. No document-content retrieval or interpretation. |
| ACR-05 | Obtain agreement terms, OPA in flight, current prices and PC1/Preferred | Missing | Those business facts are absent from W schemas/fixtures. This is more than a disconnected SAP adapter. |
| ACR-06 | Apply the OPA decision branch | Missing | W 248–252 is linear with no OPA condition. The diagram’s no-OPA/simple-add → rules versus other in-flight OPA → return behavior is absent; exact definitions remain to be confirmed. |
| ACR-07 | Evaluate every change against division-specific pricing/machine guidelines | Missing | W 173–185 provides exact-match fixture responses, not per-change evaluation. No rule applicability, thresholds or individual rule outcomes. |
| ACR-08 | Calculate/compare financial values, including machine price versus PC1/Preferred | Missing | W has no amount, currency, units, precision, comparison or financial-calculation fields. |
| ACR-09 | Identify the governing guideline version | Partial | W/E retain a version label and support release evolution. No Finance-owned rule set, effective-date policy or approved interpretation behind it. |
| ACR-10 | Produce findings, a summary and a usable specialist note | Partial | W/UI display canned findings. No comprehensive change summary, structured specialist note or source-linked explanation of each rule finding. |
| ACR-11 | Pause for independent COE review with a reason | Covered | R/T implement exact packet matching, separate reviewer, required reason, expiry, receipt integrity and current permissions. |
| ACR-12 | Support the COE’s business Yes/No disposition | Partial | UI 260–263, 434–452. Reviewer approves the fixed recommendation or rejects the assessment. Rejection ends without a disposition; no alternative route/return draft is created. |
| ACR-13 | Produce route pre-fill: action/change type, ZCAF levels, approvers and note | Missing | W/D contain none of these fields in the eight-field result or local handoff. |
| ACR-14 | Produce a return draft and support correction/resubmission | Partial | C/D support an approved `return` and linked reassessment. No revised-document intake, requested-correction tracking or Springboard resubmission cycle. |
| ACR-15 | Retire obsolete pending assessments when material facts/revision change | Partial | D 113–143 records `supersedes` lineage without invalidating the predecessor’s pending review. Historical preservation is not authoritative business supersession. |
| ACR-16 | Give the specialist an actionable Springboard handoff | Partial | D 255–303 preserves recommendation, review and receipt evidence locally. Routing fields and downstream acknowledgement/status are absent. |
| ACR-17 | Execute Springboard’s final approvals and SAP posting | Intentionally outside this phase | C 30. These remain external business responsibilities. The current application correctly performs neither; they should not become implicit agent capabilities. |
| ACR-18 | Track external approval, rejection, resubmission and SAP posting progress | Missing | D/UI always report Springboard as disconnected. No external status sequence, failed/unknown outcome handling or completion reconciliation. |
| ACR-19 | Command Centre: SLA ageing, risk, disposition mix, ownership and approval-flow views | Partial | UI provides queue, review inbox, saved dispositions and run status. No team KPIs, business SLA clocks, assignees, escalation or external approval progress. |
| ACR-20 | Represent COE supervisor/specialist, sales admin, approvers and Controls | Partial | UI roles reduce to Analyst, COE reviewer and Observer based on permissions. No business role/assignment matrix or division/approval-level eligibility. |

## Evidence, controls, SDK and operations coverage matrix

| ID | Requirement | Coverage | Evidence and gap |
| --- | --- | --- | --- |
| CTRL-01 | Trace a saved result to its reviewed packet and receipts | Covered | D 255–323 verifies result fields, origins, packet digest and publication receipt before saving. Evidence is accessible through the public SDK. |
| CTRL-02 | Retain enough business evidence to justify an ACR decision | Partial | W/D implement receipt integrity but retain minimal fictional facts. Missing requested/current values, document evidence, per-line rule results and authoritative pricing/OPA facts. |
| CTRL-03 | Enforce source-data freshness and completeness | Partial | W has one explicit `stale_source` fixture. R 78–85 measures receipt `captured_at`, not validated source watermark age. `source_as_of` is fictional business data. |
| CTRL-04 | Distinguish stale, missing, denied and uncertain technical outcomes | Covered | D/R/T have explicit local failure/recovery paths. Blocked runs cannot produce approved handoffs. This covers the modeled technical cases, not all business exceptions. |
| CTRL-05 | Handle business exceptions comprehensively | Missing | W does not model partial ACRs, mixed valid/invalid changes, conflicting source facts, unsupported change types, missing approval routing or unavailable current prices. Owners must define the outcomes. |
| CTRL-06 | Enforce independent review and current permissions | Covered | R 165–206, D/A/T. Implemented for synthetic identities and team scope; not proof of enterprise role mapping or source-level entitlements. |
| CTRL-07 | Durable pause/resume and safe replay after uncertain acknowledgement | Covered | D/E implement stored intent, original keys, exact decision replay, retained release binding and explicit recovery. |
| CTRL-08 | Preserve history across release changes | Covered | E separates publication/adoption and pins existing assessments. V2 does not silently rebind old work. |
| CTRL-09 | Refresh saved status without re-executing business operations | Covered | D/UI separate saved-run reads from explicit reassessment. Active execution is polled; event retrieval is explicit. |
| CTRL-10 | Reusable visual definition and generated consumer SDK contract | Covered | C/E/W1 use public SDK models and independently packaged consumers bound to immutable releases. |
| CTRL-11 | Native LangGraph execution and human interruption | Covered | G uses `StateGraph`, conditional edges and `interrupt`. These are real orchestration mechanics around synthetic operations. |
| CTRL-12 | Original Analysis, approved-query selection, Conversational and Evaluator responsibilities | Partial | B/W: orchestration and deterministic tests exist, but this Finance graph has no source-query selection, document extraction or substantive business-analysis implementation. Four separate agents or model calls are not required. |
| CTRL-13 | Connect Springboard, SAP, Snowflake, Azure OpenAI and the governed rule store | Intentionally outside this phase | E 17 explicitly excludes connected systems. Connector labels or catalog availability are not integration evidence. |
| CTRL-14 | Qualify Container Apps, enterprise identity, private networking, worker isolation and Azure audit destinations | Intentionally outside this phase | B/E. Local controls do not prove deployed worker isolation or real source entitlements. |
| CTRL-15 | Finance acceptance and complete live end-to-end qualification | Partial | E/P record local tests and a browser smoke check. Full live approval/recovery, accessibility, usability and Finance acceptance remain open. |

### Freshness is not yet a Finance data-quality policy

The 30-minute evidence-age limit and 60-minute review window are demonstration configuration. Review age is calculated from receipt capture time. A recently captured receipt containing old business data can satisfy that check. The separate hard-coded stale-source fixture does not implement a general source-time validation policy.

The eventual workflow needs approved source cutoffs, expected coverage, missing-versus-zero treatment and cross-source consistency/skew checks. It must distinguish source business time from collection, packet creation and result publication times. Do not silently adopt fixture thresholds as Finance requirements.

### Reassessment lineage is not business invalidation

The Desk validates that a predecessor belongs to the same ACR and records a new assessment with its `supersedes` link. That link alone does not make a pending predecessor ineligible for approval. The original run and its release remain independently usable subject to their existing review checks.

Preserving pending v1 work during a software release change is deliberate. Invalidating a recommendation because its underlying ACR facts changed is a different policy. Finance must decide when old work remains usable, when new evidence requires re-review, and which disposition is authoritative. The implementation must then enforce that decision without destroying historical records.

## DSR and broader original use cases

**DSR is intentionally outside the Finance Desk phase, but remains part of the original two-pilot Finance scope.** The wider SG&A, OTC-R, CAF and P&L opportunities are historical/future candidates, not an automatic commitment to implement all of them now.

| ID | Use case / requirement | Coverage in this workflow | Evidence and remaining scope |
| --- | --- | --- | --- |
| DSR-01 | Governed base data + versioned adjustment → validated, traceable report result | Intentionally outside this phase | C explicitly defers DSR. L preserves a separate synthetic DSR graph and USD 97.50 scenario. Neither is part of `finance-acr-review`. |
| DSR-02 | F1: monthly targets, distributor splits, comparables, calendar parameters and carry-over | Intentionally outside this phase | S pp. 9–11. No corresponding inputs, calculations or Finance review points in this workflow. |
| DSR-03 | F2: open orders/SNI, distributor/product mapping and SAP-versus-GOO reconciliation | Intentionally outside this phase | S pp. 9–11. No mapping, due-date grouping, reconciliation or new-item exception workflow. |
| DSR-04 | F3: daily actuals/tonnage refresh, tie-outs, commitments and prior-day snapshots | Intentionally outside this phase | S pp. 9–11. These are business reporting behaviors, not provided by generic execution history. |
| DSR-05 | F4: orders-based and shipment-based projections, MTD trends and outliers | Intentionally outside this phase | S pp. 9–11. No projection formulas, business calendar, approved manual inputs or outlier review. |
| DSR-06 | F5: pre-send review, commentary, four-view report package and distribution | Intentionally outside this phase | S pp. 9–11. No report generation or approved-audience delivery. Canada’s separate workbook/audience and the source-arrival-versus-send-time dependency remain unmodeled. |
| DSR-07 | Broader daily sales: chemical/equipment/service/rental/rebate projections, anomalies, GM review and CP&A output | Intentionally outside this phase | K p. 14. No category forecasts, variance investigation or projection approval. Manual journal corrections in the original process do not authorize platform posting. |
| NEXT-01 | SG&A variance analysis | Intentionally outside this phase | N p. 23. Forecast/plan/actuals/prior-year comparisons, invoice/JE evidence, Finance escalation, commentary, close pack and EPM outputs are absent. |
| NEXT-02 | Sales/revenue variance analysis | Intentionally outside this phase | N p. 26. Price/volume/channel analysis, comparisons, root causes, commentary and reporting outputs need their own workflow. |
| NEXT-03 | Invoice disputes: incorrectly sent invoice | Intentionally outside this phase | N p. 24. No ServiceNow research, account-alignment/address/output checks, EDI/portal decisions, Tier 2 escalation or customer-confirmed closure. |
| NEXT-04 | Invoice disputes: billing errors | Intentionally outside this phase | N p. 25. No error classification, approval evidence, credit/debit request handoff or closure. ERP adjustment execution remains a separate controlled process. |
| NEXT-05 | Credit holds and order blocks | Intentionally outside this phase | N p. 21. Historical candidates with near-real-time data dependencies; not committed Desk functionality. |
| NEXT-06 | CAF intake | Intentionally outside this phase | K p. 25. Subsequent use case; no intake, qualification or routing contract here. |
| NEXT-07 | P&L modeling / broader P&L analysis | Intentionally outside this phase | K p. 25; N p. 20. Future opportunity, not implemented or sufficiently specified by the ACR workflow. |
| NEXT-08 | Sales support and other high-volume Admin COE requests | Intentionally outside this phase | K p. 25. Reuse opportunity rather than delivered functionality. |

The DSR source documents identify human judgments and review points around targets/comparables, new-item mapping, outliers and pre-send review. They also warn that removing the live SAP route depends on the curated order dataset arriving before the report deadline. These cannot be replaced with invented thresholds or an assumed source substitution.

## Synthetic placeholders versus missing behavior

| Kind | Examples | Consequence |
| --- | --- | --- |
| Implemented local mechanism | SDK contract validation, graph execution, exact-packet review, evidence receipts, durable replay, release adoption and local handoff deduplication | Reusable foundation that can be retained while expanding business coverage. |
| Intentionally synthetic integration | Fictional queue, synthetic agreement source, fixture identities, disconnected Springboard/SAP/Snowflake/cloud services | Real adapters and target-environment proof remain separate work. |
| Missing business behavior | Change-line interpretation, OPA branch, pricing/rule evaluation, ZCAF routing, business return/correction lifecycle, external status reconciliation | Replacing fixture responses with real API calls will not create these behaviors automatically. |
| Unconfirmed policy | OPA/simple-add definitions, thresholds, role eligibility, source freshness, authoritative disposition, write-back and acceptance results | Requires an accountable owner’s decision. A fixture is not the answer. |

The preserved `src/eva_force/` backend contains earlier DSR/ACR examples, while the visual Finance workflow executes through `studio_lab`. Existing financial validation, scope checks or supersession behavior in the older backend is not automatically inherited by the Studio workflow. Preserve and compare the implementations explicitly; do not combine their coverage claims.

The older USD 97.50 DSR and USD 12.00 ACR examples are contract tests, not approved Finance formulas. The Finance Desk’s generic `continue`/`return` recommendations are also fictional.

## Verification and document reconciliation

`FINANCE_EVOLUTION_HANDOFF.md` describes completion of release evolution and an installed external consumer rehearsal, not completion of the original Finance process. Its statement that only qualification gaps remain must be read within that limited delivery scope.

The handoff records 532 passing Python tests, 12 original installed-consumer scenario groups, 12 evolution scenario groups and other build/contract checks. The independent technical review supports its scoped release-evolution claims. These were not rerun for this coverage review, and they do not independently validate Finance rules.

The handoff’s earlier live-browser deferral is partly superseded by P, a later preview smoke report: actual startup, loopback readiness, synthetic sign-in and queue/workflow rendering were observed. That report explicitly leaves full automated Chrome acceptance, live approval/recovery, keyboard/focus/overflow, accessibility, viewport coverage and human usability open. This review likewise inspected rendering and an existing pending run, not a completed live journey.

The stakeholder rehearsal packet exists under `docs/finance-rehearsal/`; blank participant feedback and timing fields must remain unmeasured until a rehearsal occurs. A successful technical review is not Finance acceptance.

The shared C01–C12 decision register says decisions were open as of 6 November. This is dated documentary evidence, not a claim that no team decisions occurred afterward. Reconcile later directions, including planned Container Apps hosting, without treating design choices as deployed proof.

## Recommended priorities

| Priority | Proposed work | Concrete acceptance evidence / dependency |
| --- | --- | --- |
| P0 | Agree the ACR business acceptance contract | Representative cases; required facts and documents; per-change outcomes; OPA meanings; pricing comparisons; role eligibility; route fields; independent expected results. Resolve through existing C03–C05, C08 and C10 rather than inventing a parallel policy register. |
| P1 | Build a complete offline ACR business rehearsal | Structured changes/evidence; OPA branch; rule applicability/results; pricing comparisons; route pre-fill and return drafts. Cover every agreed branch using clearly fictional policy values until Finance supplies approved examples. No live connector is required to model this behavior. |
| P1 | Complete revision and decision lifecycle controls | Separate assessment endorsement from business disposition. Define disagreement/return handling, source freshness, material-change supersession and authoritative current disposition. Retain history and deny obsolete decisions according to the agreed policy. |
| P2 | Model downstream coordination offline | Synthetic Springboard submitted/rejected/corrected/approved states and SAP posting success/failure/unknown outcomes, with explicit correlation and reconciliation. Keep posting external. Springboard draft write-back remains an open decision. |
| P2 | Deliver DSR as a separate consumer/workflow | Begin with governed report/adjustment contracts and an independently specified result; add selected F1–F5 behaviors after scope agreement. Reuse SDK execution/evidence/recovery without imposing ACR’s approval model on every DSR report. |
| P3 | Qualify business journeys before connecting systems | Tests for full branches, stale/missing/conflicting evidence, revisions, permissions and downstream uncertainty; then live browser and stakeholder rehearsal. Qualify actual brokered integrations, identity/isolation, Azure hosting and operating/cost behavior separately. |

The most valuable next increment is **business completeness for one agreed ACR scenario**, supported by the SDK foundation already built. Connecting the current five-step fixture to real systems would still leave substantial ACR behavior unimplemented.

## Receiving-session brief

The requested receiving session is “Resume Verification Plan.” It requested this cross-session coverage review and was waiting for the findings. This document packages that review; it does not authorize implementation, a workflow publication, server changes or a new production integration.

Recommended next response from the receiving session:

1. Reconcile these findings against its own current implementation and verification context. Identify agreement, disagreement and new evidence with exact source references; do not merely repeat an earlier completion claim.
2. Preserve the separate distinctions between local mechanics, business behavior, live integrations and Finance acceptance.
3. Produce a prioritized next-milestone plan with requirement IDs from these matrices, dependencies, owner decisions, synthetic acceptance cases and explicit exclusions.
4. Focus first on ACR business completeness, source freshness and supersession; retain DSR as a separate application and wider use cases as explicitly prioritized expansion candidates.
5. Remain read-only/planning-only until the user authorizes implementation. If this file or its source paths are unavailable, say which evidence is inaccessible and work from the document content rather than claiming to have inspected local code.

Preserve the original backend, current application files, databases, running previews, retained evidence and open draft. Do not reload a draft to discover its state. Do not restart or stop user-owned services. Follow workstation boundaries: no launchd/login-item/cron persistence or detached-service workaround; any later authorized server must be foreground/session-owned and bound to loopback. Do not treat historical process IDs or session handles in the preview report as current ownership evidence.

No message was sent to the receiving session as part of preparing this document. The accompanying prompt is for the user to paste there.
