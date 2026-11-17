# Custom logic in EVA Studio

> **Current implementation branch.** The active session targets C0–C3 and the synthetic, offline portions of P1–P5 in `custom-logic-complete`. See [the frozen interfaces](CUSTOM_LOGIC_CONTRACT.md) and [delivery status](CUSTOM_LOGIC_PROGRESS.md). The original planning scope and checkout references below describe the prior handoff.

17 November 2026. Design specification; **not an implemented capability**.
Prepared against `16cec31` on `codex/visual-workflow-experiment`.

The goal is for an end user to turn a policy, calculation or decision into a
tested workflow step without changing EVA's source code. Excel is one possible
source of that policy. Support routing, procurement calculations and document
completeness are equally important examples.

Read this with [the implementation plan](CUSTOM_LOGIC_IMPLEMENTATION_PLAN.md),
[the session handoff](CUSTOM_LOGIC_SESSION_HANDOFF.md) and
[the execution prompt](CUSTOM_LOGIC_KICKOFF_PROMPT.md).

## 1. Product boundary

The first implementation delivers a deterministic authoring core: calculated
values, decisions, examples, explanations, reusable definitions and explicit
version adoption. It must work through Studio, the runtime and installed Python
and TypeScript consumers. It must evaluate previously unseen valid inputs, not
select canned answers from examples.

The broader design also accommodates record transformations, reference tables,
imports, AI assistance, reusable subworkflows and developer extensions. Those
have separate increments in the plan. They are not silently included in, or
claimed complete by, the first implementation.

Finance policy approval is not a prerequisite for building this generic engine.
All examples here are fictional. Applying it to the actual Finance process
requires the existing Finance-owner decisions. DSR stays separate. Springboard
draft write-back remains an open decision; final SAP posting stays
Springboard-owned. No live data, provider calls or enterprise deployment is
introduced by this work.

## 2. What already exists

| Existing capability                                                       | Reuse                                                   | Missing capability                                                        |
| ------------------------------------------------------------------------- | ------------------------------------------------------- | ------------------------------------------------------------------------- |
| Typed fields, mappings, optional/null handling and bounded nested data    | Existing `ValueSchema`, bindings and shared validation  | Author-defined expressions and decision programs                          |
| String formats `date` and `decimal`                                       | Keep their existing wire representations and validation | Exact calculation semantics and explicit rounding                         |
| Equality condition node and visual edges                                  | Keep existing branch behavior                           | Rich decisions that return typed values/reasons                           |
| Synthetic operation registration and fixture cases                        | Preserve for connectors and simulation                  | Evaluation of rules on arbitrary valid input                              |
| Immutable releases, generated clients, durable runs, reviews and receipts | Extend rather than replace                              | Transitive logic version pins and logic explanations                      |
| Code-defined Finance calculations                                         | Keep their existing behavior and acceptance evidence    | A general editor that lets an end user author those kinds of calculations |

`studio_lab/graph.py` currently compiles workflows with LangGraph. The proposed
logic language and public SDK contract do not depend on LangChain or LangGraph.
The SDK submits data to a release; the server interprets the pinned definition.
The client does not execute arbitrary code embedded in workflow JSON.

## 3. User experience

### Start in context

- A field's **Calculate a value** action opens an expression editor with the
  fields currently available at that step.
- **Define a decision** opens a decision editor from a relevant step/branch
  context. The resulting step returns a value; its caller chooses subsequent
  workflow actions.
- **Create reusable step** in the library starts with sample input and the
  intended result. It does not require an expert to choose an implementation
  technology first.
- A one-off definition can remain private to its workflow. **Make reusable**
  names and publishes a version that other workflows can explicitly select.

These entry points share an implementation. Start with the available fields and
an example, then progressively expose input/output contracts, tests and version
details. Inferred fields/types are suggestions until confirmed. Do not require a
multi-page wizard before the author can see a computed result.

### Author logic

Provide a field/operator/value formula builder, a readable expression view and a
decision table with labeled conditions and outputs. Basic arithmetic, guards and
table editing must be possible without writing JSON or source code. Expression
text is an additional editing surface; parse it into the same bounded program.
Show syntax/type problems at the responsible field or clause.

Only offer formula/table conversion where it preserves meaning. Complex
expressions, tables, Python, JavaScript and prompts are not interchangeable
representations. Never discard unsupported logic during an editor switch.

The canvas displays a business-level step such as **Choose support queue**. Its
inspector shows inputs, outputs, definition version and examples. Twenty-five
decision rows should not require twenty-five canvas condition nodes.

### Test while authoring

Keep sample input, independently entered expected output and actual output
distinct. Show which clause matched, relevant intermediate values and an
explanation tied to stable clause IDs. An author can add a missing-value case or
boundary case without leaving the editor. Preserve expected answers when logic
changes. Do not update expectations automatically to make a candidate pass.

Each case has an explicit expectation variant: a validated output, or a stable
input-validation/evaluation failure code with an optional field/clause ID. The
actual outcome must match that variant. An expected error can pass a case; it
does not count as successful row/Otherwise coverage or produce a business result.
Do not compare variable exception prose or stack traces as expected outcomes.
Cases have stable IDs. Changing or deleting an inherited expectation requires
an explicit reason retained with the version comparison; renaming or replacing
a case must not silently remove a failing expectation from that comparison.

Draft evaluation has no workflow effects and cannot create an approval packet.
Results identify the exact draft revision/content digest and evaluator version.
Editing a draft invalidates its previous passing-test/publication state. Ignore
obsolete responses; display current results only for the tested revision.

### Save, publish, reuse and upgrade

Save is explicit and revision checked. Keep entered values after failures and
conflicts. Do not imply autosave or cross-restart recovery until it is actually
implemented and verified. Private definitions save with their owning workflow
draft; reusable definitions have their own revisioned drafts.

Publishing freezes a version. Publishing a workflow freezes every referenced
definition and evaluator version. A newer shared definition does not update its
callers. Show current usage and let the author compare before/after expected
cases, type compatibility and changed outputs before explicitly adopting a
candidate in a workflow draft. Adoption does not publish that workflow.

Publication of a rule, approval of an individual workflow result and actual
external action execution are separate operations. Use separate labels and
server permission checks for each.

### Accessibility and interaction

Follow `DESIGN.md` and `UX-CONTRACT.md`; use the current local icons, tokens and
shared controls. Keep the canvas, not a new dashboard, as the main work surface.
Large table/expression editing may use a focused panel/dialog with a deliberate
return-to-step action. At narrow widths use stacked row editors or a contained,
named horizontal table region; avoid document-wide horizontal overflow.

All editing, adding/removing/reordering rows, testing and version selection need
keyboard alternatives. Use native table semantics where possible; do not create
a spreadsheet-style ARIA grid unless its full keyboard behavior is implemented.
Give fields and errors accessible names, announce save/test status, restore focus
on close and deletion, and keep ordinary refresh from moving focus. A failed
request must preserve input, selected row and intended retry. Loading, empty,
invalid, conflict, unavailable, unauthorized and stale-preview states are part of
the implementation, not polish deferred after the happy path.

## 4. Requirements

| ID     | Requirement                                                        | First delivery     |
| ------ | ------------------------------------------------------------------ | ------------------ |
| CL-R01 | In-context visual authoring with typed named inputs/outputs        | Core               |
| CL-R02 | Bounded deterministic formulas with explicit numeric semantics     | Core               |
| CL-R03 | Unique-match decision tables and an explicit Otherwise result      | Core               |
| CL-R04 | User-maintained examples and explanations from actual evaluation   | Core               |
| CL-R05 | Workflow-private definitions and promotion to reusable versions    | Core               |
| CL-R06 | Immutable transitive release pins and explicit upgrades            | Core               |
| CL-R07 | Server authority, independent review and exact-result preservation | Core               |
| CL-R08 | Durable recovery, redaction and read-only historical inspection    | Core               |
| CL-R09 | Python/TypeScript contract, generated-project and packaging parity | Core               |
| CL-R10 | Accessible, responsive editing and honest qualification evidence   | Core               |
| CL-R11 | Bounded collection transforms and pinned lookup data               | Later increment P1 |
| CL-R12 | Reusable subworkflows with explicit orchestration semantics        | Later increment P2 |
| CL-R13 | Assisted imports with unsupported constructs disclosed             | Later increment P3 |
| CL-R14 | Optional AI drafting with human-owned expectations/publication     | Later increment P4 |
| CL-R15 | Isolated developer functions and separately governed service calls | Later increment P5 |

## 5. Definition and execution contract

This is the target semantic contract. C0 freezes exact wire schemas, endpoint
names and capability versions before agents implement them. Version changes must
be explicit; do not add optional fields to old strict contracts and assume old
clients can ignore them.

| Object               | Required meaning                                                                                                                                                                                             |
| -------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Logic draft          | Workspace-scoped stable definition ID, optimistic revision, private/shared ownership, label, description, typed input/output fields, program, expected cases                                                 |
| Published definition | Immutable version ID and canonical content digest, frozen definition, language/evaluator version and deterministic execution profile; a separate trusted attestation binds those identities to checked cases |
| Call binding         | Exact definition version/digest plus input bindings; caller owns output mappings and subsequent workflow edges                                                                                               |
| Workflow release     | Existing workflow/operation material plus exactly the required frozen logic definitions; no mutable catalog lookup for program content                                                                       |
| Evaluation result    | Exact definition/draft identity, typed outputs or a typed evaluation failure, bounded clause explanation, budget usage and completeness indicator                                                            |
| Run receipt          | Run/node/release identity, definition digest, evaluator version, input provenance, validated result or failure, and authorized explanation access                                                            |

Field names remain the public mapping keys. Stable authoring IDs for fields,
expressions and rows survive label changes and reordering. They must not silently
change wire field names or make a rename appear compatible. The frozen
definition content includes examples and explanatory metadata in its digest;
editing them produces a new version. Mutable lifecycle/audit timestamps are an
outer record, not a way to alter an already hashed artifact. Exclude the digest
itself and trusted attestation from the content being hashed. Attestations bind
that content digest, case-set digest, evaluator/profile and analyzer identity.

One server publication gate applies to workflow-private logic, shared versions,
promotion and imported definitions. It validates the exact saved revision and
content, evaluates all expected cases, checks coverage/analysis and binds any
required acknowledgement to that revision/digest. It may use a trusted server
attestation for the identical inputs/profile or recheck at publish time. A client
`testsPassed` flag or imported attestation never grants authority. Imported new
content is an unqualified local draft until this gate succeeds; an exact already
trusted local version may be reused. Promotion must not bypass qualification.

Client-local validation covers wire shape, field/type declarations, references,
canonical integrity and bounds. Full program evaluation, analysis, coverage and
trusted attestation belong to the server runtime. Installable SDKs must not
depend on the optional developer runtime to load a contract or generate a client.
Runtime-free wire validation can inspect retained unsupported evaluator versions;
execution requires an explicitly supported evaluator.

Use a new explicit `logic` node/contract variant, rather than putting executable
instructions in `fixture_response`. It behaves as a pure step with a normal
`next` edge; existing condition nodes can branch on its named outputs. Do not
relax review/publish restrictions, graph cycle limits or Finance release checks
to accommodate it. A contextual decision action can prepare the caller's branch
mapping for confirmation; a shared rule cannot change caller edges implicitly.

First-delivery logic may contain sequential named derived expressions followed
by an optional decision table and an output mapping. Expression references must
point to declared inputs or earlier derived values. Reject cycles, unknown
identifiers, duplicate IDs and invalid output paths. Calls to other logic
definitions, loops and recursion are outside the initial language.

### Types and values

- Reuse the existing strict field schemas, safe names, closed records, depth,
  collection and payload limits. Distinguish absent, `null`, zero, empty string
  and empty collection. Required nullable fields must still be present.
- Core expressions support booleans, strings, safe integers, exact decimal
  strings and ISO dates. Objects/arrays can be typed inputs and outputs or mapped
  through, but general collection operators arrive in P1.
- A field declared `number` remains valid in legacy workflows. The new exact
  arithmetic language accepts only integer or decimal operands; do not silently
  reinterpret binary floating-point values as exact decimals.
- Integers stay inside the existing portable JSON range. Overflow fails rather
  than wrapping or converting to a float. Booleans are not integers.
- Decimal wire values keep the existing `string`/`format: decimal` grammar:
  at most 18 integral digits and one to six fractional digits. Arithmetic uses
  a local exact decimal context, never the process's ambient numeric context.
- Proposed evaluator-v1 default: precision 64, exact add/subtract/multiply with
  inexact/overflow traps. Bound every intermediate coefficient to 64 digits,
  fractional scale to 24 and adjusted exponent to -24 through 38 (zero is a
  special canonical value). Check before expanding/formatting a result. Reject
  out-of-profile values rather than creating huge strings or silently rounding.
- Division and rounding require an explicit scale (0–6) and rounding mode
  (`half_even` or `half_up`). Divide using exact quotient/remainder or an
  equivalent method that rounds once to the requested scale; dividing at a
  default precision and then quantizing can double-round and is not acceptable.
  Explicit rounding permits its specified inexact result; exact operations do
  not. Final values must fit the declared wire format. C0 must freeze tie,
  near-tie, repeating-division and extreme intermediate vectors.
- Decimal comparisons are numerical, so `1.0` equals `1.00` in a rule. Decimal
  literals and copied input/output strings retain their declared bytes. Exact
  computed results remove redundant fractional zeros but keep at least one
  digit; explicit scale-producing operations keep that requested scale, with
  scale zero represented as `.0`. Normalize computed negative zero at that scale.
  Exact approval/result matching and content digests use the resulting wire
  values; do not replace their existing comparison semantics with numeric
  equivalence. These rules must have cross-language wire vectors.
- Integer-to-decimal conversion is explicit. Decimal-to-integer conversion must
  be exact or explicitly rounded first. String concatenation never implicitly
  converts numeric operands.
- ISO date equality/order compares calendar dates. Date arithmetic, instants and
  timezone conversion are later operators with separate semantics. No implicit
  `now`, timezone, locale, random value, network or environment access. A rule
  needing an assessment time takes it as declared input.
- Optional/nullable access requires a guard or explicit fallback. Boolean
  `and`/`or` and conditional branches evaluate lazily, allowing safe guards such
  as a zero-denominator check. Missing-data predicates are explicit.

Core operator families: typed constants/references, arithmetic, comparisons,
boolean composition, conditional selection, missing/null checks, explicit
fallback, literal-set membership and bounded string concatenation/length.
Freeze the exact allowlist and type signatures in C0. Unknown operators and
unsupported language versions fail closed. The parser is not `eval`, `exec`,
JavaScript `Function`, a shell, a template engine or an LLM call.

### Decision tables

Use **exactly one matching ordinary row** as the initial hit policy. All matching
ordinary rows are considered; display order is not precedence. More than one
match fails, even if the rows return identical values. Zero matches selects a
required explicit Otherwise result. Otherwise is not another ordinary row.

Conditions use typed fields/derived values, comparison/set predicates and
boolean groups. Validate the whole table's references/types before evaluation.
Before publication reject proven ordinary-row overlaps, including equal-output
overlaps, and proven unreachable ordinary rows for supported enum/range subsets.
Show uncovered inputs and their Otherwise outcome. Do not claim a general
completeness proof from examples or silently
reject all nontrivial tables because a proof is unavailable. An inconclusive
analysis must be explicit, with a retained author acknowledgement and runtime
ambiguity enforcement. Bind that acknowledgement to the exact program digest
and analyzer version; an edit invalidates it. Acknowledgement cannot override a
proven defect. No implicit first-match, priority or collect-all policy.

Evaluate all ordinary-row predicates with their own lazy guards, then evaluate
only the selected output expressions. A predicate failure fails evaluation; it
is not a non-match. Select among multiple failures by a stable clause-ID rule,
independent of display order. Do not execute an unmatched row's output or any
output for an ambiguous table. Row reordering cannot change a business result or
which deterministic failure is reported.

Publishing requires nonempty independently authored cases, all passing, and at
least one case exercising each reachable row and Otherwise. Add numeric boundary
and null/absence cases when applicable; static analysis and runtime enforcement
remain necessary because examples are not a proof. A declared unreachable
Otherwise is retained explicitly with the analyzer's evidence instead of a
fabricated impossible example.

### Bounded execution and failures

Initial engineering defaults to validate at C0: at most 12 inputs and 12 outputs,
12 derived values, 50 ordinary rows, 100 cases, 512 total expression nodes,
expression depth 16 and 10,000 interpreter operations per evaluation. Keep the
existing 16 KB input/output payload constraints and bounded strings/arrays.
Limit the canonical definition document to 256 KiB and case batches to 100
cases/1 MiB; apply the stricter applicable bound. A definition includes its
retained cases, so an independently submitted test batch can be larger than the
cases saved in one definition. Proposed new-format bundle/release ceiling:
8 MiB for complete canonical frozen material, including all definitions and
operations. Individual maxima do not guarantee an aggregate document fits.
Validate totals before publication/export, and report a bounded size error.

These are coordinated format defaults, not permission to raise the current
global HTTP limit. Baseline middleware and legacy import accept at most 65,536
bytes. C0 must freeze the new route-specific request/envelope/response bounds,
streaming raw-body limit, canonical counting rule, definition count and total
release/bundle/manifest limits together. Every accepted definition must fit its
save/test/read paths; every accepted release must fit export/import, SDK loading
and generator paths. Reject excessive bytes while streaming rather than after
buffering the whole request. Keep legacy route/format limits unchanged. Verify
both the raw JSON bytes and escaped canonical representation where they differ,
including actual HTTP boundaries. Larger tables may be a later capability, not
an unbounded opt-out.

Use bounded parsing and traversal, including rejection before deep recursive
decoding can exhaust resources. Execution budgets are part of the evaluator
profile. Add an outer request deadline as an operational limit, but do not
present a wall-clock timeout as a deterministic business result. A budget or
deadline failure creates no successful output or approval candidate.

Keep semantic failures distinct: invalid type, missing required value, arithmetic
failure, ambiguous decision, unsupported version, integrity mismatch and budget
exceeded. Map them to the existing blocked/error run behavior with stable safe
codes and clause/field identifiers. Do not add catch-and-continue edges in the
first slice. A declared output such as `needs_information` is an ordinary valid
business result; a calculation failure is not.

### Explainability and disclosure

Store a bounded authoritative explanation with stable clause IDs, selected row,
versions, output provenance and relevant intermediate values. Cap it at 64 KiB
and 200 entries; mark omitted detail. Exhausting explanation capacity must not
change a successful computation into a different business result. Execution
limits and explanation truncation are separate.

Raw values are available only through the same authorized evidence access as the
run, and only for declared synthetic fields. Do not echo entire input/program
documents into exceptions. General diagnostics and optional operational traces
contain safe identifiers/codes, not business values or credentials. Downloaded
diagnostics, events and tracing hooks must not leak the richer explanation.
Review evidence and operational telemetry remain distinct.

### Server authority, recovery and compatibility

The server performs definitive schema, type, capability, scope and program
validation. Local checks improve feedback and must agree with the server; they
do not authorize publication or execution. Reuse server-owned fixture identity,
role and workspace checks. Never accept a caller-supplied team or privileged
role from a definition. New authors cannot use logic to bypass existing
operation access, independent review, required reasons, freshness/supersession,
exact proposal/result matching or stale/expired blocking.

Freeze the fixture-role matrix at C0: authoring/test/save/publish use the existing
author/operator grants, readers can inspect only authorized published/evidence
surfaces, and reviewers retain their separate per-run decision grants. This is
local fixture governance, not a claim of enterprise rule administration.

Input provenance and authority restrictions propagate through calculations and
decisions. An AI-draft annotation cannot be relabeled as trusted derived data by
passing through a logic node, then used to drive a branch, review proposal or
source argument that the current contract forbids. Apply the existing authority
rules to the transitive dependency graph at validation and execution, including
raw/imported AST and private definitions. Test both attempted laundering and
allowed read-only explanatory annotations.

Publication pins private and shared definitions alike. A private draft edit or
shared v2 does not mutate a published workflow, accepted run or saved review.
Deleting a draft cannot remove a pinned version. Do not introduce implicit
withdrawal or cascade-revocation behavior; any later lifecycle control must have
its own permission/recovery contract. Existing authorization checks remain in
force at reads and writes.

On restart, reuse committed step receipts; evaluate an uncommitted pure step only
against its pinned inputs, program and evaluator. Commit receipts and step state
through the existing durable transaction/reconciliation path. If an older
evaluator is unavailable, report unsupported capability; do not run the latest
semantics in its place when computation is required. The current runtime treats
interrupted `dispatching` as an unknown write outcome. Introduce a distinct,
verified pure-evaluation checkpoint/classifier with worker epoch fencing and
attempt limits; do not weaken that unknown-outcome rule for legacy or effectful
operations. A caller-supplied `pure` flag is insufficient proof.

Inspecting or reopening a run is read-only and never resubmits it. Retained
successful, failed and paused-review receipts remain readable and hash-verifiable
without invoking an interpreter, even after its evaluator is unavailable.
Unsupported evaluation blocks only a step that still needs computation, not
historical evidence access or an otherwise valid decision on already frozen
evidence. Explicit new runs/replays keep their existing separate semantics.

Retain original intent and idempotency key after an unknown acknowledgement.
Timeout or cancellation of observation does not cancel execution. Do not claim
that submission idempotency guarantees exactly-once application side effects.
Event ordering, retention, cursor expiry, duplicate handling and reconciliation
keep the existing endpoint-specific contracts; logic receipts must not reset
cursors or invent a second event stream with different guarantees.

Preserve existing release bytes/digests, schema versions and generated consumers.
New logic-bearing releases/bundles/manifests require explicit capability/schema
variants. New clients must retain old-release support; old clients must reject
new unsupported contracts clearly. A definition digest or evaluator change is
at least a behavioral change even when the input/output schema is identical.
Compatibility checks must not silently rewrite pins or classify a behavioral
change as safe solely because the types match.

## 6. Complete first scenario

Create **Choose support queue**, using entirely fictional routing rules.

Inputs: `age_minutes` (required nonnegative safe integer), `severity` (required
`normal`/`critical`), `contract_tier` (required nullable string). Enforce the
nonnegative domain through an explicit supported input constraint; C0 must
extend the new contract variant if the current schema cannot represent it.
Do not silently clamp negative input or alter old integer semantics.

Derived value: `remaining_minutes = 60 - age_minutes`. Outputs: the derived
integer, `queue` and a machine-readable `reason` from the table below.

| Row          | Condition                                                | Queue               | Reason                  |
| ------------ | -------------------------------------------------------- | ------------------- | ----------------------- |
| missing-tier | Tier is null                                             | `needs_information` | `missing_contract_tier` |
| critical     | Tier is standard/premium and severity is critical        | `urgent`            | `critical_severity`     |
| premium      | Tier is premium and severity is normal                   | `urgent`            | `premium_tier`          |
| elapsed      | Tier is standard, severity normal, remaining minutes ≤ 0 | `urgent`            | `target_elapsed`        |
| within       | Tier is standard, severity normal, remaining minutes > 0 | `standard`          | `within_target`         |
| Otherwise    | No ordinary row matches                                  | `manual_review`     | `unknown_contract_tier` |

Expected v1 examples include standard/normal ages 0, 59, 60 and 61; premium/normal;
standard/critical; unknown tier; null tier; and negative age as a validation
failure. Include an unseen valid age outside the example set to demonstrate
actual evaluation. An absent required tier is invalid, while explicit null is a
valid `needs_information` result.

Use v1 in **Ticket intake** and **Ticket reassignment**. The first workflow sends
the exact output to independent review and publishes only after approval. The
second can publish the evaluated synthetic recommendation without a review.
Neither sends a ticket to an external system. Also demonstrate rejection and an
evaluation failure that creates no reviewable result, using the separate probe
below. The support rule is total for valid inputs, so do not mislabel a rejected
negative-age submission as a runtime arithmetic failure.

For runtime failure/recovery tests publish a separate synthetic **Division
probe** with required decimal inputs `numerator` and `denominator`, explicit
scale 2/half-even division and one result. Include a successful 1.00/2.00 case
and an explicitly expected divide-by-zero case. Submit an unseen valid input
such as 7.00/0.00 through the installed client. The workflow run must block at
evaluation without creating a result or review packet. A guarded variant can
return a declared `needs_information` outcome; test it separately to prove lazy
conditional evaluation. This probe is not part of the support policy.

Change the synthetic target from 60 to 45 in v2. For a standard/normal ticket
aged 50, v1 returns `standard`/10 and v2 returns `urgent`/-5. Compare all retained
examples without overwriting v1 expectations. A failing inherited expectation
requires an explicit author change with a reason before v2 publication; retain
the before/after comparison. Upgrade only Ticket intake, publish a new workflow
release, and prove Ticket reassignment and historical intake runs retain v1.

Use both generated external clients to submit, persist intent/run ID, reopen,
consume an approved result, inspect a rejected run and recover from a lost
acknowledgement. Match the exact generated snippets shown in Studio.

## 7. Broader journeys and extension boundary

| Journey                        | User-authored logic                                                              | Additional capability needed                                                                       |
| ------------------------------ | -------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------- |
| Procurement line totals        | Explicit decimal line rounding, then totals grouped by currency                  | P1 bounded map/filter/group/aggregate; row IDs and empty-group semantics                           |
| Inspection packet completeness | Required document IDs versus structured attachment metadata; missing list/reason | P1 collection/set operations and pinned lookup list; no OCR required                               |
| Existing spreadsheet migration | Import supported formulas/table data, map inputs/outputs and verify examples     | P3 explicit subset, unsupported formula/macro report, no workbook execution                        |
| Policy described in prose      | Draft a candidate and ask about ambiguous boundaries                             | P4 optional provider-backed assistance; author owns expected outcomes                              |
| Specialist calculation         | Typed call to a developer-maintained function                                    | P5 isolated runtime/resource/permission model; never arbitrary code in Studio's privileged process |

Rule functions describe data transformations and decisions. Waits, timers,
human review, document arrival, external actions and retries belong to explicit
workflow orchestration. A common typed input/output contract does not make pure
rules, model calls, services and subworkflows operationally equivalent.

## 8. Decisions and acceptance ownership

The lead may resolve reversible implementation details within this contract,
recording final schemas and rationale at C0. No Finance-owner approval is needed
for fictional support examples or generic language semantics.

Product usability research should test whether authors can create a rule from
their own examples, recognize ambiguity, decide when to share a definition and
understand an upgrade's changed outcomes. Until an unfamiliar human performs
that exercise, usability is unmeasured. Do not treat an engineer's demo as that
evidence. Actual business policies, production roles, retention and external
system behavior remain owner decisions before their respective adoption.
