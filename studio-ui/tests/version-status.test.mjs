import assert from "node:assert/strict";
import { test } from "node:test";
import {
  headingVersion,
  releaseStanding,
  suspensionControl,
  versionBadge,
  versionStatusWords,
} from "../src/version-status.ts";

test("a version's status reads in the words people use", () => {
  assert.equal(versionStatusWords("published"), "Submitted, not active");
  assert.equal(versionStatusWords("active"), "Active");
  assert.equal(versionStatusWords("quarantined"), "Suspended");
});

test("a missing or unrecognised status has no words and keeps the earlier heading label", () => {
  for (const status of [undefined, null, "", "retired", 3, "toString"])
    assert.equal(versionStatusWords(status), null, String(status));
  assert.equal(versionBadge(2), "Published · v2");
  assert.equal(versionBadge(2, "retired"), "Published · v2");
  assert.equal(versionBadge(2, "published"), "Submitted, not active · v2");
  assert.equal(versionBadge(3, "active"), "Active · v3");
  assert.equal(versionBadge(4, "quarantined"), "Suspended · v4");
});

test("only a person who may manage releases is offered suspend or restore", () => {
  assert.equal(suspensionControl(true, "published"), "suspend");
  assert.equal(suspensionControl(true, "active"), "suspend");
  assert.equal(suspensionControl(true, "quarantined"), "restore");
  for (const status of ["published", "active", "quarantined"])
    assert.equal(suspensionControl(false, status), null, status);
  assert.equal(suspensionControl(true, undefined), null);
  assert.equal(suspensionControl(true, "retired"), null);
});

test("the release panel keeps its wording for a version that was submitted and never changed", () => {
  assert.deepEqual(
    releaseStanding({
      status: "published",
      changed_by: null,
      changed_at: null,
    }),
    {
      status: "Submitted, waiting for activation",
      changeLabel: "Activated by",
      change: "Not yet",
      note: null,
    },
  );
  assert.deepEqual(releaseStanding({ status: "published" }).change, "Not yet");
  assert.deepEqual(
    releaseStanding({
      status: "active",
      changed_by: "release-owner",
      changed_at: "2026-12-03T14:09:00Z",
    }),
    {
      status: "Active",
      changeLabel: "Activated by",
      change: "release-owner at 2026-12-03T14:09:00Z",
      note: null,
    },
  );
});

test("the release panel says who suspended or restored a version and what that means", () => {
  const suspended = releaseStanding({
    status: "quarantined",
    changed_by: "release-owner",
    changed_at: "2026-12-03T15:00:00Z",
  });
  assert.equal(suspended.status, "Suspended");
  assert.equal(suspended.changeLabel, "Suspended by");
  assert.equal(suspended.change, "release-owner at 2026-12-03T15:00:00Z");
  assert.match(suspended.note, /New requests are refused/);
  assert.match(suspended.note, /restored and activated again/);

  const restored = releaseStanding({
    status: "published",
    changed_by: "release-owner",
    changed_at: "2026-12-03T15:30:00Z",
  });
  assert.equal(restored.status, "Submitted, not active");
  assert.equal(restored.changeLabel, "Restored by");
  assert.equal(restored.change, "release-owner at 2026-12-03T15:30:00Z");
  assert.match(restored.note, /activated again/);
});

test("the builder heading shows the status in the same words once it is known", () => {
  const release = { version: 2 };
  assert.deepEqual(headingVersion(true, release, "active"), {
    label: "Unsaved draft",
    state: "unsaved",
  });
  assert.deepEqual(headingVersion(false, null, "active"), {
    label: "Draft",
    state: "draft",
  });
  assert.deepEqual(headingVersion(false, release, "published"), {
    label: "Submitted, not active · v2",
    state: "submitted",
  });
  assert.deepEqual(headingVersion(false, release, "active"), {
    label: "Active · v2",
    state: "active",
  });
  assert.deepEqual(headingVersion(false, release, "quarantined"), {
    label: "Suspended · v2",
    state: "suspended",
  });
});

test("the builder heading keeps its earlier label while the status is not known", () => {
  for (const status of [undefined, null, "retired"])
    assert.deepEqual(headingVersion(false, { version: 5 }, status), {
      label: "Published · v5",
      state: "published",
    });
});
