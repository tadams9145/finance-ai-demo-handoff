# EVA Workflow Studio — offline pilot handoff

## Purpose

EVA Workflow Studio is a visual workspace for building repeatable business workflows
that gather information, prepare a proposal, pause for an independent person to
review it, and retain a traceable outcome. Developers can author reusable workflows
and integrate applications through the Python and TypeScript SDKs.

This pilot uses fictional data, scripted AI and local fixture operations. It makes
no external business changes. The original EVA Force financial fixture remains
separate, including its DSR/ACR approval semantics.

## Current entry points

- [SDK 0.5 developer experience](SDK05_HANDOFF.md) — current implementation and isolated UI; installed packages and Astra review passed, Chrome launch verification remains incomplete

- [Unified Lucide icon system](ICON_SYSTEM_HANDOFF.md) — prior isolated build; offline/SDK checks passed, Chrome launch blocked

- [Provider identities and connection inspection](PROVIDER_CONNECTIONS_HANDOFF.md) — latest implementation; offline and SDK checks passed, browser launch blocked

- [Current drag-optimized preview and remaining gate](DRAG_PERFORMANCE_HANDOFF.md) — SDK HTTP passed; Chrome launch failed before browser checks
- [Precision UI polish](APPLE_POLISH_HANDOFF.md) — prior build passed 22 browser checks and 18 axe scans
- [Stack AI-inspired UI preview and verification](UI_REDESIGN_HANDOFF.md) — full live acceptance passed
- [Passed automated Chrome and real HTTP SDK acceptance](provenance/automated-acceptance/20261111T214249Z-822bbf88/report.json)
- [Latest manual Chrome acceptance, including restart and both business workflows](provenance/chrome-acceptance/post-restart/CHROME_ACCEPTANCE.md)
- [Pilot verification and acceptance status](PILOT_VERIFICATION.md)
- [Independent runtime review](PILOT_RUNTIME_REVIEW.md)
- [Independent SDK review](PILOT_SDK_REVIEW.md)
- [Independent user-experience review](PILOT_UX_REVIEW.md)
- [Independent handoff rehearsal](PILOT_HANDOFF_REVIEW.md)
- [Second business workflow: supplier approval](SUPPLIER_APPROVAL_HANDOFF.md)
- [Milestone 2B contracts and service-brief walkthrough](MILESTONE2B_HANDOFF.md)

The current SDK is **0.4.1**. Its patch release tightens response and decision
validation. The runtime also enforces the six-claim review recovery budget before
claiming a queued continuation. Earlier milestone reports and 0.4.0 packages are
retained as historical evidence. See the SDK changelog for compatibility details.

## Run the pilot

Use Python 3.12, Node 24 and the workstation's existing cached dependencies. From
`/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab`:

```sh
uv sync --offline --frozen --extra trusted
uv pip install --offline --python .venv/bin/python --no-deps -e packages/eva-workflow-sdk
npm --prefix studio-ui ci --offline --ignore-scripts --no-audit --no-fund
npm --prefix studio-ui run build -- --outDir ../provenance/chrome-acceptance/ui
```

Setup is an explicit environment preparation step; do it with no task-owned
runtime using that environment. Do not run it against another developer's active
workspace. An exact `uv sync` can remove the separately installed SDK, hence the
following editable-install command. A new workstation needs its dependencies
prepared separately; offline commands never fetch missing packages.

In a foreground terminal, create a new disposable workspace and start the demo:

```sh
eva_pilot_workspace=$(mktemp -d /tmp/eva-pilot-demo.XXXXXX)
.venv/bin/python -m studio_lab.server --port 8788 \
  --database "$eva_pilot_workspace/workspace.sqlite" \
  --ui-directory provenance/chrome-acceptance/ui --review-fixtures
```

Open `http://127.0.0.1:8788`. Choose another explicit unused port if necessary.
The runtime binds only to loopback. Keep this terminal open and stop with Ctrl-C.
For the restart exercise, reuse the exact database path; fixture access codes
change on restart. Never delete the database lock while its runtime is open.
The original default UI and existing databases are not part of this startup.

**Execution-environment prerequisite:** the agent session forbids opening a local
listening socket. The user started and restarted the isolated foreground server,
then the agents completed the manual Chrome walkthrough against the corrected UI.
Run this interactive exercise in an allowed foreground developer terminal. The
verification report separates manual Chrome results from automated coverage.

## Finish automated acceptance

**Completed on 11 November 2026:** all three installed SDK consumers and nine
Chrome checks passed. Seven axe scans detected no violations, and both measured
mobile views had zero horizontal overflow. Cleanup passed and port 8810 closed.
The instructions below reproduce that acceptance run; it is no longer pending.

In a permitted foreground terminal, run this command from the repository root:

```sh
.venv/bin/python -B scripts/pilot_acceptance.py
```

This uses installed Chrome and cached dependencies, first running installed Python
and TypeScript SDK consumers over actual HTTP and then the automated browser
checks. It owns disposable databases and temporary consumer environments on
**127.0.0.1:8810**. Keep the terminal open until completion; Ctrl-C triggers owned
process cleanup. It does not use or stop the user-owned demonstration on 8808.
If 8810 is occupied, it refuses to proceed; select another explicit unused port
with `--port`. Fixture access codes pass privately between child processes and
are not command-line arguments or evidence artifacts.

Results go to a new `provenance/automated-acceptance/<timestamp>-<suffix>/`
directory. The final `report.json` must say `passed: true`, with both live SDK
and browser evidence and successful shutdown. A failed or interrupted run remains
failed. `--preflight-only` checks local prerequisites without opening a socket;
its success does **not** mean live acceptance passed. The agent environment blocks
localhost connections as well as listeners, so reproducing this live run requires
the permitted foreground terminal. No package downloads are required.

## Program-manager demonstration

1. **Prepare:** select **Service brief with human review** under **API & SDK**,
   return to **Builder**, and queue a durable run. Explain that the source data
   and AI output are fictional. The run should reach **Awaiting review**.
2. **Inspect:** open the review inbox. Read the proposed fields and source
   receipts. The author can inspect the proposal but cannot approve it.
3. **Recover:** stop the owned server with Ctrl-C, restart with the same database,
   reload, and verify that the run and review packet have the same IDs.
4. **Approve:** switch to the reviewer using its current terminal code. Enter a
   reason and approve. The decision is recorded first; history then shows the
   same run completed with the exact approved fields and review receipt.
5. **Reject:** as author, submit `{"case_id":"CASE-1043"}`; switch to reviewer
   and reject with a reason. History should show rejection with no saved result.
6. **Block:** as author, submit `{"case_id":"CASE-STALE"}`. It should block
   before review, explain stale evidence, and produce no result.
7. **Permissions:** switch to observer. The observer can read evidence and history
   but cannot author, submit or decide.
8. **Reuse:** follow the supplier-approval handoff to demonstrate a separately
   authored process using the same runtime and public SDK.

Approval is never permission to publish changed or expired information. If a
response is lost, inspect the recorded outcome and explicitly replay the same
request key where appropriate. A blocked run needs diagnosis, not silent replay.

## Acceptance checklist

| Requirement | Evidence to inspect |
| --- | --- |
| Approved output equals the reviewed proposal | Review packet, decision and saved-result receipt |
| Rejection creates no result | Rejected run and retained decision |
| Unauthorized users cannot decide | Author/observer denial checks |
| Restart preserves the waiting work | Same run/packet IDs before and after restart |
| Expiry, stale evidence or revoked authority blocks publication | Bounded blocked reason and retained evidence |
| Two business workflows use the same platform | Service brief and supplier approval examples |
| Another developer can consume packaged contracts | Installed SDK and standalone authoring checks |
| Original experiment boundaries are preserved | Preservation hashes and process-cleanup evidence |

Check [PILOT_VERIFICATION.md](PILOT_VERIFICATION.md) for actual results and any open
environment gates before accepting the pilot. Technical verification does not
constitute stakeholder business acceptance.

## Future production phase

These are separately scoped work packages, ordered by dependency:

| Work package | Proposed owner | Exit evidence |
| --- | --- | --- |
| Choose the first business process and success measures | Program manager + business owner | Approved requirements, data classification and acceptance scenarios |
| Enterprise sign-in, permissions and reviewer assignment | Identity/security + platform | Identity-provider integration, access review and independent permission tests |
| Real read-only source adapters and live AI evaluation | Integration + AI teams | Approved data access, freshness behavior, quality evaluation and cost limits |
| Operational deployment and audit requirements | Platform/SRE + security | Recovery exercise, monitoring, retention controls, capacity and incident procedures |
| Controlled writes to business systems, if required | Integration + business control owner | Explicit authorization, idempotency, uncertain-outcome reconciliation and rollback policy |
| Limited business pilot | Program manager + operations | User acceptance, measured outcomes, support ownership and a release decision |

Reviewer groups/quorum, cancellation, reminders, policy migration and distributed
workers should be prioritized against those requirements. The offline pilot uses
one independent reviewer, one review step and a single-owner SQLite runtime.
