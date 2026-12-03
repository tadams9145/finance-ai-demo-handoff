/** Provider and connection checks for the owned foreground acceptance browser. */
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

async function chooseWithKeyboard(page, trigger, name, focused) {
  await trigger.press("Enter");
  const listbox = page.getByRole("listbox");
  await listbox.waitFor();
  const options = listbox.getByRole("option");
  const target = listbox.getByRole("option", { name });
  await target.waitFor();
  await page.waitForFunction(
    () => document.activeElement?.getAttribute("role") === "option",
  );
  if (
    !(await options
      .first()
      .evaluate((option) => option === document.activeElement))
  ) {
    await page.keyboard.press("Home");
  }
  const names = await options.allTextContents();
  const index = names.findIndex((text) => name.test(text));
  assert(index >= 0, `The listbox contains ${name}`);
  for (let current = 0; current <= index; current++) {
    await focused(options.nth(current));
    if (current < index) await page.keyboard.press("ArrowDown");
  }
  await focused(target);
  await page.keyboard.press("Enter");
  await listbox.waitFor({ state: "hidden" });
  await focused(trigger);
}

async function checkBrandAsset(surface, iconKey) {
  const icon = surface.locator(`img[data-provider="${iconKey}"]`).first();
  await icon.waitFor();
  assert.equal(await icon.getAttribute("alt"), "");
  assert.equal(await icon.getAttribute("aria-hidden"), "true");
  await icon.evaluate(async (img) => {
    await img.decode();
    const local =
      img.src.startsWith("data:image/svg+xml") ||
      new URL(img.src).origin === location.origin;
    if (img.naturalWidth <= 0 || !local) {
      throw new Error(`Provider image did not load from Studio: ${img.src}`);
    }
  });
}

export async function exerciseProviderBuilder({
  page,
  output,
  mobile,
  focused,
  phase,
}) {
  const library = page.getByRole("complementary", { name: "Step library" });
  const inspector = page.getByRole("complementary", {
    name: "Step configuration",
  });
  const search = library.getByRole("textbox", { name: "Search steps" });
  const filter = library.getByRole("combobox", { name: "Filter by provider" });
  const choice = inspector.getByRole("combobox", {
    name: "Inspect execution connection",
  });
  const node = (id) => page.locator(`.react-flow__node[data-id="${id}"]`);
  const catalogStep = (name) => library.getByRole("button", { name });
  const serviceCase = catalogStep(/Read service case/);
  const customer = catalogStep(/Read customer context/);
  const model = catalogStep(/Draft service brief/);
  const select = (trigger, name) =>
    chooseWithKeyboard(page, trigger, name, focused);
  const originalViewport = page.viewportSize();
  const originalScroll = await page.evaluate(() => ({
    x: scrollX,
    y: scrollY,
  }));
  const checks = [];
  const checked = (description) => {
    checks.push(description);
    console.log(`PASS provider builder: ${description}`);
  };

  phase("provider builder: identities and catalog filter");
  for (const [card, id, iconKey] of [
    [serviceCase, "case", "azure-functions"],
    [customer, "customer", "snowflake"],
  ]) {
    await checkBrandAsset(card, iconKey);
    await checkBrandAsset(node(id), iconKey);
  }
  await model.locator('svg[data-provider="model"]').waitFor();
  await node("draft").locator('svg[data-provider="model"]').waitFor();
  await checkBrandAsset(inspector, "azure-functions");
  await node("customer").click();
  await checkBrandAsset(inspector, "snowflake");
  await node("draft").click();
  await inspector.locator('svg[data-provider="model"]').waitFor();
  await node("case").click();
  checked(
    "Local Azure and Snowflake assets and scripted model icon render on their applicable surfaces",
  );

  await select(filter, /^Snowflake$/);
  await customer.waitFor();
  await serviceCase.waitFor({ state: "hidden" });
  await model.waitFor({ state: "hidden" });
  await search.fill("service case");
  await library.getByText(/No matching steps/).waitFor();
  await customer.waitFor({ state: "hidden" });
  await library
    .getByRole("button", { name: "Clear step search" })
    .press("Enter");
  await customer.waitFor();
  await serviceCase.waitFor({ state: "hidden" });
  await select(filter, /^All providers$/);
  await serviceCase.waitFor();
  checked(
    "Provider filter combines with search and recovers from no results using the keyboard",
  );

  phase("provider builder: keyboard execution connection details");
  const mappedConnection = /Read service case.*Read customer context.*Next/;
  const mappedEdge = page.locator(
    '.react-flow__edge[aria-label="Read service case to Read customer context, Next exit"]',
  );
  await select(choice, mappedConnection);
  await mappedEdge.and(page.locator(".selected")).waitFor();
  await inspector
    .getByRole("heading", { name: "Execution connection", exact: true })
    .waitFor();
  const mappings = inspector.locator(".connection-mappings");
  await mappings.getByText("customer_id", { exact: true }).first().waitFor();
  assert.equal(
    await mappings.getByText("customer_id", { exact: true }).count(),
    2,
  );
  assert.equal(await mappings.getByText("case_id", { exact: true }).count(), 0);
  const detail = inspector.locator(".connection-detail");
  await detail.getByText("Read service case", { exact: true }).waitFor();
  await detail.getByText("Read customer context", { exact: true }).waitFor();
  await detail.getByText("Next", { exact: true }).waitFor();
  await checkBrandAsset(detail, "azure-functions");
  await checkBrandAsset(detail, "snowflake");
  await page.screenshot({
    path: path.join(output, "provider-connections-desktop.png"),
  });
  await select(choice, /Read customer context.*Needs priority response.*Next/);
  await mappings
    .getByText("No fields are mapped from this source to this destination.")
    .waitFor();
  assert.equal(await mappings.locator("li").count(), 0);
  const hitPath = mappedEdge.locator(".react-flow__edge-interaction");
  await hitPath.scrollIntoViewIfNeeded();
  const point = await hitPath.evaluate((line) => {
    const middle = line.getPointAtLength(line.getTotalLength() / 2);
    const { x, y } = middle.matrixTransform(line.getScreenCTM());
    return { x, y };
  });
  await page.mouse.click(point.x, point.y);
  await mappedEdge.and(page.locator(".selected")).waitFor();
  await mappings.getByText("customer_id", { exact: true }).first().waitFor();
  checked(
    "Keyboard and pointer connection selection highlight the edge and distinguish mapped fields from execution-only links",
  );

  phase("provider builder: narrow details and picker");
  try {
    // Radix closes Select on window resize. Await that event and its layout
    // frames before opening the picker, rather than racing the resize callback.
    await page.evaluate(({ width, height }) => {
      window.__evaProviderResizeReady =
        innerWidth === width && innerHeight === height;
      if (!window.__evaProviderResizeReady) {
        window.addEventListener(
          "resize",
          () => {
            requestAnimationFrame(() =>
              requestAnimationFrame(() => {
                window.__evaProviderResizeReady = true;
              }),
            );
          },
          { once: true },
        );
      }
    }, mobile);
    await page.setViewportSize(mobile);
    await page.waitForFunction(() => window.__evaProviderResizeReady === true);
    await page.evaluate(() => {
      delete window.__evaProviderResizeReady;
    });
    await mappings.getByText("customer_id", { exact: true }).first().waitFor();
    const overflowPixels = await page.evaluate(
      () =>
        document.documentElement.scrollWidth -
        document.documentElement.clientWidth,
    );
    assert(
      overflowPixels <= 2,
      `Narrow connection details overflow by ${overflowPixels}px`,
    );
    await choice.scrollIntoViewIfNeeded();
    await choice.focus();
    await focused(choice);
    await choice.press("Enter");
    const listbox = page.getByRole("listbox");
    await listbox.waitFor();
    const bounds = await listbox.boundingBox();
    assert(
      bounds && bounds.x >= -1 && bounds.x + bounds.width <= mobile.width + 1,
      "The connection listbox fits the narrow viewport",
    );
    await page.keyboard.press("Escape");
    await listbox.waitFor({ state: "hidden" });
    await focused(choice);
    await page.screenshot({
      path: path.join(output, "provider-connections-mobile.png"),
      fullPage: true,
    });
  } catch (error) {
    await page.screenshot({
      path: path.join(output, "provider-picker-failure.png"),
      fullPage: true,
    });
    const state = await choice.evaluate((trigger) => ({
      expanded: trigger.getAttribute("aria-expanded"),
      focused: trigger === document.activeElement,
      documentFocused: document.hasFocus(),
      listboxes: document.querySelectorAll('[role="listbox"]').length,
      viewport: { width: innerWidth, height: innerHeight },
      trigger: trigger.getBoundingClientRect().toJSON(),
    }));
    fs.writeFileSync(
      path.join(output, "provider-picker-failure.json"),
      JSON.stringify(state, null, 2) + "\n",
    );
    throw error;
  } finally {
    await page.setViewportSize(originalViewport);
  }
  checked(
    "Narrow connection details and keyboard picker fit at 390px with focus restored on Escape",
  );
  await select(choice, /^Back to step configuration$/);
  await inspector.getByRole("heading", { name: "Read service case" }).waitFor();
  await page.evaluate(({ x, y }) => scrollTo(x, y), originalScroll);
  return checks;
}
