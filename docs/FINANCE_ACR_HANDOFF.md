# Offline ACR business workflow handoff

**Post-demo update:** Desk 0.3.1 and its current isolated preview, regression results
and qualification limits are documented in [FINANCE_ACR_QUALIFICATION.md](FINANCE_ACR_QUALIFICATION.md).
The JSX audit stall and confirmed Desk follow-up defects are resolved. A5 browser,
human usability and Finance-owner acceptance remain open. The original 0.3.0
delivery and evidence below are preserved as history.

16 November 2026. The bounded synthetic A0–A4 implementation is delivered with
passing automated/package/HTTP checks. A5 is only partially qualified: browser,
accessibility, human usability and Finance-owner acceptance remain open.

## Delivered scope and limits

The new `finance-acr-business-v1` workflow and explicit Desk business workspace
implement a bounded synthetic ACR assessment, independent decision and local
handoff. They coexist with the retained `finance-acr-review` workflow. SDK/runtime
0.9.0 and Desk 0.3.0 are local artifacts, not externally published packages.

| Increment | Review requirements addressed | Implementation | Remaining boundary |
| --- | --- | --- | --- |
| A0 contract | ACR-01,03–10,12–16,20; CTRL-02,03,05,10 | Structured dossier, independent expected values, immutable evaluator/policy identity, explicit demonstration policy | G1–G4 Finance decisions are not approved by this work |
| A1 controls | ACR-01,09,14,15; CTRL-01–09 | Source watermark and coverage checks, transactional generations, pending-review supersession, exact historical replay and trusted claims | One synthetic source snapshot; no live multi-source reconciliation |
| A2 business journey | ACR-03–14,16,20; CTRL-02,05,06,10–12 | Bounded document interpretation/citations, native OPA branch, decimal PC1/Preferred comparisons, per-line findings, proposed route or return, independent approval/rejection, local handoff, Desk/Studio views | Machine-price and simple-add demonstration cases only; no arbitrary document extraction or Finance-approved routing |
| A3 downstream simulation | ACR-02,14,16,18; CTRL-04,07,09 | Local ordered status reports, correction/reassessment, explicit reconciliation, retained events, posting success/failure/unknown reports | Manual simulator input; no automatic Springboard discovery, polling, webhook or write-back |
| A4 work management | ACR-19,20; CTRL-05,06 | Fixture supervisor assignment/history, current role/division/level authorization, age, disposition counts and approval progress | SLA/risk/escalation not configured; further change families require independently specified policy/corpus |
| A5 verification | CTRL-15 and relevant regression controls | Unit, contract, typing, generated-consumer, package and local HTTP checks; independent Astra review | Browser/accessibility, human usability and Finance acceptance remain separate gates |

These are scoped contributions to the review IDs, not blanket claims that the
original ACR process or every requirement is covered. DSR remains a separate future
workflow. Historical SG&A, OTC-R, CAF and P&L opportunities are not commitments.
Springboard draft write-back remains unresolved and disabled. Final SAP posting
remains Springboard-owned. A simulated posting report never performs posting.

## Authority and recovery

Studio owns case generation and disposition claims in its trusted database. A
material source update invalidates old eligibility when that update is committed,
even if replacement assessment submission later fails. Reads never resubmit.
Publication/adoption alone does not change source generation. The older workflow
keeps its original semantics; new controls are not retroactive guarantees for it.

Desk persists mutation intent and original request keys before dispatch. A lost or
malformed acknowledgement stays unknown until explicit original-key recovery.
Replayed historical outcomes remain historical. Observation timeout, screen closure
and supersession do not mean execution cancellation. Submission idempotency does
not promise exactly-once external application effects.

Downstream events are scoped to team/case with strictly consecutive sequence,
stable event IDs, revision and generation. Exact duplicates acknowledge their
original event; conflicting duplicates, gaps, backward source time and invalid
transitions are rejected. Receipt and source time remain separate. The last 100
events are retained; scoped authenticated cursors survive restart. An expired
cursor requires deliberate snapshot reconciliation before restarting from retained
events. Deduplication identities remain stored beyond page retention; no production
deletion or retention policy is implied. Earlier events cannot silently regress the current snapshot. A material
source change makes prior-generation reports explicitly historical even if the
source revision number does not change.

## Finance-owner gates

The existing C01–C12 register remains the decision authority. Required decisions
include scenario scope and independent expected answers (C03/C06), pricing/OPA and
ZCAF policy (C03/C05), evidence/freshness (C03/C08), decision authority and eligibility
(C04/C05/C10), downstream states/write-back (C04/C08/C11), and work management,
acceptance and retention (C05/C06/C10–C12). No stakeholder outreach or approval was
performed. Synthetic policy constants are clearly marked fictional; absent policy
must remain unsupported or unconfigured.

## Actual verification

| Check | Result | Evidence under provenance/finance-acr-business/ |
| --- | --- | --- |
| Full Python regression | 987 passed; 22 dependency deprecation warnings | python-integration-final.txt |
| SDK response/recovery corrections | 36 focused Python tests plus standalone offline Node transport probe passed; strict typing/formatting passed | sdk-review-fixes.txt |
| Desk backend | 15 tests, strict mypy and Ruff passed, including real scope-revocation denial and original-key recovery | desk-backend-final.txt |
| Frontend | Desk 18 component tests, Studio 4 authoring tests and 8 offline Inspector checks passed; typechecks and isolated production builds passed | ui-checks.txt, desk-build-r3.txt, studio-build-r1.txt |
| Installed external consumers | F01–F11 passed using exact wheels/generated clients; 24 input cases, 21 server invalid-input cases, 6 output cases plus accepted nullable OPA output; original SDK 0.8.1/Desk 0.2.0 coexistence verified | consumer-installed.json |
| Event retention | Real 103-event simulated stream; 100 retained, cursor 410 expiry, restart/reconciliation, duplicate/conflict/authorization checks passed | consumer-installed.json |
| Actual loopback HTTP | Independent approve/return/reject, obsolete decision denial, assignment, status cursor, lost acknowledgement and restart/original-key recovery passed; served compiled assets byte-for-byte | consumer-live.json |
| Independent Astra review | One P1, five P2 and one P3 corrected and re-reviewed; no unresolved confirmed source/artifact findings | ../../docs/FINANCE_ACR_REVIEW.md |
| Artifact integrity | 65 project files verified, exact generated clients, clean closed seed, source/build/package hashes recorded | project-manifest.json, project-build-manifest.json, sdk-build-manifest.json, artifact-verification.json |

The frontend JSX audit parser still stalls; a root-only audit is not a frontend
pass. No callable permitted browser-control tool was available. Component renders
and served assets do not establish keyboard/focus, viewport, loading/error
interaction or axe/browser accessibility qualification. No screenshots or human
measurements were produced. Finance-owner rules and acceptance remain unapproved.

Initial broad-suite and harness failures are retained. The final harness repaired
two test assumptions (durable Finance grants and the loopback response interface),
without weakening the expected 403 denial or lost-acknowledgement assertion. Earlier
builds remain preserved. One formatting-only builder delta after the accepted
build is documented with its original bytes/hash and identical AST in
builder-format-equivalence.json and accepted by focused independent review.

## Accepted artifact and preview

Project: `build/finance-acr-business-20261116-r2/project`.
Archive: `build/finance-acr-business-20261116-r2/eva-finance-desk-0.3.0-project.tar.gz`.
SDK: `build/finance-acr-sdk-20261116-r2`.
Release: `rel_c496bde01d3b4c939a69c5f9`.
Project manifest SHA-256:
`40dc163dd3b6769c76ce38c7a0d32b33495ab2ce2e19289eda9a73a2f7c8e406`.

From the project directory, after verifying the ports are unused:

```sh
python3.12 bootstrap.py --environment .venv --workspace workspace
.venv/bin/python launch.py --workspace workspace --workspace-mode business --studio-port 8853 --desk-port 8854
```

Bootstrap once into a fresh environment/workspace; reuse the workspace thereafter.
Studio opens at http://127.0.0.1:8853/ and Desk at http://127.0.0.1:8854/. Use the
foreground console's process-local fixture codes. Ctrl-C stops both children.
The package's README.md contains the complete lifecycle and recovery walkthrough.

No owned preview remains running. Both test listeners closed normally and a
separate lsof check found no 8853/8854 listeners. Original backend source has no diff
from baseline 43db824. Existing databases, draft, fixture and services were preserved;
all host/recovery/migration rehearsals used disposable workspaces.

## Local milestone commits

- adecb73 — A0 contract and preserved review/plan.
- 2e70e5e — Deterministic domain evaluation and visual business graph.
- dcad323 — A1 authoritative freshness, supersession and claim controls; SDK 0.9.
- 298b8cf — Integrated A2–A4 Desk/UI, event simulation, scope controls, SDK review
  corrections, packaging and consumer harnesses.

The following documentation/evidence commit records the final qualification without
claiming that the remaining browser and Finance gates are complete.
