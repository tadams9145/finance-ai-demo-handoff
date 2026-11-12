/** Builder coverage for the redesigned build, using the approval run's monitored browser. */
import assert from "node:assert/strict";
import path from "node:path";
import { exerciseCanvasDrag } from "./canvas_drag_browser_check.mjs";
import { exerciseProviderBuilder } from "./provider_browser_check.mjs";

export async function exerciseRedesignedBuilder({
  page,
  base,
  output,
  audit,
  getJson,
  measureMobile,
  mobile,
  focused,
  phase,
  checks,
}) {
  const button = (name) => page.getByRole("button", { name, exact: true });
  const heading = (name) => page.getByRole("heading", { name, exact: true });
  const nav = page.getByRole("navigation", { name: "Workspace views" });
  const navButton = (name) => nav.getByRole("button", { name, exact: true });
  const library = page.getByRole("complementary", { name: "Step library" });
  const inspector = page.getByRole("complementary", {
    name: "Step configuration",
  });
  const search = page.getByRole("textbox", {
    name: "Search steps",
    exact: true,
  });
  const nodes = page.locator(".react-flow__node");
  const caseNode = page.locator('.react-flow__node[data-id="case"]');
  const inputs = page.getByRole("textbox", { name: "Run inputs", exact: true });
  const testRun = button("Test run");
  const checked = (name) => {
    checks.push(name);
    console.log(`PASS redesigned builder: ${name}`);
  };
  const openView = async (name) => {
    const item = navButton(name);
    await item.click();
    assert.equal(await item.getAttribute("aria-current"), "page");
    assert.equal(await nav.locator('[aria-current="page"]').count(), 1);
  };

  phase("redesign: desktop builder and workspace navigation");
  await heading("Service response brief").waitFor();
  assert.equal(await navButton("Builder").getAttribute("aria-current"), "page");
  assert.equal(await nodes.count(), 6);
  await audit("redesign desktop builder");
  await page.screenshot({ path: path.join(output, "builder-desktop.png") });
  await openView("Run history");
  await page.getByText("No runs yet", { exact: true }).waitFor();
  await openView("Review inbox");
  await page.getByText("No review packets yet", { exact: true }).waitFor();
  await openView("API & SDK");
  const savedWorkflows = page.getByRole("combobox", {
    name: "Saved workflows",
  });
  await savedWorkflows.focus();
  await page.keyboard.press("Enter");
  await page.getByRole("listbox").waitFor();
  await page.keyboard.press("Escape");
  await focused(savedWorkflows);
  await openView("Builder");

  phase("redesign: step library search and keyboard add");
  await button("Hide step library").click();
  await library.waitFor({ state: "hidden" });
  const showLibrary = button("Show step library");
  assert.equal(await showLibrary.getAttribute("aria-expanded"), "false");
  await showLibrary.press("Enter");
  await library.waitFor();
  assert.equal(
    await button("Hide step library").getAttribute("aria-expanded"),
    "true",
  );
  await search.fill("no-such-workflow-step");
  await library.getByText(/No matching steps/).waitFor();
  assert.equal(
    await library.getByRole("button", { name: "Condition" }).count(),
    0,
  );
  await audit("redesign step library empty search");
  await button("Clear step search").press("Enter");
  assert.equal(await search.inputValue(), "");
  await search.fill("condition");
  assert.equal(
    await library.getByRole("button", { name: /Read service case/ }).count(),
    0,
  );
  await button("Hide step inspector").click();
  await inspector.waitFor({ state: "hidden" });
  await library
    .getByRole("button", { name: "Condition", exact: true })
    .press("Enter");
  await inspector.getByRole("heading", { name: "Check condition" }).waitFor();
  assert.equal(await nodes.count(), 7);
  await button("Clear step search").click();
  await library.getByRole("button", { name: /Read service case/ }).waitFor();
  checked("library");

  phase("redesign: validation, inspector keyboard tabs, local edits and undo");
  await button("Hide step inspector").click();
  await testRun.click();
  await button("Check workflow").click();
  await page
    .getByText("Fix the highlighted workflow issues before publishing.")
    .waitFor();
  await inspector.waitFor();
  await page.getByText(/\d+ workflow issues?/, { exact: false }).waitFor();
  assert.equal(await testRun.getAttribute("aria-expanded"), "true");
  await button("Undo last edit").click();
  assert.equal(await nodes.count(), 6);

  await button("Hide step inspector").click();
  assert.equal(
    await button("Show step inspector").getAttribute("aria-expanded"),
    "false",
  );
  await caseNode.click();
  await inspector.getByRole("heading", { name: "Read service case" }).waitFor();
  const configure = inspector.getByRole("tab", { name: "Configure" });
  const contract = inspector.getByRole("tab", { name: "Contract" });
  await configure.focus();
  await page.keyboard.press("ArrowRight");
  await focused(contract);
  assert.equal(await contract.getAttribute("aria-selected"), "true");
  const contractPanel = inspector.getByRole("tabpanel", { name: "Contract" });
  await contractPanel.getByText(/^Example response$/i).waitFor();
  await audit("redesign operation contract");
  await page.keyboard.press("ArrowLeft");
  await focused(configure);
  const name = inspector.getByRole("textbox", {
    name: "Step name",
    exact: true,
  });
  const original = await name.inputValue();
  const edited = "Read synthetic service case";
  await name.fill(edited);
  await caseNode.getByText(edited, { exact: true }).waitFor();
  await openView("API & SDK");
  await openView("Run history");
  await openView("Builder");
  assert.equal(await name.inputValue(), edited);
  assert.equal(
    (await getJson("workflows"))
      .find(({ spec }) => spec.id === "service-brief")
      .spec.nodes.find(({ id }) => id === "case").label,
    original,
  );
  checked("navigation");
  await button("Undo last edit").click();
  assert.equal(await name.inputValue(), original);
  await caseNode.getByText(original, { exact: true }).waitFor();
  phase("redesign: direct canvas dragging and one-step undo");
  await exerciseCanvasDrag({ page, output });
  await button("Save draft").click();
  await page.getByText("Draft saved locally.", { exact: true }).waitFor();
  checked("inspector");
  const providerChecks = await exerciseProviderBuilder({
    page,
    output,
    mobile,
    focused,
    phase,
  });

  phase("redesign: narrow builder and expandable panels");
  const desktop = page.viewportSize();
  await page.setViewportSize(mobile);
  await measureMobile("redesign mobile builder");
  await audit("redesign mobile builder");
  await page.screenshot({
    path: path.join(output, "builder-mobile.png"),
    fullPage: true,
  });
  await button("Hide step library").click();
  await library.waitFor({ state: "hidden" });
  await button("Show step library").press("Enter");
  await search.waitFor();
  await button("Hide step inspector").click();
  await inspector.waitFor({ state: "hidden" });
  await button("Show step inspector").press("Enter");
  await name.waitFor();
  await testRun.press("Enter");
  await inputs.waitFor({ state: "hidden" });
  await measureMobile("redesign mobile builder with test run collapsed");
  await testRun.press("Enter");
  await inputs.waitFor();
  await page.setViewportSize(desktop);
  checked("narrow_builder");

  phase("redesign: test run controls, saved outcome and receipt");
  const scenario = page.getByRole("combobox", { name: "Demo scenario" });
  await scenario.click();
  await page
    .getByRole("option", { name: "Routine case · direct result" })
    .click();
  const entered = await inputs.inputValue();
  assert.deepEqual(JSON.parse(entered), { case_id: "CASE-1043" });
  await testRun.press("Enter");
  assert.equal(await testRun.getAttribute("aria-expanded"), "false");
  await inputs.waitFor({ state: "hidden" });
  await testRun.press("Enter");
  assert.equal(await inputs.inputValue(), entered);
  await testRun.press("Enter");
  const [response] = await Promise.all([
    page.waitForResponse(
      (r) => r.url() === `${base}/api/runs` && r.request().method() === "POST",
    ),
    button("Publish & run").click(),
  ]);
  assert.equal(response.status(), 201);
  const run = await response.json();
  assert.deepEqual(response.request().postDataJSON().inputs, {
    case_id: "CASE-1043",
  });
  assert.equal(run.status, "completed");
  assert.equal(run.result.review, "pending");
  assert(
    !run.receipts.draft,
    "Routine case must bypass the scripted draft step",
  );
  assert.equal(await testRun.getAttribute("aria-expanded"), "true");
  await page
    .locator(".run-header")
    .getByText("Run completed", { exact: true })
    .waitFor();
  assert.equal(await page.locator(".run-header code").innerText(), run.id);
  const receipt = await getJson(
    `runs/${run.id}/evidence/${run.result.receipt_id}`,
  );
  assert.equal(receipt.integrity, "verified");
  assert.deepEqual(receipt.payload, run.result.fields);
  await page
    .locator(".receipt-title")
    .getByRole("heading", { name: receipt.operation_id, exact: true })
    .waitFor();
  await button("Run workflow").and(page.locator(":enabled")).waitFor();
  await audit("redesign builder with saved run");
  await page.screenshot({
    path: path.join(output, "builder-run-result.png"),
    fullPage: true,
  });
  checked("test_run");
  return providerChecks;
}
