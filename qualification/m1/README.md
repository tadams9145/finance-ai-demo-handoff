# Milestone 1 · Local ACR review in Studio

**Engineering checkpoint, 29 November 2026.** Ecolab selected the existing Studio as its long-term workflow authoring UI. The code-authored ACR example, two read-only fixture products and a provisional scoring run now work locally. The same fictional price discrepancy appears in Studio’s existing Review inbox. Security’s C24 decision is pending. The project lead selected provisional synthetic expectations for this exercise. Finance sign-off on the business rules and answers is pending.

## What to review

1. Open **Review inbox → Preview a fictional ACR packet** in the existing Studio (`#/reviews`). The request shows USD 150.00. The normalized attachment proposes USD 162.00 for the same item. The preview identifies the source field, quotes the attachment at characters 53 through 80, and labels the summary as a draft. Opening it makes zero API calls. The screenshot-equivalent packet is versioned with the UI. [Studio fixture](../../studio-ui/src/fixtures/m1-acr-packet.json)
2. Inspect the unchanged illustrative Python file and the expected declaration. The SDK parses the file without executing author code, verifies its fixture profile, and resolves a nine-step shape with 36 locked entries. It exercises the compiler at the fixed synthetic instant 2026-11-29T12:00:00Z. The terminal branches are compiled. Their durable execution awaits the trusted-services work. [Authoring sample](../../examples/m1-authoring/acr_with_sdk.py) · [Golden declaration](../../examples/m1-authoring/acr.declaration.json)
3. Read the saved scorecard. It records 43/43 exact extraction outcomes and 43/43 provisional disposition/route pairs. The 43 requests cover 15 scenario families. Twenty-one distinct fictional documents have 24 request links because some cases share documents. Forty extractions produced lines. One each produced an explicit empty value, a schema issue and a refusal. [Scorecard](../../provenance/m1-acr/scorecard.json) · [Separate scoring key](oracle/provisional.json)

The broker derives the open-price-change lookup from the first read receipt. Each original case produced two in-memory source receipts. Replaying the reads reused both receipts. The adapter only received approved projected fields and normalized fictional document text. A separate macOS process had its network and file writes disabled, and a probe verified that the actual answer-key file could not be read. Rotating labels in the evaluator preserved canonical model replies and reduced matches to 0/43 for extraction and 31/43 for routing. Changing harness IDs, filenames and case order preserved all 43 responses and scores under independently remapped labels. The optional evidence output includes 86 source references and 43 model observations with their field paths, source editions and digests. Provider usage is recorded as unavailable.

## Scope and owners

| Plan items | Implemented in this checkpoint | Required before acceptance |
| --- | --- | --- |
| M1-01 · Package identity | Local workspace mappings, Finance’s SDK dependency correction, offline client rebuilds, clean installed consumers, local toolchain record | Release Engineering confirms the approved toolchain and disposition of the inherited Ruff findings for distribution. |
| M1-02 · Static authoring | Exact 766-byte declaration, dependency resolution, ordered branches, simulated fixture attestation, draft status for equivalent source changes | The fixture registry uses test trust material. Security and Release Engineering own release signing and independent publication. |
| M1-03 · Corpus and scoring | Generated inputs, independent provisional answer file, exact decimal and multi-line comparisons, missing-label rejection and two contamination controls | Finance process owner signs the rules, case labels and threshold under ADR-008/009. The source is normalized generated text. OCR, real model quality and real attachments have no measured result here. |
| M1-04 · Two closed reads | Scoped fixture admission, receipt-bound dependent read, freshness, replay, revocation, restricted source failures and indeterminate-outcome reconciliation | Name the C24 owner and approve worker identity, service grants, durable intent and observation ownership. The broker here has in-process, in-memory state. |
| M1-05 · Security donor | DEV is the candidate ancestry. The dependency-mapping correction was selected separately. | Independent AT-09/10/12 evidence and Security/repository-owner disposition. Original AT-12 requires separately authorized peer-branch qualification. SEC adoption remains blocked. |
| M1-06 · Scripted model | Typed extraction, bound source spans, model/prompt/schema metadata, bounded draft/fallback tests and explicit unavailable metering | Approved gateway contract, durable observations, human-wait metering and field-exit policy. |
| M1-07/08 · Rules and reviewer commands | An unsigned screening example calculates provisional outcomes for the scorer. Document provenance can escalate a fictional case for review. | Security and Finance designate writers for findings, routes and decisions. Finance signs rule semantics. Then qualify independent review, supersession, restart and replay. |
| M1-09 · Review packet | One read-only, opt-in example on the existing Review inbox, derived from an evaluated case | Owner-approved packet access, protected return and the normal Finance caller. Selection of Studio for authoring leaves the long-term reviewer surface open under ADR-031. |
| M1-10/11/12 · Runtime, release and acceptance | Static representation of the five verbs and both branches, a fixture execution identity and this local scorecard | Durable approve/return execution, caller pin, quarantine and release passport, independent critical checks, Finance acceptance and the complete normal caller journey. |

C06–C11, C22 and C24 retain the authority hold from the security review. The compile profile and the code exercised by the fixture use separate digest inventories. The scorecard binds both inventories for reproducibility. Release equivalence remains unqualified. M2 will connect the existing visual canvas to the same compilation contract and prove Python/canvas parity. A2A remains a separately gated later release alongside Ecolab’s Azure AI Gateway work. This checkpoint used fictional data, a scripted extractor and local packages.

## Reproduce the checks

Run from the candidate worktree on macOS with the locally cached toolchain. The extraction process fails closed when the sandbox or oracle-read check is unavailable.

```sh
UV_PYTHON_DOWNLOADS=never uv sync --offline --frozen --extra trusted --group dev
.venv/bin/python scripts/security/check_local_dependencies.py
.venv/bin/python -m qualification.m1
.venv/bin/python -m qualification.m1 --include-case-evidence
.venv/bin/python -m pytest -q -rs
.venv/bin/python -m mypy
```

The ordinary scorecard is reproducible. The extended output also contains fresh run-specific opaque intent/receipt values and their own digest. The JSON command exits unsuccessfully if a provisional threshold, replay, label-isolation, remapping or Studio-fixture check fails. The saved JSON is the default output at the code checkpoint.

### Compare the compiler and runtime bindings

From the same macOS worktree and offline environment, run:

```sh
.venv/bin/python -m qualification.m1.bindings
```

The JSON report compares fields from the checked compiler lock with broker descriptors, actual receipts, extraction observations, standalone draft probes and the provisional scorer. Each row carries the original compiler artifact digest and runtime descriptor, key or source file digests. The extraction comparison binds the final cohort case projection to that case’s input, prompt, schema and configuration digests. The summary draft also runs in the preview. The return and fallback probes run directly through the fixture renderer.

`semantic_agreement` applies to an individual field. `reference_agreement` records equal identifiers and links to a separate behavior comparison where available. `representation_only` identifies equivalent field inventories or exit mappings with different encodings. `mismatch` identifies a difference in comparable fields or outputs. `unverified` covers fields without a comparable runtime contract or proof. Presence flags distinguish missing evidence from a value of null. The uncovered compiler pins retain their lock digests. The command exits successfully when it can produce the report, including when it finds mismatches. Missing evidence yields a short diagnostic and a nonzero exit. The release-equivalence verdict remains unqualified.

| Local verification | Result |
| --- | --- |
| Full Python suite | 1,244 passed, 2 skipped, 22 warnings. Both skips require the pinned optional `frontend-design-premium` 1.4.0 audit script. Its calling contract and SHA check remain in the repository. |
| Focused compiler, broker, corpus, scoring, preview, screening and source-guard tests | 121 passed. Included in the full suite. |
| Configured strict mypy | 57 source files passed. |
| Aggregate Ruff | Current and clean DEV each have 17 lint findings at the same paths, lines and rule codes in the three archived `provenance/pilot/handoff/installed_*consumer*.py` scripts. The same six files fail the format check in both trees. The other three are `SDK_HANDOFF.md`, `packages/eva-workflow-sdk/README.md` and `provenance/finance-acr-business/build_finance_desk.executed-r2.py`. |
| TypeScript client | Two clean TypeScript 7.0.2 builds matched all 40 checked-in distribution files. The six shipped JS test files passed 65/65 tests on the rebuilt distribution. A separately installed offline package passed strict consumer type checking and a runtime import. |
| Studio | Production build and 15/15 Node tests passed. Chrome checked the existing route, keyboard interaction, denied detail, normal fixture review controls and zero requests from the preview. The preview fit at 375 px and the scoped automated accessibility check reported zero violations. Browser API responses were mocked. |
| Python consumers | Local SDK, development UI bundle, Finance and fixture packages resolved inside isolated environments. An SDK-only install compiled the exact sample. The full wheel consumer exercised the SDK starter checks and the Finance session/auth boundary. The development package uses the supported staging script to bundle the canonical source and UI. Direct `uv build --all-packages` cannot package its editable directory symlink. |

To rerun just the Studio checks from `studio-ui` with the existing lock and cached npm packages, use the following commands. The browser regression intercepts the built assets and mock APIs in-process.

```sh
npm ci --offline --ignore-scripts --no-audit --no-fund
npm run build
node --test tests/*.test.mjs
STUDIO_BROWSER_EXECUTABLE='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' node tests/review-packet-preview.browser.mjs
```

The independently rebuilt packages contained 42 Studio runtime Python files and ten generated UI/API documentation files. A clean SDK-only environment installed six distributions. The full locked consumer installed 57. Both passed dependency checks. Seven as-built package digests were recorded. [Package checksums](../../provenance/m1-acr/packages.sha256)

## Revisions and reproducibility

| Source or artifact | Exact identity |
| --- | --- |
| Implemented code | `337a9cd42063a41e1dd0e680e2d6987ed5cdb6d9` on `codex/studio-m1-synthetic-20261129` |
| DEV ancestry | `d3d03493765c0dfd57ef550779f1868a6420142c` |
| Paused SEC donor inspected | `efac4ca437dc3404b425fa0f25cd6a95b1844fde` |
| Selected local dependency correction | `daac52b03cebad345b52a8444b48a00f2e590cc7` |
| Polished Studio reference for M2 | `1c38e49343c6ac5d6406209b255b10a0d16d48c7` |
| Trusted core in DEV, candidate and unborn FIX checkout | SHA-256 `43aab9bc1fa3f674d4ed96aa5b0525add9099a77efbcb88fdeb64d928a927012` across 40 identical Python source files |
| Python and uv | CPython 3.12.13 binary `a395f264e5612a2819662ed3e37fd30d39ed61179b98e5f86c3c783a008d8623`, uv 0.11.16 binary `f63ec276fa13f8f392542a334c0f58f36833b24304831e5f4c221e2edf7a16f3` |
| Local Python packages | SDK `0.10.0`, development package `0.10.0`, Finance Desk `0.3.1`, backend fixture `0.1.0`. `uv.lock` SHA-256 `5ab49ba5092c55c1cfe23c4f6d9d47fdf79267370cbc52bcfdc7b8dd52b4a15a` |
| Node and compiler | Node `24.18.1` binary `f480e325ee0ca9cb9eef00b5ca6057a2a104807a1b073f1bc373a55c67facff5`, installed TypeScript `7.0.2` native binary `a82f731365ad69d5c4c15f5e18fba4584bf3b7b839960172a76c3462b5114bf2` |
| JavaScript lock and 40-file distribution | npm lock SHA-256 `621d22c5987f2c05082ef97403ee9e49c077eec741f9682fd502aa07561d3bed`, distribution manifest SHA-256 `cc873aeed94530ac04cc1a0f0c3e7b64d34801a2999ecf4eb30d05c1836f70d2` |
| Golden declaration | SHA-256 `81f1a5c79ac92189078da434d9bc041c6f82ce70b8dac05f663eae8034a9c584` |
| Corpus and scoring key | Corpus SHA-256 `a28b0fa9ca5ca50649355859eb9ff76ec07241622f3acad997e7831a71906fb0`, provisional key SHA-256 `e000d3b6549c0f7d62d0dec2825049d2232affe2a23882cfb797fc775fe0630c` |

The implementation plan, decision register and original workbooks remain available in the parent Ecolab workspace. [Milestone 1 cards](../../../../outputs/ecolab-force-implementation-plan-20261125/backlog/M1-START.md)
