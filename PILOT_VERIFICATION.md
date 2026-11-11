# Offline pilot verification — 11 November 2026

## Decision

The accessible offline implementation and packaging work is complete. Independent
runtime, SDK, handoff and UX reviews produced confirmed findings, corrections and
regression evidence. **Core manual Chrome acceptance has now passed** after the
user started and restarted a dedicated foreground test server. The follow-up
verified persistent identity/evidence, corrected expiry wording, exact reviewed
service results, rejection, observer UI restrictions, manual narrow-layout and
keyboard behavior, refresh failure recovery, and supplier workflow reuse.
See the [post-restart Chrome report](provenance/chrome-acceptance/post-restart/CHROME_ACCEPTANCE.md).
Fresh automated axe scans, instrumented overflow/page-error/network checks and a
lost-decision-acknowledgement simulation remain unverified on the corrected build.

Start with [PILOT_HANDOFF.md](PILOT_HANDOFF.md). The scope is a synthetic local
developer pilot, not production release, enterprise security approval or Finance
acceptance. Business acceptance remains a program/business-owner decision.

## Changes completed

- Enforced the six-claim budget before a queued review continuation can claim work.
  Exhaustion retains the recorded decision and evidence, blocks with `recovery_limit`,
  and creates no result.
- Released Python and TypeScript SDK **0.4.1**. Clients reject contradictory
  approval/result state, snapshot decision requests and replay keys, and validate
  mutable requests before dispatch. TypeScript rejects coerced review status/action
  values and timezone-free decision timestamps.
- Corrected approved-result wording to **Saved after independent review**.
- Corrected expired review history to describe retained proposal/evidence when
  no human decision was recorded; eight rendered UI states passed afterward.
- Added a separately authored supplier-approval bundle and SDK-only application,
  using the existing supplier operation contracts without core-runtime extensions.
- Updated SDK documentation, added the pilot demo/acceptance guide and production
  roadmap, and retained independent review reports and fail-first evidence.
- Extended the installed package checker to select the current package version or
  an explicit historical `--sdk-version`.

## Fresh verification

| Check | Result | Evidence |
| --- | --- | --- |
| Aggregate Studio tests, with IP/DNS/process guards | **228 passed** | `provenance/pilot/final/studio-tests.txt` |
| TypeScript SDK contracts | **22 passed** | `provenance/pilot/final/typescript-tests.txt` |
| Preserved financial suite | **489 passed**, 22 preexisting dependency warnings | `provenance/pilot/handoff/baseline-tests.txt` |
| Actual approval process exits | **6/6 recovered**, plus rejection without a result | `provenance/pilot/handoff/approval-demo-final.json` |
| Actual earlier durable process exits | **5/5 passed** | `provenance/pilot/handoff/recovery-demo-final.json` |
| Installed Python 0.4.1 public API consumer | Passed; 22 API requests | `provenance/pilot/handoff/installed-0.4.1.json` |
| Installed TypeScript 0.4.1 public API consumer | Passed; 22 API requests | `provenance/pilot/handoff/typescript-installed-0.4.1.json` |
| Installed supplier application | Passed; 43 API requests | `provenance/pilot/handoff/supplier-installed-0.4.1.json` |
| Supplier workflow reuse and runtime reopen | Passed; 4 bundle cases, same packet/receipts after restart, independent decisions, exact fields/decimals, replay | `provenance/pilot/supplier-approval/demo.json` |
| Standalone installed-wheel supplier authoring | Passed without Studio, FastAPI or LangGraph | `provenance/pilot/supplier-approval/installed-authoring.json` |
| Initial React component rendering | **6 states passed** | `provenance/pilot/final/rendered-ui.json` |
| Corrected expiry-copy component rendering | **8 states passed** | `provenance/chrome-acceptance/rendered-ui-after.json` |
| Manual Chrome follow-up on corrected UI | Core walkthrough passed; exact scope and remaining gates recorded | `provenance/chrome-acceptance/post-restart/CHROME_ACCEPTANCE.md` |
| Python typing / lint / formatting | 27 sources typed; lint passed; 38 files formatted | `provenance/pilot/final/typecheck-python.txt`, `lint.txt`, `format-python.txt` |
| UI typing/build, formatting, tokens, strict static design audit | Passed; audit zero findings | `provenance/pilot/ux/` |
| Package payload integrity | 13 Python source/TypeScript build files match the archives; 12 archive checksums recorded | `provenance/pilot/final/artifact-integrity.json`, `artifacts/sdk/SHA256SUMS` |
| Financial release inputs | **94 match** | `provenance/pilot/final/release-inputs.txt` |
| Original fixture and copied baseline | **105 + 105 unchanged**; original Git status unchanged | `provenance/pilot/final/preservation-after.json` |

Installed consumers use a caller-owned JSON-lines transport into a guarded
TestClient host, not an HTTP listener. The Python consumer is isolated from Studio,
FastAPI and LangGraph. Its wheel was installed offline with `--no-deps`; only its
declared Pydantic dependencies were copied from the existing local environment
because the default package cache is not writable here. This proves installed
package consumption, not clean dependency resolution on a new workstation.
The TypeScript tarball was installed with offline npm, disabled install scripts
and a new writable cache. No downloads were used.

The service consumers exercise author denial, approval, rejection, stale blockage,
exact proposal fields, same-key replay, result-to-source receipt tracing and the
review receipt. The supplier consumer proves reuse via the public SDK and never
reads the runtime database. Test hosts own their disposable databases and workers.

## Independent findings and disposition

See [runtime review](PILOT_RUNTIME_REVIEW.md), [SDK review](PILOT_SDK_REVIEW.md),
[UX review](PILOT_UX_REVIEW.md) and [handoff review](PILOT_HANDOFF_REVIEW.md).
All confirmed medium-severity findings were corrected with fail-first regression
evidence. A separate runtime reviewer also inspected the SDK corrections and reran
the nine new Python cases and 22 TypeScript contracts, finding no remaining high
or medium gap in those changes.

Known minor SDK limitation: TypeScript's `Date.parse` can accept some non-ISO or
calendar-normalized timestamps. The client now requires an explicit timezone, but
does not promise complete parsing parity with Python. The trusted service owns
publication authorization and timestamp issuance. TypeScript also relies on the
service for payload-hash verification; Python recomputes the supported digests.

## Initial browser blocker and manual follow-up

One owned approval-browser attempt exited before server readiness and ran **zero**
browser checks. A separate direct startup reported `PermissionError: Operation not
permitted` while binding loopback. No alternate mechanism or privilege bypass was
used. Port 8801 and the handoff's attempted 8805 listener were left closed; no
existing user service was stopped or restarted. All task-owned child processes
finished or were stopped by their supervising scripts.

The user subsequently supplied a foreground server on port 8808 and restarted it
with the same disposable database and corrected UI. Native Chrome testing then
verified the manual author/reviewer/observer and supplier paths, including actual
server restart retention. The user-owned test service remained running; agents
did not restart or stop it. Its synthetic workflow/run records were used for this
explicitly authorized test, while preexisting user databases were preserved.

Automated accessibility/instrumentation and lost-acknowledgement coverage remain
separate gates. The earlier milestone's 27 browser journeys and 16 accessibility
scans are historical evidence, not fresh passes of the patched source. Stakeholder
business acceptance also remains separate from technical verification.

## Preservation and release checkpoint

### Prepared automated closeout

Preparation validation on 2026-11-11: **243 guarded Studio tests passed**,
including 15 acceptance-runner cases. Offline isolated SDK 0.4.1 installation,
Python lint/format and JavaScript syntax/format checks passed. The final local
[preflight report](provenance/automated-acceptance/20261111T214056Z-5014435f/report.json)
explicitly records live HTTP and browser acceptance as **not run**.

`scripts/pilot_acceptance.py` combines installed SDK HTTP acceptance and the
updated `scripts/approval_browser_check.mjs` into one foreground command; see the
[handoff](PILOT_HANDOFF.md#finish-automated-acceptance). The SDK runner installs the
0.4.1 wheel and tarball in temporary environments using only existing local
dependencies. Service consumers deliberately discard an actual committed decision
response and explicitly replay the same key. The supplier consumer covers approval,
rejection, stale input, exact fields and receipt lineage.

The browser runner is prepared to verify restart identity, exact proposal/result
fields, author and observer restrictions, refresh failure, committed-response loss
and replay, stale blockage, mobile overflow and keyboard rejection, local axe
scans, page errors and external requests. These are **prepared checks, not new
browser passes**. Local preflight and guarded runner tests do not open sockets.
The existing manual Chrome results remain the latest live evidence until the
foreground command produces a successful aggregate report.

The runner refuses occupied ports, does not attach to existing databases, keeps
codes out of evidence, and records failure if cleanup or any required stage fails.
No runtime or SDK package implementation was changed for this closeout preparation.

### Retained evidence

Prior SDK archives, all 73 milestone 2B evidence files, and the prior default UI
remain byte-identical. The SDK checksum list was intentionally extended with the
three 0.4.1 artifacts. The retained initial pilot UI is `provenance/pilot/ui`; the
current corrected UI is `provenance/chrome-acceptance/ui`. Preexisting user
databases were not opened for execution or migrated. All business examples remain
fictional and all AI remains scripted.

`provenance/pilot/final/source-sha256.json` records the initial tagged pilot source
and build snapshot; its `evidence-sha256.json` retains that stage's evidence.
`provenance/chrome-acceptance/corrected-build-sha256.json` identifies the later
corrected UI and renderer used for the Chrome follow-up. The local Git
checkpoint, if available, is recorded separately in `PILOT_CHECKPOINT.md`; it does
not represent a remote push, deployment or production release.
