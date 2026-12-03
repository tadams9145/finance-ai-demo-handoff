import assert from "node:assert/strict";
import { test } from "node:test";
import { pricingStepHistory } from "../src/pricing-history.ts";

const spec = {
  nodes: [
    { id: "opa", label: "Check OPA", kind: "condition" },
    { id: "opa-in-flight", label: "Read OPA", kind: "operation" },
    { id: "assess", label: "Evaluate changes", kind: "operation" },
    { id: "review", label: "Human review", kind: "review" },
    { id: "publish", label: "Save approved proposal", kind: "publish" },
  ],
  edges: [
    { source: "opa", target: "opa-in-flight", port: "yes" },
    { source: "opa", target: "assess", port: "no" },
    { source: "opa-in-flight", target: "assess", port: "next" },
    { source: "assess", target: "review", port: "next" },
    { source: "review", target: "publish", port: "approved" },
  ],
};
const completed = (node_id, outcome) => ({
  node_id,
  outcome,
  status: "completed",
});
const lastSteps = [
  completed("opa", "no"),
  completed("assess", "next"),
  completed("review", "rejected"),
];
const statuses = (run) =>
  Object.fromEntries(
    pricingStepHistory(run, spec).map(({ id, status }) => [id, status]),
  );

test("history distinguishes a skipped branch, a returned review, and an unreached publish step", () => {
  assert.deepEqual(statuses({ status: "rejected", steps: lastSteps }), {
    opa: "Completed",
    "opa-in-flight": "Skipped by branch",
    assess: "Completed",
    review: "Returned",
    publish: "Not reached",
  });
});

test("a pending review is visible before its decision receipt exists", () => {
  assert.equal(
    statuses({ status: "awaiting_review", steps: lastSteps.slice(0, 2) })
      .review,
    "Awaiting review",
  );
  assert.equal(
    statuses({ status: "awaiting_review", steps: lastSteps.slice(0, 2) })
      .publish,
    "Not reached yet",
  );
});

test("retained steps remain visible if a frozen release is unavailable", () => {
  const steps = [{ ...completed("opa", "no"), label: "Check OPA" }];
  assert.deepEqual(
    pricingStepHistory({ status: "blocked", steps }, undefined),
    [{ id: "opa", label: "Check OPA", status: "Completed", step: steps[0] }],
  );
});
