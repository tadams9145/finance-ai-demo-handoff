# Offline pilot verification — 11 November 2026

## Current SDK 0.5 verification gate

The current isolated UI is `provenance/sdk05/ui`. [SDK05_HANDOFF.md](SDK05_HANDOFF.md)
records 304 guarded Python tests, 31 TypeScript tests, installed package and starter
checks, and the completed high-effort Astra review. The [full acceptance attempt](provenance/automated-acceptance/20261112T163249Z-1b749e5f/report.json)
passed all three existing SDK HTTP consumers with 0.5.0, then failed during Chrome
launch. No page assertions, new screenshots or axe scans ran. Cleanup passed.
The earlier npm registry attempt was stopped by automatic approval review; the
verification installer now performs only local tarball extraction.

## Prior icon verification gate

That build is `provenance/icon-system/ui`. The [icon handoff](ICON_SYSTEM_HANDOFF.md)
records the shared Lucide vocabulary and extended action/evidence coverage. Type
checking, formatting, build, component/provider/drag regressions and live SDK
consumers passed. Chrome closed during launch, so no new visual or browser pass
is claimed. Earlier results below belong to their specific builds.

## Prior provider and connection verification gate

The latest isolated build is `provenance/provider-connections/ui`. It includes
provider identity and connection inspection plus the prior drag optimization.
252 guarded Studio tests, component/provider/mapping regressions, canvas-state
checks, typechecking, formatting and build passed. The [latest full attempt](provenance/automated-acceptance/20261112T153604Z-62e6f394/report.json)
passed preflight and all three SDK consumers over loopback HTTP. Chrome closed
during launch; zero browser assertions, accessibility scans or new screenshots
ran. Aggregate acceptance remains failed with cleanup passed. See the
[current handoff](PROVIDER_CONNECTIONS_HANDOFF.md) for preview and verification.

The earlier precision UI build passed 22 browser checks and 18 axe scans in
[its report](provenance/automated-acceptance/20261111T225834Z-e91d2554/report.json).
That is historical evidence and does not validate the later drag/provider changes.

## Decision

The subsequent Stack AI-inspired UI redesign also passed full live acceptance:
9 workflow/browser checks, 6 redesign checks, 12 axe scans with no detected
violations, and all 3 installed SDK consumers over real HTTP. See the
[redesign handoff](UI_REDESIGN_HANDOFF.md) for that preview, exact scope,
screenshots and retained correction history. The accepted original UI build and
historical results below remain preserved.

The accessible offline implementation and packaging work is complete. Independent
runtime, SDK, handoff and UX reviews produced confirmed findings, corrections and
regression evidence. **Core manual Chrome acceptance has now passed** after the
user started and restarted a dedicated foreground test server. The follow-up
verified persistent identity/evidence, corrected expiry wording, exact reviewed
service results, rejection, observer UI restrictions, manual narrow-layout and
keyboard behavior, refresh failure recovery, and supplier workflow reuse.
See the [post-restart Chrome report](provenance/chrome-acceptance/post-restart/CHROME_ACCEPTANCE.md).
**The remaining automated acceptance checks have now passed**, using the user's
foreground run on 11 November 2026. Installed SDK consumers ran over real loopback
HTTP; Chrome verified restart, permissions, lost decision acknowledgement and
same-key replay, mobile overflow, accessibility scans and page/network monitoring.
See the [aggregate report](provenance/automated-acceptance/20261111T214249Z-822bbf88/report.json)
and [evidence review](provenance/automated-acceptance/20261111T214249Z-822bbf88/review.json).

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
| Studio tests after acceptance-runner additions | **243 passed**, including 15 runner cases | `provenance/automated-acceptance/PREPARATION.md` |
| Installed SDK 0.4.1 over real loopback HTTP | Python service, TypeScript service and Python supplier passed | `provenance/automated-acceptance/20261111T214249Z-822bbf88/report.json` |
| Automated Chrome on corrected UI | **9 checks passed**, including restart and committed-response loss/replay | `provenance/automated-acceptance/20261111T214249Z-822bbf88/chrome/report.json` |
| Accessibility and mobile instrumentation | **7 axe scans: zero detected violations**; two 390 × 844 views: zero horizontal overflow | Same Chrome report |
| Page/network monitoring and cleanup | Zero uncaught page errors or external page requests; owned port 8810 closed | Same Chrome report and aggregate cleanup |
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

The earlier pilot installed consumers used a caller-owned JSON-lines transport into a guarded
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

The later foreground automated run closed the accessibility/instrumentation and
lost-acknowledgement gates. Its seven axe scans found no violations, but each also
reported one or two incomplete rules requiring human judgment; this is not a
claim of complete accessibility conformance. The earlier milestone's 27 browser
journeys and 16 accessibility scans remain historical evidence. Stakeholder
business acceptance remains separate from technical verification.

## Preservation and release checkpoint

### Completed automated closeout

Preparation validation on 2026-11-11: **243 guarded Studio tests passed**,
including 15 acceptance-runner cases. Offline isolated SDK 0.4.1 installation,
Python lint/format and JavaScript syntax/format checks passed. The final local
[preflight report](provenance/automated-acceptance/20261111T214056Z-5014435f/report.json)
explicitly records live HTTP and browser acceptance as **not run**.
That preparation record is historical. The subsequent full run
`20261111T214249Z-822bbf88` completed successfully in about 25 seconds, with both
child exit codes zero and cleanup passed. Its 17 recorded fingerprints match the
current source/build/packages, and its embedded Chrome report matches the separate
browser report. The browser's disposable workspace was removed. Port 8810 is
closed; the user's original port 8808 service remains running as PID 29626.

`scripts/pilot_acceptance.py` combines installed SDK HTTP acceptance and the
updated `scripts/approval_browser_check.mjs` into one foreground command; see the
[handoff](PILOT_HANDOFF.md#finish-automated-acceptance). The SDK runner installs the
0.4.1 wheel and tarball in temporary environments using only existing local
dependencies. Service consumers deliberately discard an actual committed decision
response and explicitly replay the same key. The supplier consumer covers approval,
rejection, stale input, exact fields and receipt lineage.

The browser runner verified restart identity, exact proposal/result
fields, author and observer restrictions, refresh failure, committed-response loss
and replay, stale blockage, mobile overflow and keyboard rejection, local axe
scans, page errors and external requests. These are fresh passes on the corrected
build. Local preflight and guarded runner tests remain separate socket-free checks.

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
