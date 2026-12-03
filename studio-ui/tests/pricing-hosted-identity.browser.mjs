// Exercise the session display with synthetic platform identity responses.
import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";

const origin = "http://127.0.0.1:45919";
const browser = await chromium.launch({
  headless: true,
  executablePath: process.env.STUDIO_BROWSER_EXECUTABLE,
  args: ["--host-resolver-rules=MAP * ~NOTFOUND", "--disable-quic"],
});
try {
  for (const roles of [["Analyst"], []]) {
    const page = await browser.newPage();
    const protectedReads = [];
    await page.route("**/*", async (route) => {
      const url = new URL(route.request().url());
      if (url.origin !== origin) return route.abort();
      if (url.pathname === "/api/session") {
        return route.fulfill({
          json: {
            csrf: "synthetic-session", team: "lab", sign_in_mode: "entra",
            subject: "10000000-0000-4000-8000-000000000001",
            roles, permissions: roles.length ? ["read", "author", "publish"] : [],
            fixture_sign_in: false,
          },
        });
      }
      if (url.pathname.startsWith("/api/")) {
        protectedReads.push(url.pathname);
        return route.fulfill({ json: [] });
      }
      const asset = url.pathname === "/" ? "/index.html" : url.pathname;
      return route.fulfill({ path: fileURLToPath(new URL(`../dist${asset}`, import.meta.url)) });
    });
    await page.goto(origin);
    await page.getByText("Entra · synthetic", { exact: true }).waitFor({ timeout: 3000 });
    assert.equal(await page.locator(".identity-label").innerText(), roles[0] ?? "No assigned role");
    assert.equal(await page.getByRole("button", { name: "Switch fixture identity" }).count(), 0);
    if (!roles.length) {
      await page.getByRole("heading", { name: "No Studio role assigned" }).waitFor();
      assert.deepEqual(protectedReads, []);
    }
    await page.close();
  }
} finally {
  await browser.close();
}
