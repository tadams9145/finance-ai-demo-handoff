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

M0: baseline 304 Python tests and 31 TypeScript tests passed; contract reviewed with implementation owners. Release envelope bound settled at 5 MiB to support existing published workflows without weakening ordinary request limits.
M1: implementation complete, final qualification in progress. 328 Python tests; 39 TS before parity; strict typing/lint/build and exact generated installed ASGI worker rehearsals pass. Native mocked UI: explicit replay, retained intent, direct inspector; zero overflow and axe violations at1440/1024/390 (1manual rule). Live HTTP, full automated browser, pixel screenshots and human usability remain blocked/unmeasured. Final packages in provenance/developer-experience/m1/packages-final.
M2: implemented and final package verification running. 342Python/43TS, strict42moduletyping/lint/build/docs pass. Comparison parity17releasepairs+9locks. Installed legacy offline isolation and5review scenarios pass. Expanded consumer fixture failed due noncanonical newlyadded fields; harness normalized/validated fixture beforehash; final-r2 PASSED bothlanguages14scenarios plusbranches+CI. .7 packages-final sourcehashes match.
M3: starting after M2 installedgate; runtime eventwire and wholepagecheckpoint semantics settled in sharedcontract.

Each milestone will record test/build/package evidence and commit; incomplete
browser qualification remains explicitly separate from implementation completion.
