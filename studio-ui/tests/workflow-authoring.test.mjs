import assert from "node:assert/strict";
import { test } from "node:test";
import { build } from "../node_modules/esbuild/lib/main.js";

const {
  outputFiles: [bundle],
} = await build({
  entryPoints: [
    new URL("../src/workflow-authoring.ts", import.meta.url).pathname,
  ],
  bundle: true,
  platform: "node",
  format: "esm",
  write: false,
});
const {
  authoringWire,
  checkExample,
  formatAuthoringJson,
  inputSchemaVersion,
  missingInputMappings,
  newWorkflow,
  parseAuthoringJson,
  parseInputFields,
  validWorkflowId,
} = await import(
  `data:text/javascript;base64,${Buffer.from(bundle.contents).toString("base64")}`
);
const parseFields = (text) =>
  parseInputFields(parseAuthoringJson(text, "Invalid schema JSON."));

const financeFields = parseFields(`[
  {"name":"acr_id","type":"string"},
  {"name":"revision","type":"integer"},
  {"name":"agreement_id","type":"string"}
]`);

test("new workflow starts with one editable saved-result step and no input assumptions", () => {
  const spec = newWorkflow(
    "finance-acr-review",
    "ACR Finance Review",
    "Synthetic fixture",
  );
  assert.equal(spec.id, "finance-acr-review");
  assert.equal(spec.name, "ACR Finance Review");
  assert.deepEqual(
    spec.nodes.map(({ kind, bindings }) => [kind, bindings]),
    [["publish", {}]],
  );
  assert.deepEqual(spec.edges, []);
  assert.deepEqual(checkExample(spec.inputs, "{}"), {});
  assert.equal(validWorkflowId("Finance Review"), false);
  assert.equal(validWorkflowId("finance-review\n"), false);
});

test("Finance fields require exact identity and an integer revision token", () => {
  const example = '{"acr_id":"ACR-401","revision":1,"agreement_id":"AG-102"}';
  assert.equal(checkExample(financeFields, example).revision, 1);
  for (const value of ["1.0", "1e0", "true", "null", "9007199254740992"]) {
    assert.throws(
      () => checkExample(financeFields, example.replace(":1,", `:${value},`)),
      /revision/,
    );
  }
  assert.throws(
    () => checkExample(financeFields, '{"acr_id":"ACR-401","revision":1}'),
    /agreement_id/,
  );
  assert.throws(
    () =>
      checkExample(
        financeFields,
        example.replace('"revision":1', '"revision":0,"revision":1'),
      ),
    /unique keys/,
  );
  assert.throws(
    () => checkExample(financeFields, example.replace("ACR-401", "\\ud800")),
    /example object/,
  );
  assert.throws(
    () =>
      checkExample(financeFields, example.replace("ACR-401", "a".repeat(2001))),
    /acr_id/,
  );
});

test("rich schema retains v3 and enforces nested options and wire format", () => {
  const fields = parseFields(`[
    {"name":"proposal","type":"object","properties":[
      {"name":"as_of","type":"string","format":"date"},
      {"name":"amounts","type":"array","max_items":2,"items":{"type":"string","format":"decimal"}},
      {"name":"optional_count","type":"number","required":false,"nullable":true}
    ]}
  ]`);
  const text =
    '{"proposal":{"as_of":"2024-02-29","amounts":["-0.01"],"optional_count":1.0}}';
  const example = checkExample(fields, text);
  assert.match(authoringWire(example), /"optional_count":1\.0/);
  assert.match(formatAuthoringJson(example), /"optional_count":1\.0/);
  assert.throws(
    () => checkExample(fields, text.replace("2024", "2023")),
    /proposal/,
  );
  assert.throws(
    () => checkExample(fields, text.replace('"-0.01"', '"0.01","0.02","0.03"')),
    /proposal/,
  );
  assert.throws(
    () => checkExample(fields, text.replace('"-0.01"', '"01.00"')),
    /proposal/,
  );
  assert.equal(inputSchemaVersion(1, fields), 2);
  assert.equal(inputSchemaVersion(3, fields), 3);
  assert.equal(inputSchemaVersion(1, financeFields), 1);
  for (const field of [
    '{"name":"prototype"}',
    '{"name":"test","type":"integer","enum":[1.0]}',
    '{"name":"test","type":"number","enum":[1,1.0]}',
    '{"name":"test","type":"array","items":null}',
    '{"name":"test","type":"array","max_items":5.0,"items":{"type":"boolean"}}',
  ])
    assert.throws(() => parseFields(`[${field}]`));
  const deep = { type: "string" };
  let nested = deep;
  for (let index = 0; index < 5; index++)
    nested = { type: "array", items: nested };
  assert.throws(
    () => parseInputFields([{ name: "too_deep", ...nested }]),
    /four nested levels/,
  );
  assert.throws(
    () =>
      parseInputFields(
        Array.from({ length: 13 }, (_, index) => ({ name: `field_${index}` })),
      ),
    /12 fields/,
  );
});

test("removed and renamed paths surface each conflict without altering the graph", () => {
  const spec = newWorkflow("example", "Example", "");
  spec.nodes[0].bindings = {
    acr: { source: "input", field: "acr_id" },
    revision: { source: "input", field: "metadata", path: ["revision"] },
    agreement: { source: "lookup", field: "agreement_id" },
    alreadyUnmapped: { source: "input", field: "unused" },
  };
  const metadata = {
    name: "metadata",
    type: "object",
    properties: [{ name: "revision", type: "integer" }],
  };
  spec.inputs = [...financeFields, metadata];
  const original = structuredClone(spec);
  assert.deepEqual(missingInputMappings(spec, spec.inputs), []);
  assert.deepEqual(
    missingInputMappings(spec, [{ ...metadata, nullable: true }]),
    [
      "Save result · acr → acr_id",
      "Save result · revision → metadata → revision",
    ],
  );
  assert.deepEqual(spec, original);
});
