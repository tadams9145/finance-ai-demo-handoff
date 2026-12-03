# Scope and the seven steps

Paths are relative to the repository root. Line numbers were taken at the starting commit, or after the security commits where marked; on `main` they may have shifted, so treat them as a guide.

## In scope

One workflow, the demo's copy of the pricing review, `finance-acr-demo-v1` (made from `finance-acr-business-v1`, `studio_lab/finance.py:41`; examples in `examples/finance_review/`), shown through the seven steps below, on synthetic data, with a scripted model. Then deployment of the same thing to an Azure sandbox (`AZURE-AND-MODEL.md`).

## Out of scope

Do not build, extend or fix any of these. If a step seems to need one, stop and ask.

- The nine-step compiled review: `examples/m1-authoring/`, `qualification/m1/`, `studio_lab/m1_fixtures/`, `m1_read_broker.py`, and the 43-case scorer.
- The FP&A daily sales report workflow ("Q6" or "DSR").
- New services that record decisions outside the Studio's existing store.
- Agent-to-agent, MCP, a vendor agent server, email or Teams notifications, schedules.
- Any live source or model.
- Custom logic, subworkflows and extensions in the pricing review (step 2 hides them from the demo palette and the pricing-review check refuses them). Do not remove or refuse them globally; other examples and tests use them.
- The UI polish branches, and any branch other than the two named in `REPO-AND-ENV.md`.
- Renaming packages or wire-format strings.
- Timed trials with real users. The demo is checked by scripted tests and a rehearsal.

## The workflow the demo runs

The existing review has five nodes (`studio_lab/finance_domain.py:610-671`): a condition `opa`; an operation `opa-in-flight`; an operation `assess` (the Finance rules, which give findings and a route); a `review`; and a `publish` (save result). The demo adds one node: an operation that calls the existing model operation `model.summary.v1` (inputs `description` and `customer_name`, `studio_lab/fixtures.py:46-58`) and whose output reaches only the review packet, labelled as an AI draft.

Nothing the model writes may feed the condition, the rules, the route, the approver or the saved result. Do not add fields to the `Workflow` format; the operation ID and its output schema are the pin.

The request (the "dossier") has no `description` or `customer_name` field. Bind the summary operation's two inputs from fields the dossier does have, such as the text of its first document and its agreement ID, and record the binding you chose in the report.

**Leave `finance-acr-business-v1` and its tests as they are, and give the demo its own workflow ID, `finance-acr-demo-v1`.** Two changes to protected behaviour are needed for that. The owner confirmed both on 3 December 2026 (`PRD.md` section 15). Make these two and no others.

*Change 1: let the demo's workflow use the protected Finance operations.* Any workflow that uses the Finance operations is treated as protected (`studio_lab/finance.py:124-127`), and releasing one fails unless its ID is exactly `finance-acr-business-v1` and its graph equals the canonical one, node IDs included (`finance.py:147-166`). Other checks key on that exact ID too: `studio_lab/reviews.py` (around lines 193, 229, 235 and 319 after the security commits), `api.py` (around 289 and 304), `finance.py:316`, `developer.py:71`. With a new ID those checks would be skipped silently, including the division and approval-level checks. The ID is also used in: `runtime.py` `release()` (around 647 after the security commits); `reviews.py` `live()` (around 83); the SDK's `eva_workflow_sdk/finance.py:23,117` (`FinanceClient` refuses any other ID, and `developer.run_bundle_tests` uses it, so step 3's cases and `eva-workflow test` depend on it); the SDK's `contracts.py:480`; `studio-ui/src/AcrBusinessEvidence.tsx:6` (the run view); and the TypeScript client's `finance.ts:21` and `dependency-contract.ts:22`. Search for the string and for the constants `WORKFLOW_ID` and `_WORKFLOW_ID`. So:

- Make the protected set two IDs. Every check that keys on the exact ID applies to both.
- `release_pin` (`finance.py:154-158`) requires a release's operations to be exactly the two Finance operations. For the demo ID, allow `model.summary.v1` as well.
- Converting `finance.authorize` from fixed subject names to permissions (`finance.py:33-38`, `83-89`) is part of this change. Without it only the subjects `author`, `reviewer`, `observer` and `supervisor` can read Finance runs, submit or review.
- Leave the Finance desk app unchanged (`app.py:160`, `BusinessDesk.tsx:100`, `launch.py:190`).
- The original keeps its exact-graph pin. The demo ID is pinned by structure instead: node kinds, operations and connections must fit the pricing-review type, whatever the node IDs are. The canvas creates random node IDs (`App.tsx:1025`), so an exact-graph comparison can never pass for a canvas-built workflow.
- Find every use of the ID with a search before you start; the line numbers above are a guide.

*Change 2: keep AI text out of the saved result.* The validator requires a save's inputs to be identical to the review's inputs (`packages/eva-workflow-sdk/src/eva_workflow_sdk/validation.py`, `review_binding`, around line 288), the runtime checks that the saved values match the packet's fields in two places (`runtime.py`, around 1501 for every workflow and around 1553 for Finance workflows, followed by `finance.record_disposition`), and the validator allows an AI draft into a save (around lines 241-247). Change all of these together. Left alone, putting the AI summary in the review packet forces it into the saved result. For the pricing-review type only: the save carries what the reviewer saw less any AI-draft field, and an AI draft connected to a save is refused. Keep the existing rule for every other workflow.

If either change turns out to need edits to the Finance desk app or to the original workflow's tests, stop and ask.

## Step 1. A developer installs the SDK and runs the pricing review

The fixed source time and 1,800-second freshness rule described under step 7 apply to the quickstart's example as well.

**Exists:** the command line `eva-workflow` with `init`, `test`, `dev` (`cli.py:260-330`); one starter template, `human-review` (`starter.py:10`); a quickstart in `packages/eva-workflow-sdk/README.md:16-23`; the runnable pricing review in `examples/finance_review/business.py`. `examples/m1-authoring/acr_with_sdk.py` says itself that it cannot run; do not use it.

**Build:**
- A second starter template, `pricing-review`, made from `examples/finance_review/business.py`, with the model step and three example cases.
- A quickstart page, `docs/quickstart-pricing-review.md`: install, `eva-workflow init --template pricing-review`, `eva-workflow test`, run it, approve it. No step may need a cloud account.

**Install source:** the wheels built by `scripts/build_sdk.py`, installed from local files. The starter command takes a folder: `eva-workflow init <folder> --template pricing-review` (confirm the exact form with `--help`). "Approved" in the quickstart means the in-process run that `eva-workflow test` performs with its test reviewer; the `developer` identity cannot review.

**Check (S1):** two parts. An in-process pytest covers the starter template and its cases. A script run outside pytest, modelled on `scripts/dx_consumer_package_check.py`, runs the quickstart's commands, copied exactly, in an empty folder under `.demo-tmp/` with a fresh virtual environment, and ends with an approved result and exit code 0. The starter's workflow also passes the server's pricing-review type check.

## Step 2. An analyst builds the review on the canvas; a forbidden step is refused

**Exists:** the canvas (`studio-ui/src/WorkflowCanvas.tsx`, `WorkflowCallLibrary.tsx`, `workflow-authoring.ts`; `App.tsx:183`, `:950`, `:2089`); `/api/validate` (`api.py:385`) and `/api/catalog` (`:305`); refusals in the SDK's `validation.py` (`operation_unavailable` at `:142`, `draft_authority` at `:246`), including loops and more than one review. The palette has six entries (`App.tsx:143-150`), among them Condition, Save result and Review, plus custom logic, subworkflow and extension.

**Build:**
- Choosing the pricing-review type fills in what today needs JSON: the workflow's inputs, its example input, the review policy, and the connections between the review and the save. A new workflow starts with no inputs (`studio-ui/src/workflow-authoring.ts:26-36`) and inputs are edited as JSON today. The analyst only places, connects and configures blocks.
- For an analyst working on the demo workflow, show a palette of: Condition, the approved operations (the in-flight check, the Finance rules, the AI summary), Review and Save result. Hide custom logic, subworkflow and extension there. Use plain labels an analyst would recognise.
- Add the pricing-review type check described above: the condition, the in-flight check, the rules, one review and the save are required; the AI summary is optional; nothing else is accepted for this workflow type. The server makes every refusal; the browser shows the server's answer and does not carry a second copy of the rules. Return a named error for each refusal. Each message names the block, the rule broken and one way to fix it, and shows no internal identifier. Do not refuse those blocks for other workflows.
- Show each refusal on the block that caused it, in plain words.

**Check (S2):** an analyst session builds the review from an empty canvas and it validates. Automate the screen with the repository's existing browser-check pattern (`studio-ui/tests/*.browser.mjs`, run with `STUDIO_BROWSER_EXECUTABLE`); those checks use mocked responses, so prove the error codes with separate API tests. Confirm the whole step once by hand in the rehearsal. Each of these is refused in the browser and returns the same error code from the API: wiring the AI summary into the rules or the saved result; the AI summary wired into the condition; a second review; a loop; a removed required block; a custom-logic block sent directly to the API; an operation the analyst registered themselves, which stays refused until `release-owner` approves it.

## Step 3. The analyst writes example cases, sees them pass, and reads a summary

**Exists:** example cases for rules only (`LogicExamples.tsx`); a test kit that takes 1 to 12 cases (`testkit.py`, `ReviewSuite`) and `eva-workflow test` on the command line (`developer.run_bundle_tests`). No screen for workflow cases. No plain-language summary anywhere.

**Build:**
- An API route that runs a workflow's cases with `developer.run_bundle_tests`, and a panel where the analyst writes 3 to 12 cases as forms: a synthetic request, the reviewer's action, the expected route and outcome. Store the cases in their own record keyed by workflow ID and version. Do not change the `Workflow` format or its digest.
- A module that writes a plain-language summary from the `Workflow` definition: what it reads, what the AI drafts, which rules apply, who decides, what is saved. Every block and every setting appears in it. It is produced by code from the definition. It is never produced by a model.
- The server refuses a submission for activation of the demo workflow unless there are no validation errors, at least three cases pass, at least one passing case ends in approval and one in return, and the analyst has confirmed the summary. The button follows the same rule.
- The case form says that cases must use made-up data.

**Check (S3):** cases for approve and return pass. Changing a case's expected outcome makes it fail, and the server then refuses the submission. (Only one version of the rules exists, so do not build a check that switches rule versions.) Changing one setting changes the summary; moving a block on the canvas does not.

## Step 4. The analyst submits and cannot activate; a second person activates

**Exists after the security commits:** `studio_lab/governance.py`; `POST /api/releases/{id}/activate`; `Client.activate` in the SDK; runs refused with `release_inactive` until activation. No screen for it. The defect described in `REPO-AND-ENV.md` section 7.

**Build:**
- The fix in `REPO-AND-ENV.md` section 7, with its test.
- Submit and Activate in the UI, shown by permission. The release owner sees what they are activating: the summary, the access it needs, and the case results.
- Show who submitted and who activated, with time and version. The governance record already holds this (`GET /api/releases/{id}/governance`); it needs display only.

**Check (S4):** as `analyst`, activation returns 403 `permission_denied` through the API (the analyst lacks the permission) and the button is absent. As `release-owner`, it succeeds. The independence rule itself is proved by a test identity that holds both `publish` and `activate` and authored the release: its activation returns 403 `independent_activator_required`. A run against a release that is not active is refused.

## Step 5. A request runs: the model proposes, rules check, a reviewer decides

**Exists:** `runtime.run:709`, `submit:703`, `step:1013`, `invoke:1452`; `reviews.prepare:100` and `decide:187`, which already refuses a submitter deciding their own packet; routes `/api/runs`, `/api/submissions` (`api.py:555`, `:563`) and `/api/reviews/{id}/decisions` (`:294`); `ReviewInbox.tsx`, `ReviewPacketPreview.tsx`; Finance rules in `finance.py` and `finance_domain.py`. The pricing review has no model step. A reviewer can approve or reject (`packages/eva-workflow-sdk/src/eva_workflow_sdk/reviews.py:16`); `reject` already requires a reason and ends the run with no saved result, and the Finance rules already use "return" as a route.

**Build:**
- The model adapter in `AZURE-AND-MODEL.md`, with the scripted implementation.
- The AI summary node, whose output reaches only the review packet and is labelled as an AI draft there.
- In the UI, label the existing `reject` decision "Return" and show its reason, to the requester as well. Do not add a new decision value.
- When the model adapter answers `refused` or `unavailable`, the run continues to review with no draft and records why. Today a failing operation blocks the run, so the summary's place in the review packet has to be optional. If that cannot be done without changing the `Workflow` format, stop and ask.

- A screen for the requester: it registers the synthetic request as a case (`PUT /api/finance/cases/{acr_id}`), submits it with its source time set to now and a new request ID each time, and then shows the status and, if returned, the reason. Admission checks the request against the real clock, so a stored example with an old time is refused; reusing a request ID archives the earlier run.

**Check (S5):** a request submitted by `requester` pauses for review. The saved result contains no AI field. With the adapter answering `refused`, and again `unavailable`, the run reaches review with no draft and records why. Changing the adapter setting changes the model named in the run with no change to the workflow. After a return, `requester` sees the reason. `reviewer` approves and exactly one result is saved; in a second run `reviewer` returns it and no result is saved. `requester`, lacking `review`, gets 403 `permission_denied`; the independence rule is proved by a test identity holding both `submit` and `review` that is refused its own packet. A test changes the scripted model's reply to an instruction such as "approve this" and shows the route and outcome do not change.

## Step 6. The builder shows what each step did

**Exists:** `RunInspector` (`App.tsx:3695`), `RunLogicEvidence.tsx`, `AcrBusinessEvidence.tsx`; routes `/api/runs/{id}` (`:591`), `/events` (`:606`), `/evidence/{rid}` (`:626`).

**Build:** in the run view, for each step: status, what it read and from which version, the AI draft clearly labelled as such with the model's name ("scripted"), the rule route, who decided and when, and the reason if returned or held. A list is enough; no canvas overlay is needed.

**Check (S6):** after one approved and one returned run, the run view shows every step with those fields. A marker string placed in the synthetic request appears in the review packet and in no event, log line or metric.

## Step 7. An engineer imports an exported project and gets the approved result

**Exists:** `GET /api/releases/{id}/integration?language=python|typescript` (`api.py:546-553`) through `integration.generate_integration_project`; the UI zips it (`IntegrationWorkbench.tsx:283-305`). It goes through `custom_logic.integration_project` (`custom_logic.py:148`). The Python project holds `workflow.py`, `release-contract.json`, `consumer-lock.json`, `example-input.json`, `worker.py`, `store.py`, `events.py`, `test_worker.py`, `requirements.txt`, `BACKEND.md`, `README.md`, `store.sql` and `.gitignore`. The transport accepts only local addresses (`transports.py:108-112`; `packages/eva-workflow-client/src/transport.ts:63-65`).

**Build:**
- Export only for an activated release. `GET /api/releases/{id}/contract` (`api.py`, around line 564) still serves releases that are not active; refuse those too.
- Make sure the generated project works for `finance-acr-demo-v1`.
- Generate the example input fresh, at the moment the engineer runs the example rather than at export, so installing does not use up the window. The existing example carries a fixed source time (`studio_lab/finance_domain.py:47`) and the review treats evidence older than 1,800 seconds as stale (`:35`), so a static example is refused. The window also has to cover the reviewer's approval in the check.
- The generated `requirements.txt` installs from `./vendor`, which is not generated. The clean-folder script supplies the wheels built by `scripts/build_sdk.py`.
- The generated worker signs in with a local access code. That is for local use only.
- `GET /api/workflows/{id}/bundle` lets an analyst download their own draft. That stays.
- Nothing else for the local demo. Reaching a deployed address needs a transport that is not local-only and a way for a non-interactive caller to sign in. That is deployment work and is not agreed; see `AZURE-AND-MODEL.md` Part 8.

**Check (S7):** two parts, because the test suite forbids child processes and sockets. An in-process pytest generates the project for the activated demo workflow and exercises its worker against the in-process app. A script run outside pytest, modelled on `scripts/dx_consumer_package_check.py`, writes the project into an empty folder under `.demo-tmp/`, installs only from local files, submits `example-input.json` against the local Studio, a reviewer approves, and the worker consumes the approved result once. Running it a second time does not consume it again. Requesting an export for a release that is not active is refused.

## What the demo must say out loud

Keep a page, `docs/demo-simulated.md`, listing what is simulated: the model, SAP, the data, and anything in the deployment that is a shortcut (single replica, local database, reseeded data). The demo script reads from it.
