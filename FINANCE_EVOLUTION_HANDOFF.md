# Finance Desk 0.2.0 delivery

Implemented November 16, 2026 from `10e7b27` with five GPT-6.1 Sol implementation agents, lead integration, and independent GPT-6 Astra high-effort review. The original M0–M3 SDK implementation and Desk 0.1.0 artifacts remain preserved. This phase adds release evolution and a complete external consumer rehearsal. Everything remains synthetic and offline.

## Delivered

| Milestone | Result | Qualification |
| --- | --- | --- |
| Release evolution | Versioned v2 fixture operations; v1 remains executable; same-shape ACR-4101 recommendation changes from continue to return; incompatible candidate; standalone public-SDK publisher and explicit-baseline Python/TypeScript generation | Focused release tests and external installed rehearsal passed |
| Durable adoption | Transactional legacy migration and explicit adoption in the same Desk database; immutable per-assessment pins; retained contracts; original-key replay; stale process blocks new work; old reviews, handoffs and cursors survive | Regression, concurrency/rollback and installed 0.1.0→0.2.0 tests passed |
| Foreground launcher | Prerequisite/port/workspace validation, child-owned readiness and bounded cleanup; single foreground command; no database replacement | Injected unit tests and actual socket-free process rehearsal passed; live HTTP deferred |
| Release-aware UI | Active release for new requests, separate publication/adoption explanation, historical pinned versions and IDs/digests, loading/error/last-checked states | Typing, build and 11 component/static tests passed; live UI qualification remains open |
| Consumer and stakeholder rehearsal | Exact packaged projects in disposable external environments; facilitator script, fictional cases, feedback sheet and rubric | 12 original and 12 evolution scenario groups passed; human feedback unmeasured |

Publication and generation never adopt a release. Opening or inspecting saved work never resubmits it. An observation timeout or closing a screen does not cancel execution. Original replay keys and unknown outcomes remain durable. Local handoff uniqueness is independent of submission idempotency and does not promise exactly-once external side effects. Server permissions, independent review, required reasons, exact packet matching and stale/expired blocking remain authoritative.

Springboard, SAP, enterprise identity, production webhooks, cloud connectors, hosting and distributed workers remain outside scope. The fictional guidelines are not Finance-approved policy.

## Final artifact

- Project: `build/finance-evolution-20261116-r2/project/`
- Archive: `build/finance-evolution-20261116-r2/eva-finance-desk-0.2.0-project.tar.gz`
- Desk backend/UI: **0.2.0**; Python SDK, TypeScript SDK and developer runtime: **0.8.1**.
- Platform: Python 3.12, macOS arm64; installed dependency closure is platform-specific.
- Original published release: `rel_d0865a79052643a4b4fa148a`.
- Release digest: `781dc37be3dfe403251bf9473b49f8455c801ce345ef929bc5ecca767188a7f6`.
- Project manifest SHA-256: `382d68344b6af43d649d7ba049af1c731429a1eaff144950844783f229037597`.
- Archive SHA-256: `0c848de1913ac40090b47b7dd87846f10b78196480abef854ad1d1b433efca41`.

`provenance/finance-evolution/finance-build-manifest.json` records 64 source files, 58 project files and the archive. `integrity-final.json` confirms zero mismatches. SDK reuse checks verified all five accepted 0.8.1 artifacts. The only change among its 146 recorded source paths is the new Finance UI section of `UX-CONTRACT.md`, whose current hash is in the Finance manifest. Packaged SDK/runtime code remains unchanged. The r1 candidate and failed verification attempts are preserved; r2 is the final artifact.

## Executed verification

Evidence below is under `provenance/finance-evolution/`.

| Check | Result | Evidence |
| --- | --- | --- |
| Full Python regression suite | 532 passed, 22 dependency deprecation warnings | `python-final.txt` |
| Release/workflow slice | 19 passed, included in full suite | `release-tests.txt` |
| Launcher and host boundaries | 12 launcher and 3 host tests passed, included in full suite | Full suite; `tests/test_finance_launcher.py`, `tests/test_finance_host_startup.py` |
| Original installed consumer | 12 scenario groups passed on final package | `consumer-r2.json` |
| Actual legacy migration and evolution | 12 scenario groups passed in separate installed 0.1.0 and 0.2.0 environments, independently rerun by Astra on final package | `installed-evolution-r2.json` |
| Exact generated TypeScript and validation parity | Compile passed; eight Python/TS cases; zero validation transport calls | `consumer-schema-r2.json` |
| Frontend typing, formatting, component/static tests and build | Passed; 11 tests | `desk-frontend-verification-r1.txt`, `desk-frontend-build-r1.txt` |
| Studio authoring and canvas state regression | Four authoring tests and canvas assertions passed | `studio-authoring.txt`, `canvas.json` |
| Python Ruff/format and strict Mypy | Passed for application, project scripts, new checks and tests | `ruff-final.txt`, `mypy-final.txt`, `evolution-harness-static.txt` |
| Real owned process lifecycle | Parent Ctrl-C, child SIGINT, SIGTERM fallback, reaping and partial startup cleanup passed without sockets | `launcher-process-check.txt` |
| Final source/project/archive integrity | 64 sources, 58 project files and archive all match | `integrity-final.json` |

Installed rehearsals execute the shipped host loader, immutable generated clients and installed public SDKs outside this repository. They check byte-for-byte serving of the shipped compiled assets through in-process ASGI. The evolution rehearsal uses the actual prior 0.1.0 wheel to write legacy records before opening them with 0.2.0. It preserves existing rows, handoffs and cursors; tests incompatible/nonacknowledged refusals; publication without adoption; stale processes; original unknown-write and decision recovery after restart; concurrent duplicate keys; old/new pending reviews and exact approved packets; repeat-safe handoffs; release-scoped events; and current authorization. It does not claim live loopback transport or browser execution.

## Review and corrections

- Astra identified a P2 robustness gap in direct `create_app` embedding: a stale generated binder paired with a new configured contract could dispatch the wrong release. Admission now validates against the retained contract inside the transaction; dispatch constructs the public SDK binding from the stored assessment pin. The supplied generated binder only validates inputs. A regression injects the mismatched binder. Astra's focused re-review passed. The final review reports no unresolved concrete findings; see `provenance/finance-evolution/INDEPENDENT_REVIEW.md`.
- Lead integration addressed a generated-source execution gap: Python's loader could execute timestamp-compatible cached bytecode after source validation. The host now compiles the exact verified bytes. A stale-bytecode regression passes.
- The host now reserves its port before any durable adoption; occupied-port failure cannot mutate the Desk.
- The first test run attempted real helper processes within the intentionally process-free synthetic pytest suite. The unchanged audit correctly rejected it. Tests were separated into simulated process unit checks and an actual foreground, socket-free helper rehearsal. Failed evidence remains in `python-integration-r1.txt`.
- The external harness initially overgeneralized v2 operation IDs beyond the Finance catalog and reused a decision key after an intentionally malformed packet. Those harness assumptions were corrected without relaxing preservation/denial assertions. Both failed logs are retained as `installed-evolution-r1-harness-*.stderr.txt`.

## Open qualification criteria

The user-deferred live HTTP/browser gate remains deferred. There is no new desktop/laptop/narrow screenshot, observed keyboard/focus/overflow check, axe pass, browser execution, first-time developer timing or completed stakeholder rehearsal. Component/static assertions are separate evidence. The strict Desk-wide static auditor again stalled in its JSX scanner and was interrupted (exit 130); `desk-frontend-audit-desk-scope-r1.txt` preserves that gap. The separately successful audit JSON covered Studio's configured source root, not the Desk. Design-document lint passed. Source/documentation diff checks passed. The whole staged-tree whitespace check reports upstream license whitespace in the exact built JavaScript and whitespace in retained pytest failure output; those tested/evidence bytes are preserved (`diff-check.txt`).

No milestone requiring those observations is fully qualified. The facilitator packet in `docs/finance-rehearsal/` is ready, with participant responses, timings and Finance acceptance left blank. No stakeholder messages were sent.

## Open the isolated preview

No preview or owned test process is running. In an environment permitting loopback, extract/copy the final project to a new directory, then from that directory:

```sh
python3.12 bootstrap.py --environment .venv --workspace workspace
.venv/bin/python launch.py --workspace workspace --studio-port 8843 --desk-port 8844
```

The launcher checks port availability and prints both URLs after readiness. Studio uses `http://127.0.0.1:8843/`; Desk uses `http://127.0.0.1:8844/`. Fixture codes are printed only in the foreground console. Ctrl-C stops both owned hosts. Ports 8820/8822 and user-owned services were untouched; `listeners-final.txt` records no EVA listeners. No launch agents, detached persistence, pushes, deployments or external package publication were created.

Follow the packaged `EVOLUTION.md` to stage v2 operations and edit the workflow in Studio, or explicitly publish the checked candidate through `evolve.py`. Generate into a fresh directory with `prepare.py --baseline-contract ...`, then restart the launcher with `--generated ... --adopt-release --acknowledge-behavior-change`. Preserve the same workspace and original generated directories. Legacy databases must first open under their original contract for migration; 0.1.0 does not support the migrated database schema.

## Commits and resumption

- `84ece73` — checked release evolution, standalone publisher/generator, shared contract and focused evidence.
- The integration commit containing this handoff delivers Desk 0.2.0, launcher, UI, rehearsal packet and final verification evidence.

Read this handoff and `FINANCE_EVOLUTION_PROGRESS.md` to resume. Only the explicit qualification gaps above remain; further real-system integration requires a separate scope.
