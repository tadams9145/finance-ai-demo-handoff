/** Exercise package import, nested mapping and receipts against an isolated loopback Studio. */
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "../studio-ui/node_modules/playwright/index.mjs";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const port = process.env.STUDIO_BROWSER_PORT || "8788";
if (!/^\d{4,5}$/.test(port) || Number(port) < 1024 || Number(port) > 65535)
  throw new Error("Use an explicit loopback port.");
const base = `http://127.0.0.1:${Number(port)}`;
const output = path.resolve(
  root,
  process.env.STUDIO_BROWSER_OUTPUT_DIR || "provenance/milestone1/browser",
);
fs.mkdirSync(output, { recursive: true });
const bundleText = fs.readFileSync(
  path.join(root, "examples/supplier_review/workflow.bundle.json"),
  "utf8",
);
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
const context = await browser.newContext({
  viewport: { width: 1440, height: 1100 },
  reducedMotion: "reduce",
});
const report = {
  checks: [],
  externalRequests: [],
  pageErrors: [],
  accessibility: [],
};
await context.route("**/*", async (route) => {
  const url = new URL(route.request().url());
  if (url.origin !== base) {
    report.externalRequests.push(url.origin);
    await route.abort();
  } else if (url.pathname === "/__test_axe.js")
    await route.fulfill({
      contentType: "text/javascript",
      body: fs.readFileSync(
        path.join(root, "studio-ui/node_modules/axe-core/axe.min.js"),
        "utf8",
      ),
    });
  else await route.continue();
});
const page = await context.newPage();
page.on("pageerror", (error) => report.pageErrors.push(error.message));
const check = (name) => {
  report.checks.push(name);
  console.log(`PASS ${name}`);
};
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
  report.accessibility.push({
    name,
    violations: result.violations.map((v) => ({ id: v.id, impact: v.impact })),
  });
  assert.equal(result.violations.length, 0);
}
async function run(inputs) {
  await page
    .getByRole("textbox", { name: "Run inputs", exact: true })
    .fill(JSON.stringify(inputs));
  const [response] = await Promise.all([
    page.waitForResponse(
      (r) => r.url() === `${base}/api/runs` && r.request().method() === "POST",
    ),
    page
      .getByRole("button", { name: /^(Publish & run|Run workflow)$/ })
      .click(),
  ]);
  assert.equal(response.status(), 201);
  const result = await response.json();
  await page
    .locator(".run-header")
    .getByText(result.id, { exact: true })
    .waitFor();
  return result;
}
try {
  await page.goto(base);
  await page
    .getByRole("heading", { name: "Service response brief", exact: true })
    .waitFor();
  await page.getByRole("button", { name: "API & SDK", exact: true }).click();
  await page
    .getByRole("button", { name: "Import workflow", exact: true })
    .click();
  const input = page.getByRole("textbox", {
    name: "Workflow or bundle JSON",
    exact: true,
  });
  await input.fill('{"id":"first","id":"second","secret":"SENSITIVE-MARKER"}');
  await page.getByRole("button", { name: "Check import", exact: true }).click();
  await page.locator("#import-error").waitFor();
  await page.waitForFunction(
    () => document.activeElement?.id === "workflow-import",
  );
  assert.equal(
    await input.inputValue(),
    '{"id":"first","id":"second","secret":"SENSITIVE-MARKER"}',
  );
  assert.equal(
    await page
      .getByRole("button", { name: "Import as new workflow", exact: true })
      .isDisabled(),
    true,
  );
  assert.ok(
    !(await page.locator("#import-error").textContent()).includes(
      "SENSITIVE-MARKER",
    ),
  );
  await input.fill(bundleText);
  await page.getByRole("button", { name: "Check import", exact: true }).click();
  await page
    .getByRole("dialog")
    .getByText("Supplier review packet", { exact: true })
    .waitFor();
  await audit("import preview");
  await page.screenshot({
    path: path.join(output, "import-preview.png"),
    fullPage: true,
  });
  await page
    .getByRole("button", { name: "Import as new workflow", exact: true })
    .click();
  await page.getByRole("dialog").waitFor({ state: "hidden" });
  await page
    .getByRole("heading", { name: "Supplier review packet", exact: true })
    .waitFor();
  check(
    "Hostile import is rejected without losing input; valid bundle previews and imports",
  );
  await page.getByRole("button", { name: "Builder", exact: true }).click();
  await page
    .getByRole("button", { name: "Check workflow", exact: true })
    .click();
  await page
    .getByText("Fix the highlighted workflow issues before publishing.", {
      exact: true,
    })
    .waitFor();
  while (
    await page
      .getByRole("button", { name: "Approve fixture", exact: true })
      .count()
  ) {
    await page
      .getByRole("button", { name: "Approve fixture", exact: true })
      .first()
      .click();
    await page
      .getByText("Synthetic endpoint approved for this workspace.", {
        exact: true,
      })
      .waitFor();
  }
  check("Imported operations require explicit local fixture approval");
  await page.locator('.react-flow__node[data-id="policy"]').click();
  const mapping = page.getByRole("combobox", {
    name: "Map region",
    exact: true,
  });
  await mapping.click();
  await page
    .getByRole("option", {
      name: "Read supplier profile → profile.region",
      exact: true,
    })
    .click();
  await page.getByRole("button", { name: "Save draft", exact: true }).click();
  await page.getByText("Draft saved locally.", { exact: true }).waitFor();
  const bundle = JSON.parse(bundleText);
  const first = await run(bundle.content.tests[0].inputs);
  assert.equal(first.status, "completed");
  assert.equal(first.result.fields.profile.credit_limit, "1250.00");
  await page
    .locator(".receipt-detail summary")
    .filter({ hasText: "Input provenance" })
    .click();
  await page
    .locator(".lineage-row")
    .filter({ hasText: "lookup.profile.name" })
    .getByRole("button", { name: "Trace receipt" })
    .click();
  await page
    .locator(".receipt-title")
    .getByRole("heading", { name: "supplier.lookup.v1", exact: true })
    .waitFor();
  check(
    "Nested mapping executes and result provenance traces to the source receipt",
  );
  const second = await run(bundle.content.tests[1].inputs);
  assert.equal(second.status, "completed");
  assert.ok(second.receipts.manual);
  assert.ok(!second.receipts.standard);
  const stale = await run(bundle.content.tests[2].inputs);
  assert.equal(stale.status, "blocked");
  assert.equal(stale.reason.code, "stale_source");
  assert.equal(stale.result, null);
  check(
    "Alternate route and stale-source block preserve their correct outcomes",
  );
  await page.getByRole("button", { name: "API & SDK", exact: true }).click();
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page
      .getByRole("button", { name: "Export workflow bundle", exact: true })
      .click(),
  ]);
  const exported = JSON.parse(fs.readFileSync(await download.path(), "utf8"));
  assert.deepEqual(exported.content.workflow, bundle.content.workflow);
  assert.deepEqual(exported.content.tests, bundle.content.tests);
  assert.equal(exported.digest, bundle.digest);
  await page
    .getByRole("textbox", { name: "Workflow name", exact: true })
    .fill("Pending supplier edits");
  assert.equal(
    await page
      .getByRole("button", { name: "Import workflow", exact: true })
      .isDisabled(),
    true,
  );
  assert.equal(
    await page
      .getByRole("button", { name: "Export workflow bundle", exact: true })
      .isDisabled(),
    true,
  );
  check(
    "Export preserves the portable contract and tests; unsaved edits are protected",
  );
  await page.getByRole("button", { name: "Save draft", exact: true }).click();
  await page.getByText("Draft saved locally.", { exact: true }).waitFor();
  await page.setViewportSize({ width: 390, height: 844 });
  await page
    .getByRole("button", { name: "Import workflow", exact: true })
    .click();
  await input.fill(bundleText);
  await page.getByRole("button", { name: "Check import", exact: true }).click();
  await page
    .getByRole("dialog")
    .getByText("Supplier review packet", { exact: true })
    .waitFor();
  await audit("narrow import dialog");
  await page.screenshot({
    path: path.join(output, "import-mobile.png"),
    fullPage: true,
  });
  assert.equal(
    await page.evaluate(
      () => document.documentElement.scrollWidth > innerWidth,
    ),
    false,
  );
  await page.keyboard.press("Escape");
  assert.equal(
    await page
      .getByRole("button", { name: "Import workflow", exact: true })
      .evaluate((el) => el === document.activeElement),
    true,
  );
  check(
    "Narrow import dialog and keyboard focus restoration remain accessible",
  );
  assert.deepEqual(report.externalRequests, []);
  assert.deepEqual(report.pageErrors, []);
} finally {
  fs.writeFileSync(
    path.join(output, "report.json"),
    JSON.stringify(report, null, 2),
  );
  await browser.close();
}
