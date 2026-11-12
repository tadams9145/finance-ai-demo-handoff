/** Exercise actual canvas updates without a browser, HTTP or a database. */
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { createRequire } from "node:module";
import { build } from "../studio-ui/node_modules/esbuild/lib/main.js";

const temporary = fs.mkdtempSync(path.join(os.tmpdir(), "eva-canvas-state-"));
try {
  const output = path.join(temporary, "state.cjs");
  await build({
    entryPoints: ["studio-ui/src/canvas-state.ts"],
    bundle: true,
    platform: "node",
    format: "cjs",
    outfile: output,
    logLevel: "silent",
  });
  const { completedPositions, reconcileCanvasNodes, updateCanvasNodes } =
    createRequire(import.meta.url)(output);
  const model = ["case", "customer", "condition"].map((id, index) => ({
    id,
    position: { x: index * 300, y: 0 },
    data: { label: id },
  }));
  let live = model;
  let commits = 0;
  for (let frame = 1; frame <= 120; frame++) {
    const changes = [
      {
        id: "case",
        type: "position",
        dragging: true,
        position: { x: frame, y: frame / 2 },
      },
    ];
    live = updateCanvasNodes(changes, live, true);
    if (Object.keys(completedPositions(changes)).length) commits++;
    assert.equal(live[1], model[1], "Stationary node identity is retained");
    assert.equal(
      live[0].data,
      model[0].data,
      "Moving node content is retained",
    );
    assert.equal(
      live[0].position.x,
      frame,
      "Each pointer update is applied without debounce",
    );
  }
  assert.equal(commits, 0, "No document commits during dragging");
  const refreshed = model.map((node) => ({
    ...node,
    data: { ...node.data, status: "completed" },
  }));
  live = reconcileCanvasNodes(refreshed, live);
  assert.deepEqual(
    live[0].position,
    { x: 120, y: 60 },
    "An async status update cannot snap a live drag back",
  );
  assert.equal(live[0].data.status, "completed");
  const drop = [
    {
      id: "case",
      type: "position",
      dragging: false,
      position: { x: 120, y: 60 },
    },
    {
      id: "customer",
      type: "position",
      dragging: false,
      position: { x: 420, y: 60 },
    },
  ];
  const positions = completedPositions(drop);
  if (Object.keys(positions).length) commits++;
  assert.equal(commits, 1, "One completed batch for the whole gesture");
  assert.deepEqual(Object.keys(positions), ["case", "customer"]);
  live = updateCanvasNodes(drop, live, true);
  const saved = refreshed.map((node) => ({
    ...node,
    position: positions[node.id] ?? node.position,
  }));
  assert.deepEqual(
    reconcileCanvasNodes(saved, live).map((node) => node.position),
    saved.map((node) => node.position),
  );
  assert.deepEqual(
    reconcileCanvasNodes(model, live).map((node) => node.position),
    model.map((node) => node.position),
    "Undo restores original coordinates",
  );
  const keyboard = [
    { id: "case", type: "position", position: { x: 10, y: 0 } },
  ];
  assert.deepEqual(completedPositions(keyboard), { case: { x: 10, y: 0 } });
  assert.equal(
    updateCanvasNodes(keyboard, model, false)[0],
    model[0],
    "Read-only movement is ignored",
  );
  const measured = updateCanvasNodes(
    [
      {
        id: "case",
        type: "dimensions",
        dimensions: { width: 248, height: 98 },
      },
    ],
    model,
    false,
  );
  assert.equal(
    measured[0].measured.width,
    248,
    "Read-only nodes can still be measured",
  );
  assert.deepEqual(
    reconcileCanvasNodes([], live),
    [],
    "Deleted nodes are not resurrected",
  );
  console.log(
    JSON.stringify(
      {
        passed: true,
        pointerUpdates: 120,
        documentCommitsDuringDrag: 0,
        completedBatches: commits,
        cases: [
          "stationary identity",
          "moving content identity",
          "direct pointer updates",
          "async reconciliation",
          "multi-node batch",
          "drop persistence",
          "undo",
          "keyboard",
          "read-only",
          "dimensions",
          "deletion",
        ],
        browserPerformanceMeasured: false,
      },
      null,
      2,
    ),
  );
} finally {
  fs.rmSync(temporary, { recursive: true, force: true });
}
