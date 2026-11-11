/** Copy into an application with the local @eva/workflow-client tarball installed. */
import assert from "node:assert/strict";
import fs from "node:fs";
import { Client } from "@eva/workflow-client";

const [address] = process.argv.slice(2);
const base = new URL(address);
if (
  base.protocol !== "http:" ||
  base.hostname !== "127.0.0.1" ||
  !base.port ||
  base.pathname !== "/" ||
  base.search ||
  base.hash ||
  base.username ||
  base.password
)
  throw new Error("Use an explicit loopback server address.");
let cookie = "";
const client = new Client(async (path, options) => {
  const response = await fetch(new URL(path, base), {
    ...options,
    headers: { ...options.headers, ...(cookie ? { cookie } : {}) },
    signal: AbortSignal.timeout(15000),
  });
  const issued = response.headers.get("set-cookie");
  if (issued) cookie = issued.split(";")[0];
  return response;
});
await client.connect();
// Pipe one synthetic reviewer code on stdin; never put it in the command line.
const accessCode = fs.readFileSync(0, "utf8").trim();
const draft = (await client.workflows()).find(
  (d) => d.spec.id === "service-review",
);
assert(draft);
const release = await client.publish(draft.spec.id, draft.revision);
const accepted = await client.submitRun(
  release.id,
  { case_id: "CASE-1042" },
  "typescript-approval-001",
);
const run = await client.waitForRun(accepted.id);
assert(run.approval);
const packet = await client.getReview(run.approval.review_id);
await client.signInFixture(accessCode);
const request = {
  packet_digest: packet.packet_digest,
  decision: "approve",
  reason: "Reviewed synthetic source receipts and the exact proposed result.",
  idempotency_key: "typescript-decision-001",
};
const decision = await client.decideReview(packet.packet.id, request);
assert.deepEqual(
  await client.decideReview(packet.packet.id, request),
  decision,
);
const finished = await client.waitForRun(run.id);
assert.equal(finished.status, "completed");
assert.equal(finished.result.review, "approved");
assert.deepEqual(finished.result.fields, packet.packet.fields);
const receipt = await client.evidence(run.id, finished.result.receipt_id);
const reviewReceipt = await client.evidence(run.id, finished.receipts.review);
assert.equal(reviewReceipt.payload.decision_id, decision.decision.id);
console.log(
  JSON.stringify(
    {
      mode: "synthetic/loopback",
      installed_sdk: "@eva/workflow-client",
      run_id: run.id,
      status: finished.status,
      review_id: packet.packet.id,
      decision_id: decision.decision.id,
      receipt_trace: [receipt.id, reviewReceipt.id],
      decision_replay: true,
    },
    null,
    2,
  ),
);
