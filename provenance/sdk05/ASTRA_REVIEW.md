# SDK 0.5 independent review

Reviewer: GPT-6 Astra, high effort. Date: 2026-11-12.
Baseline: `ed4e8f8`; reviewed the SDK 0.5 working tree, including new files and
generated client distribution. No competing implementation edits were made.
The findings below describe the source before remediation. All six findings
were corrected and independently rechecked; closure evidence appears below.

## Findings

### F1 — P2: The generated TypeScript starter never opens a session

Location: `packages/eva-workflow-sdk/src/eva_workflow_sdk/templates/human-review/consumer.mts:10`.

The scaffold constructs `new Client(transport)` and immediately calls
`submitRun` or `inspect`. The TypeScript constructor does not establish a
session; `await studio.connect()` is required. Consequently both TypeScript
commands documented in the starter README fail with `401 session_expired`
against a fresh Studio, before performing their intended operation.

Reproduction: execute the actual starter consumer source with its package
import resolved to the built SDK, an injected fetch returning the Studio
unauthenticated response, and `inspect run_aaaaaaaaaaaaaaaaaaaaaaaa` arguments.
The observed sole request was `/api/runs/run_aaaaaaaaaaaaaaaaaaaaaaaa`, with
an empty CSRF header and no cookie; no `/api/session` request occurred.
The resulting error code was `session_expired`.

Fix: connect before either action. Verify the installed scaffold consumer,
not only the separately generated Studio snippets, for submit and inspect.

### F2 — P2: Python transport timeout does not bound request duration

Location: `packages/eva-workflow-sdk/src/eva_workflow_sdk/transports.py:109`–`113`.

Passing `timeout` to `HTTPConnection` establishes a socket inactivity timeout.
The subsequent header and body reads have no total deadline. A response that
continues supplying bytes just before each socket timeout can keep the call
running far beyond the configured budget. This also holds the transport lock
and the asynchronous client's outstanding worker, delaying closure. The
documented claim that an in-flight synchronous call is bounded by the
transport timeout and the requested explicit deadline are therefore unmet.

Reproduction used a local AF_UNIX socket pair, actual `http.client` response
parsing, and a writer thread; no TCP socket, listener, or service was created.
The connection socket had a 0.03-second timeout. The peer supplied valid
headers and one byte of `{"csrf":"valid"}` every 0.01 seconds. The SDK
successfully returned after 0.224 seconds instead of timing out.

Fix: enforce a total monotonic deadline through connection, headers, and body
consumption, with safe closure and no retry. Test a trickling response as well
as a completely stalled response.

### F3 — P2: New Python response annotations reject existing valid keys

Location: `packages/eva-workflow-sdk/src/eva_workflow_sdk/response_models.py:29`–`44`
and `client.py:catalog`.

The new closed TypedDict return annotations omit fields that the API returns:
`ReleaseResponse` omits `created_at` and `material`; `HistoryResponse` omits
`version`, `created_at`, and `reason`; `ImportPreviewResponse` omits `tests`.
`catalog()` returns `OperationResponse` although catalog entries also contain
`request_schema`, `response_schema`, and `endpoint`. Valid dictionary access
that previously type-checked now fails for SDK consumers, undermining the
promised dictionary-compatible migration and type parity.

Reproduction: strict mypy against small consumer functions reported invalid
TypedDict keys for `client.publish("workflow", 1)["created_at"]`,
`client.history()[0]["version"]`, and
`client.preview_import(document)["tests"]`. The corresponding fields are
explicitly returned in `studio_lab/runtime.py` and `studio_lab/api.py`.

Fix: audit complete public response envelopes, distinguish catalog records
from operation registration records, and type-check representative consumer
accesses rather than only implementation modules.

### F4 — P2: Malformed identity acknowledgements escape structured errors

Location: `packages/eva-workflow-sdk/src/eva_workflow_sdk/client.py:439`
(original line; `sign_in_fixture`).

After a successful identity POST, the response CSRF string is checked using
the request identifier helper. Invalid strings raise raw `ValueError`, which
the mutation wrapper does not convert. The identity/session cookie may already
have changed, yet callers receive neither `StudioRequestError` nor an unknown
write outcome and their normal SDK error handler is bypassed.

Reproduction: an in-memory transport returns a valid session followed by
HTTP 200 with `{"csrf":"bad token"}` for identity sign-in.
`Client(transport).sign_in_fixture(...)` raises `ValueError`, with no
`outcome`, rather than `StudioRequestError(outcome="unknown")`.

Fix: validate this acknowledgement as response data and preserve the unknown
write classification. Cover the asynchronous wrapper too.

### F5 — P2: Python erases known transport `not_sent` outcomes

Location: `packages/eva-workflow-sdk/src/eva_workflow_sdk/client.py:_call`
(original broad `except Exception` surrounding `transport.request`).

The Python client swallows the SDK-owned `StudioRequestError` raised by a
closed directly supplied `LoopbackTransport`. Its known `client_closed` /
`not_sent` disposition becomes `transport_error` / `unknown`. The transport
has definitively refused to send anything, so this incorrectly invokes
uncertain-write handling and differs from the TypeScript client.

Reproduction: after a valid session, make the injected transport raise
`StudioRequestError(..., code="client_closed", outcome="not_sent")` on
`submit_run`. The observed public error was
`transport_error unknown request-123`.

Fix: preserve a safe, bounded known-not-sent disposition without surfacing
arbitrary transport exception text. Keep truly dispatched failures unknown.

### F6 — P3: Build source manifest omits the shipped `.mts` starter

Location: `scripts/build_sdk.py:70` (original suffix allowlist).

The core source fingerprint loop included `.mjs` but not `.mts`. The shipped
`consumer.mts` was therefore absent from `build-manifest.json.sources`, even
though the wheel included it. Artifact hashing still detects archive changes,
but the promised source manifest does not identify this consumer's source.

Fix: include `.mts` and verify the final rebuilt artifact manifest contains
the starter's actual digest. Root has already added the suffix during review;
final artifact verification remains outstanding at this checkpoint.

## Scope and verification

Reviewed Python package isolation, sync/async clients, cookie scope and
lifecycle, structured errors, mutation snapshots, workflow type generation,
bundle diff, CLI and starter, reusable review testkit, and observation helpers;
TypeScript transport, endpoint/type coverage, JSON canonicalization and digest
validation, review timestamp checks, watch and trace; optional runtime
packaging, strict JSON boundary, developer server cleanup, Studio snippets and
release selection; build and installed-package verification scripts and the
migration documentation. Also inspected the incremental browser acceptance
assertions without executing a browser.

Independent executions:

- Guarded SDK 0.5 Python tests: **39 passed** (`test_sdk05_python.py`,
  `test_sdk05_codegen.py`, `test_sdk05_cli.py`; bytecode and pytest cache disabled).
- Built TypeScript client tests: **31 passed**.
- In-memory reproductions for F1, F4, and F5; strict consumer mypy reproduction
  for F3; local IPC deadline reproduction for F2.

The existing aggregate suite, package installation acceptance, numeric parity
corpus, UI build, and browser acceptance are owned by integration and are not
claimed as independently rerun here. No browser verification, screenshot,
external provider, real integration, or live service was used by this review.
Existing databases, reference fixture, historical artifacts, and the user's
port 8820 service were not touched.

## Readiness and remaining gaps

No P0/P1 security defect or server-side authorization/approval bypass was found
in the reviewed change. Server permissions, independent review, immutable
releases, exact proposal/result checks, stale/expiry enforcement, and explicit
idempotent replay remain owned by the existing authoritative runtime.

At the initial checkpoint, readiness was pending remediation of F1–F5 and
rebuilt artifact evidence for F6. The most consequential uncovered tests were
the installed starter TypeScript consumer and a true whole-request Python
deadline; those gaps are now covered, as recorded below.

The documented Node raw-number-token requirement, `json()`-only transport
limitation, Python dictionary return style, approximation of some generated
types, and inability to undo an already dispatched write are intentional
preview boundaries, not findings. Receipt hashes are content-consistency
checks rather than approval signatures; this review does not attribute a
stronger security guarantee to them.

## Focused remediation recheck — closed

All findings are **resolved** in the reviewed source and final candidate
`provenance/sdk05/packages-r2`. No residual correctness or security finding
was identified in the focused recheck.

| Finding | Independent closure evidence |
| --- | --- |
| F1 | Ran both branches of the actual corrected `.mts` scaffold in memory, using Node's type stripping and a fake fetch. Inspect requested `/api/session` then the run; submit requested `/api/session`, `/api/submissions`, then the run. Both exited 0 and subsequent requests carried the session cookie and matching CSRF. |
| F2 | Reviewed the monotonic deadline, bounded lock wait, numeric-loopback connection, request-scoped timer/socket shutdown, response/connection closure, and timer cancellation/join. Guarded header/body trickle regressions pass. An additional independent socket-pair sequence on the same transport timed out a trickled header, succeeded normally, then timed out a trickled body; all sockets were closed and the live-thread set returned to its baseline. |
| F3 | Complete response fields and separate `CatalogResponse` are exposed by sync/async clients and public exports. Independently ran strict mypy on `studio_tests/sdk05_consumer_typing.py`: no issues. |
| F4 | Guarded malformed-sign-in regressions for absent, incorrectly typed, and invalid-string CSRF values pass; failures remain bounded `StudioRequestError` with unknown disposition. Async delegates to the corrected common response path. |
| F5 | Guarded tests confirm a directly supplied closed transport remains `client_closed` / `not_sent`, retains the run key, and does not send a second HTTP request. Arbitrary exception text is not echoed. |
| F6 | Independently verified the final r2 manifest contains the `.mts` starter path and its SHA-256 matches current source. |

The focused Python suite now passes **46 tests**. Independently compared six
corrected core wheel payloads against current source: transport, sync client,
async client, response annotations, and both starter consumers all match.

Integration's final evidence was inspected, not rerun as this reviewer:
`package-check-final.json` records isolated core installation, both generated
type languages, ten Studio snippets, all five review exercises, installed
Python/async-Python/TypeScript clients, both actual scaffold consumers, and a
released loopback port. Integration additionally reported the complete
guarded suite at 298 tests, TypeScript at 31 tests, strict mypy at 37 source
files, and clean lint/format/UI typecheck results. Those are integration
results, distinct from the independent checks above.

Independent review disposition: **ready for the synthetic developer preview
within the documented product boundaries**. No new browser verification is
claimed; root retains ownership of final acceptance and preservation checks.

## Late offline acceptance installer review

Independently reviewed the subsequent local-only harness changes in
`scripts/offline_packages.py`, `scripts/pilot_http_sdk_check.py`, and
`scripts/pilot_acceptance.py`, plus the builder's restriction of artifact
checksums to actual package archives. No additional finding was identified
within the helper's intended use in a fresh disposable consumer directory.

The TypeScript installer now reads the supplied tarball directly. It invokes
no package manager, subprocess, dependency resolver, or network operation.
It validates archive layout, member type/count/declared size, duplicate file
paths, package identity/version, and absence of declared dependencies before
creating the destination; links and traversal paths are rejected. Installation
uses exclusive creation and refuses an existing package directory. The caller
continues to verify the archive checksum first. The new helper is included in
acceptance source fingerprints, and npm is no longer an acceptance prerequisite.

Independent verification:

- **30 tests passed** across the guarded offline-installer and existing pilot
  acceptance suites, with pytest cache and bytecode output disabled.
- Installed the actual final TypeScript tarball into a fresh temporary
  directory under `offline_guard`; no forbidden attempt occurred, and its
  `dist/index.js` matched the reviewed built source bytes.
- Independently compared all **five final package archives** in
  `provenance/sdk05/packages-final` with the reviewed/tested r2 archives:
  every archive was byte-identical.

Root reported that automatic approval review rejected an earlier final pilot
attempt after the old npm-based installer attempted registry access. This
review does not reinterpret that attempt as a pass. The correction removes
the npm execution entirely; it does not bypass registry or loopback access
restrictions. No new browser acceptance, screenshot, live service, or IP
listener was run by this reviewer. Any final browser acceptance remains a
separate integration result, subject to the environment's access controls.
