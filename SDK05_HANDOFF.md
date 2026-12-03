# SDK 0.5 developer experience

This increment makes EVA easier to build against, test, and diagnose while keeping
execution synthetic and local. Core Python authoring remains a small Pydantic-only
package. The optional `eva-workflow-dev` package contains the runtime and Studio UI;
the TypeScript client has no runtime dependencies.

## Delivered capabilities

| Area | Behavior |
| --- | --- |
| Starter CLI | `init` creates a complete human-review example; `doctor` checks the installed environment; `test` rehearses it without a listener; `dev` opens a foreground loopback Studio with a fresh database. |
| Managed clients | Python `Client.loopback` and `AsyncClient`, and TypeScript `createLoopbackTransport`, handle explicit loopback origins, private synthetic sessions, deadlines and closure. Existing injected transports remain supported. |
| Diagnostics | Stable codes and bounded guidance distinguish read-only failures, requests not sent, rejected writes and unknown outcomes. A dispatched run or decision retains its replay key. |
| API parity | Both languages cover catalog, registration, authoring, import/export, history, execution, reviews and evidence. TypeScript verifies content digests with Python-compatible JSON encoding. |
| Workflow types and diffs | `generate-types` produces input/output declarations from a verified bundle; `diff` reports workflow, mapping, contract, review-policy and fixture changes without printing payload values. |
| Studio examples | Copyable Python/TypeScript tabs separate revision-aware save/publish examples from execution of a selected published release. Unknown submissions retain the original key. |
| Reusable testkit | A portable review suite and disposable runtime cover approval, rejection, stale evidence, restart and replay after a lost acknowledgement. |
| Observation | Bounded watch iterators yield changed snapshots; bounded evidence tracing follows verified receipts and reports cycles/truncation. Stopping observation does not cancel or resubmit work. |

The complete method matrix and migration guidance are in the
[Python README](packages/eva-workflow-sdk/README.md) and
[TypeScript README](packages/eva-workflow-client/README.md).
`packages/eva-workflow-dev/README.md` documents the optional runtime.

## Product boundaries

Workflow/bundle wire schemas and database formats remain unchanged. Published
versions remain immutable. The server owns permissions, independent review,
required reasons, stale/expired blocking, exact approved-result matching, retry
and idempotency. SDK helpers do not bypass those checks. The development launcher
imports the starter as a draft; it does not approve human proposals.

Core Python is qualified on Python 3.12. The supplied Node client and raw JSON
number-token digest checks are qualified with Node 24. Injected TypeScript
transports should expose original `text()` when content can contain floats such
as `1.0`; `json()` alone loses that distinction. Generated types supplement
runtime validation; Python float enum types and some unions are necessarily
less precise than the workflow schema. Synchronous in-flight requests remain
bounded by their transport timeout. Async cancellation cannot undo a dispatched
write. Digests establish content consistency, not an approval signature.

There are no real connectors, external API calls, ambient credential discovery,
telemetry, remote assets or automatic mutation retries. The optional runtime
uses the existing local platform facilities and does not claim Windows support.

## Build and verify

From this repository, with its existing local dependencies:

```sh
npm --prefix studio-ui run typecheck
npm --prefix studio-ui run build -- --outDir ../provenance/sdk05/ui
.venv/bin/python -B scripts/build_sdk.py \
  --ui-directory provenance/sdk05/ui --output /tmp/eva-sdk05-new-artifacts
.venv/bin/python -B scripts/sdk05_package_check.py \
  --artifacts /tmp/eva-sdk05-new-artifacts --port 8822
```

Choose a new, empty artifact directory and an unused port. Package checks install
the local wheels and tarball into disposable consumers, copy only the already
installed declared dependency closure, run the exact Studio snippets, and own
and close their temporary loopback server. The core package is checked without
the optional runtime. No user database or existing service is repointed.

`build_sdk.py` stages the existing `studio_lab` source and the isolated UI into
the optional runtime distribution. Source distributions, wheels and tarball are
hashed alongside their source manifest. It uses uv's pinned built-in backend
offline without modifying the workstation cache.

## Verification status

### Closeout

The final packaged archives were rehearsed again in fresh disposable consumer
projects. Python/TypeScript starters, generated types, ten exact Studio examples,
all three managed clients, and five review scenarios (approval, rejection, stale
evidence, restart, lost response) passed. The owned listener closed normally.
See `provenance/sdk05/package-rehearsal-closeout.json`.

`closeout-integrity.json` confirms all 38 UI manifest entries, 74 package source
entries, five archives in both distribution locations, and 589 preserved
historical files match their recorded hashes.

The macOS crash report for Chrome PID 7600 (matching the latest failed automated
run) records SIGABRT in `_RegisterApplication` / `TransformProcessType`, before
EVA loads. This localizes the failure to browser application startup; it does not
identify the exact endpoint policy or OS condition responsible. Native Chrome
checks succeeded separately. Full automated browser acceptance remains incomplete;
no security controls or launcher settings were weakened to obtain a pass.

### Browser follow-up, 12 November

After user authorization, native Google Chrome was opened in Guest mode and used
to inspect the unchanged SDK 0.5 build on an isolated foreground server at port
8822. The connection menu opened at a DevTools-emulated width of 390 CSS pixels,
wrapped long labels within the viewport, and returned focus to its trigger on
Escape. Desktop connection inspection, Python/TypeScript examples and copy
feedback, publishing/running, author/reviewer restrictions, required decision
reasons, approval/resume, pending-packet page reload, and rejection without a
saved result were exercised successfully. Screenshots of the narrow picker and
desktop approved result were inspected in the session. See
`provenance/sdk05/native-chrome-followup.json` for the exact scope and limitations.
The Guest window and disposable server were closed; port 8822 is closed and the
user's port 8820 remains on its original PID. No user database was used.

This supplements acceptance evidence; it does not mark the aggregate automated
suite as passed. The modified picker automation, full axe suite, and browser
restart-recovery journey still lack a completed automated run of this candidate.

Latest follow-up: the user's run `20261112T164536Z-6d87fea2` passed the corrected
drag check (72 × 36 pixels, no release snap, zero stationary content mutations,
single undo restored), then timed out opening the narrow connection picker.
The picker test now awaits the viewport resize event and layout frames before
focusing and opening Select. This avoids racing Radix's resize-driven close handler.
Failures retain a narrow screenshot and picker/focus/viewport diagnostics before
restoring the desktop viewport. No application or package bytes changed.

The agent ran aggregate acceptance twice in this follow-up. Both SDK stages passed;
Chrome aborted during launch, before exercising the corrected picker test. The
latest report is `provenance/automated-acceptance/20261112T165106Z-56fd5593/report.json`:
Chrome exited with SIGABRT and cleanup diagnostics also include `kill EPERM`.
Server cleanup passed and the user's port 8820 remained untouched. Syntax,
formatting, offline provider verification and 24 acceptance guard tests passed.
At that point picker browser verification remained unresolved. The native Chrome
check above now verifies the UI behavior, but not the changed automated helper.
The user was not asked to rerun commands again. Launch diagnostics now retain
their tail as well as their beginning.

The user's [foreground run](provenance/automated-acceptance/20261112T163958Z-a47a011c/report.json)
launched Chrome successfully, passed the SDK consumers and seven axe scans with
zero violations, and exercised the new SDK controls. It stopped at the canvas
drag displacement assertion. The installed React Flow starts its grab offset
at the movement that crosses the drag threshold; the old test incorrectly counted
that activation movement as node travel. The check now measures 72 × 36 pixels
from the activated position and separately asserts less than one pixel of movement
on release. Camera stability, stationary-node content and single-undo assertions
remain intact. Failed runs now retain measured geometry in
`chrome/canvas-drag-diagnostics.json`.

The correction changes only the browser test; no UI rebuild or SDK package change
is required. Syntax, formatting and all 11 offline canvas cases pass. The
[agent rerun](provenance/automated-acceptance/20261112T164147Z-18b3bc54/report.json)
passed SDK HTTP again but failed at Chrome launch, with cleanup passed. The corrected
drag assertion subsequently passed in the user's 16:45 run cited above.
The table below retains the preceding SDK integration results.

Implementation and independent review are complete. The final five archives are
in `provenance/sdk05/packages-final` and `artifacts/sdk`; `SHA256SUMS` retains all
old entries and appends the new version. Final artifacts are byte-identical to
the installed and reviewed r2 candidates (`final-package-parity.json`).

| Verification | Result and evidence |
| --- | --- |
| Guarded Python suite | **304 passed**; `provenance/sdk05/pytest-final.txt` |
| TypeScript SDK | **31 passed**; `typescript-tests-final.txt` |
| Type and static checks | Strict mypy passes for 38 source/consumer files; Ruff, Python formatting, Prettier and UI typecheck pass |
| JSON digest parity | Python and TypeScript agree on **52,663** numeric values plus Unicode keys/strings; `canonical-parity.txt` |
| Installed packages | Core isolation, CLI commands, generated Python/TypeScript types, **10 exact Studio snippet cases**, **5 review exercises**, actual Python/TypeScript starter consumers, and all three managed clients pass; `package-check-final.json` |
| Existing HTTP journeys | Service Python, service TypeScript and supplier Python consumers pass with SDK 0.5; [acceptance report](provenance/automated-acceptance/20261112T163249Z-1b749e5f/report.json) |
| UI regressions | Production build, 15 offline UI states and 5 stylesheet assertions, 11 canvas cases and provider checks pass; `ui-offline-final.json`, `canvas-final.json`, `provider-final.json` |
| Independent review | GPT-6 Astra at high effort found six issues; all resolved and independently rechecked. The later local installer correction also passed review; [review report](provenance/sdk05/ASTRA_REVIEW.md) |
| Preservation | **589** historical files unchanged; original checksum entries retained; task ports closed and user-owned 8820 unchanged; `preservation-final.json` |
| Browser acceptance | **Not passed**: Chrome exited during launch before page assertions, axe scans or screenshots. Aggregate acceptance remains failed; cleanup passed. |

The first aggregate attempt was stopped by automatic approval review when the
legacy npm installer attempted registry access despite its offline flag. That
attempt is recorded in `acceptance-auto-review-block.json`. Verification now
extracts the already-hashed, dependency-free tarball using bounded local file
operations, with no npm execution. The revised full run passed its SDK stage,
then encountered the separate Chrome launch failure above. No external package
download or browser result is claimed from the blocked attempt.

The remaining automated verification task is a complete aggregate Chrome run
in an environment where its browser process can launch. It includes the new SDK
language-tab, copy-control and explicit release-selection assertions. Native
Chrome UI checks were performed after the user authorized that route; no Terminal
automation, security-setting changes, or alternative browser was used.

## Local preview

The existing preview on port 8820 belongs to the user and remains unchanged.
To open this increment separately, first choose an unused port, then run:

```sh
.venv/bin/python -B -m studio_lab.server \
  --port 8822 --ui-directory provenance/sdk05/ui --review-fixtures
```

Open `http://127.0.0.1:8822/` and use the process-local synthetic identity codes
printed in that terminal. Omitting `--database` uses a disposable database.
Ctrl-C stops the foreground preview and cleans up its temporary workspace.

The full Chrome acceptance command for this isolated build is:

```sh
.venv/bin/python -B scripts/pilot_acceptance.py \
  --ui-directory provenance/sdk05/ui \
  --build-manifest provenance/sdk05/build-sha256.json \
  --check-redesign --check-apple-polish
```

Historical builds, evidence and SDK archives are retained. Preservation is
checked against `provenance/sdk05/preserved-before-sha256.json`.
