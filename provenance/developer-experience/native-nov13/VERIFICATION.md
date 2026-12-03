# Native offline UI inspection — 13 November 2026

Resumed from `ce2780e`. No application source or final package was changed.
All 143 final source/build fingerprints still match. Git was initially clean.

## New evidence

A new file-based rehearsal was compiled with the existing
`scripts/dx_ui_static_rehearsal.mjs`, final packaged CSS/OpenAPI, and current Studio
components. This is a freshly compiled mocked UI, not the unchanged final UI JS
bundle served over HTTP. `rehearsal.html` preserves the exact inspected harness;
`evidence.json` records its hash and generator hashes.

Native Chrome successfully rendered the file. Screenshots were readable this time.
The inspected desktop 1440px and laptop 1024px API & SDK views show the release
selector, release ID/digest, input editor, uncertainty warning and explicit replay
controls without obvious clipping or overlap in the captured viewport. The harness
reported 0px document overflow at both sizes. Its local axe scans reported zero
violations and one incomplete rule at each size. The incomplete rule was not
expanded or resolved; this is not full accessibility qualification.

Observed interactions: selected published Version 1 with Down/Return; retained
focus on Integration release; used release example inputs; submitted once through
the deterministic mock and saw the unknown-acceptance warning, Open Run history,
and Resubmit same run request controls. The input remained visible. No explicit
replay, accepted-result or history-return check was performed in this pass.

Screenshots and accessibility observations were returned in the conversation.
No screenshot file or raw axe report was exported. The recorded summaries are
manual observations, not a new automated browser-suite pass.

## Remaining blockers and safe stopping point

A fresh diagnostic bind to unused 127.0.0.1:8822 still returned PermissionError,
errno 1 (EPERM). No server was started. There is no exposed permission-escalation
mechanism in this session. No security setting or policy was changed.

During native control, the active Chrome surface changed to unrelated activity.
The attempted narrow-control click failed with an invalid element ID, and a fresh
state read confirmed the context change. UI control stopped immediately. The
390px inspection, API-reference retry flow, two pending focus-race regressions,
full live browser/HTTP acceptance and human usability remain incomplete. Prior
390px results remain historical; they were not repeated here. No new automated
Chrome launch was attempted.

No EVA ports were listening at this session's initial inventory (unlike November
12). This session did not stop those prior services; why they stopped was not
investigated. No task-owned server or subprocess remains running. The task-created
offline rehearsal tab may remain open; it was not closed after the active window
changed, to avoid affecting unrelated activity.

## Next execution requirement

Use an organization-approved execution context that permits a foreground loopback
server and browser testing. A new chat with identical restrictions is insufficient.
Start the existing final build with a fresh synthetic database, then run real HTTP
consumer/snippet checks and the outstanding full browser acceptance. This agent
cannot grant itself those execution permissions or automate a Terminal bypass.
