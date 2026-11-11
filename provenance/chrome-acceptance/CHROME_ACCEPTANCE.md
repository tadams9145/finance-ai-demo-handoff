# EVA Workflow Studio Chrome acceptance

11 November 2026 · Partial live acceptance of checkpoint `a5b57bc126ec6e0c32a5f4e450bce6abc632e1ac`.

The manual rehearsal used Google Chrome on the workstation and the user-started synthetic pilot at `http://127.0.0.1:8808`, serving the existing build from `provenance/pilot/ui`. The service remained running. The only new workflow was a separate expiry-test copy in the disposable workspace.

## Observed in Chrome

| Check | Observed result |
| --- | --- |
| Empty review inbox | The inbox explained how to queue a workflow with a Review step. |
| Urgent case | `CASE-1042` paused in `run_81c6959435b3417c8312df63` with packet `rev_3224bf8c7db84c71a1817ad0` and no saved result. The author saw both exact proposal fields and three source receipts. The case lookup receipt opened and reported verified integrity. Approve and Reject were disabled. |
| Routine case | `CASE-1043` paused in `run_ffbbee7d927040609d1f5219` with packet `rev_898875752f58456fa451feed`. The packet remained pending at the end of the rehearsal. |
| Stale source | `CASE-STALE` blocked in `run_57ca633fc05947e2b7fe1cfa`. The UI reported that the case was 26 hours old against a 24-hour limit. History showed no saved result and the inbox still contained only the two existing packets. |
| Browser reload | Chrome reload followed by reopening the urgent case showed the same run ID, packet ID and packet digest. History confirmed the proposal was still waiting with no saved result. The server remained up during this check. |
| Author input and refresh | A successful inbox refresh kept an unsent decision reason while both author decision controls stayed disabled. Builder displayed a JSON validation error for malformed input and kept the entered text. History stayed at three runs. The input was then corrected without another submission. |
| Manual 390 × 844 layout | Chrome device emulation showed the author review header, list, proposal, wrapped digest and controls across the viewport and vertical scrolling without visible horizontal clipping. |
| Keyboard navigation | At 390 × 844, Tab from Decision reason skipped both disabled decision controls and focused Open run history. Enter opened the same `CASE-1043` run and packet in history. |
| Expired review | An independent workflow copy with a 60-second review window progressed from pending to expired. The proposal, digest and three source receipt IDs were retained. History marked the same run blocked with `Review Expired` and no saved result. Both original packets remained pending at the end of the check. |

## Retained evidence identifiers

The urgent packet digest was `469e4660172aa9d66f8bb672b230b691cbf4485e9fefbaba25fc69fe5e1b1baa`. Its two fields were `customer` = `Northstar Kitchens (fictional)` and `summary` = `Draft for Northstar Kitchens (fictional): Fictional rinse station needs a service visit. Confirm the service window with the account team. No external action has been taken.` Its source receipt IDs were `rcp_9452ca194fb14e3aaf1dac89`, `rcp_af204319d6854e0fa3f9bc5b` and `rcp_b2cfc75ae21344a0ade98607`. The last opened as `case.lookup.v1` and displayed `integrity: verified`.

The expiry copy was **Chrome expiry check** (`flow-2d56ee23`, published v1). The run was `run_1f9c17a98e85489f897d00b5` and the packet was `rev_eb8436f476c44c3c8529c98a`, due at `2026-11-11T21:03:32.036Z`. Before and after expiry, the digest was `3eff7fcda726ba956b59a8528a224d88af8b1c89868b466ba88113d87a34bb82` and the source receipt IDs were `rcp_8f287ab590ab4fbe981bdfa3`, `rcp_bb0d8f1631134ebdaeee0c38` and `rcp_ee04ec448fa94507bd64e03a`.

The expired history view also displayed “The decision remains in Review inbox.” The packet expired while pending and the inbox retained its evidence. The wording may suggest that a reviewer recorded a decision.

## Remaining live checks

The fixture identity dialog rejected the reviewer and observer entries and left the session in the author role. The reviewer’s reason validation, approval, exact saved fields and decision receipt, keyboard rejection, and observer permissions remain unverified in this Chrome session.

The same-database server restart, supplier reuse against the live service, failed refresh and lost acknowledgement, reviewer mobile layout, and automated axe, overflow, page-error and network checks also remain unverified. The Chrome rehearsal stopped with the original urgent packet selected and both original packets pending. The [pilot verification](../../PILOT_VERIFICATION.md) records the earlier offline and historical checks.
