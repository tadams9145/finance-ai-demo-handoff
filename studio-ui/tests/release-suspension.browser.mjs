// A release owner suspends and restores a pricing version; everyone else only sees its status.
import assert from "node:assert/strict";
import { draft, otherDraft } from "../../scripts/dx_ui_fixtures.mjs";
import {
  browserTest,
  origin,
  workflowId,
  releaseId,
  release,
  digest,
  time,
} from "./pricing-request-fixtures.mjs";

const consequence =
  "New requests will be refused and waiting requests cannot be decided until the version is restored and activated again.";
const submitted = "Submitted, waiting for activation";
const restoredNote =
  "This version was restored. It must be activated again before requests can run.";
const rereadNote =
  "The latest status could not be read again. Reload the page to check it.";
const uncheckedNote =
  "This version's status could not be checked. Reload the page before changing it.";
const evidenceNote =
  "The case evidence for this version could not be loaded. A version cannot be activated without it. Reload the page to try again.";
const suspendedAt = "2026-12-03T12:10:00Z";
const restoredAt = "2026-12-03T12:20:00Z";
const activatedAt = "2026-12-03T12:30:00Z";
const refusal = "This release transition is not permitted.";
const secondId = `rel_${"8".repeat(24)}`;
const owner = ["read", "approve_tool", "activate", "manage_releases"];
const summary = {
  name: "Pricing change review",
  description: "Synthetic.",
  reads: ["dossier (object, required)"],
  ai_drafts: [],
  rules: [],
  decides: ["A person with review permission approves or returns it."],
  saves: [],
  access: [],
  blocks: [],
  connections: [],
  digest,
};
const evidenceFor = (id, version) => ({
  release_id: id,
  workflow_id: workflowId,
  version,
  release_digest: digest,
  revision: 1,
  cases: [],
  run: {
    mode: "rehearsal",
    revision: 1,
    results: [],
    results_digest: digest,
    ran_by: "analyst",
    ran_at: time,
  },
  confirmation: {
    revision: 1,
    results_digest: digest,
    summary_digest: digest,
    confirmed_by: "analyst",
    confirmed_at: time,
  },
  summary,
  access: [`Reviewers of version ${version} need the review permission.`],
  recorded_at: time,
});
const governanceFor = (status, over = {}) => ({
  release_digest: digest,
  authors: ["analyst"],
  publisher: "analyst",
  published_at: time,
  status,
  changed_by: status === "published" ? null : "release-owner",
  changed_at: status === "published" ? null : time,
  ...over,
});
const unavailable = {
  status: 503,
  json: { code: "service_unavailable", message: "Studio is busy." },
};

async function until(check, what, timeout = 10_000) {
  const end = Date.now() + timeout;
  while (!(await check())) {
    if (Date.now() > end) throw new Error(`Timed out waiting until ${what}`);
    await new Promise((resolve) => setTimeout(resolve, 25));
  }
}

/** One mocked Studio holding the pricing versions given as [release ID, version, status]. */
function studio(versions) {
  const state = {
    governance: new Map(
      versions.map(([id, , status]) => [id, governanceFor(status)]),
    ),
    changes: [],
    // Runs when a change arrives, before it is answered; returns a refusal to send instead.
    onChange: () => undefined,
    governanceDown: false,
    evidenceDown: false,
  };
  const respond = (request, path) => {
    if (path === "/api/releases")
      return {
        json: versions.map(([id, version]) => ({
          ...release,
          id,
          version,
          status: state.governance.get(id).status,
        })),
      };
    for (const [id, version] of versions) {
      const base = `/api/releases/${id}`;
      if (path === `${base}/governance`)
        return state.governanceDown
          ? unavailable
          : { json: state.governance.get(id) };
      if (path === `${base}/pricing-cases`)
        return state.evidenceDown
          ? unavailable
          : { json: evidenceFor(id, version) };
      const change = /\/(quarantine|restore|activate)$/.exec(
        path.slice(base.length),
      );
      if (!path.startsWith(`${base}/`) || !change) continue;
      assert.equal(request.method(), "POST");
      state.changes.push(`${change[1]} ${version}`);
      const refused = state.onChange(id, change[1]);
      if (refused) return refused;
      const [status, at] = {
        quarantine: ["quarantined", suspendedAt],
        restore: ["published", restoredAt],
        activate: ["active", activatedAt],
      }[change[1]];
      state.governance.set(
        id,
        governanceFor(status, { changed_by: "release-owner", changed_at: at }),
      );
      return { json: state.governance.get(id) };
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
  const panel = (page) =>
    page.getByRole("region", { name: "Release for activation", exact: true });
  const button = (scope, name) =>
    scope.getByRole("button", { name, exact: true });
  const status = (scope, words) => scope.getByText(words, { exact: true });
  const heading = (page, words) =>
    page.locator(".title-line").getByText(words, { exact: true });
  const focused = (locator) =>
    locator.evaluate((element) => element === document.activeElement);
  const choice = (version) => version.getByLabel("Version", { exact: true });
  const shownVersion = (version) =>
    version.locator(".pricing-governance dd").first().innerText();
  const opened = async (
    desk,
    permissions = owner,
    subject = "release-owner",
  ) => {
    const { page, errors: seen } = await newPage(
      subject,
      permissions,
      desk.respond,
    );
    errors.push(seen);
    await page.goto(`${origin}/#/workflows/${workflowId}`);
    return { page, version: panel(page) };
  };
  const suspend = async (version) => {
    await button(version, "Suspend version").click();
    await button(version, "Suspend now").click();
  };

  await part("the heading describes the version in the panel", async () => {
    const desk = studio([[releaseId, 1, "active"]]);
    const { page, version } = await opened(desk);
    await status(version, "Active").waitFor();
    await heading(page, "Active · v1").waitFor({ timeout: 5000 });
    assert.equal(await heading(page, "Draft").count(), 0);
    // It follows every change made in the panel.
    await suspend(version);
    await status(version, "Suspended").waitFor();
    await heading(page, "Suspended · v1").waitFor({ timeout: 5000 });
    await button(version, "Restore version").click();
    await status(version, submitted).waitFor();
    await heading(page, `${submitted} · v1`).waitFor({ timeout: 5000 });
    await button(version, "Activate").click();
    await status(version, "Active").waitFor();
    await heading(page, "Active · v1").waitFor({ timeout: 5000 });
    assert.deepEqual(desk.state.changes, [
      "quarantine 1",
      "restore 1",
      "activate 1",
    ]);
  });

  await part("suspending asks first and keeps focus in place", async () => {
    const desk = studio([[releaseId, 1, "active"]]);
    const { version } = await opened(desk);
    await status(version, "Active").waitFor();
    assert.equal(await button(version, "Restore version").count(), 0);
    // With one version there is nothing to choose between.
    assert.equal(await choice(version).count(), 0);
    // It says what will happen, and can be abandoned.
    await button(version, "Suspend version").click();
    await version.getByText(consequence, { exact: true }).waitFor();
    await until(
      () => focused(button(version, "Keep version")),
      "focus moves to Keep version when the confirmation opens",
      3000,
    );
    assert.deepEqual(desk.state.changes, []);
    await button(version, "Keep version").click();
    assert.equal(await version.getByText(consequence).count(), 0);
    await until(
      () => focused(button(version, "Suspend version")),
      "focus returns to Suspend version when the confirmation is cancelled",
      3000,
    );
    assert.deepEqual(desk.state.changes, []);
    await status(version, "Active").waitFor();
  });

  await part("a release owner suspends and restores", async () => {
    const desk = studio([[releaseId, 1, "active"]]);
    const { version } = await opened(desk);
    await status(version, "Active").waitFor();
    await suspend(version);
    await status(version, "Suspended").waitFor();
    await version.getByText("Suspended by", { exact: true }).waitFor();
    await status(version, `release-owner at ${suspendedAt}`).waitFor();
    await status(version, "Version suspended.").waitFor();
    assert.deepEqual(desk.state.changes, ["quarantine 1"]);
    assert.equal(await button(version, "Suspend version").count(), 0);
    assert.equal(await button(version, "Activate").count(), 0);

    // Restoring returns the version to submitted, under the same status label as a version
    // that was never active. That it was restored is said on its own lines.
    await button(version, "Restore version").click();
    await status(version, "Version restored.").waitFor();
    await status(version, submitted).waitFor({ timeout: 5000 });
    await version.getByText("Restored by", { exact: true }).waitFor();
    await status(version, `release-owner at ${restoredAt}`).waitFor();
    await status(version, restoredNote).waitFor();
    assert.deepEqual(desk.state.changes, ["quarantine 1", "restore 1"]);
    assert.equal(await button(version, "Restore version").count(), 0);
    await button(version, "Activate").waitFor();
    assert.equal(await version.getByRole("alert").count(), 0);
  });

  await part("a refused change", async () => {
    const desk = studio([[releaseId, 1, "active"]]);
    const { page, version } = await opened(desk);
    await status(version, "Active").waitFor();
    // Someone else suspends the version first, so this suspension is refused.
    desk.state.onChange = (id) => {
      desk.state.governance.set(
        id,
        governanceFor("quarantined", {
          changed_by: "second-owner",
          changed_at: suspendedAt,
        }),
      );
      return { status: 409, json: { code: "release_state", message: refusal } };
    };
    await suspend(version);
    await version.getByRole("alert").filter({ hasText: refusal }).waitFor();
    // The panel shows where the version stands now, with the control that fits it.
    await status(version, "Suspended").waitFor();
    await status(version, `second-owner at ${suspendedAt}`).waitFor();
    await button(version, "Restore version").waitFor();
    assert.equal(await button(version, "Restore version").isEnabled(), true);
    assert.equal(await button(version, "Suspend version").count(), 0);
    assert.equal(await version.getByText("Version suspended.").count(), 0);
    await heading(page, "Suspended · v1").waitFor({ timeout: 5000 });
    assert.deepEqual(desk.state.changes, ["quarantine 1"]);

    // If the status cannot be read after a refusal, nothing more is offered until it can.
    desk.state.onChange = () => {
      desk.state.governanceDown = true;
      return { status: 409, json: { code: "release_state", message: refusal } };
    };
    await button(version, "Restore version").click();
    await version.getByRole("alert").filter({ hasText: refusal }).waitFor();
    await status(version, uncheckedNote).waitFor({ timeout: 5000 });
    assert.equal(await button(version, "Restore version").isDisabled(), true);
    assert.equal(await version.getByText("Version restored.").count(), 0);
  });

  await part("a change whose follow-up read fails", async () => {
    const desk = studio([[releaseId, 1, "active"]]);
    const { page, version } = await opened(desk);
    await status(version, "Active").waitFor();
    desk.state.onChange = () => {
      desk.state.governanceDown = true;
    };
    await suspend(version);
    // The change succeeded: its own answer is shown, and it is not presented as an error.
    await status(version, "Version suspended.").waitFor({ timeout: 5000 });
    await status(version, "Suspended").waitFor();
    await status(version, `release-owner at ${suspendedAt}`).waitFor();
    await status(version, rereadNote).waitFor();
    assert.equal(await version.getByRole("alert").count(), 0);
    assert.equal(await button(version, "Restore version").isEnabled(), true);
    await heading(page, "Suspended · v1").waitFor();
    assert.deepEqual(desk.state.changes, ["quarantine 1"]);
  });

  await part("evidence that cannot be read", async () => {
    // Status and suspension need the version's record alone.
    const desk = studio([[releaseId, 1, "published"]]);
    desk.state.evidenceDown = true;
    const { version } = await opened(desk);
    await status(version, submitted).waitFor({ timeout: 5000 });
    assert.equal(await shownVersion(version), "1");
    await status(version, evidenceNote).waitFor();
    // Activation still needs the evidence.
    assert.equal(await button(version, "Activate").count(), 0);
    await suspend(version);
    await status(version, "Suspended").waitFor();
    await button(version, "Restore version").click();
    await status(version, "Version restored.").waitFor();
    assert.deepEqual(desk.state.changes, ["quarantine 1", "restore 1"]);
  });

  await part("every version can be reached", async () => {
    const desk = studio([
      [releaseId, 1, "active"],
      [secondId, 2, "published"],
    ]);
    const { page, version } = await opened(desk);
    // The newest version is shown first.
    await choice(version).waitFor({ timeout: 5000 });
    assert.equal(await choice(version).inputValue(), secondId);
    assert.deepEqual(await choice(version).locator("option").allInnerTexts(), [
      `Version 2 · ${submitted}`,
      "Version 1 · Active",
    ]);
    await status(version, submitted).waitFor();
    assert.equal(await shownVersion(version), "2");
    await heading(page, `${submitted} · v2`).waitFor();
    await version.getByText("Reviewers of version 2 need").waitFor();

    // The older, active version can be suspended and restored.
    await choice(version).evaluate((element) => {
      element.dataset.seen = "kept";
    });
    await choice(version).selectOption(releaseId);
    await status(version, "Active").waitFor();
    assert.equal(await shownVersion(version), "1");
    await heading(page, "Active · v1").waitFor();
    await version.getByText("Reviewers of version 1 need").waitFor();
    assert.equal(await version.getByText("Reviewers of version 2").count(), 0);
    assert.equal(
      await choice(version).getAttribute("data-seen"),
      "kept",
      "the choice itself stays in place when the version changes, so it keeps focus",
    );
    await suspend(version);
    await status(version, "Suspended").waitFor();
    assert.deepEqual(desk.state.changes, ["quarantine 1"]);
    assert.deepEqual(await choice(version).locator("option").allInnerTexts(), [
      `Version 2 · ${submitted}`,
      "Version 1 · Suspended",
    ]);
    await button(version, "Restore version").click();
    await status(version, "Version restored.").waitFor();
    assert.deepEqual(desk.state.changes, ["quarantine 1", "restore 1"]);

    // One version's evidence never appears beside another's controls: an answer that arrives
    // after the panel has moved to a different version is dropped.
    let arrive;
    const held = new Promise((resolve) => {
      arrive = resolve;
    });
    let asked = false;
    let answered = false;
    const slow = `**/api/releases/${secondId}/pricing-cases`;
    await page.route(slow, async (route) => {
      asked = true;
      await held;
      await route.fulfill({ json: evidenceFor(secondId, 2) });
      answered = true;
    });
    await choice(version).selectOption(secondId);
    await until(() => asked, "the newer version's evidence is asked for");
    await choice(version).selectOption(releaseId);
    await version.getByText("Reviewers of version 1 need").waitFor();
    arrive();
    await until(() => answered, "the late evidence is answered");
    await page.unroute(slow);
    await page.waitForTimeout(200);
    assert.equal(await shownVersion(version), "1");
    assert.equal(await version.getByText("Reviewers of version 2").count(), 0);
    await version.getByText("Reviewers of version 1 need").waitFor();
    await button(version, "Suspend version").waitFor();
    await suspend(version);
    await status(version, "Suspended").waitFor();
    assert.deepEqual(desk.state.changes.at(-1), "quarantine 1");
  });

  await part("a status this screen does not know", async () => {
    const desk = studio([[releaseId, 1, "retired"]]);
    const { page, version } = await opened(desk);
    await status(version, "Status unavailable").waitFor({ timeout: 5000 });
    await heading(page, "Status unavailable · v1").waitFor();
    assert.equal(await version.getByText(submitted).count(), 0);
    assert.equal(await version.getByText("Restored by").count(), 0);
    for (const name of ["Activate", "Suspend version", "Restore version"])
      assert.equal(await button(version, name).count(), 0, name);
  });

  await part("a person who may also submit requests", async () => {
    // Managing releases does not take the request form away.
    const desk = studio([[releaseId, 1, "active"]]);
    const { page, version } = await opened(
      desk,
      ["read", "submit", "manage_releases"],
      "requester",
    );
    await status(version, "Active").waitFor();
    await button(version, "Suspend version").waitFor();
    assert.equal(await button(version, "Activate").count(), 0);
    const form = page.getByRole("region", {
      name: "Pricing request",
      exact: true,
    });
    await form.waitFor({ timeout: 5000 });
    await button(form, "Submit pricing request").waitFor();
    assert.equal(
      await button(form, "Submit pricing request").isEnabled(),
      true,
    );
  });

  await part("people without the permission", async () => {
    // The status is shown and no control is offered.
    for (const [subject, permissions, state] of [
      ["analyst", ["read", "author", "publish"], "quarantined"],
      ["analyst", ["read", "author", "publish"], "active"],
      ["release-owner", ["read", "approve_tool", "activate"], "quarantined"],
    ]) {
      const desk = studio([[releaseId, 1, state]]);
      const { page, version } = await opened(desk, permissions, subject);
      await status(
        version,
        state === "active" ? "Active" : "Suspended",
      ).waitFor();
      for (const name of ["Suspend version", "Restore version", "Suspend now"])
        assert.equal(
          await button(version, name).count(),
          0,
          `${subject} ${name}`,
        );
      assert.deepEqual(desk.state.changes, []);
      await page.close();
    }
  });

  await part("the general builder's heading", async () => {
    // It uses the same words once the status is known.
    const published = [];
    let statusKnown = true;
    const general = await newPage(
      "developer",
      ["read", "author", "author_uncertified", "publish", "submit"],
      (request, path) => {
        if (path === "/api/workflows") return { json: [draft, otherDraft] };
        if (path === "/api/validate")
          return { json: { valid: true, issues: [] } };
        if (path === `/api/workflows/${otherDraft.spec.id}/publish`) {
          published.push(request.postDataJSON());
          return {
            json: {
              ...release,
              id: `rel_${String(published.length + 4).repeat(24)}`,
              workflow_id: otherDraft.spec.id,
              version: published.length + 1,
            },
          };
        }
        const read = /^\/api\/releases\/rel_([5-7])\1{23}\/governance$/.exec(
          path,
        );
        if (read && statusKnown)
          return {
            json: governanceFor({ 5: "published", 6: "quarantined" }[read[1]]),
          };
        return undefined;
      },
    );
    errors.push(general.errors);
    await general.page.goto(`${origin}/#/workflows/${otherDraft.spec.id}`);
    await heading(general.page, "Draft").waitFor();
    const publish = button(general.page, "Publish version");
    await publish.click();
    await heading(general.page, `${submitted} · v2`).waitFor({ timeout: 5000 });
    await publish.click();
    await heading(general.page, "Suspended · v3").waitFor();
    statusKnown = false;
    await publish.click();
    await heading(general.page, "Published · v4").waitFor();
    assert.equal(published.length, 3);
  });

  assert.deepEqual(failures, []);
  assert.deepEqual(errors.flat(), []);
  console.log(
    "PASS release owner reaches, suspends and restores every pricing version; the heading follows the panel; others see only its status",
  );
});
