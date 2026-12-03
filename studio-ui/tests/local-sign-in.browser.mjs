import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";

const origin = "http://127.0.0.1:45919";
const browser = await chromium.launch({
  executablePath: process.env.STUDIO_BROWSER_EXECUTABLE,
  args: ["--host-resolver-rules=MAP * ~NOTFOUND", "--disable-quic"],
});
try {
  const page = await browser.newPage();
  const protectedReads = [];
  await page.route("**/*", async (route) => {
    const url = new URL(route.request().url());
    if (url.origin !== origin) return route.abort();
    if (url.pathname === "/api/session") {
      return route.fulfill({
        json: {
          csrf: "synthetic-session",
          subject: "anonymous",
          team: "lab",
          permissions: [],
          fixture_sign_in: true,
        },
      });
    }
    if (url.pathname.startsWith("/api/")) {
      protectedReads.push(url.pathname);
      return route.fulfill({
        status: 403,
        json: { code: "permission_denied" },
      });
    }
    const asset = url.pathname === "/" ? "/index.html" : url.pathname;
    return route.fulfill({
      path: fileURLToPath(new URL(`../dist${asset}`, import.meta.url)),
    });
  });
  await page.goto(origin);
  await page
    .getByRole("heading", { name: "Sign in to Workflow Studio" })
    .waitFor({ timeout: 3000 });
  await page.getByRole("button", { name: "Switch fixture identity" }).click();
  await page.getByLabel("Fixture access code", { exact: true }).waitFor();
  assert.deepEqual(protectedReads, []);
} finally {
  await browser.close();
}
