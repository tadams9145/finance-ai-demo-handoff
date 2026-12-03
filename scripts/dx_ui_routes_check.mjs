import assert from "node:assert/strict";

import {
  parseWorkspaceRoute,
  workspaceHash,
} from "../studio-ui/src/workspace-route.ts";
import {
  archiveContents,
  draft,
  encodedFiles,
  openApiFixture,
  otherDraft,
  receipt,
  responses,
  reviewId,
  runId,
  step,
  unknownRunId,
  workflowId,
  workbenchFixtures,
} from "./dx_ui_fixtures.mjs";

const routes = [
  { view: "build", workflowId },
  { view: "history", runId, stepId: "read-source" },
  { view: "history", runId },
  { view: "reviews", reviewId },
  { view: "build" },
  { view: "history" },
  { view: "reviews" },
  { view: "contract" },
];
for (const route of routes) {
  assert.deepEqual(parseWorkspaceRoute(workspaceHash(route)), route);
}
for (const invalid of [
  "#/workflows/%2fother",
  "#/workflows/A",
  "#/workflows/" + "a".repeat(65),
  "#/runs/run_short",
  `#/runs/${runId}?step=read-source&step=other`,
  `#/runs/${runId}?step=%3Cbad%3E`,
  `#/reviews/${reviewId}/other`,
  "#/unexpected",
]) {
  assert.equal(parseWorkspaceRoute(invalid).invalid, true, invalid);
}
console.log("PASS hash route formats and rejected addresses");

const [origin, browserTarget, python = ".venv/bin/python"] =
  process.argv.slice(2);
if (!origin || !browserTarget) {
  console.log(
    "Browser checks require the Studio loopback origin and --launch or an authorized Chromium CDP loopback endpoint.",
  );
  process.exit(0);
}
const loopback = /^http:\/\/127\.0\.0\.1:[0-9]{4,5}$/;
assert.match(origin, loopback);
if (browserTarget !== "--launch") assert.match(browserTarget, loopback);

const workbench = workbenchFixtures(python);
const openApi = openApiFixture(python);
const { chromium } =
  await import("../studio-ui/node_modules/playwright/index.mjs");
const browser =
  browserTarget === "--launch"
    ? await chromium.launch({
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
      })
    : await chromium.connectOverCDP(browserTarget);
const context = await browser.newContext({
  viewport: { width: 1440, height: 1000 },
  reducedMotion: "reduce",
});
// Current browsers may return a Promise from scrolling APIs. Navigation must
// never give that value to React as an effect cleanup callback.
await context.addInitScript(() => {
  const scrollTo = window.scrollTo.bind(window);
  window.scrollTo = (...args) => {
    scrollTo(...args);
    return Promise.resolve();
  };
});
const apiRequests = [];
const submissions = [];
let canSubmit = true;
let docsLoads = 0;
let releaseReferenceFailure;
const referenceFailure = new Promise((resolve) => {
  releaseReferenceFailure = resolve;
});
try {
  await context.route("**/*", async (route) => {
    const url = new URL(route.request().url());
    if (url.origin !== origin) return route.abort();
    if (url.pathname === "/api-docs/openapi.json") {
      docsLoads += 1;
      if (docsLoads === 1) {
        await referenceFailure;
        return route.fulfill({ status: 503 });
      }
      return route.fulfill({ contentType: "application/json", body: openApi });
    }
    if (!url.pathname.startsWith("/api/")) return route.continue();
    const method = route.request().method();
    apiRequests.push([method, url.pathname]);
    if (method === "POST" && url.pathname === "/api/submissions") {
      submissions.push(route.request().postData());
      if (submissions.length === 1) return route.abort("failed");
      return route.fulfill({ status: 202, json: workbench.acknowledgement });
    }
    if (
      method === "GET" &&
      url.pathname === `/api/runs/${workbench.acknowledgement.id}`
    ) {
      return route.fulfill({ json: workbench.acknowledgement });
    }
    const generated = workbench.responses.get(url.pathname + url.search);
    if (method === "GET" && generated !== undefined) {
      return route.fulfill({
        contentType: "application/json",
        body: generated,
      });
    }
    if (method === "GET" && url.pathname === "/api/session" && !canSubmit) {
      const identity = responses.get(url.pathname);
      return route.fulfill({ json: { ...identity, permissions: ["read"] } });
    }
    if (method !== "GET" || !responses.has(url.pathname)) {
      return route.fulfill({ status: 404, json: { message: "Unavailable" } });
    }
    return route.fulfill({ json: responses.get(url.pathname) });
  });
  const page = await context.newPage();
  const pageErrors = [];
  page.on("pageerror", (error) => pageErrors.push(error.message));
  page.setDefaultTimeout(12000);

  await page.goto(`${origin}/#/workflows/${workflowId}`);
  await page
    .getByRole("heading", { name: otherDraft.spec.name, exact: true })
    .waitFor();
  assert.ok(
    apiRequests.some(([, path]) => path === `/api/workflows/${workflowId}`),
  );
  const originalLabel = draft.spec.nodes[0].label;
  await page
    .locator(".react-flow__node")
    .filter({ hasText: originalLabel })
    .first()
    .click();
  await page
    .getByRole("textbox", { name: "Step name", exact: true })
    .fill("Retained draft text");

  await page.evaluate((id) => {
    window.location.hash = `#/workflows/${id}`;
  }, draft.spec.id);
  await page
    .getByRole("heading", { name: "Your draft has unsaved changes" })
    .waitFor();
  await page.getByRole("button", { name: "Return to current draft" }).click();
  assert.equal(
    await page
      .getByRole("textbox", { name: "Step name", exact: true })
      .inputValue(),
    "Retained draft text",
  );

  await page.getByRole("button", { name: "Run history", exact: true }).click();
  await page.locator(".history-row").filter({ hasText: runId }).click();
  await page.getByRole("button", { name: step.label, exact: true }).click();
  await page.waitForURL(`**/#/runs/${runId}?step=${step.node_id}`);
  await page.getByRole("heading", { name: receipt.operation_id }).waitFor();
  await page.goBack();
  await page.waitForURL(`**/#/runs/${runId}`);
  await page
    .getByRole("heading", { name: receipt.operation_id })
    .waitFor({ state: "hidden" });
  await page.goForward();
  await page.getByRole("heading", { name: receipt.operation_id }).waitFor();

  await page.getByRole("button", { name: "Open review packet" }).click();
  await page.waitForURL(`**/#/reviews/${reviewId}`);
  await page
    .locator("#review-reason")
    .fill("Reason retained for the first packet.");
  await page
    .locator(".review-list button")
    .filter({ hasText: otherReviewId })
    .click();
  await page.locator("#review-reason").fill("Second packet reason.");
  await page.goBack();
  await page.waitForURL(`**/#/reviews/${reviewId}`);
  await page.waitForFunction(
    () =>
      document.querySelector("#review-reason")?.value ===
      "Reason retained for the first packet.",
  );
  await page.goForward();
  await page.waitForFunction(
    () =>
      document.querySelector("#review-reason")?.value ===
      "Second packet reason.",
  );
  await page.getByRole("button", { name: "Builder", exact: true }).click();
  assert.equal(
    await page
      .getByRole("textbox", { name: "Step name", exact: true })
      .inputValue(),
    "Retained draft text",
  );

  async function remainsFocused(control) {
    return control.evaluate(async (element) => {
      await new Promise((resolve) =>
        requestAnimationFrame(() => requestAnimationFrame(resolve)),
      );
      return document.activeElement === element;
    });
  }

  const historyFocusPage = await context.newPage();
  await historyFocusPage.goto(`${origin}/#/reviews/${reviewId}`);
  const historyLink = historyFocusPage.getByRole("button", {
    name: "Open run history",
  });
  await historyLink.waitFor();
  // Hold the direct record read until Back leaves its history route.
  let completeRunRead;
  const blockedRunRead = new Promise((resolve) => {
    completeRunRead = resolve;
  });
  await historyFocusPage.route(`${origin}/api/runs/${runId}`, async (route) => {
    await blockedRunRead;
    await route.abort("timedout").catch(() => {});
  });
  try {
    await historyLink.click();
    await historyFocusPage.getByText("Opening run…").waitFor();
    await historyFocusPage.goBack();
    await historyLink.waitFor();
  } finally {
    completeRunRead();
  }
  const historyRail = historyFocusPage.getByRole("button", {
    name: "Run history",
    exact: true,
  });
  await historyRail.focus();
  await historyRail.press("Enter");
  await historyFocusPage
    .getByRole("heading", { name: "Run history", exact: true })
    .waitFor();
  assert.ok(await remainsFocused(historyRail));
  await historyFocusPage.close();

  const direct = await context.newPage();
  await direct.goto(`${origin}/#/runs/${runId}?step=${step.node_id}`);
  await direct.getByRole("heading", { name: receipt.operation_id }).waitFor();
  await direct.goto(`${origin}/#/reviews/${reviewId}`);
  await direct
    .getByRole("article", { name: "Selected review packet" })
    .waitFor();
  await direct.goto(`${origin}/#/runs/${unknownRunId}`);
  await direct
    .getByText(
      "This run could not be opened with the current workspace and identity.",
    )
    .waitFor();
  assert.equal(await direct.locator(".run-inspector").count(), 0);
  const requests = apiRequests.length;
  await direct.goto(`${origin}/#/runs/bad%2fid`);
  await direct
    .getByRole("heading", { name: "Invalid workspace link" })
    .waitFor();
  assert.equal(apiRequests.length, requests);
  assert.deepEqual(pageErrors, []);
  assert.ok(apiRequests.every(([method]) => method === "GET"));
  console.log(
    "PASS Studio components navigate direct links, restore history and preserve draft and review text",
  );

  async function choose(page, label, option) {
    await page.getByRole("combobox", { name: label }).click();
    await page.getByRole("option", { name: option, exact: true }).click();
  }
  const integration = await context.newPage();
  integration.on("pageerror", (error) => pageErrors.push(error.message));
  await integration.goto(`${origin}/#/api`);
  const panel = integration.getByRole("region", {
    name: "Integrate this workflow",
  });
  const initialSubmit = panel.getByRole("button", {
    name: "Submit integration run",
  });
  await initialSubmit.waitFor();
  assert.equal(await initialSubmit.isDisabled(), true);
  await choose(
    integration,
    "Integration release",
    `Version ${workbench.summary.version}`,
  );
  await panel.getByText(workbench.summary.digest, { exact: true }).waitFor();
  await integration
    .getByRole("textbox", { name: "Workflow name", exact: true })
    .fill("Unsaved workflow name");
  await panel.getByText(workbench.summary.digest, { exact: true }).waitFor();
  for (const [language, label] of [
    ["python", "Python"],
    ["typescript", "TypeScript"],
  ]) {
    await choose(integration, "Project language", label);
    const [download] = await Promise.all([
      integration.waitForEvent("download"),
      panel.getByRole("button", { name: "Download project" }).click(),
    ]);
    assert.match(
      download.suggestedFilename(),
      new RegExp(`-${language}\\.zip$`),
    );
    assert.deepEqual(
      archiveContents(python, await download.path()),
      encodedFiles(workbench.projects[language].files),
    );
  }
  const input = panel.getByRole("textbox", { name: "Integration inputs" });
  await input.fill("bad JSON");
  await initialSubmit.click();
  await panel.getByText("Enter a valid JSON object.").waitFor();
  assert.equal(await input.inputValue(), "bad JSON");
  assert.equal(submissions.length, 0);
  await panel
    .getByRole("button", { name: "Use release example inputs" })
    .click();
  const text = await input.inputValue();
  assert.ok(JSON.parse(text).case_id);
  assert.equal(submissions.length, 0);

  await initialSubmit.click();
  await panel.getByText(/Run acceptance is unknown/).waitFor();
  await panel.getByRole("button", { name: "Open Run history" }).click();
  await integration
    .getByRole("button", { name: "API & SDK", exact: true })
    .click();
  assert.equal(await input.inputValue(), text);
  assert.equal(submissions.length, 1);
  await input.fill('{"case_id":"changed"}');
  const replay = panel.getByRole("button", {
    name: "Resubmit same run request",
  });
  assert.equal(await replay.isDisabled(), true);
  await panel.getByRole("button", { name: "Restore submitted inputs" }).click();
  await replay.click();
  const response = panel.getByLabel("Integration run response JSON");
  await response.waitFor();
  for (const width of [1440, 1024, 390]) {
    await integration.setViewportSize({ width, height: 1000 });
    const geometry = await response.evaluate((code) => ({
      viewport: window.innerWidth,
      document: document.documentElement.scrollWidth,
      code: code.scrollWidth,
      panel: code.clientWidth,
    }));
    assert.equal(geometry.viewport, width);
    assert.ok(geometry.document <= width + 1, JSON.stringify(geometry));
    assert.ok(geometry.code <= geometry.panel + 1, JSON.stringify(geometry));
  }
  assert.equal(submissions.length, 2);
  assert.equal(submissions[0], submissions[1]);
  await panel.getByRole("button", { name: "Inspect accepted run" }).click();
  await integration.waitForURL(`**/#/runs/${workbench.acknowledgement.id}`);

  canSubmit = false;
  const observer = await context.newPage();
  await observer.goto(`${origin}/#/api`);
  await choose(
    observer,
    "Integration release",
    `Version ${workbench.summary.version}`,
  );
  const readOnlyPanel = observer.getByRole("region", {
    name: "Integrate this workflow",
  });
  await readOnlyPanel.getByText(/A submit grant is required/).waitFor();
  assert.equal(
    await readOnlyPanel
      .getByRole("button", { name: "Submit integration run" })
      .isDisabled(),
    true,
  );
  assert.deepEqual(pageErrors, []);
  console.log(
    "PASS Workbench exports exact files, sends only explicit submissions, replays identical intent and honors submit hints",
  );

  assert.equal(docsLoads, 0);
  const reference = observer.getByRole("region", {
    name: "API reference",
    exact: true,
  });
  const standalone = reference.getByRole("link", {
    name: "Open standalone reference",
  });
  assert.equal(await standalone.getAttribute("href"), "/api-docs/index.html");
  await reference
    .getByText("Browse and search API endpoints", { exact: true })
    .click();
  await reference.getByText("Loading API reference…").waitFor();
  releaseReferenceFailure();
  await reference
    .getByText("The bundled OpenAPI reference could not be loaded.")
    .waitFor();
  await reference.getByRole("button", { name: "Retry reference" }).click();
  const search = reference.getByRole("searchbox", {
    name: "Search API endpoints",
  });
  await search.waitFor();
  assert.ok(await search.evaluate((input) => document.activeElement === input));
  await search.fill("GET /contract");
  await reference.getByText(/1 of \d+ endpoints/).waitFor();
  await reference
    .getByText("/api/releases/{release_id}/contract", { exact: true })
    .click();
  const definitions = reference.getByLabel("Referenced definitions");
  await definitions.waitFor();
  assert.match(await definitions.innerText(), /ReleaseContract/);
  await observer.setViewportSize({ width: 390, height: 950 });
  assert.ok(
    await observer.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth + 1,
    ),
  );

  await observer.getByRole("button", { name: "Builder", exact: true }).click();
  await observer
    .getByRole("button", { name: "API & SDK", exact: true })
    .click();
  assert.equal(await search.inputValue(), "GET /contract");
  await search.fill("missing-eva-endpoint");
  await reference.getByText("No endpoints match your search.").waitFor();
  await reference.getByRole("button", { name: "Clear API search" }).click();
  assert.equal(await search.inputValue(), "");
  assert.ok(await search.evaluate((input) => document.activeElement === input));
  assert.equal(docsLoads, 2);
  assert.equal(submissions.length, 2);

  const retryFocusPage = await context.newPage();
  let pendingRetry;
  const blockedRetry = new Promise((resolve) => {
    pendingRetry = resolve;
  });
  const docsAsset = `${origin}/api-docs/openapi.json`;
  let retryReads = 0;
  await retryFocusPage.route(docsAsset, async (route) => {
    retryReads++;
    if (retryReads === 1) return route.fulfill({ status: 503 });
    if (retryReads === 2) await blockedRetry;
    return route
      .fulfill({ contentType: "application/json", body: openApi })
      .catch(() => {});
  });
  const apiRail = retryFocusPage.getByRole("button", {
    name: "API & SDK",
    exact: true,
  });
  try {
    await retryFocusPage.goto(`${origin}/#/api`);
    await retryFocusPage
      .getByText("Browse and search API endpoints", { exact: true })
      .click();
    const retry = retryFocusPage.getByRole("button", {
      name: "Retry reference",
    });
    await retry.waitFor();
    const retryStarted = retryFocusPage.waitForRequest(docsAsset);
    await retry.click();
    await retryStarted;
    await retryFocusPage.getByText("Loading API reference…").waitFor();
    await retryFocusPage
      .getByRole("button", { name: "Builder", exact: true })
      .click();
    await apiRail.focus();
    await apiRail.press("Enter");
    await retryFocusPage
      .getByRole("searchbox", { name: "Search API endpoints" })
      .waitFor();
    assert.ok(await remainsFocused(apiRail));
  } finally {
    pendingRetry();
  }
  await retryFocusPage.close();

  console.log(
    "PASS Studio API reference retries its local source, filters schemas, preserves query and fits 390px",
  );
} finally {
  releaseReferenceFailure();
  await context.close();
  await browser.close();
}
