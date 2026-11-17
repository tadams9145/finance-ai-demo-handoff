# Custom logic implementation progress

Branch codex/custom-logic-complete in the new custom-logic-complete worktree from develop 1a256c1. Scope includes C0–C3 and offline P1–P5. Existing accepted Desk 0.3.1 and SDK/runtime 0.9.0 artifacts, workflows, drafts and services remain owned by their existing checkouts.

| Stage | Delivered in the implementation branch | Qualification |
| --- | --- | --- |
| C0 | Coordinated 0.10.0 SDK/runtime, workflow 4, bundle/release/manifest 2, bounded wire and permissions | Frozen contract and original Finance digests verified |
| C1 | In-context formulas, table, examples, explanations, private rule and independent review | Engine, authoring APIs and installed HTTP passed. Actual browser authoring remains open |
| C2 | Immutable private/shared pins, two workflows, version adoption, fenced recovery and read-only evidence | Installed 60 → 45 target upgrade; authored examples, historical reads and recovery tested |
| C3 | Generated Python and TypeScript projects, Workbench, packages and offline docs | See archive/consumer evidence and final snapshot below |
| P1 | Bounded collections, exact grouped line totals, structured document completeness and pinned lookup data | Engine and reviewed child scenarios exercised |
| P2 | Typed child calls, transitive releases, isolated review/evidence, durable wait and reconciliation | Two independent parents exercised the same collection+review child |
| P3 | Mapped CSV/JSON decision tables and single supported spreadsheet formulas | Source conversion, provenance, unsupported constructs and expectations tested |
| P4 | Provider-neutral deterministic proposal fixture; explicit diff/test/adoption | Offline fixtures and source/SSR checks. Genuine model quality and browser interactions unmeasured |
| P5 | Restricted signed-i32 Wasm, typed local ledger adapter and original-intent recovery | Actual helper/installed service tested. Scope is the narrow verified module profile |

The lead owns this log, shared contract, package metadata and packaging. Engine owns flat studio_lab/logic_engine*.py and its new tests. Python owns SDK src and README including templates. TypeScript owns npm client src/README and new tests. Runtime owns remaining studio_lab modules except __init__. Studio owns studio-ui/src, DESIGN and UX-CONTRACT. Consumer owns examples/custom_logic, scripts/custom_logic_* and consumer evidence. Lead commits integrated checkpoints. Human CL-T25 requires an unfamiliar participant. CUA/Browserapp availability must be verified separately for browser qualification.

## Foundation checkpoint

1199764 recorded the first shared contract. 961432d coordinated 0.10.0 package metadata, corrected the output declaration/expression keys, and fixed request envelopes and current fixture grants. Five Sol implementation owners are active. Consumer verification follows when a writer slot opens. The lead reserves new logic_assistance.py, logic_assistance_api.py and test_logic_assistance.py for the P3/P4 draft-only backend. Explicit runtime/UI integration remains with their original owners.

Source verification environment: worktree-local .venv created without ensurepip; copied original installed dependency site-packages and redirected the two copied editable path files to this worktree's src and packages/eva-workflow-sdk/src. Verified interpreter prefix and all three imported project module paths are local. Worktree UI dependencies copied independently; TypeScript 7.0.2. Root independently recorded accepted Finance contract bytes SHA-256 131c41512a15e8751925b4f749efef672c6dac226a1bb0dc9bf0aa3865f24c20 and release material 42ee3f2af2d104284510806059e4cd4a747595c9d9da73c607f138c033ce1037. No owned service has run.

## Historical executable source checkpoint

| Stage | Implemented at this checkpoint | Verification obtained | Open |
| --- | --- | --- | --- |
| C1 | real AST authoring components, deterministic engine, qualification + durable dispatch | Studio constructor compiled to data, all support rows passed, unseen age 50 standard/10. Real FastAPI handlers via TestClient, SQLite pause/approve and separate rejection | Final rendered authoring/installed HTTP |
| C2 | server-only private/shared gate, stable same-content promotion to v1, v2 adoption, pins, fenced pure recovery, retained evidence | Runtime tests exercise two callers, changed age 50 outcome, four interruption windows and Division with no candidate. Independent observer inaccessible private source, retained review readable with interpreter disabled | Final packaged restart, authorization/negative cases |
| C3 | Python + TypeScript v2 contract/manifest validation, APIs and codegen | 82 focused Python and 61 TypeScript source tests. Preserved backend 599 passed; independent root 73 focused passed; full Studio source suite 466 passed at this snapshot. Legacy Finance bytes match | Final clean package, actual HTTP clients/workbench |
| P1 | bounded collection mapping, filtering, exact grouped totals, typed lookup, missing IDs | 50 core+collection tests include line rounding, empty/duplicate/missing behavior and completeness | Final UI, compatibility/packaged scenarios |
| P2 | nested pinned child record and parent/child SDK contract | 16 Python contract/dependency tests; working on scheduler and current grants | Full lifecycle/review/recovery and installed checks |
| P3/P4 | bounded import converter and explicit offline proposal provider with review/test UI in development | Pending integration qualification | API/Studio/full round trip |
| P5 | typed pinned extension contract, restricted i32 WebAssembly helper, synthetic service ledger | 10 negative/ledger source tests plus five actual local Node helper behaviors outside the subprocess-free suite | Runtime/installed workflow/uncertain-write reconciliation |

Source commits a19d6a8 (Python), 7707ddc (engine+collections), 4cac4db (TypeScript), 4fa2ee7 and f83d521 (runtime/routes). b078bd9 pins child and extension interfaces. Environments were offline and all temporary databases isolated. No preview service started by the lead. Sol consumer owner now verifies generated installed consumers in a separate project. Browserapp/CUA tool discovery returned no supported control surface. CL-T25 has no participant.

## Installed candidate and independent review checkpoint

At 731cbdb the compiled 0.10.0 TypeScript package entry points are present. Candidate r1's physically installed Python/TypeScript consumers passed all 14 generated projects (seven synthetic workflows in two languages), including approval/rejection, original request recovery, Division, child, Wasm and service reconciliation. See provenance/custom-logic/consumer-candidate-installed.json. The owned 18876 loopback listener was closed. Candidate bytes precede fixes below.

Independent Astra High review is in progress. It identified incomplete proposal diffs, destructive output conversion, unresolved ancestors after a child's service reconciliation, missing audit reasons when importing multiple versions, focus transfer after deleting a row, and incompatible spreadsheet text comparisons. Root review also identified formula text loss on builder switch and private cached-result revocation. Owners are fixing these with focused tests. A real listener applies an extra legacy 64 KiB limit before ASGI; the limits owner is correcting route-sensitive framing and testing actual HTTP independently. Active owners resumed after a session refresh. A final build, rerun of exact installed projects, retained-byte inspection and independent re-review remain pending.

## Acceptance evidence by case

The qualification levels below distinguish executable source, actual HTTP, installed projects and rendered interaction. The loopback artifact rehearsal stores exact request/release identity and individual project file hashes in the consumer evidence. Full boundary figures are in provenance/custom-logic/limits-http.json.

| Case | Observed evidence | Qualification |
| --- | --- | --- |
| CL-T01 visual authoring | Studio creates the rule through named formula/table controls; compiled support constructor executed successfully on unseen age 50. Static-render/helper assertions cover editor surfaces. | Source/component; actual click/keyboard journey open |
| CL-T02 types | Engine and SDK tests cover invalid keys, bool-as-integer, required/nullable/missing, explicit guard, numeric wire formats, empty arrays and strings. | Source |
| CL-T03 exact arithmetic | Positive/negative ties, near ties, repetition, numerical vs wire equality, scale zero, negative zero, bounded inputs/intermediates and overflows checked by engine and root. | Source; installed Division |
| CL-T04 lazy guards | Guarded division produces a declared outcome on zero; unguarded exact division fails with clause identity. Unmatched table outputs remain unexecuted. | Source and installed guarded/unguarded projects |
| CL-T05 table | Covered all five support rows and Otherwise, overlap/equal outputs, unreachable rows, permitted inconclusive analysis, reordered results and selected output. Unrelated opaque predicate cannot conceal a proven overlap. | Source and installed support |
| CL-T06 expectations | Three distinct expectation forms. Stable case changes require explicit reasons; changed rules initially fail old expectations. R4 checks imported same-ID versions, full transition history and atomic rollback. | Source/API and installed upgrade |
| CL-T07 revisions | Stale saved revision/digest rejected, qualification pinned to the tested revision, editor keeps local drafts. | API and source/SSR; rendered focus and response timing open |
| CL-T08 limits | API listener accepts/rejects exactly at/over 64 KiB, 512 KiB, 2 MiB and 16 MiB, including bounded chunked requests. 88,467-byte fixed-length save, export/import/re-export. Canonical definition 256 KiB and batch 1 MiB boundaries, exact aggregate 8 MiB bundle/release, 256 KiB manifest, depth/rows/cases/operations limits separately tested. | Actual loopback raw limits; aggregate maximum via SDK, no claim of an 8 MiB HTTP round trip |
| CL-T09 authority | Independent reviewer/reason/exact publication and rejection; no candidate following Division failure. Transitive AI result cannot control an operation, review or branch. | Source/API and installed HTTP |
| CL-T10 sharing | Same-content private grant promotion preserves v1. Two workflows use shared v1; previously published private release stays frozen. | Runtime and installed HTTP |
| CL-T11 adoption | Intake explicitly adopts v2 target 45; reassignment remains v1. Old intake history reopens with its original ID. | Runtime and installed HTTP; picker rendering open |
| CL-T12 pin integrity | Strict data-only Python/TS pin, graph, bundle, release, transitive dependency and generated manifest validation including altered bodies/missing/extra entries. Legacy Finance contract retained. | Both SDKs plus cross-language exchange |
| CL-T13 restart | Four evaluation transaction interruption windows, epoch fencing, retained receipts; effectful unknown dispatch and child recovery use separate states. | Runtime; installed service lost-ack |
| CL-T14 uncertain writes | Source test loses acknowledgements after committed save/publish/decision; reads recover the identity and replay uses the original request. Separate exact sharing-grant retry is idempotent. Installed consumers dropped a real accepted submission response and reopened original intent. | Source/API and installed HTTP |
| CL-T15 history | Retained succeeded, failed and paused-review receipts inspectable without evaluator. Missing evaluator blocks fresh computation only. | Source/API |
| CL-T16 scope | Cross-team, disabled role and private export/GET tests; existing private transitive child scope survives attempted legacy replacement. Denial clears private derived UI state in source regressions. | Server/source; rendered denial interaction open |
| CL-T17 redaction | A synthetic marker is visible in authorized logic explanation but absent in diagnostics, event pages, hook spans and safe errors. | Actual FastAPI in-process transport |
| CL-T18 event handling | Cursor expiry, duplicate delivery, stable read-only snapshots, and no resubmit on observer reconnect; existing event suites also cover reorder and paging. | SDK/source |
| CL-T19 wire parity | Both clients verified a serialized mixed child/logic/extension contract, bundle and lock; reverse TS bundle import reproduced identical bytes in Python. Shared exact case-reasons size limits. | Cross-language and installed projects |
| CL-T20 installed clients | 16 exact downloaded projects, two languages, eight workflows. Workers retain original intent and run ID; verified downloaded source and ZIP hashes. | Physical installations, real loopback |
| CL-T21 backwards compatibility | Preserved original 0.9.0 Finance release contract, stable hashes, existing consumers/regressions; changing a rule pin yields review_required in generated comparison tools. | Source plus installed comparison |
| CL-T22 accessibility | Static markup, responsive CSS, keyboard-addressable controls, focus helpers and expression transition regressions. Browser control unavailable for 1440×900, 1280×800, 390×844, real keyboard and axe. | Rendered/browser gate open |
| CL-T23 optional tracing | Failing observer hook leaves exact result, receipts and run counts intact. Rich evidence stays out of telemetry. Offline suites forbid outbound operations. | Source |
| CL-T24 artifacts | Fresh isolated package/SDK manifest, UI assets and checksum files; reviewer checks retained generated files and ZIP sources. | Candidate inspected; final identity below |
| CL-T25 usability | No unfamiliar participant. | Unmeasured |


## Independent review disposition

| Finding | Remediation and focused evidence |
| --- | --- |
| R1 | Show before/after for derived clauses, final outputs, every ordinary row and Otherwise; review removed rows and changed literals before adoption. Source/SSR checked. |
| R2 | Common/table conversion with ordinary rows is restricted to provably equivalent valid constants; fallible expressions retain their observable error clause identity. Source tests cover both directions. |
| R3 | Ancestors wait on a verified reconcilable downstream intent and resume after explicit child confirmation. Independent review exercised the original failure, nested chains, and terminal branches. |
| R4 | Multi-version import requires local reasons for inherited changes, persists the audit atomically, and prevents single-publish bypass. Both SDKs check the exact 256 KiB canonical case-reason map limit. |
| R5 | Deleting rows/examples chooses a surviving next/previous item or Add control. Focus helper and markup checked; rendered keyboard behavior remains open. |
| R6 | Spreadsheet comparisons require compatible numeric operands, including inferred nested IF operands. Text comparisons with different application/spreadsheet collation are disclosed as unsupported. |
| R7 | Replacement of a saved draft, including with a legacy graph, requires source access to the existing graph's private transitive child dependencies. Second-author regression passed. |
| R8 | Immutable-version picker evaluates earlier retained cases, including deleted cases, on both original frozen programs. The compare route accepts original definition bytes and a separately bounded historical case batch, with both digests checked before display. |
| Additional review | Fixed draft text loss when switching formula modes, cleared cached private evidence on authorization loss, preserved known overlaps despite an unrelated unsupported predicate, fixed the real listener's pre-ASGI request limit, and supported safe retry of an unchanged private-to-shared publication intent. |

## Final qualification and preview

The final packageable source is **83d44c316314dfa2ee7fbaffa3ed0dc75d998322**. The build and rehearsal stayed offline on the new branch. The machine-readable record is [final-qualification.json](../provenance/custom-logic/final-qualification.json); [consumer-final-installed.json](../provenance/custom-logic/consumer-final-installed.json) records the actual installed runs. Later commits to this index/evidence do not change those package bytes.

| Final verification | Result |
| --- | --- |
| Python source regressions | 1,118 passed across original tests, Studio and Finance Desk backend. 22 existing LangSmith deprecation warnings. Separate full Studio suite 504 passed. |
| Node and Studio | 80 passed: 65 SDK and 15 Studio SSR/helper/source checks. Strict TS compile, final UI production build, 5 offline OpenAPI files with zero drift. |
| Static checks | Ruff check and format clean on all 58 changed Python files, strict mypy passed on 32 SDK modules, 12 custom runtime helpers, and 49 original project/qualification modules. Git diff whitespace check passed. |
| Restricted Wasm | Six actual Node helper checks passed, including signed wrapping, unseen inputs, traps and deadline kill/reap. Separate malformed-module/resource/permissions/ledger cases in unit suite. |
| Collection child | Purchase intake and purchase recheck called the same immutable procurement release and received independent review packets on unseen currency-grouped inputs. Original caller and child identities survived read/replay. Document completeness used structured IDs. |
| Installed consumers | 16 exact Python/TypeScript generated projects across eight workflows, including original intent recovery and explicit service reconciliation. 16 ZIPs and project folders retained at build/custom-logic-final-r3/verified-consumer-projects. Both generated comparison projects classified the pin change as review_required. |
| Independent final review | GPT-6.2 Astra High reran 113 tests using isolated final wheels, checked all five archives, 186 source/build inputs, 87 UI entries, 32 SDK and 34 runtime modules, and all 40 npm files. It regenerated 216 downloaded files byte-for-byte, verified all 16 ZIPs and inspected the separate consumer's real-HTTP receipts. R1–R8 closed, no outstanding confirmed defect in the reviewed scope. |
| Legacy Finance | Accepted original contract and a canonical dump through the isolated final 0.10 Python wheel both produced SHA-256 131c41512a15e8751925b4f749efef672c6dac226a1bb0dc9bf0aa3865f24c20. |
| Browser and human | No permitted Browserapp/CUA connection after final discovery. Desktop 1440×900, laptop 1280×800, narrow 390×844, rendered focus/keyboard/axe and unfamiliar-human CL-T25 remain open. No screenshot or human completion time is asserted. |

Use the current checkout's prepared environment and final UI for a fresh preview. The seed command creates a new SQLite workspace with nine synthetic releases and serves only on loopback. It refuses an existing database. Keep the terminal open and stop it with Ctrl-C. The preview recipe was exercised with a disposable database and its listener closed. Detailed instructions cover an independent second fixture identity and reopening the original database.

```sh
cd /Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-worktrees/custom-logic-complete
preview_dir=$(mktemp -d /tmp/eva-logic-preview.XXXXXX)
PYTHONPATH="$PWD" .venv/bin/python examples/custom_logic/preview.py \
  --ui-directory "$PWD/build/custom-logic-final-r3/ui" --port 18877 \
  --database "$preview_dir/studio.sqlite" --upgrade-intake
```

Open http://127.0.0.1:18877. Omit --upgrade-intake to author the first upgrade yourself. The standalone archives and build fingerprints are in build/custom-logic-final-r3/packages. The branch is local and ready for integration review; rendered and participant qualification are outstanding. No task-owned listener remains on 18876, 18877 or 18917. The earlier demonstration database was preserved. No push, merge or deployment was performed.
