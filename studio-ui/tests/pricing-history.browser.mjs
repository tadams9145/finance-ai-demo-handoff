import assert from "node:assert/strict";
import {
  browserTest,
  origin,
  release,
  releaseId,
  spec,
  packetFor,
  runFor,
  runId,
  receiptId,
  digest,
  time,
  marker,
  returnReason,
} from "./pricing-request-fixtures.mjs";

const receipt = (run, node, id, payload, extra = {}) => ({
  id,
  node_id: node,
  run_id: run.id,
  invocation_id: "inv_test",
  operation_id: node,
  origin: "derived",
  content_digest: digest,
  request_digest: digest,
  release_digest: digest,
  captured_at: time,
  integrity: "verified",
  payload,
  lineage: {},
  ...extra,
});

await browserTest(async (newPage) => {
  const retained = new Map();
  const runs = [];
  const packets = [];
  for (const n of [1, 2]) {
    const status = n === 1 ? "approved" : "rejected";
    const run = runFor(n, status);
    const review = packetFor(n, status);
    const ids = [
      "opa",
      "assess",
      "summary",
      "review",
      ...(n === 1 ? ["publish"] : []),
    ];
    const caller = {
      source: "input",
      field: "dossier",
      origin: "caller",
      receipt_id: null,
      value_digest: digest,
    };
    run.steps = ids.map((node_id, index) => ({
      node_id,
      label: spec.nodes.find(({ id }) => id === node_id).label,
      status: "completed",
      outcome:
        node_id === "opa" ? "no" : node_id === "review" ? status : "next",
      sequence: index + 1,
      receipt_id: receiptId(index + 1),
      time,
    }));
    run.receipts = Object.fromEntries(
      run.steps.map(({ node_id, receipt_id }) => [node_id, receipt_id]),
    );
    const receipts = [
      receipt(
        run,
        "opa",
        receiptId(1),
        { outcome: "no" },
        { lineage: { value: { ...caller, path: ["opa_status"] } } },
      ),
      receipt(
        run,
        "assess",
        receiptId(2),
        { route: review.packet.fields.route },
        { lineage: { dossier: caller } },
      ),
      receipt(
        run,
        "summary",
        receiptId(3),
        n === 1 ? { summary: "Synthetic draft before the verified packet" } : {},
        {
          origin: "ai_draft",
          model: {
            status: n === 1 ? "candidate" : "unavailable",
            requested_model: "scripted",
            served_model: "scripted",
          },
          lineage: { description: { ...caller, path: ["acr_id"] } },
        },
      ),
      receipt(run, "review", receiptId(4), { outcome: status }),
      ...(n === 1
        ? [
            receipt(run, "publish", receiptId(5), run.result.fields, {
              lineage: {
                route: {
                  source: "assess",
                  field: "route",
                  origin: "derived",
                  receipt_id: receiptId(2),
                  value_digest: digest,
                },
              },
            }),
          ]
        : []),
    ];
    review.packet.receipt_digests = {
      [receiptId(2)]: digest,
      [receiptId(3)]: digest,
    };
    if (n === 2) {
      delete review.packet.fields.ai_summary;
      delete review.packet.origins.ai_summary;
    }
    for (const value of receipts)
      retained.set(`/api/runs/${run.id}/evidence/${value.id}`, value);
    runs.push(run);
    packets.push(review);
  }
  const { page, errors } = await newPage(
    "analyst",
    ["read", "author"],
    (_, path) => {
      if (path === "/api/runs") return { json: runs };
      if (path === `/api/releases/${releaseId}/contract`)
        return {
          json: {
            release: {
              ...release,
              material: { spec, operations: {}, team: "lab" },
            },
          },
        };
      const run = runs.find(({ id }) => path === `/api/runs/${id}`);
      const packet = packets.find(
        ({ packet }) => path === `/api/reviews/${packet.id}`,
      );
      const json = run ?? packet ?? retained.get(path);
      return json ? { json } : undefined;
    },
  );
  await page.goto(`${origin}/#/runs/${runId(1)}`);
  const history = page.getByRole("region", { name: "Pricing step history" });
  await history.getByText("Workflow version 1").waitFor();
  await history.getByText("Skipped by branch").waitFor();
  assert.equal(await history.locator("[data-pricing-step]").count(), 6);
  const assess = history.locator('[data-pricing-step="assess"]');
  await assess.getByText("Rule route", { exact: true }).waitFor();
  assert.match(
    await assess.innerText(),
    /Source revision 3.*Case generation 1/,
  );
  assert.match(await assess.innerText(), /Route for approval/);
  const summary = history.locator('[data-pricing-step="summary"]');
  await summary.getByText("AI draft", { exact: true }).waitFor();
  assert.match(
    await summary.innerText(),
    /Requested model scripted.*Served model scripted/,
  );
  assert.ok((await summary.innerText()).includes(marker));
  const decision = history.locator('[data-pricing-step="review"]');
  await decision.getByText("Reviewed by", { exact: true }).waitFor();
  assert.match(await decision.innerText(), /reviewer.*2026-12-03/);
  await history
    .locator('[data-pricing-step="publish"]')
    .getByText("Completed", { exact: true })
    .waitFor();

  await page.goto(`${origin}/#/runs/${runId(2)}`);
  await history.getByText(returnReason, { exact: false }).waitFor();
  assert.equal(await history.locator("[data-pricing-step]").count(), 6);
  assert.match(await assess.innerText(), /Return for changes/);
  await summary.getByText("unavailable", { exact: true }).waitFor();
  assert.equal(await summary.getByText("AI draft", { exact: true }).count(), 0);
  await history
    .locator('[data-pricing-step="publish"]')
    .getByText("Not reached", { exact: true })
    .waitFor();
  assert.deepEqual(errors, []);
});
