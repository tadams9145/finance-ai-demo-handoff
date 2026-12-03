# EVA Workflow Studio Chrome acceptance after restart

11 November 2026 · Manual Chrome rehearsal of source checkpoint `91fd0161ca64a0b8ce29039da9ac04c7b4921cbd`.

The user restarted the foreground synthetic pilot on `http://127.0.0.1:8808` with the same disposable database and the corrected build from `provenance/chrome-acceptance/ui`. The rehearsal used the same dedicated Google Chrome tab. The [pre-restart report](../CHROME_ACCEPTANCE.md) records author submission, stale-source blockage and the original expiry observation. The post-restart checks below used the corrected build.

## Recovery and expiry

| Case | Observed after restarting the service and reloading Chrome |
| --- | --- |
| `CASE-1042` | `run_81c6959435b3417c8312df63` and `rev_3224bf8c7db84c71a1817ad0` stayed pending with no saved result. The exact customer and summary strings, packet digest `469e4660172aa9d66f8bb672b230b691cbf4485e9fefbaba25fc69fe5e1b1baa` and all three source receipts matched the pre-restart evidence. |
| `CASE-1043` | `run_ffbbee7d927040609d1f5219` and `rev_898875752f58456fa451feed` stayed pending with no saved result. |
| Expiry copy | `run_1f9c17a98e85489f897d00b5` was blocked with `Review Expired` and no saved result. History displayed “The proposal and its evidence remain available in Review inbox.” Packet `rev_eb8436f476c44c3c8529c98a` still showed its proposal, digest `3eff7fcda726ba956b59a8528a224d88af8b1c89868b466ba88113d87a34bb82` and three original source receipts. |

The urgent packet’s source receipts were `rcp_9452ca194fb14e3aaf1dac89`, `rcp_af204319d6854e0fa3f9bc5b` and `rcp_b2cfc75ae21344a0ade98607`. The expired packet’s source receipts were `rcp_8f287ab590ab4fbe981bdfa3`, `rcp_bb0d8f1631134ebdaeee0c38` and `rcp_ee04ec448fa94507bd64e03a`.

## Approval, permissions and rejection

| Check | Observed in Chrome |
| --- | --- |
| Required reason | In the reviewer role, activating Approve packet with a blank reason displayed “Enter a reason before recording a decision.” Focus moved to Decision reason and the packet stayed pending. |
| Approval | The urgent packet showed **Approval recorded** with reason `Checked the synthetic source receipts and exact proposal.` and decision `dec_16f265e355e446658696c2df`. Opening history showed the same run completed. Both visible saved fields exactly matched the reviewed strings. The result footer said “Saved after independent review.” |
| Approval receipts | Verified review receipt `rcp_4c726f965100434c828f4634` listed the approval outcome, decision ID, review ID and original packet digest. Verified saved-result receipt `rcp_c97fd32222854237a6174293` traced its fields to `customer.customer_name` and `draft.summary`. |
| Observer | With the routine packet still pending, the observer could read the proposal, open verified receipt `rcp_f02ad595e2c24634beb89108` for `model.summary.v1` and open the same run in history. Both decision controls were disabled. Builder disabled Duplicate workflow, Save draft, Publish version, Publish & run and Queue durable run. Click attempts on the disabled Save and Queue controls produced no action and the history count stayed at four. |
| Failed refresh | Chrome DevTools put only the Studio tab offline. Refresh reviews failed and displayed reconnect guidance. The exact unsent reason `Needs a revised synthetic proposal.` remained in the field and both decisions were disabled. Restoring No throttling and refreshing reenabled the controls while retaining the reason. |
| Mobile and keyboard | In Chrome’s 390 × 844 responsive viewport, the scrolled reviewer proposal, reason and actions fit without visible horizontal clipping. Tab from Decision reason focused Approve packet, then Reject packet. Enter on Reject packet recorded `dec_06e5f3517e674f0ebf66d0f0`. |
| Rejection | The same routine run displayed **Review rejected** and “No result was saved.” Its executed steps ended at Human review. Verified review receipt `rcp_fd17152a15f34a2d8b228daa` linked the rejection decision and the original packet. |

The approved service result preserved `customer` as `Northstar Kitchens (fictional)` and `summary` as `Draft for Northstar Kitchens (fictional): Fictional rinse station needs a service visit. Confirm the service window with the account team. No external action has been taken.` Both comparisons used the literal strings exposed in Chrome before approval and in the completed result.

## Supplier workflow reuse

In API & SDK, the author imported the existing [supplier bundle](../../../examples/supplier_approval/workflow.bundle.json). Studio rejected an initial transcription of the bundle. After copying the exact file, the preview accepted it and listed four steps, two operations and four bundled test definitions. The author explicitly approved `supplier.lookup.v1` and `supplier.policy.v1` as synthetic fixtures in this workspace, then published v1 and queued `SUP-01` with budget `250.00` and needed-by date `2027-02-01`.

Run `run_47ea4d9cd68e4f618b869ab2` paused at packet `rev_38b3ca31937e414d80fc5eb6`. The reviewer opened verified profile receipt `rcp_28ab0cd9ea9845b0b26d698b` and policy receipt `rcp_c2c36a3ffbf5491c8b05370a`, then approved with reason `Verified the synthetic supplier profile and regional checklist.` Decision `dec_ebadefa62f564ec99bcb9d64` was acknowledged and the same run completed.

All six saved fields matched the displayed proposal literally. This covered the `250.00` budget, `Confirm contract` checklist, `2027-02-01` date, nested profile including the `1250.00` credit limit, `true` standard route and `Fictional Pine Supply` name. Verified review receipt `rcp_0b08c7d5aae9412294f84650` linked the decision, packet and digest `5fc24b61d99400c42e08a143437ea72f5d58c7dc6d1d1b7c2241bea5bd23fd95`. Verified result receipt `rcp_5079a7f9eb30492d98fc26aa` traced all six fields to the caller inputs, supplier profile and regional policy.

## Scope and handoff

Chrome was returned to desktop with the author identity and the approved service brief selected in Run history. The user’s foreground service remained running. The synthetic expiry copy and imported supplier workflow stayed in the disposable workspace.

This evidence covers the manual service-brief demo and one live supplier approval through Studio. The supplier SDK consumer over live HTTP, the other supplier case outcomes, lost acknowledgement replay, an automated axe scan, a numeric overflow assertion, and comprehensive page-error and network monitoring remain unverified in this run. The [pilot verification](../../../PILOT_VERIFICATION.md) records the offline and historical evidence.
