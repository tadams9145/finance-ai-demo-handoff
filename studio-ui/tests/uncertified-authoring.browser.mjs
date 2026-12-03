// An analyst builds certified workflow types only; a developer builds any workflow.
import assert from "node:assert/strict";
import { draft, otherDraft } from "../../scripts/dx_ui_fixtures.mjs";
import {
  browserTest,
  origin,
  workflowId as pricingId,
} from "./pricing-request-fixtures.mjs";

const why = "Your role can build certified workflow types only.";
const refusal =
  "This role can build certified workflow types only. Choose a certified type, or ask a developer.";
const general = otherDraft.spec.id;
const analyst = ["read", "author", "publish"];
const developer = ["read", "author", "author_uncertified", "publish", "submit"];

await browserTest(async (newPage) => {
  const writes = [];
  let refuseSave = false;
  const respond = (request, path) => {
    if (request.method() !== "GET") writes.push(`${request.method()} ${path}`);
    if (path === `/api/workflows/${general}` && request.method() === "PUT") {
      if (refuseSave)
        return {
          status: 403,
          json: { code: "uncertified_workflow", message: refusal },
        };
      return { json: { ...request.postDataJSON(), saved_at: "now" } };
    }
    return undefined;
  };
  const button = (scope, name) =>
    scope.getByRole("button", { name, exact: true });
  const openGeneral = async (subject, permissions) => {
    const opened = await newPage(subject, permissions, respond);
    await opened.page.goto(`${origin}/#/workflows/${general}`);
    await opened.page
      .getByRole("heading", { name: otherDraft.spec.name, exact: true })
      .waitFor();
    return opened;
  };
  const dialogFor = async (page) => {
    await button(page, "New workflow").click();
    const dialog = page.getByRole("dialog", { name: "New workflow" });
    await dialog.waitFor();
    return dialog;
  };

  // An analyst opening a workflow that is not a certified type can read it and nothing more.
  const reader = await openGeneral("analyst", analyst);
  const page = reader.page;
  await page.getByText(why, { exact: false }).waitFor();
  assert.equal(await page.getByText(why, { exact: false }).count(), 1);
  for (const name of ["Duplicate workflow", "Save draft", "Publish version"])
    assert.equal(await button(page, name).isDisabled(), true, name);
  const library = page.getByRole("complementary", { name: "Step library" });
  const adds = library.locator(".catalog-item > button, .utility-step");
  assert.ok((await adds.count()) > 3);
  for (const add of await adds.all())
    assert.equal(await add.isDisabled(), true, await add.innerText());
  for (const name of ["Edit workflow inputs", "Check workflow"])
    assert.equal(await button(page, name).isDisabled(), true, name);
  assert.equal(
    await page.getByRole("button", { name: "Undo last edit" }).isDisabled(),
    true,
  );
  const stepName = page.getByRole("textbox", {
    name: "Step name",
    exact: true,
  });
  assert.equal(await stepName.isDisabled(), true);
  const node = page.locator(".react-flow__node").first();
  const before = await node.getAttribute("style");
  const box = await node.boundingBox();
  await page.mouse.move(box.x + box.width / 2, box.y + 12);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width / 2 + 120, box.y + 80, { steps: 8 });
  await page.mouse.up();
  assert.equal(await node.getAttribute("style"), before, "steps do not move");
  await page.getByText("Unsaved draft").waitFor({ state: "detached" });
  await page
    .getByRole("navigation", { name: "Workspace views" })
    .getByRole("button", { name: "API & SDK", exact: true })
    .click();
  assert.equal(await button(page, "Import workflow").isDisabled(), true);
  assert.equal(
    await page.getByRole("textbox", { name: "Workflow name" }).isEditable(),
    false,
  );
  assert.equal(await button(page, "Export workflow JSON").isEnabled(), true);
  await page.getByText(why, { exact: false }).waitFor();

  // The analyst can still start the certified type, and is offered nothing else.
  let dialog = await dialogFor(page);
  assert.equal(
    await dialog.getByRole("radio", { name: "Blank workflow" }).count(),
    0,
  );
  assert.equal(await dialog.getByText("Blank workflow").count(), 0);
  assert.equal(
    await dialog
      .getByRole("radio", { name: "Pricing change review" })
      .isChecked(),
    true,
  );
  assert.equal(await dialog.getByLabel("Workflow name").count(), 0);
  assert.equal(await dialog.getByLabel("Workflow ID").count(), 0);
  await button(dialog, "Open pricing canvas").waitFor();
  await dialog.getByText(why, { exact: false }).waitFor();
  await button(dialog, "Cancel").click();
  await dialog.waitFor({ state: "hidden" });
  assert.deepEqual(writes, []);

  // On the certified type the analyst builds as before, with no read-only line.
  await page.goto(`${origin}/#/workflows/${pricingId}`);
  await page.getByRole("region", { name: "Pricing review canvas" }).waitFor();
  assert.equal(await page.getByText(why, { exact: false }).count(), 0);

  // A developer edits the same workflow and may start a blank one.
  const author = await openGeneral("developer", developer);
  assert.equal(await author.page.getByText(why, { exact: false }).count(), 0);
  for (const name of ["Duplicate workflow", "Save draft", "Publish version"])
    assert.equal(await button(author.page, name).isEnabled(), true, name);
  dialog = await dialogFor(author.page);
  assert.equal(
    await dialog.getByRole("radio", { name: "Blank workflow" }).isChecked(),
    true,
  );
  await dialog.getByRole("radio", { name: "Pricing change review" }).waitFor();
  await dialog.getByLabel("Workflow name").waitFor();
  assert.equal(await dialog.getByText(why, { exact: false }).count(), 0);
  await button(dialog, "Cancel").click();
  await dialog.waitFor({ state: "hidden" });

  // If the server still refuses, its own message is shown and the edit is kept.
  refuseSave = true;
  const name = author.page.getByRole("textbox", {
    name: "Step name",
    exact: true,
  });
  await name.fill("Renamed by a developer");
  await button(author.page, "Save draft").click();
  await author.page.getByRole("alert").filter({ hasText: refusal }).waitFor();
  assert.equal(await name.inputValue(), "Renamed by a developer");
  assert.deepEqual(writes, [`PUT /api/workflows/${general}`]);

  // A person with neither right keeps the earlier read-only note and cannot start a workflow.
  const observer = await openGeneral("observer", ["read"]);
  await observer.page.getByText(/Authoring is read-only/).waitFor();
  assert.equal(await observer.page.getByText(why, { exact: false }).count(), 0);
  assert.equal(await button(observer.page, "New workflow").count(), 0);

  // A hosted Studio says that the downloaded project cannot reach it; a local one says nothing new.
  const hostedNotice =
    "The downloaded project calls a Studio on the same machine. It cannot reach this hosted Studio. Calling a hosted Studio from code is not available yet.";
  const integrationFor = async (mode) => {
    const opened = await newPage("developer", developer, (request, path) =>
      path === "/api/session" && mode
        ? {
            json: {
              csrf: "fixture",
              team: "lab",
              subject: "10000000-0000-4000-8000-000000000001",
              roles: ["Developer"],
              permissions: developer,
              sign_in_mode: mode,
              fixture_sign_in: false,
            },
          }
        : respond(request, path),
    );
    await opened.page.goto(`${origin}/#/api`);
    const integration = opened.page.getByRole("region", {
      name: "Integrate this workflow",
      exact: true,
    });
    await integration.waitFor();
    return { ...opened, integration };
  };
  const hosted = await integrationFor("entra");
  await hosted.page.getByText("Entra · synthetic", { exact: true }).waitFor();
  await hosted.integration.getByText(hostedNotice, { exact: true }).waitFor();
  const shown = [];
  for (const mode of ["local", undefined]) {
    const local = await integrationFor(mode);
    await local.page.getByText("Local · synthetic", { exact: true }).waitFor();
    assert.equal(
      await local.page.getByText(/hosted Studio/).count(),
      0,
      `sign-in mode ${mode}`,
    );
    shown.push(...local.errors);
  }

  assert.deepEqual(
    [
      ...reader.errors,
      ...author.errors,
      ...observer.errors,
      ...hosted.errors,
      ...shown,
    ],
    [],
  );
  console.log(
    "PASS analyst reads workflows that are not a certified type; a developer builds them; a hosted Studio labels its export",
  );
});
