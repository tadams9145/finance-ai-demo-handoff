# Independent review — final r2

Reviewer: GPT-6 Astra, high reasoning effort, read-only code review followed by a focused re-review and an independently executed installed-package rehearsal. This report records the review returned to the integration owner on November 16, 2026.

Final verdict: **No unresolved concrete findings in final r2.** Offline release-evolution claims are supported within the qualification limits below.

## Resolved findings and re-review

- P2 public-factory robustness: stale injected generated binder plus newer configured contract could dispatch a different release from the persisted intent. Authoritative input validation now uses the retained contract in the admission transaction, and dispatch binds the assessment's stored contract. The regression and focused re-review passed.
- Generated source integrity: the host now compiles the exact source bytes checked against the immutable contract instead of allowing Python's loader to use timestamp-compatible cached bytecode. Regression passed.
- Startup ordering: the host reserves its loopback port before durable adoption; an occupied-port failure cannot mutate adoption. Regression passed.

## Independently executed checks

- `.venv/bin/python scripts/finance_evolution_check.py --project build/finance-evolution-20261116-r2/project --legacy-project build/finance-desk-20261113-r3/project`: exit 0, all 12 scenario groups passed in fresh separate 0.1.0 and 0.2.0 installed environments, SDK/runtime 0.8.1, in-process ASGI. See `installed-evolution-r2.json` and `.stderr.txt`.
- Final focused backend/host tests: 12 passed.
- Real foreground helper process rehearsal passed SIGINT, SIGTERM fallback, partial startup and reaping, without opening sockets.
- All 64 source hashes, 58 project file hashes and the archive hash matched. All 59 archive files and six Desk wheel modules matched reviewed contents.

## Remaining qualification limits

Live HTTP/browser, keyboard, accessibility and viewport execution remain deferred. React tests establish static markup and presentation logic, not interactive focus or entered-data preservation. The Desk-scoped static design parser audit was incomplete; Studio-scoped audit success does not qualify the Desk. Standalone evolution/preparation helpers were exercised through injected ASGI transport rather than live CLI-to-HTTP operation. Stakeholder responses, timings and first-time usability remain unmeasured.
