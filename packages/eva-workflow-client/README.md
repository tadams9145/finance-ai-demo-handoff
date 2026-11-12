# @eva/workflow-client 0.5.0

Dependency-free TypeScript client for the synthetic EVA Studio API. The Node
package supports Node 22 and later. Install
the supplied tarball from your offline package source. The SDK uses only an
explicitly supplied transport. Studio runs the workflow, validates authoring
requests, and provides synthetic sessions and evidence.

```ts
import {
  Client,
  createLoopbackTransport,
  StudioRequestError,
} from "@eva/workflow-client";

const client = new Client(createLoopbackTransport("http://127.0.0.1:8788"));
const inputs = { request_id: "REQ-001" };
const requestKey = "quote-submit-001"; // Persist with releaseId and inputs.

try {
  await client.connect();
  const admitted = await client.submitRun(releaseId, inputs, requestKey);
  const run = await client.waitForRun(admitted.id);
  if (run.result) {
    const trace = await client.traceEvidence(run.id, run.result.receipt_id);
    console.log(trace.receipts.map((receipt) => receipt.id));
  }
} catch (error) {
  if (error instanceof StudioRequestError && error.outcome === "unknown") {
    // Inspect Studio history and retain error.requestKey for explicit replay.
  }
  throw error;
} finally {
  client.close();
}
```

Pass an explicit HTTP loopback address and port to `createLoopbackTransport`.
It owns an in-memory synthetic session cookie, uses bounded requests, and
rejects redirects. An injected transport can supply its own session,
timeouts, and lifecycle. It receives relative API paths and an optional
observation `AbortSignal`. `client.close()` closes transports that expose
`close()`. There are no implicit retries.

## Review and observe runs

`submitRun` durably admits a run. `getRun` and its existing alias `inspect`
read a snapshot. `watchRun(runId, options)` yields changed snapshots until
`awaiting_review`, `completed`, `blocked`, or `rejected`. Defaults are a
30,000 ms budget, a 200 ms polling interval, and 150 polls. Pass an
`AbortSignal` as `options.signal` to stop local observation.
`waitForRun(runId, timeoutMs, intervalMs)` returns a settled snapshot and
retains the positional arguments from 0.4.1. `StudioWaitTimeout.runId` and
`StudioObservationAborted.runId` preserve the admitted run identifier.
Studio continues processing admitted work when local observation stops.

Use `getEvidence` for a single verified receipt and `traceEvidence(runId,
receiptId, options)` for bounded lineage in that run and release. The
trace defaults to depth 8 and 64 receipts, supports at most depth 32 and 256
receipts, and reports truncation and cycle locations. Its options accept an
`AbortSignal` to stop observation.

`signInFixture(accessCode)` uses a synthetic code from the active Studio
process. An independent reviewer calls `reviews()`, `getReview(reviewId)`,
and `decideReview(reviewId, request)`. The request carries the exact packet
digest, a reason, and an idempotency key. The runtime checks the evidence
and permissions before continuing after approval.

`StudioRequestError` exposes `code`, `outcome`, `statusCode`, and, when
available, `requestKey`, `nodeId`, and `field`. Outcomes are `read_only`,
`not_sent`, `rejected`, and `unknown`. On an unknown write, inspect the
existing run or decision first. If replay is needed, use the same release,
inputs, and key for a run, or the same packet, decision body, and key for a
review. SDK diagnostics use bounded messages and identifiers.

## Compatibility and migration from 0.4.1

| Capability | TypeScript 0.5 | Python 0.5 |
| --- | --- | --- |
| Session | `new Client(transport)`, then `await client.connect()` | `Client(transport)`, `Client.loopback`, or async equivalents |
| Author, validate, and publish | `save`, `validate`, `publish`, `registerConnector`, `approveFixture` | `save`, `validate`, `publish`, `register_connector`, `approve` |
| Import and export bundles | `previewImport`, `importBundle`, `exportBundle` | `preview_import`, `import_bundle`, `export_bundle` |
| Run and observe | `submitRun`, `getRun`, `waitForRun`, `watchRun` | `submit_run`, `get_run`, `wait_for_run`, `watch_run` |
| Evidence and review | `getEvidence`, `traceEvidence`, `getReview`, `decideReview` | `get_evidence`, `trace_evidence`, `get_review`, `decide_review` |
| Offline authoring | Use the Python CLI to validate and generate workflow-specific TypeScript types | Local models, validation, codegen, diff, and CLI |

Existing `run`, `inspect`, `evidence`, and injected transports remain
supported. `run` is the existing synchronous-execution endpoint, with an
asynchronous JavaScript return value. 0.5 adds managed loopback, structured
errors, watch, trace, and content digest verification for review packets,
receipt payloads, and exported bundles. Migrate message matching to
`code` and `outcome`.

The supplied loopback transport exposes the original response JSON text to
preserve Python's distinction between integer tokens and floating-point
tokens such as `1.0` when verifying digests. If you inject a transport,
expose the original response via `text()` for that behavior. A legacy
`json()`-only transport may reject otherwise valid responses when parsing
discards a floating-point token. Use Node 24 for the qualified offline
examples and float token checks. Digests verify the review packet, receipt
payload, or bundle content. Receipt metadata and lineage checks use response
shape, identity, and traversal constraints.

Workflow schemas v1 and v2 remain supported, and v3 adds a single independent
review step. Use matching 0.5 Studio for the new features. For scaffold and
offline rehearsal, install the Python SDK with its matching optional
`eva-workflow-dev` runtime and use `eva-workflow init` and `eva-workflow test`.
