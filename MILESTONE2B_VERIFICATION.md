# Milestone 2B verification — 2026-11-11

Implemented and verified in the separate `eva-workflow-studio-lab` experiment.
These are author-run local results, not an independent review, enterprise security
qualification, deployment, or Finance acceptance. The original financial fixture
and its copied baseline remain unchanged.

## Implemented behavior

- Workflow v3 Review node and policy; one independent reviewer acknowledges an exact
  immutable proposal. Approved execution can save only those same fields. Rejection
  is terminal and saves no result. Existing v1/v2 workflows retain pending-review semantics.
- Native LangGraph interrupt/Command continuation with persisted opaque control
  references, transactional decision/queue state and retained review/source receipts.
- Workspace-scoped synthetic author/reviewer/observer permissions, no self-approval,
  CSRF, exact decision binding, and idempotent explicit retries. Authority, expiry,
  freshness and pinned operation approval are rechecked before continuing/publishing.
- Review inbox, masked fixture identity dialog, readable waiting/rejected/approved
  history, typed Python/TypeScript SDK 0.4.0 and SDK-only approval bundle/consumers.

## Final evidence

| Check | Result | Evidence under `provenance/milestone2b/` |
|---|---|---|
| Studio suite with IP/DNS/process guards | **210/210 passed**; includes 29 approval tests | `studio-tests.txt` |
| TypeScript client contracts | **17/17 passed** | `typescript-tests.txt` |
| Original financial test suite | **489/489 passed**, 22 existing dependency deprecation warnings | `baseline-tests.txt` |
| Existing Studio browser journeys | **10/10 passed** | `browser-studio/browser-report.json` |
| SDK foundation browser journeys | **6/6 passed** | `browser-foundation/report.json` |
| Durable recovery browser journeys | **5/5 passed** | `browser-durable/report.json` |
| Approval browser journeys | **6/6 passed** | `browser-approval/report.json` |
| Browser accessibility | **16 scans, 0 violations**; 0 page errors/external page requests | Four browser reports above |
| Actual approval process crashes | **6/6 recovered**, plus rejection without a result | `approval-demo.json` |
| Existing actual process recovery rehearsal | **5/5 passed** | `recovery-demo.json` |
| Existing Studio and foundation SDK demos | Passed, 0 forbidden attempts | `studio-demo.json`, `foundation-demo.json` |
| SDK bundle scenarios | Supplier **4/4**; human approval **2/2** | `supplier-bundle.json`, `approval-bundle.json` |
| Installed packages in disposable consumer projects | Python and TypeScript durable + approval journeys passed; SDK-only authoring without Studio/LangGraph | `installed-consumers.json` |
| Python typing/format/lint | 25 files typed, 40 files formatted, lint passed | `typecheck-python.txt`, `format-python.txt`, `lint-python.txt` |
| UI build / strict static design audit / design lint | Passed; 0 blocking findings; generated design tokens unchanged | `ui-build.txt`, `ui-audit.json`, `design-lint.txt`, `design-tokens.txt` |
| Financial release inputs | **94/94 match** | `release-inputs.txt` |
| Original source / copied baseline | **105 + 105 unchanged**, original Git status unchanged | `preservation-after.json` |

DSR returns **USD 97.50**. ACR returns **USD 12.00, approval pending**. The stale DSR
case blocks with `stale_source`; it does not publish a result. Full API/evidence
inspection is retained in `dsr.txt`, `acr.txt`, and `dsr-stale.txt`.

The approval browser rehearsal covers empty state, source-receipt inspection,
author/observer denial, restart into the same packet, required reason/focus,
failed refresh retaining text, a lost decision acknowledgement replaying the same
key, one approved result retaining prior receipts, and keyboard rejection on a
390px layout. Desktop/mobile screenshots were visually inspected. All local
browser test servers were stopped and their ports verified closed.

Security/failure coverage includes cross-workspace IDs, extra caller role/team/
resume controls, CSRF, self-approval despite an internal combined grant, read/review
revocation, revocation immediately before result commit, expired/stale evidence,
concurrent conflicting decisions, changed proposals, transaction rollback, obsolete
workers, corrupted review isolation, sensitive exception text, and malformed SDK
responses. Approval is retained if a later authorization/freshness check blocks
publication. Graph control records contain opaque references, not proposal fields
or reasons. The corrupted original row is retained for diagnosis.

## Handoff and artifacts

Start with [MILESTONE2B_HANDOFF.md](MILESTONE2B_HANDOFF.md). Its public API consumer
was also run from a disposable installed-SDK environment: approve, reject, inspect
the decision, trace saved result → scripted model → source, and diagnose a stale
blocked run, all without database access. The new bundle authoring script also ran
without Studio or LangGraph installed.

`artifacts/sdk/` contains 0.4.0 wheel, source distribution and TypeScript tarball;
older artifacts are retained. `SHA256SUMS` and `artifact-integrity.json` verify the
packages and their source payloads. `source-sha256.json` identifies final experiment
sources; `evidence-sha256.json` identifies the evidence files. The separate reviewed
UI is in `provenance/milestone2b/ui`. The prior default UI and user-owned server on
8787 were left unchanged. Start a fresh foreground process with the handoff command
to use the new backend and UI together.

The before-source archive and intermediate diagnostics are retained. Files labelled
`intermediate`, `initial`, `failure` or `diagnostic` describe earlier attempts, not
final pass claims. The table above points to final evidence. Earlier milestone and
independent-review reports apply to their earlier source versions.

## Remaining product limits

Synthetic access codes simulate identity/permissions and are deliberately not
enterprise authentication. SQLite checksums are not approval signatures or defenses
against an administrator rewriting all records. This remains a single-owner local
runtime with one independent reviewer and one review step. Cancellation, identity
provider integration, reviewer assignment/quorum, policy migration, distributed
execution and live providers remain future work. No real source mutation, cloud
connection, live model call, telemetry upload or external notification was added.
