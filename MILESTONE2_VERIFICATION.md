# Milestone 2A verification · 11 November 2026

This is the initial implementation snapshot. See
[MILESTONE2_INDEPENDENT_REVIEW.md](MILESTONE2_INDEPENDENT_REVIEW.md) for the subsequent
independent review, security fixes and final verification. The results below remain
historical evidence for the initial implementation.

Durable execution and safe recovery are implemented in the experimental Studio.
This records author-run verification, installed package consumers and actual browser
rehearsals. It does not claim a new independent-agent review or production acceptance.
[The handoff](MILESTONE2_HANDOFF.md) provides setup, reproduction and scope boundaries.

## Delivered behavior

- SDK 0.3.0 Python wheel/source distribution and TypeScript tarball, preserving the
  existing authoring schemas and synchronous client methods.
- Atomic durable admission and a foreground, process-owned local worker; accepted
  work survives browser closure and process restarts with a retained database.
- Native LangGraph checkpoints/resumption and bounded retry policy, with a narrow
  JSON-only storage adapter over the existing SQLite store. Native SQLite package
  installation was attempted offline and refused because it was absent from cache;
  no dependency was downloaded and root dependency files remain unchanged.
- Receipt/checkpoint reconciliation, persisted step retry budgets, worker epoch
  checks, pinned release validation and bounded recovery attempts.
- Unknown operation outcomes block without replay. Completed publications remain
  terminal even when the final graph checkpoint was not written.
- Durable run status and execution events in both SDKs and the shared visual run
  inspector. The UI preserves request identity after a lost acceptance response,
  updates history status after inspection, and distinguishes queued from blocked.

## Observed checks

Evidence below is under `provenance/milestone2/`.

| Check | Result | Evidence |
|---|---|---|
| Guarded Studio suite | **173 passed**, including **25** new durable/security/failure cases | `studio-tests.txt` |
| TypeScript SDK | **12 passed**, including durable response validation, lost acknowledgement and read-only bounded wait | `typescript-tests.txt` |
| Original financial fixture | **489 passed**, 22 preexisting deprecation warnings | `baseline-tests.txt` |
| Real process exits | **5 passed**: source receipt gap, branch gap, uncertain outcome, publication gap, supplier receipt gap | `recovery-demo.json` |
| Existing browser journeys | **10 passed** on the final reviewed build | `browser-existing.txt`, `browser-existing/browser-report.json` |
| Foundation browser journeys | **6 passed** on the final reviewed build | `browser-foundation.txt`, `browser-foundation/report.json` |
| Durable browser journeys | **4 passed**: actual crash recovery history, lost acknowledgement, narrow keyboard refresh, restart completion under the same IDs | `durable-browser.txt`, `browser-durable/report.json` |
| Browser safety/accessibility | Zero external page requests/page errors; zero axe violations across **9** checked states. Final desktop and 390px screenshots visually inspected | Browser reports and screenshots |
| Installed consumers | Python standalone authoring has no Studio/LangGraph; installed Python durable consumer traces three receipts, replays and diagnoses stale source with zero forbidden attempts. Installed TypeScript consumer completes durable supplier execution/trace/replay | `installed-consumers.json` |
| Existing demos | Service: **3 scenarios**; supplier: **4 scenarios**; foundation and original Studio demo pass | `service-bundle.json`, `supplier-bundle.json`, `foundation-demo.json`, `studio-demo.json` |
| Types/style/build | Mypy passes **21 source/example files**; Ruff and formatting pass; TypeScript/Vite build and strict UI audit pass | `mypy.txt`, `ruff.txt`, `format.txt`, `ui-build.txt`, `ui-audit.json` |
| DSR / ACR / stale DSR | **USD 97.50**; **USD 12.00, review pending**; stale blocks with no published result | `dsr.txt`, `acr.txt`, `dsr-stale.txt` |
| Preservation | **105 original + 105 copied baseline files unchanged**, original Git status unchanged, **94 release inputs match** | `preservation.json`, `release.txt` |
| Package/default UI integrity | **12** package source/build files match delivered archives; **5** default UI files match the reviewed build | `package-integrity.json`, `default-ui-integrity.json` |

Security/failure tests cover concurrent duplicate submissions, duplicate worker claims,
workspace/CSRF isolation, prohibited execution controls, stale worker callbacks and
checkpoint access, revoked releases, corrupt checkpoints, transactional admission and
receipt rollback, queue capacity, bounded restart attempts, and step retry budgets
that survive a process restart. Only an explicitly trusted no-effect transient signal
is retried; ordinary errors and timeouts are not classified as safe retries. Injected
sensitive markers stay out of public diagnostics and persisted checkpoint error text.

The real-exit supervisor starts bounded child interpreters that deliberately exit 73;
every application child installs the IP/DNS/process guard before imports. Restart and
inspection occur in new processes. Public SDK/API inspection verifies run IDs, receipts,
publication count and replay; the developer does not query SQLite. This is separate
from the test suite's in-process crash simulation and from the loopback browser tests.

Early browser assertions were corrected to account for a history-count label, async
detail loading and CSS capitalization. Visual inspection then found and fixed two
product issues: queued runs used blocked-result copy and history rows could retain a
stale status. Final browser reports describe the corrected build. An earlier rollback
harness deliberately also prevented the failure-state write; its retained log is named
`durable-tests-before-rollback-harness-fix.txt`. The corrected regression selectively
fails the receipt transition and is included in the final 173-test pass.

## Local process cleanup and limits

Review servers ran from the experiment directory with
`.venv/bin/python -m studio_lab.server --port 8788 --ui-directory provenance/milestone2/ui`.
The durable browser script owned foreground servers on 8789 with a disposable database,
first with `--no-worker` and then with the normal worker. Every task server was stopped
normally; ports 8788 and 8789 were checked closed (`ports-final.json`). The preexisting
user server on 8787 was left alone. It holds older loaded backend code and needs a
fresh start using the handoff to use these changes. Older hashed static assets were
retained for the already-open page.

Everything remained synthetic/offline or explicitly loopback-only. No cloud resources,
external model/service calls, credentials, uploads, external source writes, OS
persistence, commits, pushes or deployment were used. Recovery requires the same
retained database. No existing user workspace database was upgraded during this task.

This is milestone **2A**, not the whole production platform. Human approval/resume,
cancellation, enterprise roles/identity, distributed workers, production storage,
live adapter side effects/freshness and model evaluation still require implementation
and qualification. Checksums are consistency checks, not administrator-proof signatures.

`artifacts/sdk/SHA256SUMS` identifies the retained 0.2 packages and new 0.3 packages.
`source-sha256.json` and `artifact-sha256.json` in this milestone's evidence directory
record the final implementation and verification snapshot. Earlier milestone and
independent-review evidence remains historical and is not a qualification of this code.
