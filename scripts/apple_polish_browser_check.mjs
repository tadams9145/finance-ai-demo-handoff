/** Additional foreground checks within the owned approval browser session. */
import assert from "node:assert/strict";
import path from "node:path";

const desktop = { width: 1440, height: 1100 };
const laptop = { width: 1280, height: 800 };
const narrow = { width: 390, height: 844 };
const reflow = { width: 720, height: 550 };

export async function runApplePolishChecks({
  stage,
  page,
  output,
  audit,
  focused,
  phase,
  checks,
  viewports,
}) {
  const button = (name) => page.getByRole("button", { name, exact: true });
  const heading = (name) => page.getByRole("heading", { name, exact: true });
  const nav = page.getByRole("navigation", { name: "Workspace views" });
  const navigate = async (name) => {
    const item = nav.getByRole("button", { name, exact: true });
    await item.click();
    assert.equal(await item.getAttribute("aria-current"), "page");
  };
  const checked = (name) => {
    checks.push(name);
    console.log(`PASS Apple polish: ${name}`);
  };
  const capture = async (
    name,
    size,
    { fullPage = false, scrollTop = true } = {},
  ) => {
    if (scrollTop) await page.evaluate(() => window.scrollTo(0, 0));
    const dimensions = await page.evaluate(() => ({
      width: innerWidth,
      height: innerHeight,
      documentScrollWidth: document.documentElement.scrollWidth,
      bodyScrollWidth: document.body.scrollWidth,
    }));
    const overflowPixels = Math.max(
      0,
      dimensions.documentScrollWidth - dimensions.width,
      dimensions.bodyScrollWidth - dimensions.width,
    );
    const screenshot = `apple-polish-${name}.png`;
    viewports.push({ name, ...dimensions, overflowPixels, screenshot });
    assert.deepEqual(
      { width: dimensions.width, height: dimensions.height },
      size,
    );
    assert(
      overflowPixels <= 1,
      `${name} exceeded one pixel of document overflow`,
    );
    await page.screenshot({ path: path.join(output, screenshot), fullPage });
  };
  const verifyFocus = async (element) => {
    await focused(element);
    const focus = await element.evaluate((node) => {
      const style = getComputedStyle(node);
      return {
        visible: node.matches(":focus-visible"),
        outlined:
          style.outlineStyle !== "none" && parseFloat(style.outlineWidth) > 0,
        shadowed: style.boxShadow !== "none",
      };
    });
    assert(
      focus.visible && (focus.outlined || focus.shadowed),
      "Keyboard focus needs a visible indicator",
    );
  };
  const verifyBuilderLayout = async (stacked) => {
    const panels = [
      page.getByRole("complementary", { name: "Step library" }),
      page.getByRole("region", { name: "Visual workflow editor" }),
      page.getByRole("complementary", { name: "Step configuration" }),
    ];
    const boxes = await Promise.all(panels.map((panel) => panel.boundingBox()));
    assert(boxes.every(Boolean), "Each Builder panel is visible");
    const [library, canvas, inspector] = boxes;
    if (stacked) {
      assert(library.y + library.height <= canvas.y + 1);
      assert(canvas.y + canvas.height <= inspector.y + 1);
    } else {
      assert(library.x + library.width <= canvas.x + 1);
      assert(canvas.x + canvas.width <= inspector.x + 1);
    }
  };
  const originalViewport = page.viewportSize();
  const originalFocus = await page.evaluateHandle(() => document.activeElement);
  const originalScroll = await page.evaluate(() => ({
    x: scrollX,
    y: scrollY,
  }));

  try {
    if (stage === "workspace") {
      phase("Apple polish: desktop, laptop, narrow and reflow Builder");
      await page.setViewportSize(desktop);
      await heading("Service response brief").waitFor();
      await page.locator(".react-flow__node").first().waitFor();
      await verifyBuilderLayout(false);
      await capture("builder-desktop", desktop);
      await page.setViewportSize(laptop);
      await page.reload();
      await heading("Service response brief").waitFor();
      await page.locator(".react-flow__node").first().waitFor();
      await verifyBuilderLayout(false);
      await capture("builder-laptop", laptop);
      await audit("Apple polish laptop Builder");
      const inspector = page.getByRole("complementary", {
        name: "Step configuration",
      });
      await inspector
        .getByRole("tab", { name: "Contract", exact: true })
        .click();
      await inspector
        .getByRole("tabpanel", { name: "Contract", exact: true })
        .waitFor();
      await capture("builder-laptop-contract", laptop);
      await inspector
        .getByRole("tab", { name: "Configure", exact: true })
        .click();
      await page.setViewportSize(narrow);
      await verifyBuilderLayout(true);
      await page.waitForFunction(() => {
        const canvas = document.querySelector(".flow-canvas");
        const nodes = [...document.querySelectorAll(".react-flow__node")];
        if (!canvas || nodes.length !== 6) return false;
        const frame = canvas.getBoundingClientRect();
        return nodes.every((node) => {
          const bounds = node.getBoundingClientRect();
          return (
            bounds.width > 0 &&
            bounds.left >= frame.left - 1 &&
            bounds.top >= frame.top - 1 &&
            bounds.right <= frame.right + 1 &&
            bounds.bottom <= frame.bottom + 1
          );
        });
      });
      await capture("builder-narrow", narrow, { fullPage: true });
      await page.setViewportSize(reflow);
      await verifyBuilderLayout(true);
      await capture("builder-reflow-720", reflow, { fullPage: true });
      checked("builder_viewports");

      phase("Apple polish: SDK keyboard, dialog and appearance preferences");
      await page.setViewportSize(narrow);
      const releasesResponse = page.waitForResponse(
        (response) =>
          new URL(response.url()).pathname === "/api/releases" &&
          response.request().method() === "GET",
      );
      await navigate("API & SDK");
      const releases = (await (await releasesResponse).json()).filter(
        (release) => release.workflow_id === "service-brief",
      );
      const select = page.getByRole("combobox", {
        name: "Saved workflows",
        exact: true,
      });
      await select.press("Enter");
      const options = page.getByRole("listbox");
      await options.waitFor();
      await capture("sdk-select-open-narrow", narrow, { scrollTop: false });
      await page.keyboard.press("ArrowDown");
      await page.keyboard.press("Escape");
      await options.waitFor({ state: "hidden" });
      await verifyFocus(select);

      const sdk = page.getByRole("region", {
        name: "SDK examples",
        exact: true,
      });
      const releaseSelect = sdk.getByRole("combobox", {
        name: "Published release",
        exact: true,
      });
      const published = releases.sort(
        (left, right) => right.version - left.version,
      )[0];
      if (published) {
        await releaseSelect.press("Enter");
        await page
          .getByRole("option", {
            name: `Version ${published.version}`,
            exact: true,
          })
          .click();
      } else {
        await sdk
          .getByText("This workflow has no published version.", {
            exact: false,
          })
          .waitFor();
        assert.equal(await releaseSelect.count(), 0);
      }
      const tab = (name) => sdk.getByRole("tab", { name, exact: true });
      const checkExample = async (name, expectedCode) => {
        const panel = sdk.getByRole("tabpanel", { name, exact: true });
        await panel.waitFor();
        const snippet = panel.locator(`pre[aria-label="${name} SDK example"]`);
        assert(await snippet.isVisible());
        assert((await snippet.textContent()).includes(expectedCode));
        assert(
          await panel
            .getByRole("button", {
              name: `Copy example: ${name} SDK example`,
              exact: true,
            })
            .isVisible(),
        );
      };
      await checkExample(
        "Python",
        published?.id ?? "client.save(spec, revision=",
      );
      await tab("Python").press("ArrowRight");
      await checkExample("TypeScript", published?.id ?? "client.save(spec, ");
      await verifyFocus(tab("TypeScript"));
      await tab("TypeScript").press("ArrowLeft");
      await checkExample(
        "Python",
        published?.id ?? "client.save(spec, revision=",
      );
      await verifyFocus(tab("Python"));

      await capture("sdk-narrow", narrow, { fullPage: true });
      await audit("Apple polish narrow SDK");

      const importButton = button("Import workflow");
      await importButton.press("Enter");
      const dialog = page.getByRole("dialog", { name: "Import a workflow" });
      const input = dialog.getByRole("textbox", {
        name: "Workflow or bundle JSON",
      });
      const overlay = page.locator(".studio-dialog-overlay");
      await dialog.waitFor();
      const longImport = JSON.stringify({
        name: "LongSyntheticIdentifier".repeat(10),
      });
      await input.fill(longImport);
      assert.equal(await input.inputValue(), longImport);
      await verifyFocus(input);
      await capture("sdk-import-dialog", narrow, { scrollTop: false });
      await audit("Apple polish SDK import dialog");
      await input.fill("");
      await page.keyboard.press("Escape");
      await dialog.waitFor({ state: "hidden" });
      await verifyFocus(importButton);
      checked("keyboard_focus");

      const cdp = await page.context().newCDPSession(page);
      const emulate = async (preferences) => {
        await cdp.send("Emulation.setEmulatedMedia", {
          features: [
            {
              name: "prefers-reduced-motion",
              value: preferences.motion ?? "no-preference",
            },
            {
              name: "prefers-reduced-transparency",
              value: preferences.transparency ?? "no-preference",
            },
            {
              name: "prefers-contrast",
              value: preferences.contrast ?? "no-preference",
            },
          ],
        });
      };
      const waitForMedia = (query) =>
        page.waitForFunction((media) => matchMedia(media).matches, query);
      const waitForStyleChange = async (locator, property, previous) => {
        const node = await locator.elementHandle();
        assert(node, `Expected a rendered element for ${property}`);
        try {
          await page.waitForFunction(
            ({ node, property, previous }) =>
              getComputedStyle(node).getPropertyValue(property) !== previous,
            { node, property, previous },
          );
        } finally {
          await node.dispose();
        }
      };
      try {
        await emulate({});
        await importButton.press("Enter");
        await dialog.waitFor();
        const normalScrim = await overlay.evaluate(
          (node) => getComputedStyle(node).backgroundColor,
        );
        const normalBorder = await input.evaluate(
          (node) => getComputedStyle(node).borderTopColor,
        );
        const normalAnimation = await dialog.evaluate(
          (node) => getComputedStyle(node).animationName,
        );
        assert.notEqual(normalAnimation, "none");

        await emulate({ transparency: "reduce" });
        await waitForMedia("(prefers-reduced-transparency: reduce)");
        await waitForStyleChange(overlay, "background-color", normalScrim);

        await emulate({ contrast: "more" });
        await waitForMedia("(prefers-contrast: more)");
        await waitForStyleChange(input, "border-top-color", normalBorder);

        await emulate({ motion: "reduce" });
        await waitForMedia("(prefers-reduced-motion: reduce)");
        await waitForStyleChange(dialog, "animation-name", normalAnimation);
        assert.equal(
          await dialog.evaluate((node) => getComputedStyle(node).animationName),
          "none",
          "Reduced motion removes the dialog's entrance animation",
        );
        await emulate({
          motion: "reduce",
          transparency: "reduce",
          contrast: "more",
        });
        await waitForMedia(
          "(prefers-contrast: more) and (prefers-reduced-transparency: reduce)",
        );
        await capture("sdk-appearance-preferences", narrow, {
          scrollTop: false,
        });
        await audit("Apple polish appearance preferences");
        await page.keyboard.press("Escape");
        await dialog.waitFor({ state: "hidden" });
      } finally {
        await emulate({ motion: "reduce" });
        await cdp.detach();
      }
      checked("appearance_preferences");

      phase("Apple polish: empty history and workspace loading/error recovery");
      await navigate("Run history");
      await page.getByText("No runs yet", { exact: true }).waitFor();
      await capture("history-empty-narrow", narrow, { fullPage: true });
      let release;
      const gate = new Promise((resolve) => {
        release = resolve;
      });
      const session = "**/api/session";
      const holdSession = async (route) => {
        await gate;
        await route.abort();
      };
      await page.route(session, holdSession);
      try {
        await page.reload();
        await heading("Opening your workspace").waitFor();
        await capture("loading-narrow", narrow);
        release();
        await heading("Workspace unavailable").waitFor();
        await page
          .getByRole("alert")
          .filter({ hasText: /local server is unavailable/i })
          .waitFor();
        await capture("unavailable-narrow", narrow);
      } finally {
        release();
        await page.unroute(session, holdSession);
      }
      await button("Try again").press("Enter");
      await heading("Service response brief").waitFor();
      checked("sdk_and_empty_states");
    } else if (stage === "review") {
      phase(
        "Apple polish: narrow packet metadata, disabled decisions and source JSON",
      );
      await page.setViewportSize(desktop);
      await capture("review-desktop", desktop, { fullPage: true });
      await page.setViewportSize(narrow);
      const details = page.locator(".review-packet-details");
      const summary = details.getByText("Packet details", { exact: true });
      await summary.press("Enter");
      try {
        assert.equal(await details.getAttribute("open"), "");
        const fullDigests = await details
          .getByText(/^[\da-f]{64}$/)
          .allTextContents();
        assert(
          fullDigests.length > 0,
          "Packet details retain complete digests",
        );
        assert(await button("Approve packet").isDisabled());
        assert(await button("Reject packet").isDisabled());
        assert((await button("Approve packet").boundingBox())?.height >= 44);
        assert((await button("Reject packet").boundingBox())?.height >= 44);
        const json = page.locator('pre[aria-label="Source receipt JSON"]');
        await json.press("Home");
        await verifyFocus(json);
        await capture("review-narrow-evidence", narrow, { fullPage: true });
        await audit("Apple polish narrow review source and packet evidence");
        checked("long_content");
        checked("review_evidence_layout");
      } finally {
        await summary.press("Enter");
      }
    } else if (stage === "history") {
      phase("Apple polish: laptop history, narrow result and verified receipt");
      const runId = await page.locator(".run-header code").innerText();
      const row = page.locator(".history-row").filter({ hasText: runId });
      const step = page
        .locator(".evidence-trail")
        .getByRole("button", { name: "Read service case", exact: true });
      await step.press("Enter");
      try {
        await page
          .locator(".receipt-title")
          .getByRole("heading", { name: "case.lookup.v1", exact: true })
          .waitFor();
        await page.setViewportSize(laptop);
        await capture("history-laptop-evidence", laptop, { fullPage: true });
        await page.setViewportSize(narrow);
        await page
          .getByText("Permitted output fields", { exact: true })
          .press("Enter");
        const json = page.locator('pre[aria-label="Receipt output JSON"]');
        await page.keyboard.press("Tab");
        await verifyFocus(json);
        await capture("history-narrow-evidence", narrow, { fullPage: true });
        await audit("Apple polish narrow history receipt");
        checked("history_evidence_layout");
      } finally {
        await row.press("Enter");
        await page.locator(".receipt-title").waitFor({ state: "hidden" });
      }
    } else {
      assert.fail(`Unknown Apple polish verification stage: ${stage}`);
    }
  } finally {
    await page.setViewportSize(originalViewport);
    await originalFocus
      .evaluate(
        (node) => node?.isConnected && node.focus({ preventScroll: true }),
      )
      .catch(() => {});
    await originalFocus.dispose();
    await page.evaluate(({ x, y }) => window.scrollTo(x, y), originalScroll);
  }
}
