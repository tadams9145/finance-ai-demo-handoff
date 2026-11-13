# Finance Desk durable progress

2026-11-13: User authorized building ACR Finance Review Desk and visual authoring with GPT-6.1 Sol agents, followed by lead review. Baseline clean at `b5d11cd`, SDK/runtime 0.8.0. Workstation instructions and current source/API/design inspected. No applicable nested AGENTS.md found in lab. Ports inspected: only OneDrive on 42050; no task-owned service running. Existing HTTP/browser qualification remains deferred at user direction.

Shared implementation decisions and exclusive file ownership: [FINANCE_DESK_CONTRACT.md](FINANCE_DESK_CONTRACT.md).

## Milestones

- A: baseline/shared contract established; five GPT-6.1 Sol implementation agents active with exclusive ownership.
- B: synthetic Finance catalog and importable bundle implemented; 10 focused workflow tests passed, six CLI rehearsal scenarios passed. Studio New workflow and typed inputs implemented; four pure authoring tests and canvas-state checks passed. Initial isolated Studio build and SDK/runtime packaging passed; final source consistency pending.
- C: independent consumer backend/frontend and offline packaging implemented/in progress; installed artifact rehearsal pending.
- D: recovery/event/permission journey passes against source; this does not qualify the delivered artifact. Awaiting the actual packaged project. Lead review already hardened unresolved decision replay and complete local review context.
- E: integration review, isolated artifacts, handoff and commit pending.

## Integration checkpoint

`06cf949` committed the shared contract, synthetic catalog/bundle and ten workflow tests. Studio authoring source is complete. Consumer source is complete; r2 installed external ASGI rehearsal passed all 12 scenarios with the exact compiled assets. Regression run: 504 Python tests, 52 TypeScript SDK tests, eight Desk presentation/static-component tests, four Studio authoring tests passed. Strict Python/TypeScript checks and isolated builds passed. No live HTTP/browser or human results are implied. The Desk strict static auditor stalled inside its installed JSX parser and was interrupted; its manual source checks and static component tests passed.

Independent GPT-6 Astra high-effort review of source and r2 package found no confirmed material defect. Lead's additional generated-client parity check subsequently found a real SDK mismatch: parsed JSON revision tokens `3.0` and `3e0` passed TypeScript bound validation but failed Python/Studio. The failed assertion is preserved in `provenance/finance-desk/generated-parity-r2-failure.json`. A Sol agent owns the focused TypeScript fix and regression tests; Astra will re-review it. Assertions remain unchanged. r2 is superseded as a final candidate until this fix passes and packages are rebuilt.

SDK/package versions are being coordinated to **0.8.1** for this validation patch (ordinary JavaScript integer inputs and public APIs remain compatible). Finance Desk stays 0.1.0 and pins SDK 0.8.1. Prior 0.8.0 artifacts are preserved. Final artifact path, complete hashes, installed rehearsal and final commits remain pending. No task-owned service is running.

No production connections, DSR compute executor, final Springboard approval, SAP posting or hosting are included. Human usability remains unmeasured; live HTTP/browser checks remain deferred. No task-owned process is running.

Builds so far: `provenance/finance-desk/studio-ui-r1`, `build/finance-sdk-20261113-r1`; both are new isolated directories. Core SDK remains 0.8.0 (no public SDK API change); Finance consumer is 0.1.0. Build/source hashes are in SDK artifact manifests. A first build command used the wrong relative executable path and failed before compilation; the corrected command passed. No assertions were weakened.
