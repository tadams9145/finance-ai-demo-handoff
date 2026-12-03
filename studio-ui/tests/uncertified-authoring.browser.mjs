// An analyst builds certified workflow types only; a developer builds any workflow.
import assert from "node:assert/strict";
import { otherDraft } from "../../scripts/dx_ui_fixtures.mjs";
import {
  browserTest,
  origin,
  workflowId as pricingId,
  spec as pricingSpec,
} from "./pricing-request-fixtures.mjs";

const why = "Your role can build certified workflow types only.";
const refusal =
  "This role can build certified workflow types only. Choose a certified type, or ask a developer.";
const notImported =
  "Your role can build certified workflow types only, so this workflow cannot be imported.";
const general = otherDraft.spec.id;
const analyst = ["read", "author", "publish"];
const developer = ["read", "author", "author_uncertified", "publish", "submit"];

/** One mocked Studio and every change sent to it. */
function studio() {
  const state = { writes: [], refuseSave: false };
  const respond = (request, path) => {
    if (request.method() !== "GET")
      state.writes.push(`${request.method()} ${path}`);
    if (path === `/api/workflows/${general}` && request.method() === "PUT") {
      if (state.refuseSave)
        return {
          status: 403,
          json: { code: "uncertified_workflow", message: refusal },
        };
      return { json: { ...request.postDataJSON(), saved_at: "now" } };
    }
    if (request.method() === "POST" && path.startsWith("/api/imports")) {
      const workflow = JSON.parse(request.postDataJSON().document);
      return path === "/api/imports/preview"
        ? {
            json: {
              workflow,
              operations: [],
              tests: [],
              valid: true,
              issues: [],
            },
          }
        : { json: { spec: workflow, revision: 1, saved_at: "now" } };
    }
    return undefined;
  };
  return { state, respond };
}

await browserTest(async (newPage) => {
  const errors = [];
  const failures = [];
  // Every part runs against its own mocked Studio, so one failing part does not hide the rest.
  const part = async (name, run) => {
    try {
      await run();
    } catch (error) {
      failures.push(`${name}: ${error.message}`);
    }
  };
  const button = (scope, name) =>
    scope.getByRole("button", { name, exact: true });
  const opened = async (subject, permissions, workflow = general) => {
    const desk = studio();
    const { page, errors: seen } = await newPage(
      subject,
      permissions,
      desk.respond,
    );
    errors.push(seen);
    await page.goto(`${origin}/#/workflows/${workflow}`);
    await page
      .getByRole("heading", {
        name: workflow === general ? otherDraft.spec.name : pricingSpec.name,
        exact: true,
        level: 1,
      })
      .waitFor();
    return { page, desk };
  };
  const dialogFor = async (page) => {
    await button(page, "New workflow").click();
    const dialog = page.getByRole("dialog", { name: "New workflow" });
    await dialog.waitFor();
    return dialog;
  };
  const apiAndSdk = (page) =>
    page
      .getByRole("navigation", { name: "Workspace views" })
      .getByRole("button", { name: "API & SDK", exact: true })
      .click();
  // Opens Import, pastes one workflow and checks it.
  const checkImport = async (page, workflow) => {
    const dialog = page.getByRole("dialog", { name: "Import a workflow" });
    if (!(await dialog.isVisible()))
      await button(page, "Import workflow").click();
    await dialog
      .getByRole("textbox", { name: "Workflow or bundle JSON" })
      .fill(JSON.stringify(workflow));
    await button(dialog, "Check import").click();
    await dialog.getByText(workflow.name, { exact: true }).waitFor();
    return dialog;
  };

  await part("an analyst reads a workflow that is not certified", async () => {
    const { page, desk } = await opened("analyst", analyst);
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
    await page.mouse.move(box.x + box.width / 2 + 120, box.y + 80, {
      steps: 8,
    });
    await page.mouse.up();
    assert.equal(await node.getAttribute("style"), before, "steps do not move");
    await page.getByText("Unsaved draft").waitFor({ state: "detached" });
    await apiAndSdk(page);
    assert.equal(
      await page.getByRole("textbox", { name: "Workflow name" }).isEditable(),
      false,
    );
    assert.equal(await button(page, "Export workflow JSON").isEnabled(), true);
    await page.getByText(why, { exact: false }).waitFor();

    // The analyst can still start the certified type, and is offered nothing else.
    const dialog = await dialogFor(page);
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
    assert.deepEqual(desk.state.writes, []);

    // On the certified type the analyst builds as before, with no read-only line.
    await page.goto(`${origin}/#/workflows/${pricingId}`);
    await page.getByRole("region", { name: "Pricing review canvas" }).waitFor();
    assert.equal(await page.getByText(why, { exact: false }).count(), 0);
  });

  await part("an import is judged by the workflow imported", async () => {
    // With the certified type open, an analyst still cannot import any other workflow.
    const { page, desk } = await opened("analyst", analyst, pricingId);
    await apiAndSdk(page);
    let dialog = await checkImport(page, otherDraft.spec);
    await dialog.getByRole("alert").filter({ hasText: notImported }).waitFor({
      timeout: 5000,
    });
    assert.equal(
      await button(dialog, "Import as new workflow").isDisabled(),
      true,
      "a workflow that is not a certified type cannot be imported",
    );
    assert.deepEqual(desk.state.writes, ["POST /api/imports/preview"]);
    // The certified type can be imported.
    dialog = await checkImport(page, {
      ...pricingSpec,
      name: "Imported review",
    });
    assert.equal(await dialog.getByText(notImported).count(), 0);
    await button(dialog, "Import as new workflow").click();
    await page.getByText(/^Workflow imported\./).waitFor();
    assert.deepEqual(desk.state.writes, [
      "POST /api/imports/preview",
      "POST /api/imports/preview",
      "POST /api/imports",
    ]);
  });

  await part(
    "the workflow that is open does not decide an import",
    async () => {
      // An analyst reading a workflow that is not certified can still import the certified type.
      const { page, desk } = await opened("analyst", analyst);
      await apiAndSdk(page);
      assert.equal(
        await button(page, "Import workflow").isEnabled(),
        true,
        "Import is offered to an author whatever workflow is open",
      );
      let dialog = await checkImport(page, otherDraft.spec);
      await dialog
        .getByRole("alert")
        .filter({ hasText: notImported })
        .waitFor();
      assert.equal(
        await button(dialog, "Import as new workflow").isDisabled(),
        true,
      );
      dialog = await checkImport(page, {
        ...pricingSpec,
        name: "Imported review",
      });
      assert.equal(
        await button(dialog, "Import as new workflow").isEnabled(),
        true,
      );
      assert.deepEqual(desk.state.writes, [
        "POST /api/imports/preview",
        "POST /api/imports/preview",
      ]);
      // A person who cannot author is not offered Import at all.
      const observer = await opened("observer", ["read", "publish"]);
      await apiAndSdk(observer.page);
      assert.equal(
        await button(observer.page, "Import workflow").isDisabled(),
        true,
      );
    },
  );

  await part("a developer builds any workflow", async () => {
    const { page, desk } = await opened("developer", developer);
    assert.equal(await page.getByText(why, { exact: false }).count(), 0);
    for (const name of ["Duplicate workflow", "Save draft", "Publish version"])
      assert.equal(await button(page, name).isEnabled(), true, name);
    const dialog = await dialogFor(page);
    assert.equal(
      await dialog.getByRole("radio", { name: "Blank workflow" }).isChecked(),
      true,
    );
    await dialog
      .getByRole("radio", { name: "Pricing change review" })
      .waitFor();
    await dialog.getByLabel("Workflow name").waitFor();
    assert.equal(await dialog.getByText(why, { exact: false }).count(), 0);
    await button(dialog, "Cancel").click();
    await dialog.waitFor({ state: "hidden" });

    // If the server still refuses, its own message is shown and the edit is kept.
    desk.state.refuseSave = true;
    const name = page.getByRole("textbox", { name: "Step name", exact: true });
    await name.fill("Renamed by a developer");
    await button(page, "Save draft").click();
    await page.getByRole("alert").filter({ hasText: refusal }).waitFor();
    assert.equal(await name.inputValue(), "Renamed by a developer");
    assert.deepEqual(desk.state.writes, [`PUT /api/workflows/${general}`]);

    // A developer may import a workflow that is not a certified type.
    desk.state.refuseSave = false;
    await button(page, "Save draft").click();
    await page.getByText("Draft saved in Studio.").waitFor();
    await apiAndSdk(page);
    const importing = await checkImport(page, {
      ...otherDraft.spec,
      id: "imported.general-v1",
      name: "Imported general workflow",
    });
    assert.equal(await importing.getByText(notImported).count(), 0);
    assert.equal(
      await button(importing, "Import as new workflow").isEnabled(),
      true,
    );
  });

  await part("publishing a workflow that is not certified", async () => {
    // Publish alone is not enough: it also needs the right to build any workflow.
    const reader = await opened("publisher", ["read", "publish"]);
    assert.equal(
      await button(reader.page, "Publish version").isDisabled(),
      true,
      "publish without the wider right does not publish a workflow that is not certified",
    );
    assert.equal(await button(reader.page, "Save draft").isDisabled(), true);
    const wider = await opened("publisher", [
      "read",
      "publish",
      "author_uncertified",
    ]);
    assert.equal(await button(wider.page, "Publish version").isEnabled(), true);
    assert.equal(await button(wider.page, "Save draft").isDisabled(), true);
  });

  await part("starting a workflow", async () => {
    // The wider right without the right to author offers nothing: its draft could not be edited.
    const widerOnly = await opened("observer", ["read", "author_uncertified"]);
    await widerOnly.page.getByText(/Authoring is read-only/).waitFor();
    assert.equal(
      await button(widerOnly.page, "New workflow").count(),
      0,
      "a blank workflow needs both authoring rights",
    );
    // A person with neither right keeps the earlier read-only note and cannot start a workflow.
    const observer = await opened("observer", ["read"]);
    await observer.page.getByText(/Authoring is read-only/).waitFor();
    assert.equal(
      await observer.page.getByText(why, { exact: false }).count(),
      0,
    );
    assert.equal(await button(observer.page, "New workflow").count(), 0);
  });

  await part("a hosted Studio's export", async () => {
    // It says that the downloaded project cannot reach it; a local Studio says nothing new.
    const hostedNotice =
      "The downloaded project calls a Studio on the same machine. It cannot reach this hosted Studio. Calling a hosted Studio from code is not available yet.";
    const desk = studio();
    const integrationFor = async (mode) => {
      const shown = await newPage("developer", developer, (request, path) =>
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
          : desk.respond(request, path),
      );
      errors.push(shown.errors);
      await shown.page.goto(`${origin}/#/api`);
      const integration = shown.page.getByRole("region", {
        name: "Integrate this workflow",
        exact: true,
      });
      await integration.waitFor();
      return { ...shown, integration };
    };
    const hosted = await integrationFor("entra");
    await hosted.page.getByText("Entra · synthetic", { exact: true }).waitFor();
    await hosted.integration.getByText(hostedNotice, { exact: true }).waitFor();
    // The line above the panel agrees with the notice inside it.
    const page = (opened) =>
      opened.page.getByRole("region", { name: "API & SDK", exact: true });
    assert.equal(
      await page(hosted)
        .getByText(/your local Studio/)
        .count(),
      0,
      "a hosted Studio is not called a local one",
    );
    await page(hosted)
      .getByText(
        "The editor and SDK use the same workflow definition. The exported project runs against a Studio on the same machine, not this hosted Studio.",
        { exact: true },
      )
      .waitFor();
    for (const mode of ["local", undefined]) {
      const local = await integrationFor(mode);
      await local.page
        .getByText("Local · synthetic", { exact: true })
        .waitFor();
      await page(local)
        .getByText(
          "The editor and SDK use the same workflow definition. Run the exported project against your local Studio.",
          { exact: true },
        )
        .waitFor();
      assert.equal(
        await local.page.getByText(/hosted Studio/).count(),
        0,
        `sign-in mode ${mode}`,
      );
    }
  });

  assert.deepEqual(failures, []);
  assert.deepEqual(errors.flat(), []);
  console.log(
    "PASS analyst reads and cannot import workflows that are not a certified type; a developer builds them; a hosted Studio labels its export",
  );
});
