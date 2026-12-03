# Experimental studio verification — 2026-11-10

The local visual workflow slice is implemented and verified. All evidence below is synthetic. Package downloads were authorized for setup only; the application uses local assets and in-process or loopback transports. The temporary test server was stopped and port 8787 was checked closed.

| Check | Observed result | Evidence |
|---|---|---|
| New Python tests | **64 passed**; collection and execution guarded against IP networking, DNS and child processes | `provenance/studio-tests.txt` |
| Original fixture tests | **489 passed**, with 22 preexisting LangSmith deprecation warnings | `provenance/original-tests-final.txt` |
| Original release inputs | **94 match** | `provenance/original-release-check.txt` |
| Original and copied source | **105 files each unchanged**, original Git status unchanged; retained ZIP inventory and hashes verified | `provenance/preservation-check.json`, `final-check.json` |
| Offline dependency reinstall | **205 npm packages** restored from the local cache, scripts/audit disabled | `provenance/npm-offline-setup.txt` |
| UI build | TypeScript and Vite **passed**, local split bundles | `provenance/ui-build.txt` |
| Python quality | Strict mypy passed for **9 source files**; Ruff passed for new Python source, tests and scripts | `provenance/studio-types.txt`, `studio-lint.txt` |
| SDK rehearsal | Urgent and routine paths, blocked stale input, receipt trace and idempotency **passed**; **zero** guarded access attempts | `provenance/studio-demo.json` |
| Browser journeys | **8 passed** in local Chromium; **zero external page requests and zero page errors** | `provenance/browser-report.json` |
| Accessibility checks | **Zero axe violations** in four exercised states: desktop builder, completed result/receipt, endpoint dialog and 390px builder | `provenance/browser-report.json` |
| UI contract and design checks | **Zero findings** in the strict UI audit; **zero errors/warnings** in design-token lint | `provenance/ui-audit.json`, `design-lint.json` |
| JSON export and local HTTP boundary | Exported six-step definition parsed correctly; invalid Host, cross-origin request and encoded path traversal each returned **403**; same-origin CSP present | `provenance/export-and-host-check.json` |

The browser journey duplicated a workflow, registered and approved a new synthetic operation, connected it into the graph, mapped its request and named result fields, published it, and obtained the expected fixture result. It also read older receipts through the API, rejected an invalid graph, exercised mouse and keyboard node movement with Undo, verified dialog focus return, and preserved unsaved input through a failed request and a revision conflict. The JSON export was checked separately through the visible download action. Screenshots were inspected at desktop and narrow widths.

Security and failure coverage includes missing/expired sessions, CSRF and Origin checks, caller-supplied team fields, cross-workspace and cross-run evidence access, duplicate JSON keys, non-finite numeric overflow, oversized bodies, unexpected URL/code/credential fields, undeclared source output, forward or cross-branch bindings, cycles, unapproved/revoked/changed operations, AI draft authority, input type mismatches, idempotency conflicts and concurrent replays, corrupted records, transaction rollback, process interruption, and bounded API/SDK diagnostics. These are tests of this local experimental boundary; they are not a claim of production authentication or a complete security assessment.

Gaps found and fixed during implementation included duplicate input schemas causing a server error, non-atomic run/request reservation, incomplete runs remaining active across restart, release numbering after a bounded history window, malformed transport errors leaking into SDK diagnostics, node selection/Undo state, dialog focus return, insufficient text contrast, small-screen action overflow, and naming/removing result fields. Browser checks measure node coordinates in graph space and wait for actionability so viewport fitting does not produce false movement failures. A build/test ordering issue was resolved by finishing the build before opening the browser. The final browser report and screenshots describe the passing build; earlier development screenshots are retained under `provenance/development/`.

The preserved DSR demo returns **USD 97.50**. ACR returns **USD 12.00** with approval still **pending**. The original stale DSR case returns `stale_source`. These separate original-fixture results do not qualify the new generic studio runtime or constitute Finance acceptance.

This was an author-run implementation and verification pass. A fresh independent review of the new studio boundary and an uncoached handoff rehearsal remain appropriate next steps. Real Azure/Snowflake/model access, production identity, durable worker recovery and human approval/resume remain deferred; see `START_STUDIO.md`.
