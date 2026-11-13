# Finance Desk durable progress

2026-11-13: User authorized building ACR Finance Review Desk and visual authoring with GPT-6.1 Sol agents, followed by lead review. Baseline clean at `b5d11cd`, SDK/runtime 0.8.0. Workstation instructions and current source/API/design inspected. No applicable nested AGENTS.md found in lab. Ports inspected: only OneDrive on 42050; no task-owned service running. Existing HTTP/browser qualification remains deferred at user direction.

Shared implementation decisions and exclusive file ownership: [FINANCE_DESK_CONTRACT.md](FINANCE_DESK_CONTRACT.md).

## Current milestone status

- A: complete — baseline/shared contract and separate Sol ownership established.
- B: implemented — synthetic catalog, importable bundle, New workflow and typed input/example editing. Ten workflow tests, six bundle scenarios, four authoring checks and canvas checks passed. Browser qualification remains deferred.
- C: implemented — independent backend/frontend and complete offline project. Actual r3 installed artifact rehearsal passed outside the repository.
- D: implemented and verified offline — twelve consumer scenarios cover review, recovery, events, permission boundaries, exact handoffs and redaction.
- E: complete for the authorized offline scope — lead review and independent Astra high-effort final artifact review passed with no remaining P0/P1/P2 finding. Full live UI qualification is not claimed.

Final delivery is documented in [FINANCE_DESK_HANDOFF.md](FINANCE_DESK_HANDOFF.md). Current artifact: `build/finance-desk-20261113-r3/project`; portable archive alongside it. SDK/runtime 0.8.1, Finance Desk 0.1.0. r1/r2 are preserved superseded candidates. No requested implementation remains pending; the explicitly deferred HTTP/browser checks and unmeasured human rehearsal remain open.

## Integration checkpoint

`06cf949` committed the shared contract, synthetic catalog/bundle and ten workflow tests. Studio authoring source is complete. Consumer source is complete; r2 installed external ASGI rehearsal passed all 12 scenarios with the exact compiled assets. Regression run: 504 Python tests, 52 TypeScript SDK tests, eight Desk presentation/static-component tests, four Studio authoring tests passed. Strict Python/TypeScript checks and isolated builds passed. No live HTTP/browser or human results are implied. The Desk strict static auditor stalled inside its installed JSX parser and was interrupted; its manual source checks and static component tests passed.

Independent GPT-6 Astra high-effort review of source and r2 package found no confirmed material defect. Lead's additional generated-client parity check subsequently found a real SDK mismatch: parsed JSON revision tokens `3.0` and `3e0` passed TypeScript bound validation but failed Python/Studio. The failed assertion is preserved in `provenance/finance-desk/generated-parity-r2-failure.json`. A Sol agent owns the focused TypeScript fix and regression tests; Astra will re-review it. Assertions remain unchanged. r2 is superseded as a final candidate until this fix passes and packages are rebuilt.

The validation patch was completed and coordinated to **0.8.1** (ordinary JavaScript integer inputs and public APIs remain compatible). The unchanged eight-case Finance parity assertion now passes against r3, as do 45 broader parity cases with zero disagreement. The final installed consumer passes all twelve scenarios. Final regression totals: 504 Python, 55 TypeScript SDK, eight Desk UI static checks and four Studio authoring checks. Prior 0.8.0 artifacts are preserved. Astra independently checked the final packaged files, source hashes, SQLite seed and shipped TypeScript fix. No task-owned service is running.

No production connections, DSR compute executor, final Springboard approval, SAP posting or hosting are included. Human usability remains unmeasured; live HTTP/browser checks remain deferred. No task-owned process is running.

Final builds: `provenance/finance-desk/studio-ui-r3`, `provenance/finance-desk/desk-ui-r2`, `build/finance-sdk-20261113-r3`, `build/finance-desk-20261113-r3`. Hash manifests are copied into `provenance/finance-desk/`. Earlier command-path/import-path failures were corrected before verification; the only functional check failure was the retained numeric parity defect, now fixed. No assertions were weakened.

Commits before application delivery: `06cf949` catalog/contract; `7a82d2c` visual authoring; `2f305cf` SDK 0.8.1 parity patch. The commit containing the final handoff delivers the application and evidence. Final listening-port inspection showed only the existing OneDrive service on 42050; no EVA test/preview service was started, and ports 8820/8822 were untouched.

The temporary frontend dependency symlink was removed after builds so it cannot enter the commit. Shared `studio-ui/node_modules` remains untouched. For a future offline source rebuild, temporarily link `apps/finance-review-desk/frontend/node_modules` to `../../../studio-ui/node_modules`, then remove that task-owned symlink before staging. Running the delivered standalone archive requires no frontend dependencies or registry access.
