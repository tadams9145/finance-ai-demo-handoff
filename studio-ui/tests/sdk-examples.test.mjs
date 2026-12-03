import assert from "node:assert/strict";
import { test } from "node:test";
import { authoringExample } from "../src/sdk-examples.ts";

const draft = {
  spec: { id: "service-brief", name: "Service brief" },
  revision: 3,
  saved_at: "2026-12-03T12:00:00Z",
};
const afterPublish = (code) => {
  const lines = code.split("\n");
  const publish = lines.findIndex((line) => /\.publish\(/.test(line));
  assert.ok(publish > 0, "the example publishes");
  return lines.slice(publish + 1);
};
const comment = { Python: /^\s*#/, TypeScript: /^\s*\/\// };

for (const language of ["Python", "TypeScript"]) {
  test(`the ${language} authoring example says who must activate the version before it runs`, () => {
    const rest = afterPublish(authoringExample(language, draft));
    const notes = rest
      .filter((line) => comment[language].test(line))
      .join(" ")
      .replace(/\s*(#|\/\/)\s*/g, " ");
    assert.match(notes, /cannot run yet/);
    assert.match(notes, /different person/);
    assert.match(notes, /release owner role/);
    assert.match(notes, /activate/);
  });

  test(`the ${language} authoring example never activates the version itself`, () => {
    const executed = authoringExample(language, draft)
      .split("\n")
      .filter((line) => !comment[language].test(line));
    assert.deepEqual(
      executed.filter((line) => /activate\(/.test(line)),
      [],
    );
    // Publishing stays the script's last request.
    const requests = executed
      .join("\n")
      .match(/client\.[a-zA-Z_]+\(/g)
      .map((call) => call.slice(7, -1));
    assert.equal(requests.filter((name) => name !== "close").at(-1), "publish");
  });
}

test("the Python example names the release owner's call; the TypeScript one names none", () => {
  const python = afterPublish(authoringExample("Python", draft)).join("\n");
  assert.match(python, /#.*client\.activate\(release_id\)/);
  // The TypeScript client has no activation call, so the example points to Studio.
  const typescript = authoringExample("TypeScript", draft);
  assert.ok(!/activate\(/.test(typescript));
  assert.match(afterPublish(typescript).join("\n"), /\/\/.*in Studio/);
});
