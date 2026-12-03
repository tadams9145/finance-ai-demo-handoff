# EVA developer experience handoff

Scope: M0–M3 of SDK_DEVELOPER_EXPERIENCE_PLAN.md. Synthetic and offline only.
Production webhooks, enterprise authentication, cloud connectors, hosting and
multiple distributed workers remain outside this experiment.

## Delivery record

| Milestone | Local commits | Status |
| --- | --- | --- |
| M0 | 506b92b | Baseline and shared contract established |
| M1 / 0.6.0 | 34820b5, 376b1a6 | Implemented; qualified by source and installed ASGI tests; browser gaps remain |
| M2 / 0.7.0 | 94955d7 | Implemented; installed CLI, compatibility and simulation checks pass; browser gaps remain |
| M3 / 0.8.0 | `bceb70a` | Implemented; final installed checks and independent artifact re-review pass; qualification gaps remain |

The durable progress record is SDK_DX_PROGRESS.md. Public interfaces and ownership
are in SDK_DX_CONTRACT.md. Each milestone's provenance directory preserves exact
results, failures and corrections; final package directories contain source/build
manifests and archive SHA256SUMS. Historical evidence is not rewritten.

## Consumer lifecycle

Export a complete project from an explicitly selected published release in Studio's
API & SDK workbench, or use the immutable release-contract API and SDK generator.
Each project includes a generated bound client, exact release contract and lock,
synthetic input, SQLite application intent/effect store, tests and setup recipe.
Install only the supplied local package artifacts and cached dependencies.

Persist the application request key and intent before submitting. Keep the database
through process restarts. Reopen using the accepted run ID. A timeout stops waiting;
it does not cancel execution. An unknown acknowledgement retains the original key
and body. Inspect history and explicitly replay that same intent when appropriate.
Review pauses require an independent authorized reviewer. Only validated completed
results may produce the demonstrated application effect; rejected or blocked runs
remain inspectable. Submission idempotency does not guarantee exactly-once effects
at external destinations. The project's SQLite example has its own effect key.

Before adopting a candidate release, run the generated compatibility recipe.
Exit 0 permits wire compatibility checks to proceed, exit 2 means breaking, exit 3
requires behavioral review, and exit 1 means invalid input or a mismatched lock.
A compatible schema is not proof of equivalent workflow behavior. No command
silently upgrades a pin or rewrites a lock.

## Offline documentation and readiness

The isolated UI build contains api-docs/index.html, a searchable standalone local
reference, the actual openapi.json, and audit.json. Dynamic payload constraints are
identified explicitly. Studio's embedded reference uses the same document.

Doctor defaults to installed offline readiness. Live origin/release checks require
explicit options and a bounded deadline. Synthetic identity codes are supplied
explicitly; they are never discovered or written into generated projects. Doctor
does not start a server or mutate workflow/configuration state.

## Verification boundaries

ASGI consumer rehearsals install wheels/tarballs into new external projects and
run the exact exported CLI entrypoints in separate Python/Node processes through
injected transports. They validate packaging and runtime behavior, but they do
not establish actual HTTP transport or browser-to-server acceptance.

This environment rejects new loopback listeners with EPERM. Existing services and
databases were left untouched. Spawned Chrome also has a historical macOS
registration failure. Targeted native Chrome checks used actual compiled Studio
components with mocked API responses. Their observations and targeted axe results
are recorded per milestone. Native screenshot capture returned white content, and
later browser use changed the active window during control; further native checks
were stopped. Full live/automated browser qualification and visual pixel inspection
remain incomplete. No unfamiliar human participated, so first-time-developer
usability timing is unmeasured.

## Durable event consumers

The event API returns bounded pages with run/release identity even when empty.
Python `get_run_events`/`event_pages` and TypeScript `getRunEvents`/`eventPages`
validate envelopes and continuity. Bound handles provide `get_events`/`getEvents`
and page iteration with pinned release checks. Iterators are bounded reads, not
a worker, polling service or durable checkpoint store.

Generated project `events` commands record one page per invocation. Cursor and
event-ID deduplication share a SQLite transaction per consumer/run. Reconnect
using that committed cursor; replay a failed page. Out-of-order/gapped pages
do not advance state. Each independent consumer keeps its own checkpoint.
Retention is 1,000 events per run with no global ordering promise. On HTTP 410,
`reconcile-events` explicitly verifies expiry, inspects the snapshot and records
its status while resetting only that consumer's cursor. The next explicit read
starts at retained events. Prior deduplication records remain. No event action
resubmits a workflow or automatically writes the separate application result.

Local delivery simulation demonstrates duplicates, out-of-order delivery and
disconnection without sending webhooks. Optional operational hooks emit bounded
operation/status/duration and safe run/release/step identifiers. The optional
OpenTelemetry adapter uses a caller-owned tracer; exporters/providers are not
created or configured. Hook failures cannot approve, retry or repeat business
operations. Operational spans and evidence receipts are separate concepts.

## Final packages and isolated preview

Final local 0.8.0 archives are in
`provenance/developer-experience/m3/packages-final`. Check SHA256SUMS and
build-manifest.json there for archive and source fingerprints. The preview is
`provenance/developer-experience/m3/ui-final`; its offline reference is
`api-docs/index.html`. The independent review report and final installed results
are in the same milestone's provenance directory.

This session could not start a new listener. No task-owned preview server is
running. Port 8822 was unused at final inspection; an occupied port fails without
stopping another service. From this repository, a permitted foreground terminal
can open the isolated build using a new temporary synthetic database:

```sh
.venv/bin/python -m studio_lab.server --port 8822 --ui-directory provenance/developer-experience/m3/ui-final --review-fixtures
```

Open http://127.0.0.1:8822/ and stop normally with Ctrl-C. Existing previews on
8820 and the other recorded ports remain unchanged. No package was published,
no branch was pushed, and no deployment was performed.

## Review disposition

GPT-6 Astra at high reasoning effort reviewed the actual code, generated projects,
archives and evidence. It independently reproduced the lead-found P2 doctor
event-capability issue, verified the source fix and passed the focused regression
against the final rebuilt wheel. No confirmed engineering finding remains open.
The candidate UI preceded a shared-validator signature refactor; final UI was
rebuilt after source freeze. Independent normalized-AST comparison accounted for
that delta and found its default validation behavior unchanged. The final package
and UI source hashes match; the candidate remains historical review evidence.

Final results: 373 integrated Python tests, 52 TypeScript tests, strict typing for
46 source files, and cross-language corpora covering 45 payload cases, 17 release
pairs, nine locks and 58 event cases. Installed final CLI projects pass 14 worker
and eight event/privacy scenarios per language plus branch and CI checks. These
results do not close the explicit HTTP, browser, visual or human acceptance gaps.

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
