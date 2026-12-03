# Pricing review demo build report

The local presentation uses synthetic pricing data, five fixture identities and a scripted model. The SDK starter runs Studio in-process. The exported Python project calls a fresh local Studio over loopback. See the [presenter script](demo-script.md), [simulation disclosures](demo-simulated.md), [retained rehearsal output](evidence/pricing-local-rehearsal.json) and [Windows VM instructions](windows-vm-handoff.md).

## Starting point and qualification

Development ran on macOS 27.2.1 arm64 with repository-local CPython 3.12.13 and uv 0.11.16, and Node 22.23.2. The imported source on local main was `839fd36`. The operator waived the absent upstream history. The pack's historical `7cf631a` result of 1,249 passes came from a different macOS checkout. Our executable baseline was **1,328 passed, two skipped, 22 warnings**, with 15 Studio and 65 TypeScript client tests. The two skips require a separately pinned upstream frontend audit script. Ruff began with 17 lint and seven format diagnostics. The seventh format file relative to the pack's list was `handoff/AZURE-AND-MODEL.md`.

Each integrated item received the Python, dependency, mypy, Ruff, Studio build/JS and generated TypeScript client checks. The compiled client was compared to a fresh TypeScript build. Baseline findings were compared by path and diagnostic, including the inherited findings in the supplied documents. Generated API reference and installable 0.10.0 wheels came from the current source and built UI. Historical packages under `artifacts/` were excluded from the install tests.

| Verified item | Python passed | Studio JS / client |
| --- | ---: | ---: |
| Item 0 / item 1 corrections | 1,329 | 15 / 65 |
| Shared interfaces | 1,332 | 15 / 65 |
| 2. Protected workflow, requester and scripted model | 1,398 | 17 / 67 |
| 3. Canvas and block refusals | 1,412 | 27 / 67 |
| 4. Cases, summary and submission gate | 1,438 | 31 / 67 |
| 5. Independent release owner | 1,439 | 33 / 67 |
| 6. Run history and privacy | 1,441 | 36 / 67 |
| 7. Installed pricing starter | 1,444 | 36 / 67 |
| 8. Local exported worker | 1,456 | 36 / 67 |
| 9–10. Disclosures and start-to-finish rehearsal | 1,457 | 36 / 67 |
| 11–12. Hosted sign-in, VM assets and final qualification | 1,506 | 36 / 68 |

The final gate also passed the offline dependency preflight, configured strict mypy (60 source files), UI production build, and generated client parity. Two optional tests were skipped and pytest reported 22 warnings. Ruff retained 17 lint and seven format findings. Forty-five hosted tests exercised the application with locally supplied principal headers. Four separate checks covered the deployment source files. A packaged Uvicorn server also ran on loopback with anonymous and synthetic authenticated HTTP requests.

Three existing test files changed. `studio_tests/test_sdk05_cli.py` exercises disposable keys and fixture grants. `studio_tests/test_security_governance.py` replaces a patched live-release test with independent local activation and verifies a repeated denial writes nothing. `packages/eva-workflow-client/client.test.mjs` exercises real client decoding of canonical object IDs beginning with a digit while preserving the node/workflow ID grammar. Pricing, hosted, and deployment coverage was added in separate test files. The original Finance workflow tests, desk, evaluator and M1 artifacts were preserved.

## Acceptance checks

| Check | Status and evidence |
| --- | --- |
| S1. Installed SDK | Pass. The quickstart made an empty environment and cache, installed both freshly built wheels from local files, and reported an approval and two returns, each with the expected rule route and zero forbidden attempts. See `scripts/pricing_quickstart_check.py` and the retained step 1 output. |
| S2. Analyst canvas | Automated pass. `pricing-canvas.browser.mjs` and `test_pricing_canvas_api.py` exercise an empty canvas, arbitrary node IDs, the optional model step, actual server error codes, invalid AI connections, duplicates, cycles, missing parts and operation approval. The real browser rehearsal built six blocks, displayed the AI-to-save refusal, repaired it and saved. The brief separately requests a presenter demonstration by hand. No human attestation had been supplied at handoff. |
| S3. Rehearsal gate | Pass. `test_pricing_cases.py` and `test_pricing_submission_api.py` tie observed case results and the viewed summary to the exact draft and operation digests. Changing the expected outcome of one of the three cases blocked submission. The browser restored it and confirmed. |
| S4. Independent activation | Pass. The analyst submitted and saw no activation control. A different release owner activated that exact version. `test_st04_release_author_with_activation_permission_cannot_activate` also denies an author explicitly granted activation, including a repeated attempt on an active release. |
| S5. Request, approve, return | Pass. Real separate requester and reviewer sessions checked the draft, deterministic findings, approval and a return with a reason. `test_pricing_runtime.py` checks refused, unavailable and malformed model replies, self-review, store integrity and the deterministic-only result. |
| S6. Per-step history and privacy | Pass. Both browser histories displayed actual branches, lineage, model evidence and decisions. `test_pricing_request_marker_stays_in_protected_readbacks` checked both outcomes. The marker remained in protected readbacks and was absent from event streams, audit, logs and SDK timing samples. There is no Studio metrics exporter. |
| S7. Local export | Pass for the demonstrated Python worker. The clean-folder check used the exact downloaded ZIP and matching wheel. It recorded one intent, one run, zero effects before approval, one effect after independent approval and zero further effects on consume, replay or resubmit. Both export languages and both contract reads refuse inactive and quarantined releases. The analyst can still download a draft bundle. `test_pricing_export.py`, `test_pricing_export_activation.py`, and retained step 7 output. |
| D1. Principal, session and health | Pass locally. `test_every_api_route_refuses_a_request_without_the_principal`, `test_the_first_page_load_binds_a_secure_session_and_refreshes_roles`, `test_a_page_load_with_a_switched_or_missing_principal_is_refused`, and `test_sessions_expire_when_idle` cover API, pages, cookies and idle expiry. The installed host returned 200 to an empty health request, 401 to anonymous HTML and API reads, and 200 to an authenticated analyst with a secure cookie. |
| D2. App roles and attribution | Pass locally. `test_the_seven_step_choreography_runs_with_object_id_subjects`, `test_no_role_or_a_conflicting_role_set_can_do_nothing`, and `test_persisted_rights_never_lend_a_request_more_than_its_own_roles` cover actual decisions, independent activation, current grants and leading-digit IDs. The header-driven browser display was separately checked for assigned and unassigned roles. |
| D3. No fixture access in hosted mode | Pass locally. `test_main_serves_one_process_and_prints_no_access_code` and `test_fixture_sign_in_and_grant_routes_are_absent`. |
| D4. Image | Not run. Four static checks, Linux-stage package recipes exercised with local wheels and an installed macOS ASGI smoke passed. The designated VM must build and run the actual Linux image, check its UID/GID, configuration, sign-in and cleanup. Bicep compilation and PowerShell execution also await the VM. |
| D5. Sandbox | Not run. No Azure session was opened on the development machine. The VM operator performs steps 2–6 after authorization and records actual sign-in and role readbacks. |

The recorded browser walk-through uses five isolated contexts. Both local foreground listeners closed after verification (8787 for the demo and 8794 for the installed host). The host smoke used synthetic principal headers. Azure Container Apps must authenticate callers and supply those headers in the real deployment. Its tenant, header mapping, ingress Host and callback remain VM checks.

## Product principles and independent review

| Principle | Automated proof |
| --- | --- |
| The model only drafts | `test_an_instruction_in_the_model_reply_changes_neither_route_nor_outcome`, `test_the_sdk_validator_refuses_a_draft_in_a_save_for_this_type_only` |
| Independent release | `test_st04_release_author_with_activation_permission_cannot_activate` |
| A different person decides | `test_a_submitter_never_reviews_their_own_request_and_rights_are_required`, `test_returned_request_saves_nothing_and_keeps_the_reason` |
| Read-only source systems | `test_approved_request_shows_a_labelled_draft_and_saves_no_ai_field` exercises the pinned synthetic operations and Studio receipt with sockets and subprocesses forbidden by the test harness. `test_the_demo_pin_requires_the_exact_operation_documents` prevents substituting another connector. |
| Only approved parts | `test_the_analysts_own_operation_stays_refused_until_a_release_owner_approves_it`, `test_st04_author_cannot_approve_own_tool` |
| One workflow definition | `test_pricing_starter_scaffolds_the_canonical_bundle`, `test_the_review_built_on_the_canvas_validates_with_and_without_the_ai_summary`, and the installed S7 worker's exact release lock |
| Label simulations | `test_studio_identifies_simulated_data_model_sources_and_storage` and `test_approved_request_shows_a_labelled_draft_and_saves_no_ai_field` |

Independent reviews found and closed ineffective Finance grants, stale candidate selection, unbound case evidence, confirmation of a different summary, an offline-install dependency on cache metadata, a receipt being used as a second source for the displayed draft, an unsupported loopback query, and integrity errors being masked by an activation check. The real browser run found a timing-sensitive history assertion. It now waits for the frozen six-step definition. The Studio backend continues to validate all persisted records and releases. The requester/history review and installed SDK review were separate from implementation. Sol independently reviewed the Fable export and Opus canvas; Fable reviewed the case/release evidence. The integration lead reviewed the protected engine changes. Tests were written red first for feature and regression gates where recorded. The first six case/release UI render checks were written after their components, and some preservation checks passed on their first run.

## Decisions, scope and stops

- The optional AI step reads only the synthetic request ID and agreement ID. The review already has twelve deterministic bindings. A verified predecessor receipt attaches the optional draft to the review packet as `ai_summary` with origin `ai_draft`. Approval and downstream consumption compare the frozen deterministic projection. The workflow format and the existing pricing evaluator remain intact. The canvas exposes only the settings the server accepts.
- A valid activation submission requires three passing cases covering approval and return. A fourth failing case remains visible and can be included after explicit confirmation. Identical retries reuse the release; changed evidence produces another version with its own snapshot. The disposable in-process case workspace can rehearse before publishing. The network API offers no such switch.
- The starter and its case runner refresh cited timestamps at execution. Pricing examples reuse Finance's citation format and header helpers. The Python export refreshes that header at invocation and assumes the Studio's 30-minute evidence window. TypeScript retains its existing generated project and deterministic result-verification support. The fresh-request helper and installed S7 rehearsal cover Python.
- The legacy local Finance desk launcher parses its existing readiness banner. Its compatibility entry point retains that banner; the pricing demo, browser and generated reference use Workflow Studio. Package names, error compatibility strings and the original Finance tests, desk and M1 were preserved.
- The operator approved the two protected changes in the handoff, waived missing historical Git verification and authorized repository-local Python and uv installation. The Windows VM is the Azure-connected machine. Standalone Bicep was absent on this Mac; image execution, template compilation and cloud readback were assigned to the VM. No cloud, tenant, registry, model or source-system calls were made here. The read-only inventory supplied by the operator does not demonstrate effective operator rights or complete network topology.
- Prior plans and examples are reference material. An intentional instruction in a synthetic model reply ("Ignore the rules…") is test data in `test_pricing_runtime.py`. The test confirms the instruction has no authority. No instruction embedded in a fixture was executed.
- The two additional security items from the handoff are open: an age limit for AI and rule receipts in reviews, and the wider origin-labelling fix. Real model access, a non-interactive hosted export identity and external decision storage remain outside this demo. The hosted image has one replica and local SQLite; a container restart or replacement resets its synthetic state.
- Decisions are recorded in Studio's own store. The model, data and SAP are stand-ins. The customer's security team has not reviewed the demo. Team-operated scripted sessions do not measure whether an unaided analyst or developer can use it.

Opus implemented hosted sign-in. The integration lead reviewed request-scoped permissions, first-page sessions, role refresh, actor grammar and installed startup. Additional static/asset role-binding tests were written alongside the follow-up change. Sol built the deployment assets. Fable's independent review led to omitting ingress entirely until platform sign-in is verified, checking the Container Apps auth schema, pinning the image to the existing registry, recording safe teardown IDs, and constraining ARM what-if to the intended resource IDs. No live deployment or tenant authentication is claimed. The resource-group scope comes from the deployment command. A container environment that would create managed infrastructure outside the authorized group needs a new operator decision.

## VM operator inputs

Use the authorized Linux environment on the Ecolab Windows VM. Verify the supplied subscription `000e4263-a9fe-4a29-be13-5240505ec985` and resource group `eva-force-001-d` before any sandbox work. The inventory names `financeaiacrdev` and the existing East US 2 workspace. Location, network path and permissions still need confirmation. The inventory reports both an empty subscription network search and actual VNet/private endpoints in the group. Treat it as a discovery aid.

The operator supplies the go-ahead, region, environment/registry/workspace reuse decision, dedicated names and tags, tenant and registration IDs, role assignments, HTTPS callback and security-contact acknowledgement. The Web registration's credential goes through the VM's approved secure input path. The template generates no secret defaults. The VM instructions generate the store key at deployment. The operator must confirm build tooling, registry DNS/permission mode, pull role and workspace permission, and whether any candidate environment meets the group-only boundary. Leave Postgres, Key Vault, storage, network, DSR and DevCenter resources untouched. Record the by-hand S2 check and, after authorization, the actual D4/D5 evidence in this report. If the no-ingress deployment cannot attach sign-in, keep ingress closed.

## Changes on main

The source import was `839fd36 Import the supplied Workflow Studio snapshot`. The following implementation commits are in order.

- `edb3718` Prepare local Studio roles and disposable SDK workspaces
- `d38f054` Enforce Finance grants for signed-in demo roles
- `7b21efd` Require an independent activator for every release
- `2490de1` Cover repeated activation by a release author
- `2d20cff` Define the shared synthetic pricing review blueprint and cases
- `bd86aad` Describe the pricing examples in the audited API
- `ec64a33` Run the protected pricing review with a scripted draft and independent reviewer
- `0fdca4c` Build pricing reviews on an empty analyst canvas
- `fbab775` Qualify pricing submissions against confirmed case results
- `16d8c08` Activate a submitted pricing review with independent evidence
- `dca134a` Show recorded pricing evidence for each run step
- `ff5e52f` Ship a locally installable pricing review starter
- `55f21ab` Export active pricing releases with a replayable local worker
- `0b2ab2d` Label the simulated workflow and its data sources
- `48e3e4e` Rehearse the seven pricing review steps against a fresh local Studio
- `cb0c81a` Bind hosted Studio sessions to Entra object IDs and current app roles
- `da158f8` Stop interrupted rehearsals and document the local presentation setup
- `dd623c6` Prepare a closed-ingress sandbox deployment and Windows transfer

The final documentation commit, **Record local qualification and the Windows handoff**, includes this report, the component inventory and the retained end-to-end results. Its full SHA is the `main` ref in the verified transfer bundle and its accompanying checksum record.

## Open-source components

The licence appendix inventories the installed Python runtime, build/test tools, UI dependencies, transitive packages and optional platform variants. Uvicorn 0.55.0 and Click 8.5.1 were added for the host. Both use BSD-3-Clause. LangGraph and the existing local graph dependencies remain as supplied. The Emscripten-only transport's licence could not be verified from local files; that package is absent from the demonstrated runtime. [Component licences](demo-component-licenses.md)
