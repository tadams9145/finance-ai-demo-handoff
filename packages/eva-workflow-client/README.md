# @eva/workflow-client 0.4.1

Local developer preview. No dependencies or implicit networking. Create a Client
with an explicitly supplied transport, then await `connect()` for the synthetic
session. Methods use relative API paths and forbid redirects and implicit retries.
The caller owns cookies, timeouts and transport lifetime. Use only a loopback
transport in this milestone; the service remains the authoring/execution authority.

TypeScript types mirror the versioned Python contract; server validation is shared
by the UI and both clients. Python provides local schema validation and bundle tooling.
See `SDK_HANDOFF.md` in the experiment for offline package installation and examples.

Use `submitRun(releaseId, inputs, requestKey)` for durable admission, then
`waitForRun(run.id, timeoutMs, intervalMs)` or `inspect(run.id)` to observe it.
Waiting is bounded and only reads; timeout throws `StudioWaitTimeout` with `runId`.
It does not cancel work or resubmit. The matching 0.4 foreground runtime drains the local
queue and recovers safe checkpoints after restart with the same database.
Legacy `run` remains synchronous. Durable states are queued, running, recovering,
awaiting_review, completed, blocked and rejected. No caller may submit a worker claim or checkpoint.

Milestone 2B adds typed review packets and decisions: Python `reviews`, `get_review`,
`decide_review`; TypeScript `reviews`, `getReview`, `decideReview`. Waiting returns
on `awaiting_review` and `rejected` as well as completed/blocked. Supply a reason,
exact packet digest and explicit idempotency key. A lost response never causes an
automatic retry; replay the identical request and key or inspect the decision.

`sign_in_fixture` / `signInFixture` use only an opt-in host-generated synthetic
identity code. They do not implement enterprise authentication. Authors cannot
approve their own proposals; reviewer grants are checked again during continuation.
Upgrade strict 0.3 clients before enabling review workflows. Existing v1/v2
bundles and prior runs remain readable by 0.4. See `MILESTONE2B_HANDOFF.md` for
full restart, receipt-tracing and blocked-run examples without database access.


The 0.4.1 patch tightens review state validation and preserves the exact decision
body and request key while awaiting transport. Python remains the hash-verification
authority; this client does not recompute packet or receipt hashes or sign approvals.
The patch adds no database migration and retains v1/v2 bundle compatibility.
See `PILOT_SDK_REVIEW.md` for the independent regression evidence.
