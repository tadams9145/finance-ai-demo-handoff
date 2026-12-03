import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";
import {
  responses,
  reviewId,
  workflowId,
} from "../../scripts/dx_ui_fixtures.mjs";
import fixture from "../src/fixtures/m1-acr-packet.json" with { type: "json" };

// Serve built assets and existing API fixtures from Playwright interception.
const origin = "http://127.0.0.1:45917";
const forbidden = `rev_${"f".repeat(24)}`;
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
  const page = await browser.newPage({
    viewport: { width: 1440, height: 1000 },
  });
  const requests = [];
  const errors = [];
  let permissions = ["read"];
  page.on("pageerror", (error) => errors.push(error.message));

  await page.route("**/*", async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    if (url.origin !== origin) return route.abort();
    if (url.pathname.startsWith("/api/")) {
      requests.push(request.method());
      if (url.pathname === `/api/reviews/${forbidden}`) {
        return route.fulfill({ status: 403, json: { code: "forbidden" } });
      }
      const value = responses.get(url.pathname);
      if (value === undefined) {
        return route.fulfill({ status: 404, json: { code: "not_found" } });
      }
      return route.fulfill({
        json:
          url.pathname === "/api/session" ? { ...value, permissions } : value,
      });
    }
    const asset = url.pathname === "/" ? "/index.html" : url.pathname;
    return route.fulfill({
      path: fileURLToPath(new URL(`../dist${asset}`, import.meta.url)),
    });
  });

  await page.goto(`${origin}/#/`);
  await page.getByRole("button", { name: "Review inbox", exact: true }).click();
  assert.ok(page.url().endsWith("#/reviews"));
  const selected = page.getByRole("article", {
    name: "Selected review packet",
  });
  await selected.waitFor();

  const summary = page
    .locator("summary")
    .filter({ hasText: "Preview a fictional ACR packet" });
  const preview = page.getByRole("article", {
    name: "Fictional ACR review packet",
  });
  assert.equal(await preview.count(), 0);
  const requestsBeforePreview = requests.length;
  await summary.focus();
  await page.keyboard.press("Space");
  await preview.waitFor();
  const visible = await preview.innerText();
  for (const text of [
    fixture.caseId,
    "Read-only",
    "Verified fixture source",
    `${fixture.source.price} ${fixture.source.currency}`,
    fixture.source.route,
    fixture.source.fieldPath,
    "AI proposal · Needs review",
    `${fixture.candidate.price} ${fixture.candidate.currency}`,
    fixture.candidate.model,
    fixture.candidate.prompt,
    fixture.candidate.document,
    `[${fixture.candidate.start}, ${fixture.candidate.end})`,
    fixture.candidate.excerpt,
    "AI draft · Advice only",
    fixture.draft.text,
    "Decisions require an eligible independent reviewer.",
    "Release requires separate authorization.",
  ]) {
    assert.ok(visible.includes(text), text);
  }
  assert.equal(
    await preview.locator("button, form, input, textarea, a").count(),
    0,
  );

  await page.setViewportSize({ width: 375, height: 812 });
  assert.ok(
    await preview.evaluate(
      (article) => article.scrollWidth <= article.clientWidth,
    ),
  );
  await page.addScriptTag({
    path: fileURLToPath(import.meta.resolve("axe-core")),
  });
  const violationIds = await preview.evaluate(async (article) => {
    const { violations } = await window.axe.run(article, {
      runOnly: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"],
    });
    return violations.map(({ id }) => id);
  });
  assert.deepEqual(violationIds, []);
  await summary.focus();
  await page.keyboard.press("Enter");
  assert.equal(await preview.count(), 0);
  assert.equal(requests.length, requestsBeforePreview);

  await page
    .getByRole("button", { name: new RegExp(workflowId) })
    .first()
    .click();
  assert.ok(page.url().endsWith(`#/reviews/${reviewId}`));
  await selected.getByText("synthetic", { exact: true }).waitFor();
  assert.equal(await selected.getByText("derived", { exact: true }).count(), 1);
  assert.equal(await summary.count(), 0);

  permissions = ["read", "review"];
  await page.reload();
  await selected.getByRole("heading", { name: "Record a decision" }).waitFor();
  assert.ok(
    await selected.getByRole("button", { name: "Approve" }).isEnabled(),
  );
  assert.equal(await summary.count(), 0);

  await page.goto(`${origin}/#/reviews/${forbidden}`);
  await page
    .getByRole("alert")
    .filter({ hasText: "This review could not be opened" })
    .waitFor();
  assert.equal(await selected.count(), 0);
  assert.equal(await summary.count(), 0);
  assert.ok(requests.every((method) => method === "GET"));
  assert.deepEqual(errors, []);
  console.log(
    "PASS fictional review preview and ordinary Studio review routes",
  );
} finally {
  await browser.close();
}
