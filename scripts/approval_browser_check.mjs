/** Owned loopback server and real Chrome: approval, restart, permissions and lost acknowledgements. */
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";
import { chromium } from "../studio-ui/node_modules/playwright/index.mjs";
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const port = process.env.STUDIO_BROWSER_PORT || "8797";
assert(/^\d{4,5}$/.test(port) && +port >= 1024 && +port <= 65535);
const base = `http://127.0.0.1:${port}`;
const output = path.resolve(
  root,
  process.env.STUDIO_BROWSER_OUTPUT_DIR ||
    "provenance/milestone2b/browser-approval",
);
const ui = path.resolve(
  root,
  process.env.STUDIO_BROWSER_UI_DIR || "provenance/milestone2b/ui",
);
fs.mkdirSync(output, { recursive: true });
const directory = fs.mkdtempSync(
  path.join(os.tmpdir(), "eva-approval-browser-"),
);
const database = path.join(directory, "studio.sqlite");
const report = {
  passed: false,
  checks: [],
  accessibility: [],
  externalRequests: [],
  pageErrors: [],
  portClosed: false,
  server: {
    port,
    workingDirectory: root,
    command: ".venv/bin/python -m studio_lab.server --review-fixtures",
  },
};
let server,
  browser,
  page,
  codes = {};
const check = (name) => {
  report.checks.push(name);
  console.log(`PASS ${name}`);
};
async function closed() {
  await assert.rejects(fetch(`${base}/api/session`));
}
async function start() {
  await closed();
  codes = {};
  server = spawn(
    path.join(root, ".venv/bin/python"),
    [
      "-m",
      "studio_lab.server",
      "--port",
      port,
      "--database",
      database,
      "--ui-directory",
      ui,
      "--review-fixtures",
    ],
    { cwd: root, stdio: ["ignore", "pipe", "pipe"] },
  );
  await new Promise((resolve, reject) => {
    let output = "";
    let ready = false;
    let startupFailure = "unavailable";
    server.stderr.on("data", (data) => {
      const message = data.toString().toLowerCase();
      if (/operation not permitted|permission denied/.test(message))
        startupFailure = "local_bind_denied";
      else if (message.includes("address already in use"))
        startupFailure = "port_in_use";
    });
    const timer = setTimeout(
      () => reject(Error("Server startup timeout")),
      15000,
    );
    server.once("exit", () => {
      clearTimeout(timer);
      if (ready) return;
      report.startupFailure = startupFailure;
      reject(Error(`Server exited before ready: ${startupFailure}`));
    });
    server.stdout.on("data", (data) => {
      output += data.toString();
      for (const match of output.matchAll(
        /Synthetic (author|reviewer|observer) access code \(this process only\): ([A-Za-z0-9_-]+)/g,
      ))
        codes[match[1]] = match[2];
      if (Object.keys(codes).length === 3) {
        ready = true;
        clearTimeout(timer);
        resolve();
      }
    });
  });
}
async function stop() {
  if (!server) return;
  if (server.exitCode !== null) {
    await closed();
    report.portClosed = true;
    return;
  }
  const owned = server;
  const exit = new Promise((resolve, reject) => {
    const timer = setTimeout(() => {
      owned.kill("SIGKILL");
      reject(Error("Normal shutdown failed"));
    }, 15000);
    owned.once("exit", () => {
      clearTimeout(timer);
      resolve();
    });
  });
  owned.kill("SIGINT");
  await exit;
  server = undefined;
  await closed();
  report.portClosed = true;
}
async function audit(name) {
  await page.addScriptTag({ url: `${base}/__test_axe.js` });
  const result = await page.evaluate(() =>
    window.axe.run(document, {
      runOnly: {
        type: "tag",
        values: ["wcag2a", "wcag2aa", "wcag21aa", "best-practice"],
      },
    }),
  );
  const violations = result.violations.map((v) => ({
    id: v.id,
    nodes: v.nodes.map((n) => ({
      target: n.target,
      summary: n.failureSummary,
    })),
  }));
  report.accessibility.push({ name, violations });
  assert.deepEqual(violations, [], name);
}
async function identity(subject) {
  await page
    .getByRole("button", { name: "Switch fixture identity", exact: true })
    .click();
  const field = page.getByLabel("Fixture access code", { exact: true });
  assert.equal(await field.getAttribute("type"), "password");
  await field.fill(codes[subject]);
  await page
    .getByRole("button", { name: "Use fixture identity", exact: true })
    .click();
  await page.getByRole("dialog").waitFor({ state: "hidden" });
  await page
    .locator(".identity-label")
    .getByText(subject, { exact: true })
    .waitFor();
}
async function queue(caseId) {
  await page.getByRole("button", { name: "API & SDK", exact: true }).click();
  await page
    .getByRole("combobox", { name: "Saved workflows", exact: true })
    .click();
  await page
    .getByRole("option", {
      name: "Service brief with human review",
      exact: true,
    })
    .click();
  await page.getByRole("button", { name: "Builder", exact: true }).click();
  await page
    .getByRole("textbox", { name: "Run inputs", exact: true })
    .fill(JSON.stringify({ case_id: caseId }));
  const response = page.waitForResponse(
    (r) =>
      r.url() === `${base}/api/submissions` && r.request().method() === "POST",
  );
  await page
    .getByRole("button", { name: "Queue durable run", exact: true })
    .click();
  const result = await response;
  assert.equal(result.status(), 202);
  const accepted = await result.json();
  await page.getByText("Awaiting review", { exact: true }).waitFor();
  return (await page.request.get(`${base}/api/runs/${accepted.id}`)).json();
}
async function selectReview(id) {
  await page.getByRole("button", { name: "Review inbox", exact: true }).click();
  await page.locator(".review-list button").filter({ hasText: id }).click();
}
try {
  await start();
  browser = await chromium.launch({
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
  const context = await browser.newContext({
    viewport: { width: 1440, height: 1100 },
    reducedMotion: "reduce",
  });
  let loseDecision = false,
    failRefresh = false;
  const decisionKeys = [];
  await context.route("**/*", async (route) => {
    const url = new URL(route.request().url());
    if (url.origin !== base) {
      report.externalRequests.push(url.origin);
      return route.abort();
    }
    if (url.pathname === "/__test_axe.js")
      return route.fulfill({
        contentType: "text/javascript",
        body: fs.readFileSync(
          path.join(root, "studio-ui/node_modules/axe-core/axe.min.js"),
          "utf8",
        ),
      });
    if (url.pathname === "/api/reviews" && failRefresh) return route.abort();
    if (url.pathname.endsWith("/decisions")) {
      decisionKeys.push(route.request().postDataJSON().idempotency_key);
      if (loseDecision) {
        loseDecision = false;
        await route.fetch();
        return route.abort();
      }
    }
    return route.continue();
  });
  page = await context.newPage();
  page.setDefaultTimeout(15000);
  page.on("pageerror", (e) => report.pageErrors.push(e.message));
  await page.goto(base);
  await page.getByRole("button", { name: "Review inbox", exact: true }).click();
  await page.getByText("No review packets yet", { exact: true }).waitFor();
  await audit("empty inbox");
  check("Empty inbox explains how to create a review");
  const paused = await queue("CASE-1042");
  assert.equal(paused.status, "awaiting_review");
  assert.equal(paused.result, null);
  await selectReview(paused.approval.review_id);
  assert(
    await page
      .getByRole("button", { name: "Approve packet", exact: true })
      .isDisabled(),
  );
  await page.getByText("Source receipts (3)", { exact: true }).click();
  await page
    .getByRole("button", {
      name: Object.values(paused.receipts)[0],
      exact: true,
    })
    .click();
  await page
    .getByRole("heading", { name: "case.lookup.v1", exact: true })
    .waitFor();
  await audit("author reads proposal and evidence");
  check("Author can trace proposal evidence but cannot decide");
  await stop();
  await start();
  await page.reload();
  await identity("reviewer");
  await selectReview(paused.approval.review_id);
  await page
    .getByRole("button", { name: "Approve packet", exact: true })
    .click();
  await page
    .getByText("Enter a reason before recording a decision.", { exact: true })
    .waitFor();
  assert.equal(
    await page
      .locator("#review-reason")
      .evaluate((e) => document.activeElement === e),
    true,
  );
  await page
    .getByLabel("Decision reason", { exact: true })
    .fill("Checked the synthetic source receipts and exact proposal.");
  failRefresh = true;
  await page
    .getByRole("button", { name: "Refresh reviews", exact: true })
    .click();
  await page.getByText(/Reviews could not be refreshed/).waitFor();
  assert(
    await page
      .getByRole("button", { name: "Approve packet", exact: true })
      .isDisabled(),
  );
  assert(
    (
      await page.getByLabel("Decision reason", { exact: true }).inputValue()
    ).includes("exact proposal"),
  );
  failRefresh = false;
  await page
    .getByRole("button", { name: "Refresh reviews", exact: true })
    .click();
  await page.waitForFunction(
    () => !document.querySelector("#review-reason")?.disabled,
  );
  await audit("reviewer pending decision");
  await page.screenshot({
    path: path.join(output, "reviewer-packet.png"),
    fullPage: true,
  });
  check(
    "Restart retains the packet; reviewer validation and refresh failure preserve the reason",
  );
  loseDecision = true;
  await page
    .getByRole("button", { name: "Approve packet", exact: true })
    .click();
  await page.getByText(/local server is unavailable/i).waitFor();
  await page
    .getByRole("button", { name: "Approve packet", exact: true })
    .click();
  await page
    .getByRole("heading", { name: "Approval recorded", exact: true })
    .waitFor();
  assert.equal(decisionKeys.length, 2);
  assert.equal(decisionKeys[0], decisionKeys[1]);
  await page
    .getByRole("button", { name: "Open run history", exact: true })
    .click();
  await page.getByText("Run completed", { exact: true }).waitFor();
  const completed = await (
    await page.request.get(`${base}/api/runs/${paused.id}`)
  ).json();
  assert.equal(completed.result.review, "approved");
  for (const [key, value] of Object.entries(paused.receipts))
    assert.equal(completed.receipts[key], value);
  assert.equal(Object.keys(completed.receipts).length, 5);
  await audit("approved history");
  assert.equal(
    await page.locator(".result-footnote").innerText(),
    "Saved after independent review. No message or source change was sent.",
  );
  check(
    "Lost decision acknowledgement reuses the key; one approved result retains original receipts",
  );
  await identity("author");
  const rejectedRun = await queue("CASE-1043");
  await identity("observer");
  await selectReview(rejectedRun.approval.review_id);
  assert(
    await page
      .getByRole("button", { name: "Approve packet", exact: true })
      .isDisabled(),
  );
  assert(
    await page
      .getByRole("button", { name: "Reject packet", exact: true })
      .isDisabled(),
  );
  check("Observer can read but cannot approve, reject or publish");
  await identity("reviewer");
  await selectReview(rejectedRun.approval.review_id);
  await page
    .getByLabel("Decision reason", { exact: true })
    .fill("Needs a revised synthetic proposal.");
  await page.setViewportSize({ width: 390, height: 844 });
  await audit("mobile reviewer");
  assert(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth + 1,
    ),
  );
  await page.screenshot({
    path: path.join(output, "reviewer-mobile.png"),
    fullPage: true,
  });
  await page
    .getByRole("button", { name: "Reject packet", exact: true })
    .focus();
  await page.keyboard.press("Enter");
  await page
    .getByRole("heading", { name: "Rejection recorded", exact: true })
    .waitFor();
  await page
    .getByRole("button", { name: "Open run history", exact: true })
    .click();
  await page
    .locator(".run-header")
    .getByText("Review rejected", { exact: true })
    .waitFor();
  const rejected = await (
    await page.request.get(`${base}/api/runs/${rejectedRun.id}`)
  ).json();
  assert.equal(rejected.status, "rejected");
  assert.equal(rejected.result, null);
  assert(!rejected.receipts.publish);
  await audit("rejected history");
  await page.screenshot({
    path: path.join(output, "rejected-mobile.png"),
    fullPage: true,
  });
  check(
    "Keyboard rejection ends the run without a result and remains readable on mobile",
  );
  assert.deepEqual(report.externalRequests, []);
  assert.deepEqual(report.pageErrors, []);
  report.passed = true;
} catch (error) {
  if (page)
    await page
      .screenshot({ path: path.join(output, "failure.png"), fullPage: true })
      .catch(() => {});
  throw error;
} finally {
  await browser?.close();
  await stop();
  fs.writeFileSync(
    path.join(output, "report.json"),
    JSON.stringify(report, null, 2),
  );
  fs.rmSync(directory, { recursive: true, force: true });
}
