import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import tailwindcss from "@tailwindcss/vite";
import { chromium } from "playwright";
import { build } from "vite";

const fromHere = (path) => fileURLToPath(new URL(path, import.meta.url));
execFileSync(
  process.env.STUDIO_FIXTURE_PYTHON || fromHere("../../.venv/bin/python"),
  [fromHere("./fixtures/locked-acr/check_compile.py")],
  { stdio: "inherit" },
);

const { output } = await build({
  root: fromHere("../"),
  configFile: false,
  plugins: [tailwindcss()],
  esbuild: { jsx: "automatic" },
  logLevel: "warn",
  build: {
    write: false,
    rollupOptions: { input: fromHere("./fixtures/locked-acr/main.tsx") },
  },
});
const origin = "http://127.0.0.1:45918";
const assets = new Map(output.map((file) => [`/${file.fileName}`, file]));
const tags = output.map((file) => {
  if (file.fileName.endsWith(".css")) {
    return `<link rel="stylesheet" href="/${file.fileName}">`;
  }
  if (file.type === "chunk" && file.isEntry) {
    return `<script type="module" src="/${file.fileName}"></script>`;
  }
  return "";
});

const expectedNodes = [
  ["read_acr", "Read pricing request"],
  ["read_open", "Read open price change"],
  ["extract_lines", "Extract line facts"],
  ["apply_rules", "Apply COE rules"],
  ["draft_summary", "Draft review summary"],
  ["review_request", "Review pricing request"],
  ["finish_approved", "Save approved route"],
  ["draft_return", "Draft protected return"],
  ["finish_return", "Record protected return"],
];
const expectedEdges = [
  ["read_acr:ok:read_open", "OK"],
  ["read_open:ok:extract_lines", "OK"],
  ["extract_lines:ok:apply_rules", "OK"],
  ["extract_lines:needs_review:apply_rules", "Needs review"],
  ["apply_rules:ok:draft_summary", "OK"],
  ["draft_summary:ok:review_request", "OK"],
  ["review_request:approve:finish_approved", "Approve"],
  ["review_request:return:draft_return", "Return"],
  ["draft_return:ok:finish_return", "OK"],
];

const browser = await chromium.launch({
  executablePath: process.env.STUDIO_BROWSER_EXECUTABLE,
  args: [
    "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
    "--proxy-server=http://127.0.0.1:1",
    "--proxy-bypass-list=127.0.0.1",
    "--disable-quic",
  ],
});

try {
  const context = await browser.newContext({
    viewport: { width: 1440, height: 1100 },
    serviceWorkers: "block",
  });
  const unexpected = [];
  const errors = [];
  await context.routeWebSocket("**/*", (socket) => {
    unexpected.push(`WebSocket ${socket.url()}`);
    socket.close();
  });
  await context.route("**/*", async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    if (request.method() === "GET" && url.origin === origin && !url.search) {
      if (url.pathname === "/") {
        return route.fulfill({
          contentType: "text/html",
          body: `<!doctype html><html lang="en"><meta charset="utf-8"><title>Locked ACR fixture</title>${tags.join("")}<div id="root"></div></html>`,
        });
      }
      const file = assets.get(url.pathname);
      if (file) {
        const body = file.type === "chunk" ? file.code : file.source;
        return route.fulfill({
          contentType: url.pathname.endsWith(".css")
            ? "text/css"
            : "text/javascript",
          body,
        });
      }
    }
    unexpected.push(`${request.method()} ${request.url()}`);
    return route.abort();
  });

  const page = await context.newPage();
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto(origin);
  const nodes = page.locator(".react-flow__node");
  const edges = page.locator(".react-flow__edge");
  const node = (id) => nodes.and(page.locator(`[data-id="${id}"]`));
  const edge = (id) =>
    edges.and(page.locator(`[data-testid="rf__edge-${id}"]`));
  await page
    .getByRole("heading", { name: "ACR review · locked fixture" })
    .waitFor();
  await edge(expectedEdges.at(-1)[0]).waitFor();
  assert.deepEqual(
    await page
      .getByRole("list", { name: "Named source slots" })
      .getByRole("listitem")
      .allTextContents(),
    ["request · sap.get_acr@1", "open_change · sap.open_price_change@1"],
  );
  assert.deepEqual(
    await nodes.evaluateAll((items) =>
      items.map((item) => [
        item.dataset.id,
        item.querySelector("strong").textContent,
      ]),
    ),
    expectedNodes,
  );
  await node("read_acr")
    .getByText("request · sap.get_acr@1", { exact: true })
    .waitFor();
  await node("read_open")
    .getByText("open_change · sap.open_price_change@1", { exact: true })
    .waitFor();
  assert.equal(await edges.count(), expectedEdges.length);
  for (const [id, label] of expectedEdges) {
    await edge(id).getByText(label, { exact: true }).waitFor();
    const [source, port, target] = id.split(":");
    const rendered = edge(id);
    const sourceHandle = node(source).locator(
      `.source[data-handleid="${port}"]`,
    );
    const targetHandle = node(target).locator(`.target[data-handleid="${id}"]`);
    const endpoints = await rendered
      .locator(".react-flow__edge-path")
      .evaluate((path) => {
        const matrix = path.getScreenCTM();
        return [0, path.getTotalLength()].map((distance) => {
          const { x, y } = path
            .getPointAtLength(distance)
            .matrixTransform(matrix);
          return { x, y };
        });
      });
    for (const [index, handle] of [sourceHandle, targetHandle].entries()) {
      const bounds = await handle.boundingBox();
      assert.ok(bounds, `Missing physical handle for ${id}`);
      assert.ok(
        Math.hypot(
          endpoints[index].x - bounds.x - bounds.width / 2,
          endpoints[index].y - bounds.y - bounds.height / 2,
        ) < 8,
        `Rendered edge ${id} misses its expected ${index ? "target" : "source"}`,
      );
    }
  }
  await node("finish_approved")
    .getByText("Approved result", { exact: true })
    .waitFor();
  await node("finish_return")
    .getByText("Returned · protected internal draft", { exact: true })
    .waitFor();
  assert.equal(await page.locator(".react-flow__edgeupdater").count(), 0);

  const graph = () =>
    page.evaluate(() => ({
      positions: Array.from(
        document.querySelectorAll(".react-flow__node"),
        (item) => [item.dataset.id, item.style.transform],
      ),
      paths: Array.from(
        document.querySelectorAll(".react-flow__edge"),
        (item) => [
          item.dataset.testid,
          item.querySelector("path").getAttribute("d"),
        ],
      ),
    }));
  const before = await graph();
  const read = node("read_acr");
  const readTitle = read.getByText("Read pricing request", { exact: true });
  await readTitle.click();
  assert.equal(
    await page.getByRole("status", { name: "Selected step" }).textContent(),
    "read_acr",
  );

  const center = async (locator) => {
    const bounds = await locator.boundingBox();
    assert.ok(bounds, "The control used for the gesture must be reachable");
    return [bounds.x + bounds.width / 2, bounds.y + bounds.height / 2];
  };
  async function drag(from, to) {
    await page.mouse.move(...from);
    await page.mouse.down();
    await page.mouse.move(...to, { steps: 12 });
    await page.mouse.up();
  }
  const [x, y] = await center(readTitle);
  await drag([x, y], [x + 90, y + 45]);
  const review = node("review_request");
  const incorrectTarget = await center(
    node("draft_summary").locator(".target"),
  );
  await drag(
    await center(review.locator('.source[data-handleid="approve"]')),
    incorrectTarget,
  );
  const approvedEndpoint = node("finish_approved").locator(".target");
  await drag(await center(approvedEndpoint), incorrectTarget);
  await read.focus();
  await page.keyboard.press("ArrowRight");
  await page.keyboard.press("Delete");
  await page.keyboard.press("Backspace");
  assert.deepEqual(await graph(), before);
  assert.equal(await page.getByTestId("edits").textContent(), "0");
  assert.deepEqual(errors, []);
  assert.deepEqual(unexpected, []);
  console.log(
    "PASS locked canvas: 2 named slots, 9 nodes, 9 labelled edges, 2 terminal outcomes, 0 API or external requests",
  );
} finally {
  await browser.close();
}
