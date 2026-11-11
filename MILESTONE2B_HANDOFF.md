# Milestone 2B: human approval and durable continuation

SDK 0.4.0 adds an independent human review to the separate Studio experiment. A
workflow prepares a proposal, pauses without occupying a worker, and continues only
from a recorded decision for that exact proposal. All data, identities, connectors
and AI remain synthetic and local. The original EVA Force implementation is unchanged.

## Start the review demo

Work in `/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab`.
Existing caches are required; these commands never download packages.

```sh
uv sync --offline --frozen --extra trusted
uv pip install --offline --python .venv/bin/python --no-deps -e packages/eva-workflow-sdk
npm --prefix studio-ui ci --offline --ignore-scripts --no-audit --no-fund
npm --prefix studio-ui run build -- --outDir ../provenance/milestone2b/ui
.venv/bin/python -m studio_lab.server --port 8788 --database milestone2b-demo.sqlite --ui-directory provenance/milestone2b/ui --review-fixtures
```

Open `http://127.0.0.1:8788` in Chrome. Use another unused explicit port if needed.
This command stays in the foreground, binds only to loopback, and owns its worker
thread. Stop with Ctrl-C; do not register a background service. A second process
cannot own the same database. The isolated UI build avoids changing another running
Studio's static files. An older running backend must be restarted before it can
serve these contracts; refreshing its page alone does not upgrade it.

`--review-fixtures` seeds **Service brief with human review** and prints three
process-only access codes: author, reviewer and observer. Keep the terminal open.
Codes are random each start, never stored in the database or a workflow, and are
entered into the masked **Switch fixture identity** dialog. A new session starts
as the synthetic author. These codes demonstrate permissions; they are not real
identity verification, authentication-provider integration, or production credentials.

## Browser rehearsal, including restart

1. In **API & SDK → Saved workflows**, select **Service brief with human review**.
   Return to **Builder**. The Review step has an **Approved** connection to the
   saved result; rejection ends the run. Its policy controls expiry and evidence age.
2. Choose **Queue durable run**. Wait for **Awaiting review** and note the run ID.
   No result exists yet. Open **Review inbox**, select its packet, expand **Source
   receipts**, and inspect the source payload. The author cannot decide.
3. Stop the server with Ctrl-C. Restart the exact command above, retaining the same
   database. Reload Chrome. The same packet, run ID and source receipts remain.
4. Use **Switch fixture identity** with the new reviewer code from the terminal.
   Open the packet, inspect its fields and evidence, and enter a reason. Approve it.
   The recorded decision identifies reviewer, time and packet digest. **Open run
   history** shows the same run completing with an approved result and review receipt.
5. Switch back with the author code. Select the review workflow again, set run inputs
   to `{"case_id":"CASE-1043"}`, and queue another run. Switch to the reviewer, enter
   a reason, and reject its packet. History shows **Review rejected**, with no result.
6. The observer code permits reading packets, history and receipts, but no decisions,
   authoring or submissions. The author cannot self-approve, even if an internal
   fixture grant also permits review.
7. As author, queue `{"case_id":"CASE-STALE"}`. It blocks with `stale_source` before
   review. Read the reason and retained evidence in history; no result or packet is
   created. A blocked run is never silently replayed.

Approve/reject acts on the displayed immutable packet, not a mutable draft. If a
response is lost, keep the same reason/action and explicitly retry in that open
inbox: it reuses the decision key. After reloading, inspect the recorded decision
before acting. Refresh failures retain the reason and disable decisions until a
successful refresh. A successful decision means recorded/queued; history separately
reports whether continuation completed, was rejected, or was blocked.

## SDK handoff without database access

With the foreground server above running, open another terminal in this directory:

```sh
.venv/bin/python examples/human_approval/python_consumer.py http://127.0.0.1:8788
```

Paste the current reviewer fixture code at the masked prompt. This consumer imports
only the installed SDK and caller-owned HTTP transport. It prepares, approves and
rejects synthetic proposals, replays an identical decision, traces a saved result
through model and source receipts, reads the review receipt, and diagnoses a stale
blocked run. It reads no database and discovers no credentials. Its JSON output
contains IDs and outcomes, never the access code. The fixed request keys make
repeating this rehearsal inspect the same runs; use a fresh workspace for a new set.

`examples/human_approval/typescript-consumer.mjs` provides the installed TypeScript
consumer. It takes the loopback URL as its only argument and reads the synthetic
reviewer code from stdin. A caller supplies cookies, redirects policy and timeouts.
Do not place access codes in command-line arguments or saved shell scripts.

Python methods are `reviews()`, `get_review(review_id)` and
`decide_review(review_id, DecisionRequest(...))`; TypeScript supplies `reviews()`,
`getReview(reviewId)` and `decideReview(reviewId, request)`. A decision body is:

```json
{
  "packet_digest": "<the 64-character digest from this packet>",
  "decision": "approve",
  "reason": "Reviewed the exact proposal and its source evidence.",
  "idempotency_key": "team-review-request-001"
}
```

Use `reject` for rejection. Reason is required, nonblank and at most 500 characters.
The request key is scoped to this packet. An identical request from the same reviewer
returns the same decision. A conflicting action, reason, reviewer, digest or key is
refused. Concurrent decisions produce one winner, never two outcomes. SDK failures
retain `request_key` / `requestKey` and never retry automatically or expose transport
exception text. `wait_for_run` / `waitForRun` returns at `awaiting_review`; inspect the
packet rather than submitting a replacement run. It also returns at `rejected`.

Public routes are `GET /api/reviews`, `GET /api/reviews/{id}`, and
`POST /api/reviews/{id}/decisions`, alongside existing run/evidence routes. Lists show
up to 100 recent records. Identity and workspace come from the server session; all
mutations require CSRF. Bodies cannot select roles, teams, subjects, checkpoints,
worker epochs or raw resume values. The optional fixture sign-in route accepts only
a host-generated code. There is no public permission-editing or worker-resume route.

## Authoring and execution contract

A review workflow uses schema v3, one `kind: "review"` node, and a `ReviewPolicy`:
`expires_after_seconds` defaults to 3600; `evidence_max_age_seconds` defaults to
86400. Both accept 60–86400 seconds. Its single `approved` edge must lead directly
to a publish node. Review and publish bindings must match exactly, and all paths
to a published result must pass that review. Rejection ends the run without publishing.
V1/v2 workflows and existing bundles keep their definitions and behavior.

`examples/human_approval/build_bundle.py` constructs a separate SDK-only proposal
example. Its checked-in `workflow.bundle.json` includes awaiting-review and stale
scenarios. Validate/rehearse it entirely offline:

```sh
.venv/bin/python -m studio_lab.developer examples/human_approval/workflow.bundle.json
.venv/bin/python scripts/approval_demo.py
```

The second command supervises guarded child processes. It actually terminates them
at six failure windows: packet commit, native interrupt save, waiting-state save,
decision commit, native resume save, and review-receipt commit. Each recovers the
same run and packet without duplicating committed receipts. It also proves rejection.
Private fault hooks cannot be configured by an SDK, workflow or request.

```mermaid
flowchart LR
    A[Prepare exact proposal] --> B[Awaiting review]
    B --> C[Independent reviewer decision]
    C -->|Approve| D[Recheck authority and evidence]
    D --> E[Save approved result]
    C -->|Reject| F[Rejected: no result]
    D -->|Expired, stale or revoked| G[Blocked: retained decision]
```

The packet binds run, release digest, submitter, proposed fields and origins,
source receipt digests, expiry and freshness policy. Packet + run and decision +
queued continuation commit atomically. Native LangGraph `interrupt()` and
`Command(resume=...)` implement pause/continuation. The trusted runtime resolves the
opaque decision reference and owns permissions, freshness, receipts and publication.
No proposed fields or decision reasons are put in graph control records. The existing
JSON-only checkpoint adapter encodes bounded native interrupt/resume references;
it never deserializes arbitrary Python objects.

The submitter's current submit grant, reviewer's read/review grants, pinned operation
approval and evidence freshness are checked at decision, continuation and result
commit. Revocation or expiry after approval blocks new publication while preserving
the decision. Already completed results remain historical evidence. Pending expiry
becomes `review_expired` when the worker checks it. No decision overrides these gates.
A changed proposal requires a new run and new review; packets and decisions cannot
be edited. Checksums detect inconsistency, not a malicious database administrator.

Review runs allow at most six worker claims across pause and continuation; ordinary
runs retain three. Individual trusted no-effect retries retain their three-attempt
limit. Unknown operation outcomes still block without replay. Waiting runs count
against the 100-run workspace capacity. Corrupt pending reviews are retained and
block their run without starving unrelated work; reading corrupt evidence returns
a bounded integrity error and a damaged record may make the inbox unavailable.

## Compatibility and limits

Install both SDK 0.4.0 packages from `artifacts/sdk/`; `SHA256SUMS` covers the artifacts.
Upgrade strict 0.3 clients before enabling review workflows: they do not understand
new run states, approved results or workflow v3. The new runtime/SDK reads old runs
and bundles; optional review metadata is omitted when absent so old content hashes
remain stable. Stop the service and retain a database backup before changing runtime
versions. Downgrading a database containing v3 review runs is not supported.

Python verifies packet and receipt digests. TypeScript validates identities, shapes,
state/decision bindings and declared integrity; it relies on the trusted service for
hash verification. Neither SDK signs approvals. The original DSR and ACR demos retain
their separate financial approval semantics; this does not approve an ACR or establish
Finance acceptance.

This slice has one independent reviewer and one review step, local SQLite ownership,
synthetic roles, and no external effects. Enterprise identity and grant administration,
reviewer assignment/groups/quorum, cancellation, reminders, production audit export,
policy migration, distributed workers and live Azure/Snowflake/model adapters remain
future work. See [MILESTONE2B_VERIFICATION.md](MILESTONE2B_VERIFICATION.md) for exact
local evidence. Earlier milestone reports describe their earlier source versions.
