/** Browser rehearsal against the foreground loopback server. No external requests. */
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "../studio-ui/node_modules/playwright/index.mjs";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const port = process.env.STUDIO_BROWSER_PORT || "8787";
if (!/^\d{4,5}$/.test(port) || Number(port) < 1024 || Number(port) > 65535)
  throw new Error("Choose a loopback port between 1024 and 65535.");
const base = `http://127.0.0.1:${Number(port)}`;
const output = process.env.STUDIO_BROWSER_OUTPUT_DIR
  ? path.resolve(process.env.STUDIO_BROWSER_OUTPUT_DIR)
  : path.join(root, "provenance");
fs.mkdirSync(output, { recursive: true });
const browser = await chromium.launch({
  headless: true,
  args: [
    "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1, EXCLUDE localhost",
    "--proxy-server=http://127.0.0.1:1",
    "--proxy-bypass-list=127.0.0.1",
    "--disable-quic",
  ],
  ...(process.env.STUDIO_BROWSER_EXECUTABLE
    ? { executablePath: process.env.STUDIO_BROWSER_EXECUTABLE }
    : {}),
});
const report = {
  browser: browser.version(),
  checks: [],
  externalRequests: [],
  pageErrors: [],
  accessibility: [],
};
const check = (name) => {
  report.checks.push(name);
  console.log(`PASS ${name}`);
};
const context = await browser.newContext({
  viewport: { width: 1440, height: 1100 },
  reducedMotion: "reduce",
});
await context.route("**/*", async (route) => {
  const url = new URL(route.request().url());
  if (url.origin !== base) {
    report.externalRequests.push(url.origin);
    await route.abort();
  } else if (url.pathname === "/__test_axe.js") {
    await route.fulfill({
      contentType: "text/javascript",
      body: fs.readFileSync(
        path.join(root, "studio-ui/node_modules/axe-core/axe.min.js"),
        "utf8",
      ),
    });
  } else await route.continue();
});
const page = await context.newPage();
page.on("pageerror", (error) => report.pageErrors.push(error.message));
page.setDefaultTimeout(12000);
async function choose(label, option) {
  await page.getByRole("combobox", { name: label, exact: true }).click();
  await page.getByRole("option", { name: option, exact: true }).click();
}
async function run() {
  const [response] = await Promise.all([
    page.waitForResponse(
      (r) => r.url() === `${base}/api/runs` && r.request().method() === "POST",
    ),
    page
      .getByRole("button", { name: /^(Publish & run|Run workflow)$/ })
      .click(),
  ]);
  assert.equal(response.status(), 201);
  const data = await response.json();
  await page
    .getByRole("button", { name: "Run workflow", exact: true })
    .waitFor();
  return data;
}
async function audit(label) {
  await page.addScriptTag({ url: `${base}/__test_axe.js` });
  const results = await page.evaluate(() =>
    window.axe.run(document, {
      runOnly: {
        type: "tag",
        values: ["wcag2a", "wcag2aa", "wcag21aa", "best-practice"],
      },
    }),
  );
  const violations = results.violations.map((v) => ({
    id: v.id,
    impact: v.impact,
    nodes: v.nodes.map((n) => ({
      target: n.target,
      summary: n.failureSummary,
    })),
  }));
  report.accessibility.push({ label, violations });
  assert.deepEqual(violations, [], `${label}: accessibility findings`);
}
async function connect(from, to) {
  await choose("Connection from", from);
  await choose("Connection to", to);
  await page
    .getByRole("button", { name: "Connect steps", exact: true })
    .click();
}
try {
  await page.goto(base);
  await page
    .getByRole("heading", { name: "Service response brief", exact: true })
    .waitFor();
  assert.equal(await page.locator(".react-flow__node").count(), 6);
  await audit("desktop builder");
  await page.getByRole("button", { name: "Run history", exact: true }).click();
  await page.getByText("No runs yet", { exact: true }).waitFor();
  await page.getByRole("button", { name: "Builder", exact: true }).click();
  await page.getByRole("textbox", { name: "Search steps" }).fill("not-a-step");
  await page
    .getByText("No matching steps. Clear the search to see the catalog.")
    .waitFor();
  await page.getByRole("button", { name: "Clear step search" }).click();
  const mapping = page.getByRole("combobox", { name: "Map case_id" });
  await mapping.focus();
  await page.keyboard.press("Enter");
  await page.getByRole("listbox").waitFor();
  await page.keyboard.press("Escape");
  assert.equal(
    await mapping.evaluate((el) => el === document.activeElement),
    true,
  );
  check("Empty history, catalog search, and authored keyboard listbox");

  const first = await run();
  assert.equal(first.status, "completed");
  assert.equal(first.result.review, "pending");
  await page
    .locator(".receipt-title h3")
    .filter({ hasText: "publish" })
    .waitFor();
  await page.getByText("Input provenance", { exact: true }).click();
  await page
    .locator(".lineage-row")
    .filter({ has: page.locator("code", { hasText: /^summary$/ }) })
    .getByRole("button", { name: "Trace receipt" })
    .click();
  await page
    .locator(".receipt-title h3")
    .filter({ hasText: "model.summary.v1" })
    .waitFor();
  await page.getByText("Input provenance", { exact: true }).click();
  await page
    .locator(".lineage-row")
    .filter({ has: page.locator("code", { hasText: /^description$/ }) })
    .getByRole("button", { name: "Trace receipt" })
    .click();
  await page
    .locator(".receipt-title h3")
    .filter({ hasText: "case.lookup.v1" })
    .waitFor();
  await page.screenshot({
    path: path.join(output, "studio-desktop.png"),
    fullPage: true,
  });
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: path.join(output, "studio-preview.png") });
  await audit("completed result and receipt");
  check(
    "Publish, urgent branch, and result → model → source receipt trace without database access",
  );

  await choose("Demo scenario", "Routine case · direct result");
  const routine = await run();
  assert.equal(routine.status, "completed");
  assert(!routine.receipts.draft);
  await choose("Demo scenario", "Stale case · safely blocked");
  const stale = await run();
  assert.equal(stale.status, "blocked");
  assert.equal(stale.reason.code, "stale_source");
  assert.equal(stale.result, null);
  await page.locator(".blocked-reason").waitFor();
  await page.screenshot({
    path: path.join(output, "studio-blocked.png"),
    fullPage: true,
  });
  check("Routine branch skips AI; stale source blocks with no result");

  const runInput = page.getByRole("textbox", {
    name: "Run inputs",
    exact: true,
  });
  await runInput.fill('{"case_id":"CASE-1043","case_id":"CASE-1042"}');
  const [duplicate] = await Promise.all([
    page.waitForResponse((response) => response.url() === `${base}/api/runs`),
    page.getByRole("button", { name: "Run workflow", exact: true }).click(),
  ]);
  assert.equal(duplicate.status(), 422);
  await page
    .getByRole("button", { name: "Run workflow", exact: true })
    .waitFor();

  let committed;
  const runPath = `${base}/api/runs`;
  const loseResponse = async (route) => {
    const response = await route.fetch();
    assert.equal(response.status(), 201);
    committed = await response.json();
    await route.abort("failed");
  };
  await page.route(runPath, loseResponse);
  await choose("Demo scenario", "Urgent case · AI draft");
  await page.getByRole("button", { name: "Run workflow", exact: true }).click();
  await page.getByText(/The local server is unavailable/).waitFor();
  await page.unroute(runPath, loseResponse);
  await choose("Demo scenario", "Routine case · direct result");
  await choose("Demo scenario", "Urgent case · AI draft");
  assert.equal((await run()).id, committed.id);
  check(
    "Duplicate JSON keys are rejected; an edited and restored input replays its lost response",
  );

  await page.getByRole("button", { name: /^Run history/ }).click();
  await page.locator(".history-row").filter({ hasText: first.id }).click();
  await page
    .locator(".run-status")
    .filter({ hasText: "Run completed" })
    .waitFor();
  await page
    .locator(".evidence-trail")
    .getByRole("button", { name: "Read service case" })
    .click();
  await page
    .locator(".receipt-title h3")
    .filter({ hasText: "case.lookup.v1" })
    .waitFor();
  check("Saved history opens prior receipts through the API");
  await page.getByRole("button", { name: "Builder", exact: true }).click();
  await page.getByRole("button", { name: "Condition", exact: true }).click();
  assert.equal(await page.locator(".react-flow__node").count(), 7);
  await page
    .getByRole("button", { name: "Check workflow", exact: true })
    .click();
  await page
    .getByText("Fix the highlighted workflow issues before publishing.")
    .waitFor();
  await page.getByRole("button", { name: "Undo last edit" }).click();
  assert.equal(await page.locator(".react-flow__node").count(), 6);
  await page.evaluate(
    () =>
      new Promise((resolve) =>
        requestAnimationFrame(() => requestAnimationFrame(resolve)),
      ),
  );
  const canvasNode = page.locator('.react-flow__node[data-id="case"]');
  await canvasNode.hover();
  const before = await canvasNode.boundingBox();
  const originalX = await canvasNode.evaluate(
    (el) => new DOMMatrix(el.style.transform).m41,
  );
  await page.mouse.move(before.x + 65, before.y + 38);
  await page.mouse.down();
  await page.mouse.move(before.x + 105, before.y + 65, { steps: 12 });
  await page.mouse.up();
  await page.waitForFunction(
    (x) =>
      new DOMMatrix(
        document.querySelector('.react-flow__node[data-id="case"]').style
          .transform,
      ).m41 >
      x + 5,
    originalX,
  );
  await canvasNode.click();
  await canvasNode.focus();
  const draggedX = await canvasNode.evaluate(
    (el) => new DOMMatrix(el.style.transform).m41,
  );
  await page.keyboard.press("ArrowRight");
  await page.waitForFunction(
    (x) =>
      new DOMMatrix(
        document.querySelector('.react-flow__node[data-id="case"]').style
          .transform,
      ).m41 > x,
    draggedX,
  );
  await page.getByRole("button", { name: "Undo last edit" }).click();
  await page.getByRole("button", { name: "Undo last edit" }).click();
  check(
    "Invalid graph is rejected; drag, keyboard movement, and Undo update the definition",
  );

  await page.getByRole("button", { name: "Duplicate workflow" }).click();
  await page.getByRole("button", { name: "API & SDK", exact: true }).click();
  await page
    .getByRole("textbox", { name: "Workflow name", exact: true })
    .fill("Regional service brief");
  await page.getByText(/revision = client.save\(spec/).waitFor();
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page
      .getByRole("button", { name: "Export workflow JSON", exact: true })
      .click(),
  ]);
  const exported = JSON.parse(fs.readFileSync(await download.path(), "utf8"));
  assert.equal(download.suggestedFilename(), `${exported.id}.json`);
  assert.equal(exported.name, "Regional service brief");
  assert.equal(exported.nodes.length, 6);
  await page.getByRole("button", { name: "Save draft", exact: true }).click();
  await page.getByText("Draft saved locally.", { exact: true }).waitFor();
  await page.getByRole("button", { name: "Builder", exact: true }).click();
  await page
    .getByRole("button", { name: "Register endpoint", exact: true })
    .click();
  await page.getByRole("dialog").waitFor();
  await audit("endpoint dialog");
  await page.keyboard.press("Escape");
  await page.getByRole("dialog").waitFor({ state: "hidden" });
  assert.equal(
    await page
      .getByRole("button", { name: "Register endpoint", exact: true })
      .evaluate((el) => el === document.activeElement),
    true,
  );
  await page
    .getByRole("button", { name: "Register endpoint", exact: true })
    .click();
  await page
    .getByRole("textbox", { name: "Operation ID", exact: true })
    .fill(`policy.browser-${Date.now()}.v1`);
  const fixture = page.getByRole("textbox", { name: "Fixture response" });
  const fixtureText = await fixture.inputValue();
  await fixture.fill(
    '{"response_window":"Next business day","response_window":"Tomorrow"}',
  );
  const [invalidOperation] = await Promise.all([
    page.waitForResponse(
      (response) => response.url() === `${base}/api/operations`,
    ),
    page
      .getByRole("button", { name: "Save endpoint draft", exact: true })
      .click(),
  ]);
  assert.equal(invalidOperation.status(), 422);
  await page.getByRole("dialog").waitFor();
  await fixture.fill(fixtureText);
  await page
    .getByRole("button", { name: "Save endpoint draft", exact: true })
    .click();
  await page.getByRole("dialog").waitFor({ state: "hidden" });
  await page
    .getByRole("button", { name: "Approve fixture", exact: true })
    .click();
  await page
    .getByText("Synthetic endpoint approved for this workspace.")
    .waitFor();
  await page
    .locator(".catalog-item")
    .filter({ hasText: "Read service policy" })
    .getByRole("button")
    .click();
  await choose("Map region", "Read customer context → region");
  await connect("Read customer context", "Read service policy");
  await connect("Read service policy", "Needs priority response?");
  await page.locator('.react-flow__node[data-id="publish"]').click();
  await page
    .getByRole("button", { name: "Add result field", exact: true })
    .click();
  await page
    .getByRole("textbox", { name: "Result field name field_3", exact: true })
    .fill("response_window");
  await choose("Map response_window", "Read service policy → response_window");
  await choose("Demo scenario", "Urgent case · AI draft");
  const custom = await run();
  assert.equal(custom.status, "completed");
  assert.equal(custom.workflow_name, "Regional service brief");
  assert.equal(custom.result.fields.response_window, "Next business day");
  check(
    "Duplicate, register and approve an endpoint, map fields, reconnect, publish, and run a second workflow",
  );
  check(
    "Unsaved draft exports with a matching SDK save call; ambiguous endpoint examples are refused",
  );

  await page.route("**/api/validate", (route) => route.abort("failed"));
  await page
    .getByRole("textbox", { name: "Step name", exact: true })
    .fill("Preserved during failure");
  await page
    .getByRole("button", { name: "Check workflow", exact: true })
    .click();
  await page
    .getByText(
      "The local server is unavailable. Keep your draft open and restart the server.",
    )
    .waitFor();
  assert.equal(
    await page
      .getByRole("textbox", { name: "Step name", exact: true })
      .inputValue(),
    "Preserved during failure",
  );
  await page.unroute("**/api/validate");
  const conflict = await page.evaluate(async () => {
    const session = await (await fetch("/api/session")).json();
    const workflows = await (await fetch("/api/workflows")).json();
    const draft = workflows.find(
      (d) => d.spec.name === "Regional service brief",
    );
    draft.spec.description = "Saved from another local window.";
    return (
      await fetch(`/api/workflows/${draft.spec.id}`, {
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
          "x-studio-csrf": session.csrf,
        },
        body: JSON.stringify({ spec: draft.spec, revision: draft.revision }),
      })
    ).status;
  });
  assert.equal(conflict, 200);
  await page.getByRole("button", { name: "Save draft", exact: true }).click();
  await page
    .getByText("This draft changed in another window. Reload it before saving.")
    .waitFor();
  assert.equal(
    await page
      .getByRole("textbox", { name: "Step name", exact: true })
      .inputValue(),
    "Preserved during failure",
  );
  check("Transport failure and revision conflict preserve the unsaved draft");

  // Keep this same page's unsaved work intact; exercise the narrow viewport in a fresh page.
  const mobile = await context.newPage();
  mobile.on("pageerror", (error) => report.pageErrors.push(error.message));
  await mobile.setViewportSize({ width: 390, height: 844 });
  await mobile.goto(base);
  await mobile
    .getByRole("heading", { name: "Service response brief", exact: true })
    .waitFor();
  await mobile
    .waitForFunction(
      () => document.documentElement.scrollWidth <= innerWidth,
      undefined,
      {
        timeout: 5000,
      },
    )
    .catch(async (error) => {
      await mobile.screenshot({
        path: path.join(output, "mobile-overflow-failure.png"),
        fullPage: true,
      });
      console.log(
        await mobile.evaluate(() =>
          [...document.querySelectorAll("body *")]
            .filter((el) => el.getBoundingClientRect().right > innerWidth + 1)
            .map((el) => ({ tag: el.tagName, class: String(el.className) }))
            .slice(0, 20),
        ),
      );
      throw error;
    });
  const overflow = await mobile.evaluate(
    () => document.documentElement.scrollWidth > innerWidth,
  );
  assert.equal(
    overflow,
    false,
    "Narrow viewport must not overflow the document",
  );
  await mobile.getByRole("combobox", { name: "Demo scenario" }).click();
  await mobile
    .getByRole("option", { name: "Routine case · direct result", exact: true })
    .click();
  await mobile.screenshot({
    path: path.join(output, "studio-mobile.png"),
    fullPage: true,
  });
  await mobile.addScriptTag({ url: `${base}/__test_axe.js` });
  const mobileAudit = await mobile.evaluate(() =>
    window.axe.run(document, {
      runOnly: {
        type: "tag",
        values: ["wcag2a", "wcag2aa", "wcag21aa", "best-practice"],
      },
    }),
  );
  report.accessibility.push({
    label: "narrow builder",
    violations: mobileAudit.violations.map((v) => ({
      id: v.id,
      impact: v.impact,
      nodes: v.nodes.map((n) => n.target),
    })),
  });
  assert.equal(mobileAudit.violations.length, 0);
  check("390px layout, narrow popup interaction, and accessibility scan");
  assert.deepEqual(report.externalRequests, []);
  assert.deepEqual(report.pageErrors, []);
  report.status = "passed";
} catch (error) {
  report.status = "failed";
  report.error = String(error);
  await page
    .screenshot({
      path: path.join(output, "studio-browser-failure.png"),
      fullPage: true,
    })
    .catch(() => {});
  throw error;
} finally {
  fs.writeFileSync(
    path.join(output, "browser-report.json"),
    JSON.stringify(report, null, 2) + "\n",
  );
  await browser.close();
}
