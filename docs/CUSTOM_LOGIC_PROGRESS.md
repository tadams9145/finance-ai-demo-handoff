# Custom logic implementation progress

Branch codex/custom-logic-complete in the new custom-logic-complete worktree from develop 1a256c1. Scope includes C0–C3 and offline P1–P5. Existing accepted Desk 0.3.1 and SDK/runtime 0.9.0 artifacts, workflows, drafts and services remain owned by their existing checkouts.

| Stage | Implementation | Qualification |
| --- | --- | --- |
| C0 | First data/ABI/route freeze in CUSTOM_LOGIC_CONTRACT.md | Baseline only |
| C1–C3 | In progress | Pending |
| P1–P5 | Pending core integration | Pending |

The lead owns this log, shared contract, package metadata and packaging. Engine owns flat studio_lab/logic_engine*.py and its new tests. Python owns SDK src and README including templates. TypeScript owns npm client src/README and new tests. Runtime owns remaining studio_lab modules except __init__. Studio owns studio-ui/src, DESIGN and UX-CONTRACT. Consumer owns examples/custom_logic, scripts/custom_logic_* and consumer evidence. Lead commits integrated checkpoints. Human CL-T25 requires an unfamiliar participant. CUA/Browserapp availability must be verified separately for browser qualification.

## Foundation checkpoint

1199764 recorded the first shared contract. 961432d coordinated 0.10.0 package metadata, corrected the output declaration/expression keys, and fixed request envelopes and current fixture grants. Five Sol implementation owners are active. Consumer verification follows when a writer slot opens. The lead reserves new logic_assistance.py, logic_assistance_api.py and test_logic_assistance.py for the P3/P4 draft-only backend. Explicit runtime/UI integration remains with their original owners.

Source verification environment: worktree-local .venv created without ensurepip; copied original installed dependency site-packages and redirected the two copied editable path files to this worktree's src and packages/eva-workflow-sdk/src. Verified interpreter prefix and all three imported project module paths are local. Worktree UI dependencies copied independently; TypeScript 7.0.2. Root independently recorded accepted Finance contract bytes SHA-256 131c41512a15e8751925b4f749efef672c6dac226a1bb0dc9bf0aa3865f24c20 and release material 42ee3f2af2d104284510806059e4cd4a747595c9d9da73c607f138c033ce1037. No owned service has run.

## Executable source checkpoint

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
