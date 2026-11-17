# Copy-ready implementation prompt

> **Current implementation branch.** The active session targets C0–C3 and the synthetic, offline portions of P1–P5 in `custom-logic-complete`. See [the frozen interfaces](CUSTOM_LOGIC_CONTRACT.md) and [delivery status](CUSTOM_LOGIC_PROGRESS.md). The original planning scope and checkout references below describe the prior handoff.

Paste the text below into a new Codex session with access to the local workspace.
This prompt authorizes the complete C0–C3 core; the plan's P1–P5 roadmap remains
explicit later scope. It does not authorize production integrations.

---

Implement the custom-logic authoring capability in EVA Workflow Studio. Act as
engineering lead and integration owner. Use coordinated **GPT-6.1 Sol**
implementation subagents, followed by an independent **GPT-6.2 Astra** reviewer
at **high** reasoning effort. Do the work, integrate it, test it, document it and
commit completed milestones locally. Do not stop after producing another plan.

Implementation workspace:
`/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-worktrees/custom-logic`

Use its branch `codex/custom-logic-integration`, created from the shared local
`develop` baseline. The primary repository remains at
`/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab`; preserve that
checkout and its active preview. Read `docs/WORKTREE_SETUP.md` for setup status,
dependency isolation and collaboration rules. Verify these paths and branches
before work; do not assume a remote has been configured or pushed.

Read these four documents first:

- `docs/CUSTOM_LOGIC_SPEC.md`
- `docs/CUSTOM_LOGIC_IMPLEMENTATION_PLAN.md`
- `docs/CUSTOM_LOGIC_SESSION_HANDOFF.md`
- `docs/CUSTOM_LOGIC_KICKOFF_PROMPT.md`

## Objective and authorized scope

Complete C0–C3 of the implementation plan. An end user must be able to visually
author a calculated value and a decision table, test independently expected
examples, inspect actual explanations, save privately or publish a reusable
version, use it in two workflows and explicitly upgrade one workflow. Generated
release-bound Python and TypeScript projects must execute the resulting
workflows outside the repository using locally packaged artifacts.

Implement executable rules on previously unseen valid inputs. A fixture lookup,
JSON-only editor, standalone evaluator, mock UI or new planning document does
not complete the scope. The authoring language and SDK contract should remain
independent of the internal graph framework. Reuse the existing runtime rather
than undertaking an unrelated framework migration.

The plan's P1–P5 collection transforms, subworkflows, imports, genuine AI
assistance and developer/service extensions remain later increments. Preserve
their extension boundaries and report them as unimplemented. Do not silently
reduce C0–C3 or claim later capabilities were delivered. Generic logic authoring
does not depend on unanswered Finance business policies.

## Establish the actual baseline

1. Read `/Users/tyler.a.adams/.codex/AGENTS.md` and every applicable repository
   instruction. Discover/read relevant available UI guidance before UI changes.
2. Read `DESIGN.md`, `UX-CONTRACT.md`, current SDK/developer-runtime/package
   READMEs, `SDK_DX_CONTRACT.md`, `SDK_DX_HANDOFF.md`, the earlier SDK handoffs,
   `docs/FINANCE_ACR_CONTRACT.md`, `docs/FINANCE_ACR_PROGRESS.md` and
   `docs/FINANCE_ACR_QUALIFICATION.md`. Follow references where needed to preserve
   review, durability, events, compatibility and packaging guarantees.
3. Inspect Git state, current code, dependencies, build manifests and acceptance
   evidence. The documented baseline was `16cec31` on
   `codex/visual-workflow-experiment`; SDK/runtime 0.9.0 and Desk 0.3.1. The
   planning docs follow that checkpoint. Reconcile newer work and preserve
   unrelated changes. Do not reset the checkout to the historical baseline.
4. Inspect running ports and identify owners before starting anything. Historical
   preview ports 8820/8822 and 8853/8854 are not reservations. Do not stop existing
   services to reuse their ports.
5. Reuse completed mechanisms and retained acceptance evidence. Do not rebuild
   the Finance app or count its old tests as proof of the new capability.

## Contract first, then coordinated implementation

Complete C0 and write `docs/CUSTOM_LOGIC_CONTRACT.md` before parallel writers
implement dependent interfaces. Freeze exact schemas/capabilities, canonical
material, evaluator version, API/function signatures, failure codes, type and
numeric semantics, bounds and golden test vectors. Existing strict wire formats
and release digests need explicit versioned extensions. Keep legacy support.

Include output/error expectation variants, case-change audit, the server-only
publication/attestation gate, transitive input authority, fixture-role matrix,
numeric intermediate limits and single-round division. Coordinate raw streamed
request/envelope and aggregate bundle/release bounds; existing 65,536-byte
legacy limits must not be raised globally. Keep client-local validation runtime
independent and ensure all new runtime modules are included in installed wheels.

Use the plan's six non-overlapping implementation owners:

1. Logic engine: bounded parser/type checker/interpreter, table analysis,
   arithmetic, explanations and engine tests.
2. Python SDK/contracts: shared schemas/validation, immutable release/bundle
   extensions, clients/code generation/templates, compatibility and tests.
3. TypeScript SDK: matching contracts/validation/clients/compatibility and tests.
4. Runtime: logic drafts/publication/storage/API, server authorization, graph
   dispatch, durable receipts/recovery and runtime tests.
5. Studio: contextual editors, examples, library/reuse/version comparison,
   inspector and frontend tests. This agent alone owns shared UI primitives,
   tokens, global styles and maintained design/UX documents.
6. Consumer verification: independent scenarios, parity, exact generated projects,
   installed-package and actual HTTP rehearsals, evidence.

You own public interface decisions, shared written contracts, repository
package/build manifests and version coordination, integration, review and commits.
Generated template manifests remain with the Python owner, design/UX docs with
the UI owner and consumer verification scripts with the consumer owner.
Use the implementation plan's exact file exclusions; assign existing tests before
agents edit them. No overlapping edits or competing contract definitions. Keep
the lead plus six writers within seven slots; run the reviewer after slots free.
If a requested model is unavailable, report the actual limitation and clearly
state any substitution rather than pretending the requested model ran.

## First vertical slice and subsequent integration

Build the fictional **Choose support queue** scenario exactly as specified:
`remaining_minutes = 60 - age_minutes`, with explicit null/unknown tier cases,
critical/premium routing, a unique-match table and named outputs/reasons. Show
an input not present in the examples being evaluated correctly.

Complete this lifecycle:

- Author/save/test through Studio, publish an immutable definition/workflow and
  submit through a clean external generated consumer.
- Persist original request intent/key before submission and accepted run ID
  afterward; reopen a paused run without resubmitting it.
- Independently approve the exact output, consume the completed result, inspect
  rejection and show that a failed calculation produces no review candidate.
  Use the separate Division probe for the runtime failure; a rejected negative
  age is only an input-validation failure. Retain distinct expected-error cases.
- Reuse v1 in Ticket intake and Ticket reassignment. Publish v2 with a fictional
  target of 45, compare changed outputs while preserving old expectations,
  explicitly upgrade only intake and prove reassignment/history retain v1.
- Test crashes before/after receipt commit and uncertain acknowledgements while
  preserving the original pin, input and request identity.

Integrate and verify each milestone before advancing. Continue through C3,
including both installed SDKs, exact generated projects, workbench snippets,
offline docs, capability readiness, regressions and independent review.

## Correctness requirements

- The server is authoritative. Pure rules cannot grant permissions, approve a
  run, write to sources or change caller edges. Preserve independent review,
  required reasons, exact proposal/result matching and stale/expired/superseded
  blocking.
  Apply one server qualification gate to private/shared/imported definitions;
  client flags/imported attestations do not grant authority. Logic cannot launder
  an AI-draft annotation into a trusted branch/review/source argument.
- Pin full logic material and evaluator semantics transitively in releases.
  Draft edits/new shared versions never mutate old runs or clients. Unsupported
  semantics fail clearly; do not execute a newer evaluator as a substitute.
- Reuse existing decimal/date/null schemas. Keep arithmetic exact and rounding
  explicit. Distinguish missing/null/zero/empty and require guarded optional
  access. Use bounded AST interpretation, never arbitrary eval/exec or an LLM.
- Unique-match means overlap is an error, even with equal outputs. Otherwise
  is explicit. Explain analysis limitations and enforce runtime ambiguity.
- Expected answers are authored separately from actual outputs. Never replace
  expected results automatically to obtain a passing test.
  Preserve stable case IDs and reasons for changed or removed expectations.
- Reading/reopening history does not execute. Observation timeout/cancellation
  does not cancel execution. Unknown writes retain their original intent/key
  and use explicit reconciliation/retry. Submission idempotency does not imply
  exactly-once downstream effects.
  Recover pure evaluation only through verified pinned inputs, explicit epoch
  fencing and bounded attempts. Keep interrupted operation dispatch uncertain.
  Retained success/failure/paused-review evidence stays readable without an
  interpreter even after an evaluator is unavailable.
- Keep rich authorized evidence separate from redacted errors/diagnostics,
  events and optional operational traces. Preserve existing cursor, retention,
  ordering, deduplication and reconciliation guarantees.
- Preserve legacy workflows/releases/clients, Finance release guards and existing
  serialized hashes. Do not loosen schemas globally to support the new node.

## Environment, preservation and design

Everything starts synthetic and offline. Use installed dependencies/assets and
local package artifacts; no registry downloads, remote fonts/CDNs, live model
calls or automatic telemetry export. Do not invent Finance rules. DSR stays
separate; Springboard draft write-back remains undecided and final SAP posting
stays Springboard-owned.

Preserve the original backend, `src/eva_force/`, sibling
`../eva-force-backend-fixture`, existing databases/open drafts, accepted builds
and retained evidence. Use fresh isolated build/output directories and disposable
workspace copies. Record source/build/package hashes. Never overwrite accepted
artifacts or reseed a retained demo to bypass expired evidence.

Use only task-owned foreground processes on verified-unused loopback ports.
No launchctl, LaunchAgents, detached persistence, Terminal automation or changes
to security settings. Keep process handles, stop normally and verify ports close.
Do not leave an owned preview running unless explicitly requested.

Keep the current professional desktop design and shared components. Preserve
entered values, keyboard focus, revision conflicts and honest status. Provide
usable narrow layouts and accessible formula/table editing; no JSON-only
substitute for the intended end-user authoring surface.

## Verification and independent review

Run every applicable CL-T01–T24 case in the plan, focused unit/contract tests,
strict typing/formatting/static checks, builds, cross-language validation,
installed-package and exact-example tests, review/rejection, restart/uncertain
acknowledgement, duplicate/cursor-expiry, redaction, tracing isolation and
existing acceptance regressions. Use independently specified expectations.
Do not weaken assertions to obtain a pass.

Inspect the actual UI at desktop/laptop/narrow sizes; test keyboard/focus,
overflow, loading/error/conflict states and accessibility through permitted
browser tooling. Rediscover availability. Historical automated Chrome/axe
qualification was incomplete; static/component checks are not a browser pass.
If an environment restriction blocks a check, preserve the precise evidence,
finish all independent work and report that gate open. Human first-time
usability (CL-T25) is unmeasured unless a real unfamiliar user participates.

After implementation/integration, have GPT-6.2 Astra high review actual code,
generated projects, final artifacts, tests and evidence without editing. Resolve
confirmed findings and obtain focused re-review against the rebuilt final bytes.
Report which checks the reviewer actually ran versus evidence it inspected.

## Autonomy, progress and final output

This prompt authorizes implementation, reversible local decisions, tests,
isolated builds and local milestone commits. Continue without repeatedly asking
for approval. Do not push, deploy, publish externally, contact others or touch
production. Resolve routine engineering choices; only genuinely missing owner
decisions should block dependent work, and independent work should continue.

Maintain `docs/CUSTOM_LOGIC_PROGRESS.md` so a new session can resume without
reconstruction. Give concise progress updates about completed work, findings and
the next dependency. Record implemented status separately from qualification.

Finish with capabilities by milestone, commit hashes/working-tree status, actual
test and review results, evidence/screenshots, remaining limitations, a precise
fresh isolated preview recipe and the state of all owned processes. Never call
a milestone fully qualified when required browser/human verification is missing.
