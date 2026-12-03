# Milestone 2A independent review

The review covered the local synthetic workflow lab. I performed the first
rehearsal from the written handoff before reading the implementation or inspecting
the database. I then reviewed the worker, native checkpoint adapter, API and SDK
contracts, added regressions for the observed failures, and verified the corrections.
The review and changes were confined to `eva-workflow-studio-lab`.

## Written-handoff rehearsal

- Offline setup, editable SDK installation and the UI build succeeded using cached
  dependencies. With the worker disabled, two submissions stayed queued and a
  polling timeout preserved the accepted run ID. Restarting against the same
  disposable workspace completed the urgent run and blocked the stale run under
  their original IDs. Explicit request replay returned the same result receipt.
- The public SDK traced result → `model.summary.v1` → `case.lookup.v1`. The
  recorded trace includes three receipt IDs, invocation IDs and content digests.
  The saved result was review pending. The stale case reported `stale_source`,
  with a 26-hour source against a 24-hour limit and no result.
- The real process-exit rehearsal passed five cases. The documented direct service
  and foundation demos passed. Bundle verification passed all three service and
  four supplier scenarios. Both packaged consumers completed durable runs and
  traced evidence. The original handoff required joining two examples to supply
  the Python transport. The updated handoff has a single runnable command for
  result tracing and stale diagnosis, verified against a fresh workspace.

[First-pass observations](provenance/durable-independent-review/first-pass.md) ·
[Receipt and stale evidence](provenance/durable-independent-review/first-pass-trace.json) ·
[Updated handoff output](provenance/durable-independent-review/updated-handoff-trace.txt)

## Findings and fixes

| Finding | Corrected behavior |
| --- | --- |
| Two internal callbacks sharing an epoch could both dispatch a step while its first invocation released the lock. | The persisted dispatch phase excludes a second callback. Receipt commit and retry transitions recheck the epoch and active invocation ID. |
| An approval change during fixture execution could still permit a receipt, and a change after the last operation receipt could still permit a result. | The worker rechecks the specific operation before committing its receipt and all pinned operations before publication. Evidence committed before revocation remains available. |
| Arbitrary adapter `Denied` codes and messages reached synchronous and durable run diagnostics. | Built-in fixture refusals use an internal type. Unexpected adapter failures produce bounded diagnostics. Durable failures with an uncommitted dispatch report `outcome_unknown`. Raw failure text stays out of public responses, checkpoints and logs in the regression. |
| A damaged historical run prevented startup and could starve the queue. | Startup and scheduling use status as a candidate filter, then verify records before use. An unreadable run is preserved, and direct inspection returns a bounded integrity error. Recent history can return the same error while healthy runs remain executable and inspectable by ID. Known pending rows and invalid JSON still count toward the capacity bound. |
| A missing checkpoint head could be treated as a fresh graph even when saved checkpoints remained. | A missing head with prior checkpoint evidence or durable step attempts blocks as `checkpoint_integrity` before dispatch. Checkpoint reads and pending writes verify the checkpoint ID, run ID and pinned release digest. |
| The blocked view could retain the acceptance notice and show a next step. | The status notice follows the run to completion or blockage. Next-step and restart guidance appear only on active runs. |

All seven runtime fail-first cases reproduced before the fixes. A separate regression
persisted native branch writes before the next checkpoint, restarted, and verified
that the native graph reused those writes. The branch callback was not re-entered,
and its committed receipt ID remained unchanged.

[Fail-first results](provenance/durable-independent-review/fail-first.txt) ·
[Corrected durable suite](provenance/durable-independent-review/durable-tests.txt)

## Final verification

| Scope | Observed result |
| --- | --- |
| Durable tests | 33 passed. Coverage includes atomic admission and receipt transitions, epoch fencing, retry and recovery limits, pending writes, checkpoint corruption, same-key replay, scoped API access and bounded adapter failures. |
| Aggregate Studio and SDK | 181 Studio tests and 12 TypeScript tests passed. Type checking, lint and formatting checks passed. Both installed SDK 0.3.0 consumers passed against the corrected runtime. Twelve package source/build files matched the delivered archives byte-for-byte. |
| Real process exits | 5/5 passed. Source receipt gap, branch gap, publication gap and supplier receipt gap recovered or retained completion. An uncertain dispatch blocked without replay. The guarded children reported zero forbidden attempts. |
| Chrome | Five durable, ten existing Studio and six foundation checks passed. Ten axe views reported zero violations. No page errors or external page requests were observed. |
| Financial fixture | The preserved suite passed 489 tests with 22 existing dependency warnings. DSR committed USD 97.50, ACR produced USD 12.00 with review pending, and stale DSR retained source evidence and produced no result. The release verifier matched 94 inputs. |
| Original and copied baseline | All 105 original and 105 copied files matched their recorded hashes. The original Git status was unchanged. |

[Process-exit results](provenance/durable-independent-review/recovery-after-fixes.json) ·
[Durable Chrome report](provenance/durable-independent-review/browser/report.json) ·
[Studio Chrome report](provenance/durable-independent-review/browser-studio/browser-report.json) ·
[Foundation Chrome report](provenance/durable-independent-review/browser-foundation/report.json) ·
[Aggregate tests](provenance/durable-independent-review-parent/studio-tests.txt) ·
[TypeScript tests](provenance/durable-independent-review-parent/typescript-tests.txt) ·
[Installed SDKs](provenance/durable-independent-review-parent/installed-consumers.json) ·
[Financial baseline](provenance/durable-independent-review-parent/baseline-tests.txt) ·
[Preservation check](provenance/durable-independent-review-parent/preservation-final.json)

The retained screenshots show recovery events and the result on attempt two, a
390 px queued inspector with its status refresh, and the blocked inspector with
its stale-source diagnosis. The browser check separately asserted that the
blocked notice replaced the acceptance notice and that next-step guidance was
absent on the terminal view.
[Recovering](provenance/durable-independent-review/browser/recovering.png) ·
[Queued at 390 px](provenance/durable-independent-review/browser/queued-mobile.png) ·
[Recovered](provenance/durable-independent-review/browser/recovered.png) ·
[Blocked](provenance/durable-independent-review/browser/blocked.png)

The manual SDK rehearsal used foreground `uv run --offline --frozen --extra trusted
python -m studio_lab.server --port 8792 --database <disposable-path>` from
`/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab`, initially with
`--no-worker`. The Chrome rehearsal owned foreground
`.venv/bin/python -m studio_lab.server --port 8793 --database <disposable-path>
--ui-directory provenance/durable-independent-review/ui` children from the same
directory. The Studio and foundation browser rehearsals used the same executable,
module and UI directory on 8795 and 8796, with separate temporary workspaces.
The servers stopped normally, all four ports were verified closed, and disposable
SDK databases were removed. The existing server process and database on 8787
were left alone. The default static build now serves the reviewed UI on reload,
with the previous hashed assets retained for open pages. A fresh process is
required to load the corrected Python runtime.
[Reviewer port check](provenance/durable-independent-review/ports-final.json) ·
[Parent package server port check](provenance/durable-independent-review-parent/ports-final.json) ·
[Default UI build verification](provenance/durable-independent-review/ui-default-promotion.json)

## Qualification boundary

LangGraph 1.2.20 and its checkpoint interface 4.3.1 own traversal, checkpoint
resumption and retry scheduling. The local JSON adapter is scoped to the locked
sequential compiler. SQLite and the trusted runtime own the single-process
claim, invocation and receipt boundaries. This review qualifies synthetic
loopback and offline recovery. Production deployment, live connector outcomes,
distributed ownership, enterprise identity, approval and Finance acceptance
remain outside this evidence.
