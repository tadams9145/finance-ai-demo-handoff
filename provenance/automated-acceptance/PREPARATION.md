# Automated pilot acceptance preparation — 2026-11-11

Status: **prepared; live HTTP and automated Chrome acceptance NOT RUN**.
The execution environment blocks local listeners and direct localhost connections.
No alternate route was used to bypass that boundary. The user's existing server
remains PID 29626 on 127.0.0.1:8808; no task-owned listener was started.

Run from the repository root in a permitted foreground terminal:

```sh
.venv/bin/python -B scripts/pilot_acceptance.py
```

The runner uses disposable workspaces on 127.0.0.1:8810, cached dependencies and
installed Chrome. It records unique evidence, keeps fixture codes private, and
stops its owned processes. An occupied port or unsuccessful cleanup fails the run.
Do not interpret a successful preflight as live acceptance.

## Checks executed during preparation

| Check | Result |
| --- | --- |
| `.venv/bin/python -B -m pytest studio_tests -q` | 243 passed in 9.25 seconds; includes 15 runner safety cases |
| `.venv/bin/python -B scripts/pilot_http_sdk_check.py --install-only` | Isolated Python/TypeScript 0.4.1 installs passed; `live_http: not_run` |
| `.venv/bin/python -B scripts/pilot_acceptance.py --preflight-only` | Passed; final report in `20261111T214056Z-5014435f/report.json` |
| Ruff lint and formatting | Four changed/new Python files passed |
| Node syntax and Prettier | Browser runner and TypeScript consumer passed |
| `git diff --check` | Passed |
| `scripts/verify_preservation.py` | 105 original and 105 copied files unchanged; original Git status unchanged |

The SDK Sol reviewer additionally reported socketless rehearsals against staged,
installed packages: Python service 24 requests, TypeScript service 25, supplier
43. Both service cases exercised loss of a committed acknowledgement, read-back,
same-key replay, author denial, approval, rejection, stale input and receipt trace.
Legacy single-reviewer inputs passed (Python 21 / TypeScript 12 requests). Six
invalid CLI/input cases and SIGINT/SIGTERM cleanup passed. The live harness rejects
the socketless Python report because it records zero actual socket connections.
These rehearsals are not live HTTP evidence.

The browser Sol reviewer verified a deliberately missing UI build produces a
failed report with zero server starts and zero scans, cleans its temporary
workspace, and refuses to overwrite that evidence on a second invocation.
No Chrome automation or accessibility scan executed during preparation.

## Independent review corrections

- A consumer cleanup error cannot skip the owned server cleanup; regression tested.
- Cleanup is marked failed as soon as an owned server starts, until closure is proven.
- The aggregate waits up to 60 seconds for the browser harness's bounded cleanup.
- Preflight fingerprints include the supplier consumer, bundle and dependency helper.
- Abort checks prevent new Chrome/server creation after interruption begins.

Runtime, SDK package payloads, the corrected UI and historical evidence remain
unchanged. Only test orchestration, example consumer acceptance coverage and current
handoff documentation changed. Stakeholder acceptance and production work remain
separate decisions.
