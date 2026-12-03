# ACR Finance Review Desk delivery

Implemented on 2026-11-13 using five GPT-6.1 Sol implementation agents, a focused Sol SDK fix, lead integration/review and independent GPT-6 Astra high-effort review. Everything remains synthetic and offline. This builds on the existing M0–M3 developer-experience implementation; its deferred live HTTP/browser qualification is still deferred.

## Delivered milestones

| Milestone | Delivered | Qualification |
| --- | --- | --- |
| A — Shared contract | Explicit ownership, workflow inputs/outputs, server authority, recovery and event semantics | Contract and source reviewed |
| B — Visual workflow | New workflow flow; typed inputs and examples; conflict-preserving edits; three editable synthetic Finance operations; importable ACR review bundle | Ten Finance workflow tests, six bundle scenarios, four Studio authoring checks and canvas regression checks passed; live UI checks deferred |
| C — Consumer application | Independent Python backend and React/TypeScript Desk: analyst queue, confirmed revision/agreement, independent COE review, evidence, local dispositions and direct saved-record navigation | Packaged external consumer rehearsal passed |
| D — Recovery and simulation | Durable intent, accepted run IDs, original-key recovery, decision recovery, explicit reassessment, event deduplication/checkpoints/reconciliation, current permission checks, exact approved handoffs | Twelve installed ASGI scenarios passed, including failure paths and restart |
| E — Integration and review | Offline bootstrap, generated release clients, local wheelhouse/dependency closure, compiled assets, hashes, coordinated SDK 0.8.1, independent review and local commits | Automated checks below passed; HTTP/browser/human gates remain open |

Approving a `return` recommendation records a valid request for changes. Rejecting an assessment publishes no disposition. A saved record is a **local COE disposition**; Springboard approval and SAP posting are not connected. Fictional agreement facts and deterministic guideline fixtures are not Finance-approved rules. DSR, production webhooks, enterprise identity, real cloud connectors, hosting and distributed workers remain outside this assignment.

## Exact final artifact

- Project: `build/finance-desk-20261113-r3/project/`
- Portable archive: `build/finance-desk-20261113-r3/eva-finance-desk-0.1.0-project.tar.gz`
- Source/build/archive hashes: `provenance/finance-desk/finance-build-manifest.json`
- SDK/runtime package hashes: `provenance/finance-desk/sdk-build-manifest.json`
- Application 0.1.0; Python SDK, TypeScript SDK and local developer runtime 0.8.1.
- Published release: `rel_a4fb66df27cd47f5922c359f`
- Release digest: `781dc37be3dfe403251bf9473b49f8455c801ce345ef929bc5ecca767188a7f6`
- Project manifest SHA-256: `aaadf37ffd8372b3671190039fa5f73e4d78b272a477a99980b10d4977c99b6d`

The archive contains a new synthetic seed database, immutable contract, exact generated Python and TypeScript modules, compiled Desk UI, local SDK/runtime/Desk wheels, the declared installed dependency closure, source snapshots and foreground host scripts. It runs outside this repository using Python 3.12 on macOS arm64. The platform restriction is explicit; no registry download is needed. The checked standalone package is not a production hosting artifact.

Older r1/r2 candidates and their evidence are retained. They are superseded by r3. In particular, r2 exposed a real numeric-token parity defect and must not be described as the final qualified SDK artifact.

## Executed verification

| Check | Actual result | Evidence |
| --- | --- | --- |
| Python regression suite, including Finance and backend boundaries | 504 passed; 22 dependency deprecation warnings | `provenance/finance-desk/python-final.txt` |
| Fresh packaged TypeScript SDK tests | 55 passed | `provenance/finance-desk/typescript-sdk-final.txt` |
| Exact generated Finance TypeScript compile and Python/TS input parity | Eight cases passed; zero validation transport calls | `provenance/finance-desk/generated-parity-r3.json` |
| Broader Python/TypeScript schema parity | 45 cases; zero disagreements | `provenance/finance-desk/sdk-parity-final.stdout.txt` |
| Finance UI presentation and static-render component tests | Eight passed | `provenance/finance-desk/frontend-tests.txt` |
| Studio authoring tests | Four passed | `provenance/finance-desk/studio-authoring-final.txt` |
| Existing canvas state assertions | Passed; no browser performance claim | `provenance/finance-desk/canvas-final.json` |
| Strict Python typing, Ruff and formatting | Passed | `provenance/finance-desk/mypy-final.txt`, `ruff-final.txt` |
| Strict TypeScript and isolated Studio/Desk builds | Passed; accepted outputs preserved | `provenance/finance-desk/studio-r3-build.txt`, build manifests |
| Offline API documentation | Built and drift check passed | Studio r3 `api-docs/audit.json`, `sdk-r3-build.txt` |
| Actual independent installed consumer | Twelve scenarios passed using packaged bootstrap and exact host loader | `provenance/finance-desk/consumer-verification-r3.json` |

The installed rehearsal copies the project outside the repository, creates a fresh environment, installs packaged artifacts without network resolution, verifies import isolation, then runs the real Desk and Studio APIs through in-process ASGI. It validates the immutable generated binding and byte-for-byte serving of the actual compiled HTML/CSS/JavaScript. Its scenarios cover approved continue/return, rejection, independent review, altered results, stale/expired evidence, reassessment, uncertain submission/decision acknowledgements, restart with original keys, fresh reviewer discovery, event ordering/duplicates/reconnect/expiry, team permissions, CSRF/origin restrictions and redaction. Source operations are not invoked by list/read/reopen/evidence calls.

These results do **not** establish loopback transport or browser execution. The earlier environment blocker was explicitly deferred by the user and was not bypassed. No new screenshots, keyboard/focus observations, desktop/laptop/narrow viewport measurements, axe pass or first-time human timing is claimed. The Desk's strict static UI auditor stalled in its JSX parser and was interrupted; static component tests and manual source review are separate evidence. Full UI qualification remains incomplete.

## Review findings resolved

- The first-reviewer queue could omit a newly pending packet. It now discovers matching current review summaries through server-authorized reads, without requiring the analyst to reopen first. The installed journey tests that sequence.
- An unresolved decision could be followed with a replacement key. Prepared/unknown decision intents now block another key until the original intent is recovered, and retain its exact digest, choice and reason.
- Lead-generated parity testing caught TypeScript accepting parsed `3.0`/`3e0` for integer inputs after snapshotting erased numeric metadata. SDK 0.8.1 preserves numeric categories through validation, detached snapshots and run submission. The regression tests fail against the earlier source and pass with the fix. The original failed assertion is retained in `generated-parity-r2-failure.json`.
- Local handoffs now include the full verified review decision, reviewer, reason, time, packet digest, release identity and publication receipt alongside the exact output. A transactional unique-run rule prevents duplicate local handoffs; submission idempotency alone does not promise exactly-once application side effects.

Independent Astra review found no confirmed remaining material defect in the implemented paths. Its focused numeric fix re-review passed 12 freshly compiled release-client tests. Final release integrity checks and qualification limits are recorded in `provenance/finance-desk/INDEPENDENT_REVIEW.md`.

## Open the isolated preview

No preview is currently running. In an environment permitting loopback, extract the archive into a new directory, then follow its `README.md` (also maintained at `apps/finance-review-desk/README.md`). Bootstrap the isolated environment and workspace, inspect current port ownership, and run Studio and Desk in separate foreground sessions:

```sh
python3.12 bootstrap.py --environment .venv --workspace workspace
.venv/bin/python studio.py --database workspace/studio.sqlite --port 8843
```

In the second foreground session:

```sh
.venv/bin/python serve.py --studio-origin http://127.0.0.1:8843 --database workspace/desk.sqlite --port 8844
```

Studio: `http://127.0.0.1:8843/`; Desk: `http://127.0.0.1:8844/`. Use verified unused ports; these are suggestions, not reservations. Sign in with the process-scoped fixture codes printed by Studio. Stop both hosts with Ctrl-C and verify their ports close. Ports 8820/8822 and user-owned services were untouched. No launch agents, detached persistence, deployments or external package publication were created.

## Commits and resumption

- `06cf949` — shared contract, synthetic Finance catalog/bundle and workflow tests.
- `7a82d2c` — visual New workflow and typed input/example authoring.
- `2f305cf` — numeric wire-category fix and coordinated SDK 0.8.1.
- The commit containing this handoff delivers the consumer application, isolated build/rehearsal scripts and evidence.

Read this handoff and `FINANCE_DESK_PROGRESS.md` to resume. The frozen build contract retains the original baseline; current delivery status is documented here. Continue from the preserved r3 artifact. The next independent qualification work is live HTTP/browser/keyboard/accessibility/viewport testing when the environment permits it, followed by a real first-time usability rehearsal. Do not mark these unmeasured gates complete.
