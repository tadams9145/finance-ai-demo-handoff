# Milestone 1 verification · 11 November 2026

**Current SDK 0.5 results:** [SDK05_HANDOFF.md](SDK05_HANDOFF.md) records the
implemented developer experience, installed package checks, Astra review and
remaining Chrome launch gate. The milestone 1 evidence below is historical.

**Follow-up:** [SDK_INDEPENDENT_REVIEW.md](SDK_INDEPENDENT_REVIEW.md) records the
fresh Sol 6.1 review, its fixes and subsequent verification. The results below
describe the pre-review implementation. Current rebuilt packages remain developer
preview 0.2.0 and have updated `artifacts/sdk/SHA256SUMS`; pre-review packages are
retained under `provenance/sdk-independent-review-parent/pre-review-packages/`.

Implemented in the experimental copy. This is author-run verification with isolated
consumer installations and real browser rehearsals. No new independent-agent review
or real-team adoption is claimed. The earlier independent review covers its earlier
Studio version.

## Delivered

- Python SDK 0.2.0 wheel/source distribution and TypeScript client 0.2.0 tarball.
- Shared Python contracts and validator used by the service and SDK; shared
  TypeScript declarations used by the editor and client.
- V1 compatibility plus bounded V2 objects, arrays, optional/nullable values, enums,
  dates, exact decimal strings and explicit nested field mappings.
- Atomic data-only connector registration, portable workflow bundles, conservative
  operation compatibility checks, and local validation/package/test commands.
- Visual preview/import/export, explicit fixture approval, nested mapping and
  readable results/provenance. Import errors retain text and focus the input.
- A separately authored supplier-review workflow, Python application consumer and
  TypeScript consumer; the original service workflow also has a testable bundle.
- Updated `START_STUDIO.md`, `SDK_HANDOFF.md`, `UX-CONTRACT.md` and package documentation.

## Results

| Check | Observed result | Evidence under `provenance/milestone1/` |
|---|---|---|
| Studio/security suite | **137 passed**, including 50 new foundation cases, under the IP/DNS/process guard | `studio-tests.txt` |
| TypeScript client | **7 passed**: path injection, malformed/substituted responses, redirect/error handling, explicit replay, JSON coercion and sensitive error text | `typescript-tests.txt` |
| Original backend | **489 passed**, 22 preexisting LangSmith deprecation warnings | `baseline-tests.txt` |
| Existing visual journeys | **10 passed** against the final default UI build | `existing-browser.txt`, `existing-browser/browser-report.json` |
| Foundation visual journeys | **6 passed**: hostile import, approval, nested mapping/receipt trace, branches/block, portable export/unsaved protection, narrow keyboard flow | `foundation-browser.txt`, `browser/report.json` |
| Browser boundaries | Zero external page requests and page errors. Zero axe violations in four existing states and two new import states | Both browser reports; screenshots alongside them |
| Python package consumption | Installed wheel in an isolated environment; authored/validated supplier bundle with no Studio or LangGraph installed | `installed-consumers.json` |
| TypeScript package consumption | Installed tarball in a disposable application; completed a loopback run, traced result → source receipt and explicitly replayed the request | `installed-consumers.json` |
| Developer demos | Service bundle: 3 scenarios. Supplier bundle: 4 scenarios. SDK-only author/consumer rehearsal and original SDK rehearsal passed with zero guarded attempts | `service-bundle.json`, `supplier-bundle.json`, `foundation-demo.json`, `studio-demo.json` |
| CLI | Installed `eva-workflow validate` accepted the supplier bundle and reported that it did not execute it. Pack/compare and failure behavior also have tests | `cli-validate.json`, `studio-tests.txt` |
| Types/style/build | Strict mypy passed for **20 source/example files**; Ruff, formatting, TypeScript, Vite and strict UI audit passed | `mypy.txt`, `ruff.txt`, `format.txt`, `ui-build.txt`, `ui-audit.json` |
| DSR/ACR | DSR: **USD 97.50**. ACR: **USD 12.00, review pending**. Stale DSR: **stale_source**, no result | `dsr.txt`, `acr.txt`, `dsr-stale.txt` |
| Original release/preservation | **94 release inputs match**. All **105 original files** and **105 copied baseline files** match; original Git status unchanged | `release.txt`, `preservation.json` |
| Built artifact integrity | Five default served UI files match the reviewed build. Eight SDK wheel source/type-marker files match source; TypeScript tarball matches its build | `default-and-package-integrity.json`, `ui-build-sha256.json` |

## Security and failure behavior

New tests cover duplicate JSON keys, non-finite and oversized values, excessive
schema nesting, unknown/executable/credential fields, bundle tampering, import
conflicts and atomicity, approval bypass, workspace separation, incompatible or
absent nested fields, immutable releases, operation revocation and legacy V1 records.
Execution independently checks mapped source declarations/types; a simulated failure
of admission validation still blocks an undeclared nested path without publishing a
result. Existing AI-draft authority checks remain covered.

Development checks caught and fixed TypeScript's silent non-finite-to-null JSON
coercion and forwarding of transport-supplied error text. Other final checks ensure
connector response IDs cannot redirect fixture approvals, built-in test fixtures
cannot silently substitute for a different bundled operation, and typed authoring
examples themselves pass mypy. Expected/actual comparison payloads are omitted from
failed rehearsal diagnostics.

The frontend retains the project's palette, layout, shared controls and feedback
patterns. The new import dialog uses the shared owners, including a label-associated
textarea, error focus, keyboard close/focus restoration and a narrow layout. No
design-token change was required.

## Process and scope

Review servers used foreground managed sessions on `127.0.0.1:8788`, with temporary
workspaces, from the experiment directory. They were stopped normally and port 8788
was verified closed. The preexisting user server on port 8787 (PID 25080) was preserved;
its Python process still holds older loaded code. Start a fresh server using the
updated handoff to use the new backend. Earlier hashed UI assets remain available
for the already-open page. No operating-system persistence was created.

All package preparation used existing offline caches. Application rehearsals were
in-process or loopback-only. No cloud services, credentials, real data, external
models, telemetry uploads, source writes, commits, pushes or deployments were used.

The SDK remains a developer preview. Connector extensions are synthetic fixture
contracts, not live adapters or arbitrary code plugins. Identity is synthetic;
durable recovery, enterprise approvals, live integration qualification and business
acceptance remain outside milestone 1. Bundle/receipt digests are consistency checks,
not signatures or protection against a privileged database administrator.

`artifacts/sdk/SHA256SUMS` identifies the delivered packages.
`provenance/milestone1/source-sha256.json` records the implementation snapshot;
`artifact-sha256.json` records verification and package evidence without hashing itself.
