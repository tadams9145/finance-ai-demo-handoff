# Custom logic — new-session handoff

> **Current implementation branch.** The active session targets C0–C3 and the synthetic, offline portions of P1–P5 in `custom-logic-complete`. See [the frozen interfaces](CUSTOM_LOGIC_CONTRACT.md) and [delivery status](CUSTOM_LOGIC_PROGRESS.md). The original planning scope and checkout references below describe the prior handoff.

Prepared 17 November 2026. This handoff is for the next implementation session.
**No custom-logic engine or authoring UI has been implemented by this planning
turn.** The only intended changes in this turn are the four custom-logic
documents. The corresponding planning commit can be located with
`git log -1 --format='%h %s' -- docs/CUSTOM_LOGIC_SESSION_HANDOFF.md`.

## Start here

**Collaboration setup update:** Use the dedicated implementation worktree at
`/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-worktrees/custom-logic`
on `codex/custom-logic-integration`. It starts from local `develop`, including the
planning and collaboration-setup commits. Read [WORKTREE_SETUP.md](WORKTREE_SETUP.md).
The original application/planning checkpoint below remains historical context.
Remote setup is pending a destination; this is not a claim of a successful push.

Workspace: `/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab`.
Branch at inspection: `codex/visual-workflow-experiment`.
Application baseline: `16cec31` (clean working tree before these documents).

1. Read [CUSTOM_LOGIC_SPEC.md](CUSTOM_LOGIC_SPEC.md).
2. Follow [CUSTOM_LOGIC_IMPLEMENTATION_PLAN.md](CUSTOM_LOGIC_IMPLEMENTATION_PLAN.md).
3. Use [CUSTOM_LOGIC_KICKOFF_PROMPT.md](CUSTOM_LOGIC_KICKOFF_PROMPT.md) as the
   copy-ready instruction for implementation.
4. Establish the actual current state before edits; this checkpoint is not a
   claim that the checkout or running processes can never change.

The user asked for a platform-wide way for end users to define custom logic,
not only an Excel replacement. The preceding discussion was read-only. This turn
was authorized to create the specification, plan and handoff. The kickoff
prompt, when invoked by the user, authorizes the next session to implement the
bounded C0–C3 core and make local commits. It must not stop after another plan.

## Product decision and scope

Start with contextual **Calculate a value**, **Define a decision** and library
**Create reusable step** entry points. Use a deterministic typed language for
formulas and unique-match decision tables, with expected cases, explanations,
private/shared definitions, immutable versions and explicit adoption. The first
scenario is fictional support routing, used by two workflows. Change v2 and
upgrade only one workflow, preserving the other and historical runs.

The broader roadmap covers collection transforms, reference tables, reusable
subworkflows, imports, AI drafting and isolated developer extensions. C0–C3 is a
complete first deliverable, not a claim those later increments are built.
Natural-language inference and arbitrary spreadsheet execution are not part of
the first language. Real AI calls require a separately approved provider setup.

GPT-6.2 Astra at high reasoning effort participated in the read-only design
deliberation. Its recommendation emphasized contextual authoring, independently
expected examples, pure logic versus orchestration, unique-match tables and
explicit version changes. That is design advice, not independent review of code
that does not yet exist.

The generic engine is a **new engineering gap**. Earlier statements that the
bounded Finance demo engineering was finished did not mean general custom-logic
authoring existed. Unanswered Finance policies are not a reason to postpone the
generic platform. Apply no invented Finance policies to the accepted workflow.

## Preserved application baseline

| Item                     | Verified reference at planning time                                                       |
| ------------------------ | ----------------------------------------------------------------------------------------- |
| Latest commit            | `16cec31` — Record remaining Finance and platform input dependencies                      |
| Prior implementation     | `c6e1de0` — Harden Finance Desk interactions and complete offline qualification follow-up |
| Prior demo               | `3cb8dcc` — Prepare isolated Finance workflow demo and presenter walkthrough              |
| SDK/runtime              | 0.9.0                                                                                     |
| Finance Desk             | 0.3.1                                                                                     |
| Accepted Desk project    | `build/finance-acr-business-20261116-r4/project`                                          |
| Accepted archive         | `build/finance-acr-business-20261116-r4/eva-finance-desk-0.3.1-project.tar.gz`            |
| Reused SDK artifacts     | `build/finance-acr-sdk-20261116-r2`                                                       |
| Latest frontend evidence | `provenance/finance-acr-qualification/frontend-r2`                                        |
| Published seed release   | `rel_c11e92080a394de281235edd`                                                            |
| Workflow digest          | `42ee3f2af2d104284510806059e4cd4a747595c9d9da73c607f138c033ce1037`                        |
| Project manifest SHA-256 | `a3fa9e75a07ac38aeae4b990ac5f242543bebc0e9f473cd8645c5e3e7b18606f`                        |

These identities are recorded by [FINANCE_ACR_QUALIFICATION.md](FINANCE_ACR_QUALIFICATION.md).
They are preservation references, not new hashes or test results produced by this
documentation turn. Verify applicable identities before packaging new work.

Preserve `src/eva_force/`, the original backend fixture, sibling
`../eva-force-backend-fixture`, all existing databases/open drafts, accepted
builds and historical evidence. In particular, do not renew or reseed the retained
`build/finance-demo-20261116-r1` workspace to make expired evidence look fresh.
Create new synthetic workspaces and new output directories.

## Existing qualification: what passed and what did not

The latest qualification report records the following for the Finance baseline;
these checks were **not rerun for the planning documents**:

- 992 Python tests passed, with 22 dependency deprecation warnings.
- Frontend: 25 Desk tests, four Studio authoring tests and eight Inspector cases;
  typing, formatting and isolated builds passed.
- Installed F01–F11 consumers, Python/TypeScript parity, exact generated examples,
  legacy coexistence and actual packaged loopback HTTP recovery passed.
- Project integrity: 67 files, 86 source fingerprints and 68 archive members.
  SDK artifacts/executable sources were reused unchanged, with one disclosed
  non-executable UX contract delta in `sdk-reuse-final.json`.
- Independent Astra review/re-review had no unresolved confirmed finding for
  that delivered scope.
- The repaired scoped static UI audit completed with strict exit 1 and five
  retained false positives. This is **not** a clean strict audit pass. Generated
  vendor whitespace findings are retained separately from passing source checks.
- Full Chrome/axe, actual desktop/laptop/narrow visual interaction and
  keyboard/focus qualification remain open. At the last qualification there was
  no callable permitted browser connection. Earlier spawned Chrome aborted in
  macOS registration before loading EVA; targeted native checks were separate.
- First-time human usability and Finance-owner acceptance remain unmeasured.

Rediscover browser tooling in the new session and use applicable browser
instructions. Installed Playwright/axe packages alone do not establish that an
authorized browser control surface is available. Preserve exact blocking errors;
complete independent checks and report the remaining gap without a bypass.

## Source map and compatibility traps

| Area                   | Existing source                                                                                                                                | Integration implication                                                                                                            |
| ---------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| Shared Python contract | `packages/eva-workflow-sdk/src/eva_workflow_sdk/contracts.py`                                                                                  | Strict schemas; existing decimal/date string formats, null/optional fields, safe numbers and nested/payload bounds                 |
| Graph validation       | `packages/eva-workflow-sdk/src/eva_workflow_sdk/validation.py`                                                                                 | Dominating bindings, no graph cycles, review/publish exactness and AI-draft restrictions must remain                               |
| Release identity       | Python SDK `release_contract.py`, `bundles.py`, `release_comparison.py`                                                                        | Existing material contains workflow/operations/team; new logic material needs an explicit versioned extension                      |
| Generation             | Python SDK `codegen.py`, `integration.py`, `consumer_lock.py`, `templates/integration/`                                                        | Generate both languages from immutable releases, update locks/projects/snippets together                                           |
| TypeScript contracts   | `packages/eva-workflow-client/src/types.ts`, `wire.ts`, `release-contract.ts`, `release-compatibility.ts`, `bound-workflow.ts`                 | Mirror new shapes and bounds; do not create a second arithmetic interpreter                                                        |
| Runtime                | `studio_lab/runtime.py`, `api.py`, `graph.py`, `run_events.py`                                                                                 | Existing equality branch and fixture/code-defined operation dispatch; add pure logic dispatch, persistence and receipt integration |
| Existing Finance math  | `studio_lab/finance_domain.py`                                                                                                                 | Reuse as evidence of exact calculation patterns, not as an end-user rule engine or new policy source                               |
| Studio                 | `studio-ui/src/App.tsx`, `WorkflowCanvas.tsx`, `WorkflowInputs.tsx`, `workflow-authoring.ts`, `IntegrationWorkbench.tsx`, `workspace-route.ts` | Contextual authoring, shared controls, release selection and direct evidence navigation                                            |
| UI foundations         | `studio-ui/src/components/ui/`, `styles.css`, `tokens.css`; `DESIGN.md`, `UX-CONTRACT.md`                                                      | Single UI owner; generated tokens originate in DESIGN.md                                                                           |
| Packaging/parity       | `scripts/build_sdk.py`, `build_api_docs.py`, `dx_schema_parity_check.py`, `dx_schema_parity_check.mjs`, `dx_consumer_package_check.py`         | Reuse local artifact/build conventions and add capability-specific checks                                                          |

At baseline, workflow schema versions are 1–3, node kinds are operation/condition/
publish/review, and release-contract/bundle versions are 1. Operation schemas are
1–2. Current schemas restrict inputs/outputs to 12, workflows to 20 nodes/30
edges, and reject unknown keys. Existing release readers recompute canonical
digests. Changing default serialization can invalidate historical releases;
test exact old bytes and keep new material in a new variant.

The baseline packages do not contain a general expression parser, reusable rule
definition store or decision-table editor. Synthetic API registration records
fixture responses; it does not turn supplied JSON into user-authored calculations.

Three additional integration traps were confirmed during the document review:
the API's global raw-body limit and legacy import limit are 65,536 bytes; the
builder copies only flat `studio_lab/*.py` modules; and startup treats interrupted
`dispatching` as an uncertain operation outcome. Coordinate new format/request
limits without raising old limits, verify all new modules are packaged, and use
a separately verified/fenced pure-evaluation checkpoint without weakening
unknown-write handling. SDK shape/hash checks must remain runtime independent;
authoritative evaluation and publication attestations stay server-owned.

The support rule is total for valid inputs. Use the specification's separate
Division probe for runtime failure evidence, with an expected-error case and an
unseen valid zero-denominator submission. An invalid negative-age request is
input validation evidence, not a runtime calculation-failure demonstration.

## Planning review

The same GPT-6.2 Astra high agent reviewed the draft documents and focused source
paths, with no application edits or test runs. Its findings prompted explicit
error-case expectations, coordinated size limits, fenced pure recovery, one
trusted publication gate, transitive input authority, exact table/decimal
semantics, case-change audit and file-ownership/packaging exceptions. This review
qualifies the planning material only; implementation and its independent review
are still future work.

Focused re-review closed all eight findings, with no unresolved material
contradiction across the four documents. The reviewer performed no application
tests. Documentation checks passed: local Prettier, relative-link/fence checks,
complete CL-R01–R15 and CL-T01–T25 identifiers, and absence of application-file
edits. Git whitespace verification is part of the final planning commit check.

## Instructions and environment

Read `/Users/tyler.a.adams/.codex/AGENTS.md` and discover applicable ancestor/
nested instructions again. This planning inspection found no repository
AGENTS.md; the user supplied the general Ecolab context instructions.

Use the local Python environment, Node dependencies and local package cache.
Python 3.12 and SDK/runtime 0.9.0 were available at the prior checkpoint; verify
current executable/dependency versions before relying on them. No registry
downloads, remote assets/fonts/CDNs, live model calls or automatic telemetry
export. Use available relevant UI guidance before interface changes.

Do not assume historical ports are free. Ports 8820/8822 were previous previews;
8853/8854 were the latest demo/test ports and closed at the preceding handoff.
An unrelated Python service on 8085 was previously observed. These are historical
observations, not a fresh listener audit. This documentation turn started or
stopped no service. Inspect current process ownership before starting anything.

Use only task-owned foreground processes bound to verified-unused loopback
ports. Keep their execution handles. No launchctl, LaunchAgents, background
persistence, Terminal automation, detached-process wrappers or security-setting
changes. Stop owned processes normally and verify ports close. Never kill a
user-owned listener to obtain a convenient port.

## Remaining Finance boundaries

The user confirmed on 17 November that approved Finance/platform inputs are not
yet available. The canonical C01–C12 register remains
`../EVA Force – Sprint Team/04-decisions-and-evidence.md` (relative to repository
root). Reconcile it only if new decisions are supplied; do not create a competing
policy register. Real pricing/guideline/routing/SLA/risk/retention rules,
documents, providers, identity, hosting and downstream bindings stay outside
this generic synthetic implementation. DSR is its own workflow requirement.

## First actions in the new session

Perform C0, write the shared implementation contract and durable progress record,
then assign the six GPT-6.1 Sol writers with the plan's exclusive ownership. The
lead integrates and owns manifests/build/version coordination. Prove the first
vertical slice before expanding reuse. Complete C0–C3, obtain independent Astra
high review of final code/artifacts, fix findings and obtain focused re-review.

No application tests or UI screenshots were produced by the planning turn. Its
own verification is document consistency, repository-relative source links and
Git diff/whitespace checks. The new session must produce new evidence for the
new capability rather than inheriting the Finance suite's pass count as proof.
