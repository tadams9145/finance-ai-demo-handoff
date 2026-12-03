import assert from "node:assert/strict";
import { test } from "node:test";
import {
  createPricingIntent,
  submitPricingIntent,
} from "../src/pricing-request.ts";

test("an interrupted pricing request replays the same case and submission intent", async () => {
  const calls = [];
  let interruptRegistration = true;
  let interruptSubmission = true;
  const api = async (path, method, body) => {
    calls.push({ path, method, body });
    if (path.endsWith("/example-input"))
      return { dossier: { acr_id: "ACR-1234" }, generation: 1 };
    if (method === "PUT" && interruptRegistration) {
      interruptRegistration = false;
      throw Error("registration acknowledgement lost");
    }
    if (method === "PUT") return { generation: 1 };
    if (interruptSubmission) {
      interruptSubmission = false;
      throw Error("submission acknowledgement lost");
    }
    return { id: "run_test" };
  };
  const intent = createPricingIntent("rel_original", "120.00", "none");
  await assert.rejects(submitPricingIntent(api, intent), /registration/);
  await assert.rejects(submitPricingIntent(api, intent), /submission/);
  assert.deepEqual(await submitPricingIntent(api, intent), { id: "run_test" });
  assert.deepEqual(
    calls.map(({ method, path }) => [method, path]),
    [
      ["POST", "/pricing-review/example-input"],
      ["PUT", "/finance/cases/ACR-1234"],
      ["PUT", "/finance/cases/ACR-1234"],
      ["POST", "/submissions"],
      ["POST", "/submissions"],
    ],
  );
  assert.deepEqual(calls[1], calls[2]);
  assert.deepEqual(calls[3], calls[4]);
  assert.equal(calls[4].body.release_id, "rel_original");
  assert.equal(calls[4].body.inputs.generation, 1);
  assert.equal(calls[1].body.expected_generation, 0);
  const next = createPricingIntent("rel_original", "120.00", "none");
  assert.notEqual(next.caseKey, intent.caseKey);
  assert.notEqual(next.submissionKey, intent.submissionKey);
});
