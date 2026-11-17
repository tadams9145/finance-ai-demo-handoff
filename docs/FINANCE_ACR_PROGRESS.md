# ACR implementation progress

## Remaining-scope dependency checkpoint — 17 November 2026

The user requested completion of the remaining broader business/production work.
Read-only inspection found no completed answers in the shared C01–C12 register;
the ACR guardrail worksheet is unanswered, the DSR decision sheet is blank, and
the DSR happy-path contract is explicitly proposed. The user confirmed that
updated approved Finance rules and platform bindings are **not available yet**.

Retain the completed synthetic offline application at implementation commit
`c6e1de0`. Broader Finance rules/change families, SLA/risk/escalation, real-document
and model requirements, connected data/status services, enterprise identity and
production runtime bindings remain dependent on their applicable owner decisions.
DSR remains a separately scoped workflow. No rule, approver, model deployment,
source query, hosting target, retention period or Springboard write-back behavior
was invented. Final SAP posting remains Springboard-owned.

This checkpoint made no application changes, installed no dependencies, started
no services and accessed no live data. Original backend, databases, drafts and
accepted artifacts remain unchanged. Resume implementation when the completed
owner documents and relevant service contracts are supplied; keep C01–C12 as the
decision authority rather than creating a competing policy register.

## Current post-demo handoff

Desk 0.3.1 is built in `build/finance-acr-business-20261116-r4/project` using the
unchanged SDK/runtime 0.9.0. Read `FINANCE_ACR_QUALIFICATION.md` for current source,
package, verification and preview details. This follow-up fixes the JSX audit
stall and seven Desk interaction/control issues. Final checks: 992 Python tests,
25 Desk tests, Studio four authoring/eight Inspector checks, strict typing and
formatting, installed consumers and loopback HTTP recovery passed. All 67 project
files and 86 package source fingerprints match. SDK reuse has one documented
non-executable UX contract delta. Raw strict-audit findings are retained and
adjudicated; no browser/axe pass is claimed.

The user explicitly retained synthetic policy. No Finance rules, live integrations
or model calls were added. Browser, human usability and Finance-owner acceptance
remain open. Existing demo/user databases, drafts, original backend and unrelated
services remain preserved. Test ports 8853/8854 closed after normal shutdown.
Astra high review found no confirmed product regression and requested the corrected
SDK reuse evidence; focused final consistency review is recorded in the new report.

## Prior accepted handoff (preserved)

Implementation complete for the bounded synthetic A0–A4 scope; A5 remains partially
qualified. Final source integration commit 298b8cf follows adecb73 (contract),
2e70e5e (domain/visual graph), and dcad323 (authoritative A1/runtime/SDK controls).
Read FINANCE_ACR_HANDOFF.md and FINANCE_ACR_REVIEW.md for qualification and startup.
Accepted project: build/finance-acr-business-20261116-r2/project, SDK build r2,
Desk UI r3 and Studio UI r1. Release rel_c496bde01d3b4c939a69c5f9.
Final 987 Python tests passed, 18 Desk component tests passed, installed consumer and
real HTTP rehearsals passed. Astra resolved one P1, five P2 and one P3 with focused
re-review; no unresolved confirmed code/artifact finding remains. Final reports and
hashes are retained under provenance/finance-acr-business/.

No task-owned host remains; 8853/8854 closed. No user DB/draft/service was modified.
Browser/viewport/keyboard/accessibility checks remain blocked by unavailable browser
tools; JSX audit parser gap retained. Human usability and Finance-owner acceptance
remain unmeasured; additional Finance policy/change families, SLA/risk and all live
integrations remain outside the qualified demonstration. DSR stays separate.
The only post-build source fingerprint difference is formatting of the builder;
its exact executed bytes, manifest hash and identical AST are preserved and
independently accepted. No product artifact changed.

Next work requires the remaining Finance-owner decisions and browser/human
qualification. Do not repeat engineering or mutate a user workspace merely to
resume this record. The chronology below preserves earlier incomplete checkpoints.

## Chronology

2026-11-16: Implementation authorized. Baseline 43db824; two untracked planning/review documents preserved. No nested AGENTS.md. Read workstation rules and current contracts/design/evidence. Only listeners were Codex 49609/49610 and OneDrive 42050; no EVA listener. No service started. A0 shared engineering contract: FINANCE_ACR_CONTRACT.md. Synthetic demo configuration is not Finance approval; C03–C06/C08/C10–C12 remain explicit owner gates.

Initial checkpoint: A0 contract established; A1–A4 implementation and A5 checks pending
at that checkpoint. Subsequent entries below supersede these initial statuses.

Next: assign five Sol agents with non-overlapping ownership; settle exact runtime/Desk interfaces; integrate A1/A2 before A3/A4. Preserve all existing data, builds, evidence, legacy backend and open draft. No publication or migration into user workspace.

A0 committed adecb73 with plan/review/shared contract. Five GPT-6.1 Sol implementation agents active with exclusive ownership. Domain schemas and runtime case API agreed; lead added Python/TS FinanceClient, 0.9.0 package metadata and explicit 0.3.0 Desk business workspace flag. SDK TypeScript compile and focused Python typing passed. No new runtime milestone qualification yet. Browser connector discovery found no callable browser extension tool; no live UI claim made.

A1 checkpoint: domain/evaluator committed 2e70e5e (40 new domain tests; independent constants and source-mutation cases). Runtime + SDK committed dcad323: authoritative case generation, source-time freshness, pin verification, direct review/publication/claim control. Focused runtime/legacy/API audit36 passed, strict mypy22 modules and Ruff passed (runtime-a1-a2.txt). SDK4 focused tests and host/SDK19 passed. Full interim suite958 passed/8failed caught six invalid test method calls, offline business test setup and missing API examples; runtime corrected these without weakening core assertions. Failed output retained python-integration-r1.txt. Desk15 tests passed with real in-process source→review→claim→supersession→historical replay; assignment/events currently mocked, explicitly labeled. A3/A4 runtime implementation now proceeding. No services started.

Integration checkpoint: A1/A2 integrated71 tests passed. Desk/Studio UI implemented and
typechecked; Desk15, Studio authoring4 and offline Inspector8 passed. A3/A4 runtime
focused23 passed with strict typing. Astra independent review62 tests passed and
confirmed two P2 issues: SDK accepted malformed successful acknowledgements; replayed
case snapshots could label historical dispositions current. Fixes underway with strict
shared response models and replay eligibility recomputation. Additional downstream
generation/current visibility is being added for same-revision material changes.
Domain owner temporarily owns new SDK Finance response models/wrappers/tests for this
fix; runtime will import the shared model. UI/Desk owners coordinate those wire changes.
Installed-package/live HTTP rehearsals wait on final package freeze. No task-owned
services started yet. Browser tool unavailable under current permitted browser surface;
no standalone browser substitute used. Targeted static frontend audit hit the retained
JSX parser stall; it is not a frontend audit pass. Human and Finance acceptance unmeasured.

Integrated runtime/shared-model regression: `pytest tests studio_tests
apps/finance-review-desk/backend/tests -q` passed972 with22 existing dependency
deprecation warnings in51.96s (python-integration-r2.txt). This ran before final
SDK wrapper/last UI freshness corrections; those require focused follow-up and exact
installed artifacts. Astra runtime re-review58 passed and confirmed original replay
and downstream generation findings fixed. Host regression24 passed. Desk UI r1
built successfully but is superseded by the pending time-based freshness UI fix;
retain r1 and build r2. No services started.

Final review checkpoint: strict SDK fix passed36 focused Python tests plus an
offline Node fake-transport proof-read probe; both SDK implementations frozen.
Studio UI/API docs built at studio-ui-r1; Desk final candidate is desk-ui-r3 after
source expiry and event-cursor reconciliation UI repairs (18 component tests).
SDK build r2 captures updated UX contract; r1 retained. Astra found a P1 Desk cached
evidence read after Finance division revocation (Studio correctly denied the direct
read). Desk owner is adding a trusted common business read gate and direct original
decision replay authorization. Packaging held until that fix and focused re-review.
Earlier review findings are corrected at source; final exact-package verification
remains pending. No task-owned listener started yet.
