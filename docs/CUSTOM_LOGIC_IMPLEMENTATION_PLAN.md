# Custom logic implementation and verification plan

> **Current implementation branch.** The active session targets C0–C3 and the synthetic, offline portions of P1–P5 in `custom-logic-complete`. See [the frozen interfaces](CUSTOM_LOGIC_CONTRACT.md) and [delivery status](CUSTOM_LOGIC_PROGRESS.md). The original planning scope and checkout references below describe the prior handoff.

17 November 2026. **Planned, not implemented.** Baseline: `16cec31`.
The authoritative product/semantic requirements are in
[CUSTOM_LOGIC_SPEC.md](CUSTOM_LOGIC_SPEC.md). This plan covers the complete
first implementation, C0–C3, and gives separate gates for the broader roadmap.

The first-session deliverable is a usable authoring capability: visually create
a calculated field and decision table, test/explain them, reuse a pinned version
in two workflows, explicitly upgrade one, and consume their results from
installed generated Python and TypeScript projects. An evaluator without this
integration is an incomplete milestone.

## 1. Engineering approach

Reuse typed schemas, immutable workflow releases, revisioned draft saves,
published-release code generation, durable checkpoints, receipts, review,
diagnostics and the existing Studio surfaces. Extend them with a distinct logic
definition and pure logic node. Keep the current runtime's graph compiler; the
new language does not require a framework migration or a new production
service.

First prove support routing from the specification. Use a new synthetic workflow
and disposable workspace, not the accepted Finance workflow or an existing
database. Build the generic platform before considering adoption of actual
Finance rules. C01–C12 remain business gates for Finance, not blockers for C0–C3.

New outputs must use fresh directories such as
`build/custom-logic-<date>-r1/` and `provenance/custom-logic/<milestone>-r1/`.
Never overwrite an earlier failed or accepted build. Record source, contract,
generated-project and artifact hashes, dependency versions, commands and exit
codes. Evidence must distinguish source tests, installed in-process transport,
actual loopback HTTP, browser checks and human acceptance.

## 2. Agent orchestration and exclusive ownership

Use GPT-6.1 Sol implementation agents, as requested, with the lead owning
integration. There are seven available slots including the lead: six writers
fit; independent review starts after writer slots are freed. If the requested
model is unavailable, report that accurately before using an available
substitution. Never call an alternative model the requested model.

The following are proposed new file names where files do not yet exist. Existing
paths must be rechecked at C0. Ownership is by explicit file, not by a broad
permission to edit another agent's directory.

| Owner                      | Exclusive writing scope                                                                                                                                                                                                           | Responsibilities                                                                                                                            |
| -------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| Lead                       | Shared custom-logic docs/contract, root and repository package manifests/lockfiles, `studio_lab/__init__.py`, `scripts/build_sdk.py`, `scripts/build_api_docs.py`, root integration configuration, root/developer-runtime READMEs | Freeze interfaces, coordinate versions, packaging, integration, milestone evidence index and commits                                        |
| Sol: logic engine          | New flat `studio_lab/logic_engine.py` / `logic_engine_*.py`; `studio_tests/test_custom_logic_engine*.py`                                                                                                                          | Bounded parser/type checker/interpreter, decimal semantics, table analysis, explanations and adversarial unit tests                         |
| Sol: Python SDK/contracts  | Python SDK `src/` and README, including `__init__.py` and generated-project templates; assigned `studio_tests/test_custom_logic_sdk*.py`                                                                                          | Shared Python data-only schemas and graph validation, bundles/release contracts, clients, codegen/templates, compatibility and Python tests |
| Sol: TypeScript SDK        | TypeScript SDK `src/`, README and assigned `custom-logic*.test.mjs`, excluding repository package manifests                                                                                                                       | Matching contracts/validation, clients, bound releases, compatibility and TypeScript tests; no independent business interpreter             |
| Sol: runtime               | `studio_lab/` except `__init__.py` and engine-owned modules; `studio_tests/test_custom_logic_runtime*.py`; developer-runtime source when explicitly assigned                                                                      | Revisioned logic persistence/API, authorization, publication, compiler dispatch, durable receipts/recovery, diagnostics/events              |
| Sol: Studio                | `studio-ui/src/`, assigned UI tests, `DESIGN.md`, `UX-CONTRACT.md`, excluding package manifests                                                                                                                                   | Editors, tests, contextual actions, library/reuse/upgrade, inspector; sole owner of shared UI primitives, tokens and global styles          |
| Sol: consumer verification | New `examples/custom_logic/` including walkthrough/README, `scripts/custom_logic_*`, assigned installed-consumer tests and `provenance/custom-logic/consumer-*`                                                                   | Independent scenario expectations, cross-language vectors, exact generated examples, disposable projects and HTTP rehearsals                |

At C0 assign specific existing tests before modification; do not have two agents
edit a shared test module. The Python owner implements the lead's frozen schemas;
the engine/runtime import them. The TypeScript owner mirrors the same wire
contract. The runtime owns API/OpenAPI wiring; the lead owns documentation/build
generation. SDK generator templates belong to the Python owner even when they
produce TypeScript, including template `package.json` files. Those are excluded
from lead-owned repository manifests. Consumer verification scripts are excluded
from lead-owned build scripts. Consumer and TS agents submit requested template
changes to the Python owner. The UI owner alone changes shared design surfaces;
DESIGN.md and UX-CONTRACT.md are excluded from lead-owned shared docs.

The lead supplies coordinated version values to owners of version constants
inside SDK source; only that file's owner edits it. The Python owner owns doctor
and client-local shape/reference/canonical checks. Full evaluation/coverage and
trusted attestations remain runtime responsibilities; SDK installation must not
require the optional runtime. Give each writer a separate evidence prefix
(`engine-*`, `python-*`, `typescript-*`, `runtime-*`, `studio-*`, `consumer-*`);
the lead owns the common index and final build outputs. Assign and record process
handles/ports per rehearsal, with one owner per foreground service.

The existing SDK builder copies only top-level `studio_lab/*.py`. Keep new runtime
helpers flat for this increment, or have the lead explicitly extend and test
packaging before using nested packages. Verify imports from installed wheels,
not only from the checkout.

Agents send interface requests and blockers to the lead. Ownership transfers
must be explicit and recorded. Do not silently work around a mismatch in another
layer. Writers report tests and changed files; only the lead stages integrated
milestone commits. No agent publishes packages, starts persistent services or
contacts external people.

## 3. Milestones and exit gates

### C0 — Establish baseline and freeze the shared contract

Requirements: CL-R01–R10 contract foundations.

1. Read workstation/repository instructions, the four custom-logic documents,
   current Finance qualification, SDK handoffs, design/UX contract and package
   READMEs. Reconcile newer commits rather than resetting to this baseline.
2. Inspect Git state, installed dependencies/build tools, accepted artifact
   hashes, active agents and listening ports. Preserve unrelated edits.
3. Write `docs/CUSTOM_LOGIC_CONTRACT.md` with final wire schemas, routes, function
   signatures, package/capability versions, canonicalization, limits and error
   codes. Update the specification if a reversible engineering choice changes;
   explain it rather than silently reducing scope.
4. Freeze the versioned workflow/release/bundle/manifest extension. Existing
   contracts are strict and existing digest material must remain byte compatible.
   Start with coordinated SDK/runtime 0.10.0 as a proposal; verify no newer
   version already exists before assigning it. Leave Desk/original-backend
   versions unchanged unless their code actually changes.
5. Freeze `validate_definition`, `evaluate_definition`, table analysis,
   draft-test and publication results as logical interfaces. Specify request
   revision/digest, stale-response handling, safe diagnostics, auth and output
   bounds. Lock the number/date/missing-value examples before implementation.
6. Settle new nonnegative input constraints, arithmetic rounding, exact byte
   counting, unsupported-version responses, public authoring APIs and the
   schema-v4-equivalent node capability without weakening old contracts. Extend
   the operation-free workflow/release path where needed; do not invent a dummy
   fixture operation just to satisfy legacy assumptions.
   Freeze output/error expectation variants and route-specific streaming request,
   envelope, response and aggregate bundle/release limits as one contract. Current
   global/import limits are 65,536 bytes; do not raise them indiscriminately or
   accept an artifact that its read/export/import paths cannot carry.
   Freeze the publication/attestation gate, fixture-role matrix, transitive input
   authority, numeric intermediate/exponent bounds and single-round division.
   Specify a fenced pure-evaluation recovery state distinct from unknown writes.
7. Create `docs/CUSTOM_LOGIC_PROGRESS.md` with milestone status, owned files,
   decisions, source/artifact checkpoints and the next dependency. Commit C0.

Exit: a concrete shared contract and test vectors, not competing implementations
of an informal idea. No runtime claim is qualified at C0.

### C1 — Author, execute and explain one real custom rule

Requirements: CL-R01–R04, R07 and core R10 behavior.

Implement in this dependency order:

1. Shared schemas and bounded pure evaluator; deterministic errors and numeric
   vectors. UI and SDK work can proceed against the frozen contract.
2. Author-scoped draft/save/test endpoints using the same evaluator as runs.
   Add server validation, optimistic conflicts and safe error handling. Use one
   exact-revision server qualification/publication gate for private/shared/imported
   logic; client pass flags and imported attestations are never authoritative.
3. Formula builder, expression view, table editor and expected-case editor,
   preserving local state/focus. Bind preview results to the submitted revision.
4. A workflow-private definition, a new logic node, frozen release material and
   actual runtime/compiler dispatch. Wire real evaluation into the inspector.
5. Run the support case through the UI/API, independent review and exact output
   publication. Exercise unseen input, rejection and unauthorized paths. Use the
   separate Division probe for runtime failure, an expected-error example and
   guarded lazy evaluation; the total support rule alone cannot prove this.

Reuse: field schemas/mapping, visual canvas, shared controls, graph validation,
server roles, review and result publication. New behavior: executable definition
semantics, clause-level explanation and revision-bound tests. No Finance-owner
decision is needed; the support policy is explicitly fictional.

Exit: authoring produces executable logic on new inputs; no hand-edited Python,
fixture-response lookup, JSON-only substitute UI or mock runtime can satisfy the
gate. Unit/API/component integration evidence is required. If actual browser
control is unavailable, mark C1 implemented but browser-unqualified and continue
independent work; never label it fully qualified.

### C2 — Reuse, adoption, durable execution and historical integrity

Requirements: CL-R05–R08 and release aspects of R09.

Implement:

1. Promote private logic to a named immutable shared version; explicit use from
   both Ticket intake and Ticket reassignment. Copying must not change the first
   workflow's published release.
2. Shared draft revision conflicts, immutable definition reads, dependency
   display, version comparison, before/after examples and explicit adoption.
   Display reachable callers within the authorized workspace only.
3. Pin evaluator and complete logic material in workflow releases, bundle
   import/export and generated locks. Exact dependency sets, IDs and hashes must
   agree. Import creates a new draft; conflicting IDs/content are handled
   explicitly, never overwritten. Imported programs get full validation.
4. v2 changes the target from 60 to 45. Retain old expectations/results, require
   explicit reasoned edits to changed expected outcomes, upgrade only intake
   and demonstrate reassignment remains on v1.
5. Durable receipt/checkpoint recovery before and after evaluation commits.
   Lost acknowledgement, duplicate replay, review pause/restart, rejection and
   historical reads preserve original version, input and request identity.
   Add verified pure-evaluation state with epoch/attempt fencing. Keep interrupted
   legacy/effectful dispatch blocked as `outcome_unknown`. A retired evaluator
   blocks uncommitted computation, not read-only inspection of frozen evidence.
6. Separate explanation access from diagnostic/event/trace output. Reuse existing
   event endpoints/cursor rules and current authorization at every read/write.

Reuse: release locks and compatibility tool, existing intent store, receipt
transactions, event consumers, independent review. New behavior: transitive logic
pins, behavioral comparison and reusable-definition lifecycle.

Exit: two workflows, two definition versions, explicit one-workflow adoption and
old-run integrity proven with durable restart evidence. Tampered/unsupported
logic cannot execute; failed calculations never produce approval candidates.

### C3 — Installed developer experience and qualification

Requirements: complete CL-R01–R10.

Implement and verify:

1. Python/TypeScript authoring and runtime validation parity, release-bound
   generated clients, updated workbench snippets, manifests and offline API docs.
   Show new capability/semantics readiness in doctor without executing a rule or
   starting a server during a read-only check.
2. Complete disposable consumer projects installed from local wheels/tarballs,
   outside this checkout. Include rules/contracts/locks, synthetic input, tests,
   durable application intent storage and the exact generated lifecycle commands.
   Do not rely on repository imports, editable installs or a developer's cwd.
3. Installed in-process transport checks and actual loopback HTTP checks as
   distinct evidence. Persist request intent before submit, recover an accepted
   run, consume the approved result and inspect rejection/failure. Application
   effects retain their own deduplication key.
4. Full relevant Python/TS regression, static typing/formatting, isolated builds,
   legacy release/client coexistence, event and tracing regressions, retained
   artifact hashes and exact generated-example checks.
5. Actual desktop (1440×900), laptop (1280×800) and narrow (390×844) browser
   journeys, keyboard/focus, contained overflow, loading/error/conflict states
   and accessibility scans through permitted browser tooling. Rediscover tool
   availability; historical blockage is not proof it is still blocked. Never
   bypass workstation/browser restrictions to obtain a pass.
6. Update package READMEs, design/UX contract, a short author walkthrough and the
   durable progress/evidence handoff. Include explicit limits and later scope.
7. After integration, run **GPT-6.2 Astra at high reasoning effort** as an
   independent read-only reviewer. Review actual source, generated projects,
   artifacts and evidence. Resolve confirmed findings with the responsible
   owners, rebuild affected artifacts, then obtain focused re-review.

Exit: no unresolved confirmed engineering finding; all required automated checks
passed or precisely identified as environment blocked. Report qualification
separately from implementation. Browser or human evidence that was not obtained
stays open; do not call the milestone fully qualified. No unfamiliar human means
first-time usability is unmeasured, not passed.

## 4. Acceptance matrix

These are new required cases, not assertions that have already passed.

| Case                       | Required assertion                                                                                                                                                                                                              | Gate                         |
| -------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------- |
| CL-T01 Visual authoring    | Create a formula and table with named fields through UI controls; saved program executes on an unseen input                                                                                                                     | C1                           |
| CL-T02 Type/null rules     | Distinguish missing/null/zero/empty; reject extra fields, bool-as-int, invalid enums and unsafe identifiers                                                                                                                     | C1                           |
| CL-T03 Arithmetic          | Exact decimals; positive/negative ties and near-ties; single-round division; zero/scale/numeric-versus-wire equality; exponent, magnitude and intermediate bounds                                                               | C1                           |
| CL-T04 Lazy guards         | Unselected branches do not evaluate; invalid executed branches fail with the correct clause ID                                                                                                                                  | C1                           |
| CL-T05 Table hits          | Each support row/Otherwise; reject proven overlap/unreachable ordinary rows; inconclusive acknowledgement bound to digest; unmatched output stays unevaluated; row order preserves errors/results                               | C1                           |
| CL-T06 Honest expectations | Output/validation-error/evaluation-error variants; changed rule fails old case; stable IDs and reasons for edits/deletions; client/imported attestation cannot bypass server gate                                               | C1/C2                        |
| CL-T07 Revision safety     | Late test responses do not qualify a newer draft; save conflicts preserve local input and server revision                                                                                                                       | C1                           |
| CL-T08 Limits              | At/over raw-body, canonical, envelope, aggregate release/bundle, depth, AST, row, case and operation budgets; bounded streaming; full save/export/import round trip and real HTTP edges                                         | C1/C3                        |
| CL-T09 Review authority    | Independent authorized reviewer/reason required; exact candidate equality; Division probe blocks without candidate; AI-draft inputs cannot gain decision authority through a logic node; rejection remains terminal/inspectable | C1/C2                        |
| CL-T10 Private to shared   | Promote and use v1 in two workflows; private edits do not alter published material                                                                                                                                              | C2                           |
| CL-T11 Explicit adoption   | v1 age-50 result differs from v2; upgrade only intake; reassignment stays v1; caller edges unchanged                                                                                                                            | C2                           |
| CL-T12 Immutable identity  | Missing/extra/tampered dependencies, wrong evaluator and digest/lock mismatch fail; old digests unchanged                                                                                                                       | C2                           |
| CL-T13 Restart             | Crash before/after receipt commit; fenced bounded pure recomputation; unknown operation dispatch stays blocked; review resume/decision retains pinned result with no duplicate receipt/effect                                   | C2                           |
| CL-T14 Uncertain writes    | Lost submit/save/publish/decision acknowledgement retains intent; reconcile exact identity before explicit retry; no blind new request                                                                                          | C2/C3                        |
| CL-T15 Read-only history   | Success/failure/paused-review history remains hash-verifiable without interpreter calls after evaluator retirement; unavailable evaluator blocks only needed computation                                                        | C2                           |
| CL-T16 Scope enforcement   | Cross-workspace IDs/role changes fail at draft/read/test/publish/inspect/export; cached results clear on denial; raw/imported AST cannot launder AI-originated authority                                                        | C2                           |
| CL-T17 Redaction           | Marked input secrets/value sentinels absent from diagnostics/events/spans/errors; authorized explanation remains bounded                                                                                                        | C2/C3                        |
| CL-T18 Events              | Reconnect/duplicate/out-of-order/cursor-expiry reconciliation retain existing guarantees and never resubmit                                                                                                                     | C3                           |
| CL-T19 Language parity     | Shared valid/invalid wire vectors agree in Python/TS/server, including exact byte bounds and unsupported versions                                                                                                               | C3                           |
| CL-T20 Installed consumers | Exact generated Python and TS projects work outside repository with local packaged artifacts and original request keys                                                                                                          | C3                           |
| CL-T21 Compatibility       | Existing SDK/client releases and Finance behavior retained; changed logic with same types requires behavioral review                                                                                                            | C3                           |
| CL-T22 Accessible UI       | Three viewports, keyboard-only authoring, focus return/retention, status/error announcements and actual axe results                                                                                                             | C3                           |
| CL-T23 Tracing isolation   | Disabled/default tracing makes no export; a failing optional hook cannot change business result/retry/review                                                                                                                    | C3                           |
| CL-T24 Artifact identity   | Source/build/package hashes, clean exact regeneration and review of final bytes; previous evidence preserved                                                                                                                    | C3                           |
| CL-T25 Human authoring     | Unfamiliar author creates/tests/reuses a rule and understands changed outcomes; record observations without fabricated timing                                                                                                   | Separate human qualification |

Test expectations must be independent of the implementation. For example,
arithmetic expected strings are fixed vectors, not values computed by the same
evaluator under test. Do not delete or soften an assertion to get a pass.

## 5. Roadmap after the core

All increments remain synthetic/offline until a later explicit integration
authorization. They have engineering dependencies and acceptance gates; they
are not promises that arbitrary Excel, code or AI behavior already works.

| Increment                                 | Requirements and reuse                                                     | Necessary changes and synthetic acceptance                                                                                                                                                                                                                                                                                 | Dependencies/owner decisions                                                                                                                                                     |
| ----------------------------------------- | -------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| P1 Collection logic and lookup data       | CL-R11; reuse interpreter, type system, version pins, example UI           | Bounded map/filter/group/sum and named aggregates; explicit row identity/order, empty-set/null/error behavior; pinned reference-table revisions, missing/duplicate lookup cardinality. Procurement: line-level rounding and totals separated by currency; completeness: missing document IDs from metadata.                | C3; settle per-operator bounds, decimal aggregation/rounding and lookup semantics. Actual pricing/document policy needs its domain owner. No OCR or live source required.        |
| P2 Reusable subworkflows                  | CL-R12; reuse immutable graph/review/recovery mechanisms                   | Typed child invocation, transitive version pins, bounded nesting/no recursion, child receipt/event identity, crash/approval propagation and explicit effect classification. Reuse a synthetic collection-plus-review flow twice.                                                                                           | C3; do not embed orchestration in the pure interpreter. Define caller/child permissions and review isolation before implementation.                                              |
| P3 Assisted rule imports                  | CL-R13; reuse AST, cases, table editor and compatibility preview           | First CSV/JSON decision tables with typed mapping, source provenance and conflicts; then a documented spreadsheet formula subset. Preview unsupported formulas, named ranges, macros, external links and volatile behavior. Never execute macros/workbook code. Imported examples must match independent expected answers. | C3; P1 for table-heavy formulas; inspect available offline parser dependencies. Domain owner maps inputs/outputs and confirms equivalence; unsupported features remain explicit. |
| P4 AI-assisted authoring                  | CL-R14; reuse draft contract, deterministic evaluator and examples         | Provider-neutral candidate interface and deterministic offline proposal fixture first. Real assistance later proposes AST, explanations and unresolved boundary questions. No runtime prompt-as-code, automatic expectation replacement, approval or publish.                                                              | C3; approved provider/model/data policy needed for genuine model behavior. Synthetic fixture tests qualify proposal handling only, not AI quality.                               |
| P5 Developer extensions and service calls | CL-R15; reuse typed call contracts, receipts and explicit workflow effects | Packaged pure functions in a separate bounded sandbox; declared dependencies/permissions/resource budgets and version identity. Service connectors separately define auth, unknown outcomes, retry/deduplication and side effects.                                                                                         | C3 and platform security/runtime decisions. No arbitrary code in the privileged server, production credentials or live integration in this assignment.                           |

Optional later features such as first-match/priority tables, date arithmetic,
timers, collection fan-out and cross-workspace sharing each need explicit
semantics and tests. They must not be slipped into C1 through permissive JSON or
unbounded expression evaluation.

## 6. Completion record

Maintain milestone records with status values **planned**, **in progress**,
**implemented**, **automated checks passed**, **browser qualified** and
**human measured** as separate dimensions. Record blocked criteria, exact tool
errors, independent-review findings and the disposition of each. Do not collapse
them into a misleading single completion percentage.

Commit integrated milestones locally with accurate messages and evidence links.
Do not push, deploy or publish externally. Final reporting includes capabilities,
commit hashes, working-tree status, actual results, review/re-review, screenshots
where captured, remaining gates, a fresh isolated preview recipe and the state
of every task-owned process. No preview is left running unless explicitly
requested; stop owned foreground processes normally and verify ports close.
