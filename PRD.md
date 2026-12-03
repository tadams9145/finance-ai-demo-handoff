# Product requirements: Workflow Studio and its SDK

3 December 2026 · Draft 2, after two independent reviews · Finance AI Foundation program

## 1. Summary

Workflow Studio is a visual builder for governed AI workflows, with a Python SDK that runs the same workflows from code. A Finance analyst assembles a workflow from approved blocks, checks it against their own examples, and submits it for activation. A second person activates it. When it runs, a model may draft and summarise, fixed rules check, and a person decides. For each active workflow, engineers get a generated client project so they can call it from their own code.

The first workflow is a pricing change-request review for Commercial Finance. The first release is a demonstration on synthetic data: built and verified on one machine, then deployed to an Azure sandbox once the operator gives the go-ahead.

This document says what the product must do. How the demo is built is in `handoff/`.

## 2. Background and problem

**Today's process.** From a draft process map of October 2026: a sales administrator raises a pricing change request in the SAP front end. A Finance specialist picks it up, reads the notes and attachments, checks for a change already in flight, checks each change against about 200 guideline rules kept in a spreadsheet, and either returns it or sets the approvers. Approvers approve in sequence, and the front end posts the change to SAP.

**What is wrong with it.** The checks are repetitive, the rules sit in documents, and what was checked is hard to see afterwards.

**Evidence not yet gathered.** No document on hand gives request volumes, time per request, error rates or rework. Those are needed to set a business measure for Release 1 (section 11).

**Why a builder.** Building an AI workflow for this needs engineers who know how to build agents. Each workflow is built by hand and has to answer the same safety questions again: what the model may decide, who can release a change, what is recorded.

**The contract,** in the owner's words: an SDK that developers who are new to agentic workflows can use easily; a visual workflow builder so that non-engineers can build workflows, publish them, and have them work as intended; and an importable item for a code base, so a workflow built visually can be used by engineers. The signed text was not available when this was written. Every reading of it here is an assumption (section 14).

## 3. Goals and non-goals

### Goals

1. A Finance analyst with no coding skill can build, check and submit a working workflow.
2. A developer new to agentic workflows can run and call a workflow from the SDK without learning how agents are built. Writing new workflow types from code comes in Release 1.
3. A workflow built on the canvas can be used from an engineer's code base.
4. The safety rules hold whoever builds the workflow: a model never decides; the person who built a version never activates it; nothing is written to a source system.
5. Anyone entitled to can see what each step of a run did.

### Non-goals

- Replacing the customer's existing AI platform. The intent is an authoring layer whose underlying services that platform can supply. This is an assumption: the platform's team has not yet said what it offers, and the demo runs on its own runtime and store.
- Free-form automation. The first releases accept only certified workflow types. In the demo there is one type, and it admits the pricing review with or without the AI summary. Free composition is not shown.
- Letting analysts write code, expressions or prompts.
- Writing to SAP or any other source system. People enter final results in the existing screens.
- Notifications by email or chat. In the demo the review inbox and the run view are the only way a requester or reviewer learns of a change.
- Agent-to-agent protocols, MCP, a vendor-hosted agent server.

## 4. Users

| User | What they do | What they need |
|---|---|---|
| **Finance analyst** (builder) | Builds and revises workflows on the canvas | Blocks they recognise; clear refusals; a way to prove the workflow does what they meant; no code |
| **Release owner** | Approves new parts; activates what an analyst submitted | To see what a version reads, what the AI drafts, who decides and the case results, before activating |
| **Requester** | Submits a pricing request | To see where the request stands and why it was returned |
| **Reviewer** | Approves or returns a request | The request, the rule findings, and any AI text clearly marked as a draft |
| **Developer** | Runs and calls workflows from Python; in the demo also plays the engineer who imports the client project | A quickstart that works first time; typed inputs and outputs; no cloud account to start |
| **Operator and security reviewer** (not a product role) | Runs the service; checks it | Sign-in on everything; a record of who did what; no secrets in code; clear limits on the AI |

## 5. Product principles

These are requirements. A feature that breaks one is not shipped.

1. **A model proposes; it never decides.** Model output may fill a draft or a review packet. It may not set a route, pass a check, choose an approver, feed a read, or become part of a saved result.
2. **Two people to release.** The author of a version cannot activate it, for synthetic versions too.
3. **A person decides each case.** Every run that produces a result passes a human review, and nobody reviews a request they submitted.
4. **Read-only towards source systems.** Nothing in a workflow writes to a system of record.
5. **Only approved parts.** A workflow uses only data sources, model operations and rules that a person other than their author has approved.
6. **One definition.** The canvas and the SDK produce and run the same workflow definition. What is drawn is what runs.
7. **Say what is simulated.** Anything standing in for a real system is labelled wherever a user sees it.

## 6. The request and the life of a workflow

**A pricing request** (synthetic in the demo) carries the agreement it changes, the lines affected, and supporting documents. The existing example defines its exact fields; the demo keeps them.

**A workflow's life.** Draft → cases written and passing → submitted for activation (the version is frozen) → activated by a second person → runs → revised as a new version → retired.

**A run's life.** A requester submits a request → an in-flight check and the Finance rules run → the model drafts a summary → the run waits for a reviewer → the reviewer approves (one result is saved) or returns it with a reason (the run ends; nothing is saved).

**Who sees what.** In the demo, anyone signed in with read access to the workspace can see runs and review packets. Narrower entitlement is a Release 1 requirement.

## 7. Scope by release

| Release | What it is | Data and model |
|---|---|---|
| **Demo (D)** | One workflow, the pricing review, shown in seven steps (section 9). Built and verified locally; deployed to an Azure sandbox after the operator's go-ahead, with the security contact informed and a sign-in registration in place. Steps 1 and 7 run against a local Studio in every case; calling a deployed Studio from code is Release 1 | Synthetic data; scripted model; no source connection |
| **Release 1 (R1)** | The two use cases security named when it asked for scope to be narrowed (pricing review; an FP&A daily sales report question), for a named group of analysts. Not yet agreed with the customer | Approved lower-environment copies of sources; a real model through an approved route |
| **Later (L)** | More workflow types; wider composition; a private package feed; more sources | As approved |

## 8. Functional requirements

The last column names the check in `handoff/SCOPE-AND-STEPS.md` or `handoff/AZURE-AND-MODEL.md` that proves a demo requirement.

### 8.1 Build on the canvas

| ID | Requirement | Rel. | Check |
|---|---|---|---|
| BLD-1 | An analyst can add, connect, configure and remove blocks without code or JSON | D | S2 |
| BLD-2 | For the pricing review, the palette shows only: a condition, the approved operations (in-flight check, Finance rules, AI summary), a review, and a save | D | S2 |
| BLD-3 | For the pricing review, a workflow is accepted only if it has the condition, the in-flight check, the rules, exactly one review and the save; the AI summary is optional; any other block is refused. The comparison is by structure, not internal identifiers | D | S2 |
| BLD-4a | Refused: model output connected to a condition, a rule, a route, an approver, a read or a saved result | D | S2 |
| BLD-4b | Refused: a second review | D | S2 |
| BLD-4c | Refused: a loop | D | S2 |
| BLD-4d | Refused: a required block missing | D | S2 |
| BLD-4e | Refused: a part the analyst is not approved to use, or one not yet approved by a second person | D | S2 |
| BLD-5 | Every refusal is made by the server and shown in the browser, with its named error. The message names the block, the rule broken and one way to fix it, and shows no internal identifier | D | S2 |
| BLD-6 | For the pricing review, custom logic, nested workflows and extensions are hidden from the palette and refused by BLD-3 | D | S2 |
| BLD-7 | The same holds for every workflow an analyst can build: no code, expressions, custom logic, nested workflows or extensions | R1 | |
| BLD-8 | A workflow type is certified by a named owner before analysts can build it, with its required and optional blocks recorded | R1 | |
| BLD-9 | An analyst can start from a template of a certified type | R1 | |
| BLD-10 | A whole workflow can be built with the keyboard alone, and the builder meets WCAG 2.1 AA | R1 | |

### 8.2 Check that it does what was meant

| ID | Requirement | Rel. | Check |
|---|---|---|---|
| CHK-1 | An analyst can write 3 to 12 example cases as forms: a request, the reviewer's action, the expected route and outcome | D | S3 |
| CHK-2 | The analyst can run the cases. A failed case shows expected against actual route and outcome | D | S3 |
| CHK-3 | The builder shows a plain-language summary: what the workflow reads, what the AI drafts, which rules apply, who decides, what is saved. Every block and setting appears in it. It is produced from the definition by code | D | S3 |
| CHK-4 | The summary changes when a setting changes and does not change when a block is moved | D | S3 |
| CHK-5 | The form warns that cases must use made-up data | D | S3 |
| CHK-6 | The cases run again against the activated version, and the result is shown | R1 | |

### 8.3 Submit and activate

| ID | Requirement | Rel. | Check |
|---|---|---|---|
| PUB-1 | The server refuses a submission for activation unless: there are no errors; at least three cases pass; at least one passing case ends in approval and one in return; the analyst has confirmed the summary | D | S3 |
| PUB-2 | Submitting freezes a version. A frozen version cannot be changed; a revision is a new version | D | S4 |
| PUB-3 | Only a person with the activation right can activate, and never an author of that version | D | S4 |
| PUB-4 | Before activating, the release owner sees the summary, the sources, operations and rule versions the workflow uses, and the case results | D | S4 |
| PUB-5 | A workflow cannot run until its version is active | D | S4 |
| PUB-6 | Who submitted and who activated are recorded with time and version, and shown on the version's page to anyone with read access | D | S4 |
| PUB-7 | A release owner can decline a submission with a reason | R1 | |
| PUB-8 | A new version does not disturb runs already waiting on the old one | R1 | |
| PUB-9 | A version can be retired; an operator can suspend one, after which no new run starts | R1 | |

In the demo there is no way to decline or withdraw a version. That is a stated limit.

### 8.4 Run

| ID | Requirement | Rel. | Check |
|---|---|---|---|
| RUN-1 | A requester can submit a request to an active workflow and see its status | D | S5 |
| RUN-2 | The model can be changed by a deployment setting without changing any workflow | D | S5 |
| RUN-3 | The AI summary is labelled an AI draft, appears in the review packet, and is not part of the saved result | D | S5 |
| RUN-4 | If the model refuses or is unavailable, the run continues to review without a draft and records why | D | S5 |
| RUN-5 | Rules produce findings and a route | D | S5 |
| RUN-6 | The run waits for a reviewer, who approves, or returns it with a reason | D | S5 |
| RUN-7 | On approval, one result is saved for that run. On return, none is, and the requester sees the reason | D | S5 |
| RUN-8 | Nobody can review a request they submitted | D | S5 |
| RUN-9 | Changing what the model says, including to an instruction, does not change the route or the outcome | D | S5 |
| RUN-10 | A workflow pins a rule-set version, and more than one version can exist | R1 | |
| RUN-11 | A waiting run survives a restart and resumes exactly once | R1 | |
| RUN-12 | Decisions and evidence are recorded by the separate Trusted API, not by the workflow engine | R1 | |
| RUN-13 | Limits are set and enforced: runs per requester, request size, model cost per run | R1 | |

### 8.5 See what happened

| ID | Requirement | Rel. | Check |
|---|---|---|---|
| OBS-1 | For each run the builder lists each step with its status, the version of what it used, the rule route, who decided and when, and any return reason | D | S6 |
| OBS-2 | AI output is always shown as a draft, with the name of the model that produced it | D | S6 |
| OBS-3 | Request content is visible only to a signed-in user viewing a run or a packet. It never appears in events, logs or metrics | D | S6 |
| OBS-4 | Run content is shown only to people entitled to that request | R1 | |
| OBS-5 | Logs and metrics reach the platform's monitoring service | R1 | |
| OBS-6 | A record of who viewed and exported what; retention periods for runs, cases and records | R1 | |
| OBS-7 | Per-version figures: outcomes, returns, reviewer agreement, model cost | L | |

### 8.6 SDK

| ID | Requirement | Rel. | Check |
|---|---|---|---|
| SDK-1 | A developer can install the SDK from local files and run the pricing review from a quickstart, with no cloud account | D | S1 |
| SDK-2 | One command creates a starter project for the pricing review, with example cases | D | S1 |
| SDK-3 | A pricing review made with the SDK and one built on the canvas use the same definition format and are accepted by the same server check | D | S1, S2 |
| SDK-4 | The same certified types are accepted from code as from the canvas, and the SDK's own check applies the type rules | R1 | |
| SDK-5 | Errors carry a stable code, where the problem is and how to fix it, and never request content | R1 | |

### 8.7 Export for engineers

| ID | Requirement | Rel. | Check |
|---|---|---|---|
| EXP-1 | For an active version, the Studio generates a client project in Python: typed inputs and outputs, the frozen definition as data, a lock to that version, a fresh example input, a worker and its tests | D | S7 |
| EXP-2 | The project calls the workflow in the Studio. It contains no runtime and cannot run the workflow without the Studio. It holds no credential | D | S7 |
| EXP-3 | In an empty folder, an engineer installs from local files, submits the example, and after a reviewer approves receives the result once | D | S7 |
| EXP-4 | No client project or release record is served for a version that is not active. An analyst can still download their own draft | D | S7 |
| EXP-5 | The project can call a deployed Studio, with a sign-in method for callers that are not people | R1 | |
| EXP-6 | When a version is retired, projects locked to it are warned beforehand and then refused cleanly | R1 | |
| EXP-7 | A TypeScript project; versioned, signed packages from a private feed | L | |

### 8.8 Sources, models and parts

| ID | Requirement | Rel. | Check |
|---|---|---|---|
| SRC-1 | A workflow names an operation, never a model or a provider | D | S5 |
| SRC-2 | A scripted model ships. A real one is not called | D | S5 |
| SRC-3 | The demo connects to no source. The requester supplies a synthetic request, which is checked against a stored synthetic case | D | S5 |
| SRC-4 | A new part can be registered, and cannot be used until a different person approves it | D | S2 |
| SRC-5 | A model hosted in Azure, reached with the service's own identity and no stored key | R1 | |
| SRC-6 | SAP through the customer's integration layer, and the sales data platform, each read-only and approved by its owner | R1 | |
| SRC-7 | Parts are versioned, and it is possible to list which workflows pin a given version | R1 | |

### 8.9 Identity and access

| ID | Requirement | Rel. | Check |
|---|---|---|---|
| IAM-1 | Nothing reachable over a network works without sign-in, except a health check that returns no data | D | D1 |
| IAM-2 | When deployed, people sign in through the identity provider, and only people assigned a role can sign in | D | D2 |
| IAM-3 | Five roles decide what a person can do: developer, analyst, release owner, requester, reviewer. No role, no rights | D | D2 |
| IAM-4 | A person is identified by a stable identifier from the identity provider, never a display name | D | D2 |
| IAM-5 | The signed-in identity is checked on every request, not only at the start of a session | D | D1 |
| IAM-6 | Test sign-in codes work only on the local machine. A deployed Studio never creates, prints or accepts them | D | D3 |
| IAM-7 | Session cookies are sent only over an encrypted connection and expire when idle | D | D1 |
| IAM-8 | Rights are not granted from inside a deployed Studio; they come from role assignment | D | D2 |
| IAM-9 | Limits on requests per person | R1 | |

## 9. The demo, as a viewer sees it

1. A developer follows the quickstart in an empty folder and gets an approved pricing review.
2. An analyst builds the same review on the canvas. An attempt to connect the AI summary to the saved result is refused, with the reason.
3. The analyst writes three example cases, runs them, and reads and confirms the plain-language summary.
4. The analyst submits for activation and has no way to activate. A release owner reviews and activates.
5. A requester submits a synthetic request. A reviewer sees the AI summary, marked as a draft, beside the rule findings, and approves. A second request is returned with a reason.
6. The analyst opens both runs and sees what each step did.
7. A developer unpacks the client project into an empty folder, submits the example, a reviewer approves, and the developer's code receives the result.

The presenter closes by listing what is simulated.

## 10. Release criteria for the demo

- Checks S1 to S7 pass from a clean start, and D1 to D3 pass locally.
- One rehearsal of the seven steps was run end to end and its output kept.
- `docs/demo-simulated.md` is complete and true.
- The build report states what a viewer must not conclude. At minimum: decisions are recorded in the Studio's own store, not by a separate Trusted API; the customer's security team has not reviewed it; the data, the model and SAP are stand-ins; the analyst and developer steps were performed by team members, so ease of use has not been measured.

## 11. Success measures

| Measure | Demo | Release 1 |
|---|---|---|
| The seven steps run end to end | All pass | n/a |
| Every refusal in BLD-4 holds in the browser and at the server | All | All |
| An author can never activate their own version | Proved by test | Proved by test |
| An analyst builds the pricing review unaided | Not measured; a team member rehearses it | 4 of 5 analysts from outside the team, in a time agreed with the customer |
| A developer new to agentic workflows reaches a first approved result | Not measured; a team member rehearses it | 2 of 3 developers from outside the team, in a time agreed with the customer |
| The time a specialist spends per request, and what was checked being visible afterwards | n/a | To be set once today's figures are gathered |

## 12. Other requirements and constraints

- **Security.** Each principle in section 5 has a named automated test. No secret appears in code, images, templates, template outputs, logs, console output or the client project.
- **Stored records.** Each row carries a keyed check that detects an altered or moved row. It does not detect a deleted row or a rollback, and it does not make the record tamper-proof. A tamper-proof record is a Release 1 requirement with the Trusted API.
- **Data.** The demo uses synthetic data only. No production data enters a sandbox at any release; Release 1 uses lower-environment copies approved by their owners.
- **Privacy of content.** Request content and model prompts do not appear in logs, metrics or events.
- **Least privilege when deployed.** The service's identity can pull its image from one registry and nothing else. Whoever deploys is limited to the sandbox resource group.
- **Reliability in the demo.** One instance and a local database that resets on restart. The page of simulated items says so.
- **Open-source components.** Each is listed with its licence. The customer has said it does not accept unsupported open-source software, so each needs a named source of support before Release 1.
- **Names.** "EVA" is the customer's own platform. What a viewer sees in the interface says "Workflow Studio". For the demo the command and package names keep their current form (`eva-workflow`, `eva_*`), which developers will see in steps 1 and 7. The final name is an open question.

## 13. Dependencies and risks

**Needed before deployment:** a named sandbox subscription and resource group; tools to build and deploy a container; a sign-in registration with the five roles and people assigned; the security contact informed.

**Needed before Release 1:** the platform team's answers on which services to reuse and whether it already has a builder; owners' approval for each source; an approved model route; an owner for the Trusted API; named analysts and someone to support and train them; today's figures for the pricing review.

**Constraint:** the customer's security team has not approved the program's demand. It asked for scope to be narrowed to two use cases and for alignment with the existing platform first.

| Risk | Effect | Response |
|---|---|---|
| The customer reads "visually build" as free composition | The demo's one type, with one optional block, looks too narrow | Agree the reading in writing before the demo is shown as meeting the contract |
| The customer's platform already has a builder | The Studio duplicates it | Ask before Release 1 work |
| Security sees the demo as building ahead of approval | Trust is lost | Inform the security contact before deployment; synthetic data; label what is simulated |
| The demo is taken as proof of the full design | Over-commitment | The statements in section 10 |
| Unsupported open-source components | Release 1 blocked | List them now |
| The demo needs two changes to protected parts of the existing code (section 15) | The build stops until the operator agrees | Decide before the build starts |

## 14. Assumptions and open questions

**Assumptions about the contract, to confirm against the signed text**

- "Non-engineers" means Finance staff, not delivery engineers.
- "Visually build" is met by assembling approved blocks within a certified workflow type.
- "Publish" is met when the analyst submits and a different person activates.
- "Work how they intended" is met by the analyst's own cases passing before submission, and by the plain-language summary. Re-running the cases after activation is Release 1.
- "Importable item" is met by a generated client project that calls the workflow.
- "Used by engineers" means called from their code, not changed.
- "An SDK … for creating agentic workflows" is met in the demo by running and calling one workflow from a template; writing other types from code is Release 1.

**Other assumptions:** that deploying a synthetic-data demo to a sandbox is permitted; that Finance analysts are available for Release 1.

**Open questions**

1. Which model, through which route, replaces the scripted one?
2. How does a caller that is not a person sign in to a deployed Studio?
3. Who owns the Trusted API?
4. Which of the customer's platform services does the Studio use instead of its own?
5. Who are the first analysts, and who supports and trains them?
6. What time limits does the customer accept for the two unaided trials?
7. What is the product's final name?
8. Who certifies a workflow type?

## 15. Two decisions the demo depends on

A read of the code found two places where the demo as specified needs a change to protected behaviour. **The owner confirmed both on 3 December 2026.** The brief tells the implementation session to make these two and no others.

1. **The saved result must be able to leave out the AI summary.** Today the code requires the saved result to carry exactly what the reviewer saw. With an AI summary in the review packet, that rule would put AI text in the saved result, against principle 1. For the pricing review the rule changes to: the saved result carries what the reviewer saw, less any AI draft.
2. **The demo's workflow must be allowed to use the protected Finance operations.** Today only one named workflow may. The demo's workflow, which adds the AI summary, gets the same protection and the same checks. As part of this, the Finance checks stop recognising people by fixed test names and use their assigned rights instead.

## 16. Terms

| Term here | Meaning | In the code |
|---|---|---|
| Pricing review | The review of a pricing change request (an Agreement Change Request, ACR) | `finance-acr-business-v1`; the demo's copy is `finance-acr-demo-v1` |
| Block | One step on the canvas | node |
| Operation | A registered thing a block calls: a check, the rules, or a model summary | operation |
| Part | A source, operation or rule set that can be registered and approved | operation, connector pack |
| Workflow type | A certified pattern of required and optional blocks | no single concept; a check for the pricing review |
| Version | A frozen copy of a workflow | release |
| Submit for activation | The analyst freezes a version and asks for it to be activated | `publish` |
| Activate | A second person makes a version runnable | `activate` |
| Submit a request | A requester starts a run | `submit` |
| Requester | The identity that submitted a request | submitter |
| Return | The reviewer sends a request back with a reason; the run ends | `reject` |
| Example case | A made-up request with its expected outcome, used to check a workflow | review case; not `finance_case`, which is a pricing request |
| AI draft | Anything a model wrote. Shown as such; never used to decide | `ai_draft` |
| Review packet | What the reviewer sees for one request | review packet |
| Client project | The generated code an engineer imports to call a workflow | integration project |
| Trusted API | The separate service that will record decisions and evidence from Release 1 | not built |
