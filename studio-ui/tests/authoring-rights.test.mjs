import assert from "node:assert/strict";
import { test } from "node:test";
import { authoringRights } from "../src/authoring-rights.ts";

const analyst = ["read", "author", "publish"];
const developer = ["read", "author", "author_uncertified", "publish", "submit"];
const certified = { certified: true };
const other = { certified: false };

test("an analyst builds the certified type and reads every other workflow", () => {
  assert.deepEqual(authoringRights(analyst, certified), {
    canAuthor: true,
    certifiedOnly: false,
    canStart: true,
    offersBlank: false,
    offersCertified: true,
  });
  assert.deepEqual(authoringRights(analyst, other), {
    canAuthor: false,
    certifiedOnly: true,
    canStart: true,
    offersBlank: false,
    offersCertified: true,
  });
});

test("a developer builds any workflow and may start a blank one", () => {
  for (const workflow of [certified, other, null])
    assert.deepEqual(authoringRights(developer, workflow), {
      canAuthor: true,
      certifiedOnly: false,
      canStart: true,
      offersBlank: true,
      offersCertified: true,
    });
});

test("a session from a server without the new permission is treated as an analyst's", () => {
  const legacy = ["read", "author", "review", "submit"];
  assert.equal(authoringRights(legacy, certified).canAuthor, true);
  assert.equal(authoringRights(legacy, other).canAuthor, false);
  assert.equal(authoringRights(legacy, other).certifiedOnly, true);
  assert.equal(authoringRights(legacy, other).offersBlank, false);
});

test("with no workflow open an author is not told the builder is read-only", () => {
  assert.equal(authoringRights(analyst, null).canAuthor, true);
  assert.equal(authoringRights(analyst, null).certifiedOnly, false);
});

test("a person with neither right cannot author or start a workflow", () => {
  for (const permissions of [
    [],
    ["read"],
    ["read", "review"],
    ["read", "submit"],
  ])
    for (const workflow of [certified, other, null])
      assert.deepEqual(authoringRights(permissions, workflow), {
        canAuthor: false,
        certifiedOnly: false,
        canStart: false,
        offersBlank: false,
        offersCertified: false,
      });
});

test("the wider right alone offers only a blank workflow and does not edit", () => {
  const widerOnly = ["read", "author_uncertified"];
  assert.deepEqual(authoringRights(widerOnly, other), {
    canAuthor: false,
    certifiedOnly: false,
    canStart: true,
    offersBlank: true,
    offersCertified: false,
  });
});
