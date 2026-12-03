# Independent SDK and developer handoff review

11 November 2026 · EVA Workflow Studio lab · SDK 0.2.0 developer preview

## Handoff-only rehearsal

I used `START_STUDIO.md` and `SDK_HANDOFF.md` before inspecting implementation. The offline setup worked from the workstation’s existing uv and npm caches. The documented package check installed the Python wheel and TypeScript tarball in separate disposable projects. The Python wheel validated a four-scenario supplier bundle without a Studio installation. The installed TypeScript consumer imported, approved, published and ran the supplier workflow, traced its saved packet to a source receipt, and replayed the request on a disposable loopback workspace.

The guarded Studio demo passed both branches, the stale case, receipt tracing and replay. The foundation demo passed four cases and produced a review-pending packet with supplier receipt lineage. The developer runner passed all three service and all four supplier scenarios. The public SDK bundle builder reproduced supplier bundle digest `ac91ba5d3cdc87442a3d2c06d87a9225d2ca35bdcfd84fdbf6b6a81a8c2e3b08`; `eva-workflow validate` reported two operations, four tests and `executed: false`. All guarded demos reported zero forbidden attempts.

I used the documented dictionary client against a fresh Studio to follow `run_feba157f5c724657b57fd80d` through its saved result, scripted model and source receipts. The IDs were `rcp_a210f69916a343f8957af188`, `rcp_d41263dfe24742ebbc9b81db` and `rcp_17ef3b3a318d44bfb5f271c8`. `run_b4ff761a182a4798999c4da8` returned `stale_source`, a 26-hour case against a 24-hour limit, zero receipts and no result. I used the public SDK and did not inspect the database or ask the implementation author for help. I recorded these observations before opening the source.

The two documented browser rehearsals passed 10 existing and six foundation journeys on separate fresh workspaces. The foundation script used its historical output location even when given a temporary output directory. Its two screenshots and report still match all three pre-review SHA-256 hashes. The script now supports `STUDIO_BROWSER_OUTPUT_DIR`, which the post-fix browser checks used to preserve evidence from both passes. The handoff now includes a complete typed trace and blocked-run example and identifies which installed consumer each command checks. [First-pass notes and browser reports](provenance/sdk-independent-review/)

## Findings and fixes

| Finding reproduced before the fix | Correction and regression evidence |
|---|---|
| Python single registration accepted an unrelated operation ID and an already-approved state in a successful response. A caller using the returned ID for the next step could approve the wrong fixture. Approval also accepted a response that still said `draft`. | Registration checks the requested ID, draft state and operation shape. Approval checks the requested ID, approved state and operation shape. Tests substitute identifiers and approval states and inject an undeclared credential marker. |
| Both Python run entry points accepted another input set under the requested release. Legacy reads also accepted inconsistent run state and payloads with mismatched receipt digests. TypeScript accepted an array-valued status and could accept a receipt without verified integrity. | Python dictionary and typed methods share validation for run state, receipt IDs and payload digests. Both SDKs compare returned inputs with the request and preserve the replay key on ambiguous failure. TypeScript validates run and receipt state and required evidence fields. Tests substitute inputs, run IDs, receipts and states. Synthetic markers stay out of exception messages; the Python validation exception does not retain the underlying validation exception as its context. |
| TypeScript serialized a bundle before checking its contents. A fixture value of `NaN` reached the transport as `null`. | Import checks the bundle before serialization. Plain-data checks also refuse accessors and array `toJSON` hooks. Tests cover non-finite values, custom serialization, getters and zero transport calls. |
| A synthetic workspace without preseeded operations could register a connector operation named `case.lookup.v1`, the name reserved for a built-in fixture. The connector endpoint returned 201. | Both single and pack registration reserve built-in IDs in every workspace. The regression tests an unseeded workspace and checks that a mixed pack leaves the catalog empty after rejection. |
| Python distinguished `1` from `1.0` in number enums and fixture keys. JavaScript serializes both as `1`, so equivalent inputs could fail validation or select no fixture. | Number enum, fixture, scenario and replay comparisons treat equal JSON numbers consistently. Booleans remain distinct, number bounds are enforced, integer fields still require integers and exact decimals remain strings. Equivalent fixture cases are rejected as duplicates. Stored digest encoding stays intact. A regression follows numeric input through fixture dispatch, receipt verification and replay. |

I also checked bundle digest and operation-set validation, duplicate and reserved JSON keys, schema depth and size checks, registration/import atomicity, separation of import and approval, workspace scope, pinned releases, nested mapping admission and execution, and the scripted model’s inability to drive operations or conditions. These checks use local fixtures and a Python audit guard. They exercise declared boundaries without external endpoints or credentials. [Pre-fix observations and reproduction commands](provenance/sdk-independent-review/pre-fix-observations.txt)

## Post-fix verification

Run these commands from the `eva-workflow-studio-lab` experiment after the offline setup in the handoff.

```sh
uv run --offline --frozen --extra trusted pytest -q studio_tests
uv run --offline --frozen --extra trusted mypy studio_lab packages/eva-workflow-sdk/src examples/supplier_review
uv run --offline --frozen --extra trusted ruff check studio_lab studio_tests scripts packages/eva-workflow-sdk/src examples/supplier_review
uv run --offline --frozen --extra trusted ruff format --check studio_lab studio_tests packages/eva-workflow-sdk/src examples/supplier_review
studio-ui/node_modules/.bin/tsc -p packages/eva-workflow-client/tsconfig.json
node --test packages/eva-workflow-client/client.test.mjs
uv run --offline --frozen --extra trusted python -m studio_lab.developer examples/service_brief.bundle.json
uv run --offline --frozen --extra trusted python -m studio_lab.developer examples/supplier_review/workflow.bundle.json
uv run --offline --frozen --extra trusted python scripts/verify_preservation.py
uv run --offline --frozen --extra trusted python qualification/release.py
```

The guarded Studio suite passed **148 tests**, including the 11 independent SDK regression cases. TypeScript passed **10 tests**. Mypy passed on 20 source and example files. Ruff and formatting checks passed. Post-fix browser rehearsals passed **10 existing journeys and six foundation journeys**. The preservation check matched **105 original files and 105 copied baseline files**, with the original checkout’s Git status unchanged. The qualification verifier matched **94** local release inputs. Separate baseline verification passed **489 tests** with 22 existing deprecation warnings.

I installed the rebuilt Python wheel from the offline cache in a new Python 3.12 environment, added `httpx==0.28.1` as the caller’s transport and ran the handoff example outside the project with Python isolated mode. The package loaded from that environment. Studio, FastAPI, LangGraph and EVA Force were absent from the consumer environment. On a fresh runtime it published, ran, verified the three receipts below, and replayed the same key to recover the same run ID. The client made nine connections to `127.0.0.1:8789` and the audit recorded zero forbidden attempts. [Installed-wheel output](provenance/sdk-independent-review/installed-python-wheel.json)

| Operation | Receipt | Invocation | Content SHA-256 |
|---|---|---|---|
| `publish` | `rcp_99fe50b3f2bb432bba664b16` | `inv_f574fe7a6aae40d1b607e1aa` | `c77750a0cd8eec0b7822b046fa7523af0179a56cc263f56aa5f7ae18dc91cdcb` |
| `model.summary.v1` | `rcp_bc86cc61aff943b395dabc03` | `inv_9ee930e97b8f4aff84b3c819` | `d8b15bc99133171e475df8d306181b76c9cbc37770c2f49422b1b2e647dcc861` |
| `case.lookup.v1` | `rcp_12b9b005dee34479937bd70b` | `inv_558b6f632d4e437a90d2ae36` | `f9335252a936a2016c173b0336635a32604e51b66e618ade42a9391ef46b0c44` |

The wheel SHA-256 was `0a10b6c96daaa3d66526f26541d583232271714c9189e191a71306179a54b7ac`. The typed result for `run_c6d5de82d4b34e5fa3a41ecc` remained review-pending. Blocked run `run_e03c619a88ac40fa916424ba` returned `stale_source`, 26 hours against 24, zero receipts and no result. The rebuilt TypeScript tarball separately passed its installed consumer’s loopback run, trace and replay. Package integrity and post-fix browser reports are in [`provenance/sdk-independent-review-parent/`](provenance/sdk-independent-review-parent/).

For the preserved financial fixture I ran `qualification/demo.py` with `dsr --inspect`, `acr --inspect` and `dsr-stale --inspect`. DSR completed at USD 97.50 with verified `dsr.read.v1` evidence. ACR completed at USD 12.00 with approval pending and verified `acr.read.v1` evidence. Stale DSR was blocked as `insufficient_evidence` / `stale_source`. It retained one unused receipt at 93,600 seconds against the 86,400-second limit and published no result. Those observations describe the preserved financial fixture. Studio has separate generic runs and evidence.

## Process and scope

I started disposable servers from `/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab` with `uv run --offline --frozen --extra trusted python -m studio_lab.server --port 8788 --ui-directory "$studio_review_ui"` for the handoff and with port `8789` for the installed-wheel check. Both were foreground sessions bound to `127.0.0.1`. I stopped each and verified its listening port closed. The existing service on 8787, PID 25080, was left running. Package installation used offline caches. All run data were fictional. The rehearsal made no external source writes, service calls, model calls, telemetry uploads, credential lookups or OS persistence changes.

This review qualifies the local developer preview and handoff. Extensions are bounded data-only fixtures, identity is a synthetic session, and digests provide consistency checks. The Python client recomputes receipt payload digests. The TypeScript client validates the receipt’s response shape and reported integrity. Enterprise authorization, real connectors, model quality, recovery and approval workflows, and Finance acceptance require their own evidence.
