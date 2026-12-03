# EVA developer experience progress

## Baseline / M0

- User authorized M0–M3 implementation, subagents, local commits; no push/deploy.
- HEAD 5a37ea0; only preexisting untracked file SDK_DEVELOPER_EXPERIENCE_PLAN.md.
- Read workstation ~/.codex/AGENTS.md; no ancestor/repository AGENTS.md found.
- Read plan, SDK05/SDK handoffs and verification, pilot handoffs/verification,
  DESIGN.md, UX-CONTRACT.md, all three package READMEs and manifests.
- Existing services: 8818 PID12858, 8820 PID19949, 8808 PID29626, 8812 PID46481,
  8816 PID61389, 8814 PID95099; 8822 free. 8820 cwd is this experiment.
  ps is denied by workstation; lsof identifies listeners/open files. Preserve all.
- SDK 0.5 reusable managed transports, type generation, durable/review semantics,
  testkit, exact snippets, offline package installer and build pipeline inspected.
- Shared implementation contract: SDK_DX_CONTRACT.md. Owners assigned before edits.
- Current historical Chrome gate: spawned Chrome aborts in macOS registration.
  Targeted native Chrome checks are separate; no current full automated/axe pass.
- No unfamiliar human available: 15-minute / five-minute usability gates unmeasured.

## Milestone state

- M0 committed as 506b92b. Baseline: 304 Python and 31 TypeScript tests passed.
  Shared release envelopes use a 5 MiB bound; ordinary request limits are unchanged.
- M1 committed as 34820b5 and 376b1a6 (SDK 0.6.0). Release-bound clients,
  complete durable projects, inspector, routing and workbench implemented.
  328 Python / 39 TypeScript tests and installed ASGI projects passed.
  Native mocked workbench checks reported zero overflow and targeted axe violations
  at 1440/1024/390 pixels, with one manual-review rule. Full browser qualification
  remains incomplete. Artifacts: m1/packages-final.
- M2 committed as 94955d7 (SDK 0.7.0). Compatibility, locks, simulation, doctor
  and offline reference implemented. 342 Python / 43 TypeScript tests passed;
  parity covers 17 release pairs and nine locks. Installed CLI failure scenarios,
  branches and CI checks passed after correcting candidate-fixture normalization.
  Artifacts: m2/packages-final.
- M3 implemented (SDK 0.8.0). Final source: 373 Python / 52 TypeScript tests,
  strict typing for 46 source files, lint/format/build and docs drift pass.
  Event parity: 58 cases, zero disagreement. Both final installed projects passed
  14 worker scenarios and eight event/privacy scenarios, two branches and CI.
  Core isolation and all five original review scenarios pass offline. Guarded
  real process-crash recovery and approval demos also pass. Final artifacts:
  m3/packages-final and m3/ui-final. All recorded package source hashes match.

GPT-6 Astra high independent review found no additional must-fix source defects.
The lead-owned P2 doctor capability gap was independently reproduced and fixed;
focused final artifact re-review passed and closed the finding. No confirmed engineering finding remains open. M3 was committed locally as `bceb70a`. All authorized milestones are implemented; the documented environment and human-verification gaps remain unqualified.

Live HTTP/new-listener checks remain blocked by EPERM. Full automated browser,
current visual pixels and new focus-regression browser paths remain incomplete.
Human first-time-developer usability/timing is unmeasured. These are qualification
limits, not claims of completed acceptance. No existing service was changed.

## Post-interruption verification

On 12 November 2026, resumed verification from `6119164`. Final source/build/UI
and all five package archives still match their hashes. Offline documentation,
27-operation API reference, route parsing, and exact generated project archive
checks pass. A fresh loopback probe still returns EPERM, and a fresh isolated
automated Chrome process exits with SIGABRT before loading a page. No HTTP, full
browser, current visual, or human usability gate is newly qualified. No application
source changed; existing services remain untouched and no task-owned process remains.
See `provenance/developer-experience/resume-verification/VERIFICATION.md` and its
adjacent raw evidence.

## Native visual follow-up — 13 November 2026

Readable native screenshots now support a bounded visual inspection of the mocked
API & SDK workbench at 1440px and 1024px. Both reported zero document overflow and
zero targeted axe violations, with one unresolved incomplete rule each. This
partially advances the visual gap; it does not qualify the complete final build,
390px layout, pending focus races or HTTP acceptance. Native control stopped when
the active browser surface changed to unrelated activity. Loopback binding still
returns EPERM, and prior EVA services were no longer listening at initial inventory.
No source changes or service mutations were made. Full details and the inspected
harness are in `provenance/developer-experience/native-nov13/VERIFICATION.md`.
