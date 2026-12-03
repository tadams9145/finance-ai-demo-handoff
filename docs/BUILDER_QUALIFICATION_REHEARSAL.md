# Builder browser and unfamiliar-author qualification

17 November 2026. Prepared protocol; not a record of completed interaction testing.

Current baseline: custom-logic delivery `d9e1814`, executable source `83d44c3`, retained final-r3 artifacts in the custom-logic-complete worktree. Automated evidence is in `provenance/custom-logic/final-qualification.json`. Existing automated passes do not establish the browser or human criteria below.

## Current access and limits

Fresh tool discovery found no permitted Browser app control or CUA connection. Do not substitute shell browser automation, a standalone Playwright launch, or a remote crawler to bypass that restriction. No unfamiliar participant is present. User demonstration activity is not a measured unfamiliar-author rehearsal.

Use a new synthetic preview database and the documented foreground launcher in `examples/custom_logic/README.md`. Preserve the demo database, accepted artifacts and existing open drafts. Check unused loopback ports before starting; stop owned processes normally and verify the ports close afterwards.

## Browser acceptance

Run the same journeys at 1440×900, 1280×800 and 390×844 with permitted browser tooling. Record actual browser/build identity and screenshots, not inferred CSS results.

| Journey | Required observable outcome |
| --- | --- |
| Create a rule | Use fields, formula controls and decision-table rows; execute an unseen input and inspect clause-level results. |
| Edit safely | Switch formula text/builder modes, remove a row, change tabs and encounter a save conflict. Entered text survives; focus has a useful destination. |
| Compare versions | Run retained v1 cases, including removed cases, against selected v2. Show actual before/after outcomes and unchanged historical expectations. Adopt only one of two callers. |
| Review lifecycle | Submit, pause, independently approve or reject with a reason, reopen and consume. Reopening does not resubmit. |
| Freshness and recovery | Exercise supersession, uncertain acknowledgement and explicit original-key reconciliation. Observation interruption does not imply execution cancellation. |
| Permission changes | Revoke access while evidence is visible; protected cached results clear and invalid actions remain unavailable. |
| Keyboard and accessibility | Keyboard-only authoring and dialogs, visible focus, focus return, status/error announcements, meaningful labels and actual axe scan. |
| Responsive and failure states | Contained table/form overflow, usable narrow controls, loading, empty, validation, network-error and conflict states. |

Retain failed observations and exact steps. Fix confirmed defects, run focused regressions, rebuild affected artifacts and recheck those browser paths. Do not replace failed assertions with weaker criteria.

## Unfamiliar-author rehearsal

Recruit a participant who has not built this feature. Give the fictional support policy and expected outcomes, plus access to the normal author guide. Do not give hidden click instructions.

Ask the participant to create/test a rule, reuse v1 in two workflows, change the target from 60 to 45, explain which cases change, adopt v2 in only one workflow, and find a rejected run. Observe where they pause, misunderstand, lose data or need help. Record assistance and distinguish assisted completion from independent completion.

Afterward ask what publication, adoption, rejection and retry mean, and whether they believe an observation timeout cancels execution. Record their answers verbatim only with permission. Avoid inventing timing targets or declaring success from the demonstrator's familiarity.

## Result record

For each criterion record: build hash, participant/browser context, date, steps, expected result, actual result, evidence path, assistance, finding and disposition. Current status for all actual browser journeys is **blocked by unavailable control tooling**; unfamiliar-author status is **unmeasured**. Finance-owner acceptance is a separate gate and is not conferred by either exercise.
