// A release owner suspends and restores the pricing version; everyone else only sees its status.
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
const suspendedAt = "2026-12-03T12:10:00Z";
const restoredAt = "2026-12-03T12:20:00Z";
const refusal = "This release transition is not permitted.";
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
const evidence = {
  release_id: releaseId,
  workflow_id: workflowId,
  version: 1,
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
  access: ["Reviewers need the review permission."],
  recorded_at: time,
};
const owner = ["read", "approve_tool", "activate", "manage_releases"];

await browserTest(async (newPage) => {
  let governance = {
    release_digest: digest,
    authors: ["analyst"],
    publisher: "analyst",
    published_at: time,
    status: "active",
    changed_by: "release-owner",
    changed_at: time,
  };
  const changes = [];
  let refuse = false;
  const respond = (request, path) => {
    if (path === "/api/releases")
      return { json: [{ ...release, status: governance.status }] };
    if (path === `/api/releases/${releaseId}/governance`)
      return { json: governance };
    if (path === `/api/releases/${releaseId}/pricing-cases`)
      return { json: evidence };
    const change = /^\/api\/releases\/([^/]+)\/(quarantine|restore)$/.exec(
      path,
    );
    if (!change) return undefined;
    assert.equal(request.method(), "POST");
    assert.equal(change[1], releaseId);
    changes.push(change[2]);
    if (refuse)
      return { status: 409, json: { code: "release_state", message: refusal } };
    governance = {
      ...governance,
      status: change[2] === "quarantine" ? "quarantined" : "published",
      changed_by: "release-owner",
      changed_at: change[2] === "quarantine" ? suspendedAt : restoredAt,
    };
    return { json: governance };
  };
  const panel = (page) =>
    page.getByRole("region", { name: "Release for activation", exact: true });
  const button = (scope, name) =>
    scope.getByRole("button", { name, exact: true });
  const status = (scope, words) => scope.getByText(words, { exact: true });

  const { page, errors } = await newPage("release-owner", owner, respond);
  await page.goto(`${origin}/#/workflows/${workflowId}`);
  const version = panel(page);
  await status(version, "Active").waitFor();
  assert.equal(await button(version, "Restore version").count(), 0);

  // Suspending asks first, says what will happen, and can be abandoned.
  await button(version, "Suspend version").click();
  await version.getByText(consequence, { exact: true }).waitFor();
  assert.deepEqual(changes, []);
  await button(version, "Keep version").click();
  assert.equal(await version.getByText(consequence).count(), 0);
  assert.deepEqual(changes, []);
  await status(version, "Active").waitFor();

  await button(version, "Suspend version").click();
  await button(version, "Suspend now").click();
  await status(version, "Suspended").waitFor();
  await version.getByText("Suspended by", { exact: true }).waitFor();
  await version
    .getByText(`release-owner at ${suspendedAt}`, { exact: true })
    .waitFor();
  await version.getByText("Version suspended.", { exact: true }).waitFor();
  assert.deepEqual(changes, ["quarantine"]);
  assert.equal(await button(version, "Suspend version").count(), 0);
  assert.equal(await button(version, "Activate").count(), 0);

  // Restoring returns the version to submitted; it must be activated again.
  await button(version, "Restore version").click();
  await status(version, "Submitted, not active").waitFor();
  await version.getByText("Restored by", { exact: true }).waitFor();
  await version
    .getByText(`release-owner at ${restoredAt}`, { exact: true })
    .waitFor();
  assert.deepEqual(changes, ["quarantine", "restore"]);
  assert.equal(await button(version, "Restore version").count(), 0);
  await button(version, "Activate").waitFor();

  // A refusal leaves the status as it was and shows the server's own message.
  refuse = true;
  await button(version, "Suspend version").click();
  await button(version, "Suspend now").click();
  await version.getByRole("alert").filter({ hasText: refusal }).waitFor();
  await status(version, "Submitted, not active").waitFor();
  assert.equal(await version.getByText("Version suspended.").count(), 0);
  assert.deepEqual(changes, ["quarantine", "restore", "quarantine"]);
  refuse = false;

  // Without the permission the status is shown and no control is offered.
  for (const [subject, permissions, state] of [
    ["analyst", ["read", "author", "publish"], "quarantined"],
    ["analyst", ["read", "author", "publish"], "active"],
    ["release-owner", ["read", "approve_tool", "activate"], "quarantined"],
  ]) {
    governance = { ...governance, status: state, changed_at: suspendedAt };
    const reader = await newPage(subject, permissions, respond);
    await reader.page.goto(`${origin}/#/workflows/${workflowId}`);
    const shown = panel(reader.page);
    await status(shown, state === "active" ? "Active" : "Suspended").waitFor();
    for (const name of ["Suspend version", "Restore version", "Suspend now"])
      assert.equal(await button(shown, name).count(), 0, `${subject} ${name}`);
    assert.deepEqual(reader.errors, []);
    await reader.page.close();
  }
  assert.deepEqual(changes, ["quarantine", "restore", "quarantine"]);

  // The general builder's heading uses the same words once the status is known.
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
          json: {
            ...governance,
            status: { 5: "published", 6: "quarantined" }[read[1]],
          },
        };
      return undefined;
    },
  );
  await general.page.goto(`${origin}/#/workflows/${otherDraft.spec.id}`);
  const heading = general.page.locator(".title-line");
  await heading.getByText("Draft", { exact: true }).waitFor();
  const publish = button(general.page, "Publish version");
  await publish.click();
  await heading
    .getByText("Submitted, not active · v2", { exact: true })
    .waitFor();
  await publish.click();
  await heading.getByText("Suspended · v3", { exact: true }).waitFor();
  statusKnown = false;
  await publish.click();
  await heading.getByText("Published · v4", { exact: true }).waitFor();
  assert.equal(published.length, 3);
  assert.deepEqual([...errors, ...general.errors], []);
  console.log(
    "PASS release owner suspends and restores the pricing version; others see only its status",
  );
});
