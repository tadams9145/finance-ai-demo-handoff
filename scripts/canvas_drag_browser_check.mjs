/** Real pointer regression, run only inside the owned foreground acceptance browser. */
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

export async function exerciseCanvasDrag({ page, output }) {
  const node = page.locator('.react-flow__node[data-id="case"]');
  const stationary = page.locator('.react-flow__node[data-id="customer"]');
  const viewport = page.locator(".react-flow__viewport");
  const button = (name) => page.getByRole("button", { name, exact: true });
  await button("Hide step inspector").click();
  await node.scrollIntoViewIfNeeded();
  const start = await node.boundingBox();
  const stable = await stationary.boundingBox();
  const transform = await viewport.getAttribute("style");
  await page.evaluate(() => {
    window.__evaDrag = { frames: [], changes: 0, last: 0 };
    const metrics = window.__evaDrag;
    metrics.observer = new MutationObserver((records) => {
      metrics.changes += records.length;
    });
    metrics.observer.observe(
      document.querySelector(
        '.react-flow__node[data-id="customer"] .workflow-node',
      ),
      { subtree: true, attributes: true, childList: true, characterData: true },
    );
    const tick = (time) => {
      if (metrics.last) metrics.frames.push(time - metrics.last);
      metrics.last = time;
      metrics.frame = requestAnimationFrame(tick);
    };
    metrics.frame = requestAnimationFrame(tick);
  });
  let metrics;
  const geometry = {
    start,
    activated: null,
    beforeRelease: null,
    afterRelease: null,
  };
  try {
    const x = start.x + start.width / 2,
      y = start.y + 24;
    await page.mouse.move(x, y);
    await page.mouse.down();
    // React Flow starts the drag after its pointer threshold and captures the
    // grab offset there. Measure travel from that activated position, rather
    // than counting the activation gesture as node movement.
    const activeX = x + 12,
      activeY = y + 6;
    await page.mouse.move(activeX, activeY);
    await page.evaluate(() => new Promise(requestAnimationFrame));
    const activated = await node.boundingBox();
    geometry.activated = activated;
    for (let step = 1; step <= 24; step++) {
      await page.mouse.move(activeX + step * 3, activeY + step * 1.5);
      // Frame-paced sampling measures real movement, not an artificial event burst.
      await page.evaluate(() => new Promise(requestAnimationFrame));
      assert.equal(
        await viewport.getAttribute("style"),
        transform,
        "Dragging cannot reset the camera",
      );
    }
    assert.equal(
      await button("Show step inspector").getAttribute("aria-expanded"),
      "false",
      "Dragging cannot open a hidden inspector",
    );
    const beforeRelease = await node.boundingBox();
    geometry.beforeRelease = beforeRelease;
    assert(
      Math.abs(beforeRelease.x - activated.x - 72) < 2 &&
        Math.abs(beforeRelease.y - activated.y - 36) < 2,
      "The activated node follows the pointer while dragging",
    );
    await page.mouse.up();
    await page.evaluate(() => new Promise(requestAnimationFrame));
    const moved = await node.boundingBox();
    geometry.afterRelease = moved;
    assert(
      Math.abs(moved.x - beforeRelease.x) < 1 &&
        Math.abs(moved.y - beforeRelease.y) < 1,
      "Releasing the pointer does not snap the node",
    );
    const still = await stationary.boundingBox();
    assert(
      Math.abs(still.x - stable.x) < 1 && Math.abs(still.y - stable.y) < 1,
      "Other nodes stay in place",
    );
    await button("Undo last edit").click();
    await page.waitForFunction(({ x, y }) => {
      const rect = document
        .querySelector('.react-flow__node[data-id="case"]')
        .getBoundingClientRect();
      return Math.abs(rect.x - x) < 1 && Math.abs(rect.y - y) < 1;
    }, start);
  } finally {
    await page.mouse.up();
    metrics = await page.evaluate(() => {
      const metrics = window.__evaDrag;
      cancelAnimationFrame(metrics.frame);
      metrics.observer.disconnect();
      delete window.__evaDrag;
      return {
        frames: metrics.frames,
        stationaryContentMutations: metrics.changes,
      };
    });
    fs.writeFileSync(
      path.join(output, "canvas-drag-diagnostics.json"),
      JSON.stringify({ geometry, ...metrics }, null, 2) + "\n",
    );
    await button("Show step inspector").click();
  }
  // Undo legitimately refreshes content data; DOM still must be visually stable.
  assert.equal(metrics.stationaryContentMutations, 0);
  const sorted = [...metrics.frames].sort((a, b) => a - b);
  fs.writeFileSync(
    path.join(output, "canvas-drag.json"),
    JSON.stringify(
      {
        passed: true,
        pointerMoves: 24,
        cameraStable: true,
        singleUndoRestored: true,
        ...metrics,
        frameIntervalP95Ms: sorted[Math.floor((sorted.length - 1) * 0.95)],
        note: "Frame intervals are diagnostic and depend on the foreground host; no FPS claim is inferred from source tests.",
      },
      null,
      2,
    ) + "\n",
  );
}
