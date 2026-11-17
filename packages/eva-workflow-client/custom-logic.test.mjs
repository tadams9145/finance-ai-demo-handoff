import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import test from "node:test";

import {
  bindWorkflow,
  Client,
  compareReleases,
  parseReleaseContract,
  parseWorkflowBundle,
  validateFrozenLogic,
  validateLogicDefinition,
  validateReleaseLock,
} from "./dist/index.js";

// Fixtures are written against the wire contract, including Python float tokens
// for workflow positions and escaped Unicode for content hashes.
function encoded(value) {
  if (typeof value === "string") {
    return JSON.stringify(value).replace(
      /[\x7f-\uffff]/g,
      (code) => "\\u" + code.charCodeAt(0).toString(16).padStart(4, "0"),
    );
  }
  if (Array.isArray(value)) return "[" + value.map(encoded).join(",") + "]";
  if (value && typeof value === "object") {
    return (
      "{" +
      Object.keys(value)
        .sort()
        .map((key) => encoded(key) + ":" + encoded(value[key]))
        .join(",") +
      "}"
    );
  }
  return JSON.stringify(value);
}
function hash(value) {
  return hashText(encoded(value));
}
function hashText(value) {
  return createHash("sha256").update(value).digest("hex");
}
function workflowText(value) {
  return encoded(value).replaceAll(
    '"position":{"x":0,"y":0}',
    '"position":{"x":0.0,"y":0.0}',
  );
}

const ref = (id, name) => ({ id, op: "ref", name });
const contractId = "rel_000000000000000000000000";
const runId = "run_000000000000000000000000";
const logicReceiptId = "rcp_000000000000000000000000";
const publishReceiptId = "rcp_000000000000000000000001";
const time = "2026-11-17T12:00:00Z";
const input = { age: 50 };
const fields = { target: 60 };

function definition() {
  return {
    id: "target",
    label: "SLA \u03b1",
    description: "",
    language: "eva.logic/1",
    evaluator: "eva.eval/1",
    profile: "bounded/1",
    inputs: [{ name: "age", type: "integer" }],
    output_fields: [{ name: "target", type: "integer" }],
    constraints: { age: { minimum: 0 } },
    derived: [],
    table: null,
    outputs: {
      target: { id: "value", op: "literal", type: "integer", value: 60 },
    },
    cases: [
      {
        id: "normal",
        inputs: input,
        expect: { kind: "output", outputs: fields },
      },
      {
        id: "missing",
        inputs: {},
        expect: { kind: "input_error", code: "missing_required", field: "age" },
      },
    ],
  };
}
function frozen(rule = definition(), version = 1) {
  return { id: rule.id, version, digest: hash(rule), definition: rule };
}
function workflow(material = frozen()) {
  const { definition: _, ...pin } = material;
  const spec = {
    schema_version: 4,
    id: "ticket",
    name: "Ticket intake",
    description: "",
    inputs: [
      {
        name: "age",
        required: true,
        type: "integer",
        nullable: false,
        enum: [],
        format: null,
        properties: [],
        items: null,
        max_items: 50,
      },
    ],
    example_input: input,
    nodes: [
      {
        id: "calculate",
        kind: "logic",
        label: "Calculate",
        operation: null,
        logic: pin,
        bindings: { age: { source: "input", field: "age", path: [] } },
        equals: null,
        position: { x: 0, y: 0 },
      },
      {
        id: "save",
        kind: "publish",
        label: "Save target",
        operation: null,
        bindings: {
          target: { source: "calculate", field: "target", path: [] },
        },
        equals: null,
        position: { x: 0, y: 0 },
      },
    ],
    edges: [{ source: "calculate", target: "save", port: "next" }],
    logic_definitions: { [pin.digest]: material },
  };
  return spec;
}
function releaseText(spec = workflow(), version = 2) {
  const material = { operations: {}, spec, team: "fixture" };
  return workflowText({
    schema_version: version,
    release: {
      id: contractId,
      workflow_id: spec.id,
      version: 1,
      digest: hashText(workflowText(material)),
      created_at: time,
      material,
    },
  });
}
function bundleText(spec = workflow(), version = 2) {
  const content = { workflow: spec, operations: [], tests: [] };
  return workflowText({
    format: "eva.workflow.bundle",
    version,
    content,
    digest: hashText(workflowText(content)),
  });
}
function stub(handler) {
  const calls = [];
  const client = new Client(async (path, options) => {
    calls.push({ path, ...options });
    const value = await handler(path, options);
    return typeof value === "string"
      ? { status: 200, text: async () => value }
      : { status: 200, json: async () => value };
  });
  return { client, calls };
}

test("strict retained definitions preserve omitted schemas and canonical Unicode", async () => {
  const rule = definition();
  assert.equal(validateLogicDefinition(rule), rule);
  assert.equal(
    await validateFrozenLogic(frozen(rule)).then((item) => item.digest),
    hash(rule),
  );
  const explicit = { ...rule, inputs: [{ ...rule.inputs[0], required: true }] };
  assert.notEqual(hash(explicit), hash(rule));
  await assert.rejects(
    validateFrozenLogic({ ...frozen(rule), definition: explicit }),
    /digest mismatch/,
  );

  const variants = [
    { ...rule, testsPassed: true },
    { ...rule, language: "eva.logic/2" },
    { ...rule, evaluator: "eva.eval/01" },
    {
      ...rule,
      provenance: { source: "\u03b1".repeat(45000), source_digest: hash(rule) },
    },
    { ...rule, outputs: { target: { id: "value", op: "arbitrary" } } },
    {
      ...rule,
      outputs: {
        target: { id: "value", op: "literal", type: "integer", value: true },
      },
    },
    { ...rule, outputs: { target: ref("value", "future") } },
    { ...rule, inputs: [{ name: "unsafe-field" }] },
    {
      ...rule,
      output_fields: [{ name: "target", items: { type: "integer" } }],
    },
    {
      ...rule,
      derived: [{ id: "derived", name: "later", expr: ref("early", "later") }],
    },
    { ...rule, cases: [rule.cases[0], rule.cases[0]] },
    { ...rule, table: { rows: [], otherwise: rule.outputs } },
  ];
  for (const variant of variants)
    assert.throws(
      () => validateLogicDefinition(variant),
      /Invalid Studio logic/,
    );
});

test("depth-16 logic composes inside v2 workflow, and duplicate IDs fail", async () => {
  const rule = definition();
  let expr = { id: "end", op: "literal", type: "boolean", value: true };
  for (let index = 0; index < 15; index++)
    expr = { id: "not-" + index, op: "not", args: [expr] };
  rule.output_fields = [{ name: "target", type: "boolean" }];
  rule.outputs = { target: expr };
  rule.cases = [];
  await assert.doesNotReject(
    parseReleaseContract(releaseText(workflow(frozen(rule)))),
  );
  assert.throws(() =>
    validateLogicDefinition({
      ...rule,
      outputs: { target: { id: "too-deep", op: "not", args: [expr] } },
    }),
  );
  assert.throws(() =>
    validateLogicDefinition({
      ...rule,
      outputs: { target: { id: "not-12", op: "not", args: [expr.args[0]] } },
    }),
  );
});

test("wires reject missing, extra, wrong and edited pins even if outer hashes match", async () => {
  const spec = workflow();
  assert.equal(
    (await parseReleaseContract(releaseText(spec))).schema_version,
    2,
  );
  assert.equal((await parseWorkflowBundle(bundleText(spec))).version, 2);
  await assert.rejects(parseReleaseContract(releaseText(spec, 1)));
  await assert.rejects(parseWorkflowBundle(bundleText(spec, 1)));
  const extra = frozen({ ...definition(), id: "unused" });
  const variants = [
    { ...spec, logic_definitions: {} },
    {
      ...spec,
      logic_definitions: { ...spec.logic_definitions, [extra.digest]: extra },
    },
    {
      ...spec,
      nodes: [
        { ...spec.nodes[0], logic: { ...spec.nodes[0].logic, version: 2 } },
        spec.nodes[1],
      ],
    },
    {
      ...spec,
      logic_definitions: {
        [spec.nodes[0].logic.digest]: {
          ...frozen(),
          definition: { ...definition(), description: "edited" },
        },
      },
    },
    { ...spec, nodes: [{ ...spec.nodes[0], bindings: {} }, spec.nodes[1]] },
  ];
  for (const variant of variants) {
    await assert.rejects(parseReleaseContract(releaseText(variant)));
    await assert.rejects(parseWorkflowBundle(bundleText(variant)));
  }
});

test("v2 lock and compatibility bind exact program and evaluator versions", async () => {
  const retained = frozen({ ...definition(), evaluator: "eva.eval/99" }, 2);
  const source = releaseText(workflow(retained));
  const { release } = await parseReleaseContract(source);
  const manifest = {
    schema_version: 2,
    workflow_id: release.workflow_id,
    release_id: release.id,
    release_digest: release.digest,
    release_version: release.version,
    generator_version: "0.10.0",
    operation_digests: {},
    logic_digests: {
      [retained.digest]: {
        id: retained.id,
        version: retained.version,
        evaluator: retained.definition.evaluator,
        language: retained.definition.language,
        profile: retained.definition.profile,
      },
    },
  };
  assert.deepEqual(
    await validateReleaseLock(encoded(manifest), source),
    manifest,
  );
  await assert.rejects(
    validateReleaseLock({ ...manifest, logic_digests: {} }, source),
  );
  await assert.rejects(
    validateReleaseLock({ ...manifest, schema_version: 1 }, source),
  );
  assert.deepEqual(
    (await compareReleases(releaseText(), source)).changes.map(
      ({ code, path }) => ({ code, path }),
    ),
    [{ code: "logic_changed", path: "/workflow/nodes/calculate/logic" }],
  );
});

test("bound history and trace verify an unavailable evaluator without computing", async () => {
  const material = frozen({ ...definition(), evaluator: "eva.eval/99" });
  const source = releaseText(workflow(material));
  const { release } = await parseReleaseContract(source);
  const run = {
    id: runId,
    release_id: release.id,
    release_digest: release.digest,
    version: release.version,
    workflow_name: release.material.spec.name,
    status: "completed",
    inputs: input,
    steps: [
      {
        sequence: 1,
        node_id: "calculate",
        label: "Calculate",
        status: "completed",
        time,
        receipt_id: logicReceiptId,
      },
      {
        sequence: 2,
        node_id: "save",
        label: "Save target",
        status: "completed",
        time,
        receipt_id: publishReceiptId,
      },
    ],
    receipts: { calculate: logicReceiptId, save: publishReceiptId },
    result: {
      fields,
      origins: { target: "derived" },
      receipt_id: publishReceiptId,
      review: "pending",
    },
    reason: null,
    created_at: time,
    finished_at: time,
  };
  let evaluator = material.definition.evaluator;
  const { client, calls } = stub((path) => {
    if (path === `/api/runs/${runId}`) return run;
    assert.match(path, /\/evidence\/rcp_/);
    const publishing = path.endsWith(publishReceiptId);
    return {
      id: publishing ? publishReceiptId : logicReceiptId,
      run_id: runId,
      node_id: publishing ? "save" : "calculate",
      operation_id: publishing ? "publish" : "logic",
      invocation_id: "inv_fixture",
      release_digest: release.digest,
      request_digest: hash(input),
      content_digest: hash(fields),
      origin: publishing ? "saved_result" : "derived",
      payload: fields,
      lineage: publishing
        ? {
            target: {
              receipt_id: logicReceiptId,
              source: "calculate",
              field: "target",
              value_digest: hash(60),
              origin: "derived",
            },
          }
        : {},
      captured_at: time,
      integrity: "verified",
      ...(!publishing
        ? {
            logic: {
              pin: release.material.spec.nodes[0].logic,
              evaluator,
              explanation: {
                entries: [],
                selected_row: null,
                truncated: false,
              },
            },
          }
        : {}),
    };
  });
  const reopened = bindWorkflow(client, source).reopen(runId);
  assert.deepEqual((await reopened.observe()).fields, fields);
  const trace = await reopened.trace();
  assert.equal(trace.receipts[1].logic.evaluator, evaluator);
  assert.ok(calls.every(({ method }) => method === "GET"));
  evaluator = "eva.eval/1";
  await assert.rejects(reopened.trace(), /pinned definition/);
});

test("logic authoring and separate import qualification use dedicated routes", async () => {
  const material = frozen();
  const saved = {
    id: material.id,
    revision: 1,
    digest: material.digest,
    definition: material.definition,
    visibility: "private",
    workflow_id: "ticket",
    case_reasons: {},
  };
  const spec = workflow(material);
  const workflowDraft = JSON.parse(
    workflowText({ spec, revision: 1, saved_at: time }),
  );
  const { client, calls } = stub((path, { method, body }) => {
    const request = body ? JSON.parse(body) : undefined;
    if (path === "/api/logic/definitions/target" && method === "PUT") {
      assert.equal(request.revision, 0);
      return saved;
    }
    if (path === "/api/logic/definitions/target/test") {
      return {
        revision: 1,
        digest: material.digest,
        evaluator: material.definition.evaluator,
        passed: true,
        cases: [],
        coverage: { rows: [], otherwise: false },
        analysis: {
          status: "proven",
          analyzer: "unique/1",
          issues: [],
          otherwise_reachable: null,
        },
      };
    }
    if (path === "/api/logic/definitions/target/publish") return material;
    if (path === "/api/logic/definitions/target/versions/1") return material;
    if (path === "/api/workflows/ticket/bundle") return bundleText(spec);
    if (path === "/api/logic/import") {
      assert.deepEqual(Object.keys(request), ["document"]);
      assert.equal(request.document.version, 2);
      return workflowDraft;
    }
    if (path === "/api/logic/workflows/ticket/qualify") {
      assert.deepEqual(request, { revision: 1, acknowledgements: {} });
      return [material];
    }
    assert.fail(`Unexpected call: ${path}`);
  });
  assert.deepEqual(
    await client.saveLogicDefinition("target", {
      revision: 0,
      definition: material.definition,
      visibility: "private",
      workflow_id: "ticket",
      case_reasons: {},
    }),
    saved,
  );
  const revision = { revision: 1, digest: material.digest };
  assert.equal(
    (await client.testLogicDefinition("target", { ...revision, cases: [] }))
      .passed,
    true,
  );
  assert.deepEqual(
    await client.publishLogicDefinition("target", revision),
    material,
  );
  assert.deepEqual(await client.getLogicVersion("target", 1), material);
  const bundle = await client.exportBundle("ticket");
  const draft = await client.importBundle(bundle);
  assert.deepEqual(await client.qualifyLogicImport(draft), [material]);
  assert.equal(calls.length, 7);
});

function embedded(spec, suffix, team = "fixture") {
  const material = { spec, operations: {}, team };
  return {
    id: "rel_" + suffix.padStart(24, "0"),
    workflow_id: spec.id,
    version: 1,
    digest: hashText(workflowText(material)),
    material,
    created_at: time,
  };
}

function parent(child) {
  const spec = workflow();
  spec.nodes[0] = {
    id: "calculate",
    label: "Calculate",
    kind: "subworkflow",
    operation: null,
    equals: null,
    position: { x: 0, y: 0 },
    child: { release_id: child.id, release_digest: child.digest },
    bindings: { age: { source: "input", field: "age", path: [] } },
  };
  spec.logic_definitions = {};
  spec.child_releases = { [child.digest]: child };
  return spec;
}

function extensionWorkflow(extension) {
  const spec = workflow();
  const digest = hash(extension);
  spec.logic_definitions = {};
  spec.extensions = { [digest]: extension };
  spec.nodes[0] = {
    id: "calculate",
    label: "Calculate",
    kind: "extension",
    operation: null,
    equals: null,
    position: { x: 0, y: 0 },
    extension: { id: extension.id, version: extension.version, digest },
    bindings: { age: { source: "input", field: "age", path: [] } },
  };
  return spec;
}

function extension() {
  return {
    id: "compute",
    version: 1,
    label: "Compute",
    kind: "wasm_i32",
    effect: "pure",
    inputs: [{ name: "age", type: "integer" }],
    outputs: [{ name: "target", type: "integer" }],
    permissions: [],
    dependencies: [],
    limits: { max_steps: 10, max_bytes: 256, timeout_ms: 100 },
    implementation: {
      // Bounded i32 identity module, one input, one result, export `run`.
      module_base64: Buffer.from(
        "0061736d0100000001060160017f017f030201000707010372756e00000a0601040020000b",
        "hex",
      ).toString("base64"),
      export_name: "run",
    },
  };
}

test("child pins transitively verify release material, versions and typed output", async () => {
  const inner = embedded(workflow(), "2");
  const outer = embedded(parent(inner), "1");
  const spec = parent(outer);
  const source = releaseText(spec);
  const { release } = await parseReleaseContract(source);
  const [child] = Object.values(release.material.spec.child_releases);
  assert.equal(child.id, outer.id);
  await assert.doesNotReject(parseWorkflowBundle(bundleText(spec)));
  const retained = frozen();
  const manifest = {
    schema_version: 2,
    workflow_id: spec.id,
    release_id: release.id,
    release_digest: release.digest,
    release_version: release.version,
    generator_version: "0.10.0",
    operation_digests: {},
    child_digests: { [outer.id]: outer.digest, [inner.id]: inner.digest },
    logic_digests: {
      [retained.digest]: {
        id: retained.id,
        version: retained.version,
        language: retained.definition.language,
        evaluator: retained.definition.evaluator,
        profile: retained.definition.profile,
      },
    },
  };
  assert.deepEqual(await validateReleaseLock(manifest, source), manifest);
  const shallowLock = {
    ...manifest,
    child_digests: { [outer.id]: outer.digest },
  };
  await assert.rejects(validateReleaseLock(shallowLock, source));
  await assert.rejects(
    validateReleaseLock({ ...manifest, logic_digests: {} }, source),
  );
  const retired = frozen({ ...definition(), evaluator: "eva.eval/2" }, 2);
  const upgraded = parent(
    embedded(parent(embedded(workflow(retired), "2")), "1"),
  );
  assert.deepEqual(
    (await compareReleases(source, releaseText(upgraded))).changes.map(
      ({ code }) => code,
    ),
    ["child_changed"],
  );

  const altered = {
    ...outer,
    material: {
      ...outer.material,
      spec: { ...outer.material.spec, description: "tampered" },
    },
  };
  const mismatches = [
    parent(altered),
    parent({ ...outer, id: contractId }),
    parent(embedded(parent(outer), "3", "wrong-team")),
    parent(embedded({ ...workflow(), id: "finance-acr-business-v1" }, "a")),
    { ...spec, child_releases: {} },
    { ...spec, extensions: {} },
    parent(embedded(parent(embedded(parent(outer), "4")), "3")),
  ];
  for (const mismatch of mismatches)
    await assert.rejects(parseReleaseContract(releaseText(mismatch)));
});

test("extensions pin resource and effect declarations through a child manifest", async () => {
  const definition = extension();
  const child = embedded(extensionWorkflow(definition), "3");
  const source = releaseText(parent(child));
  const { release } = await parseReleaseContract(source);
  const digest = hash(definition);
  const manifest = {
    schema_version: 2,
    workflow_id: release.workflow_id,
    release_id: release.id,
    release_digest: release.digest,
    release_version: release.version,
    generator_version: "0.10.0",
    operation_digests: {},
    child_digests: { [child.id]: child.digest },
    logic_digests: {},
    extension_digests: {
      [digest]: {
        id: definition.id,
        version: 1,
        kind: "wasm_i32",
        effect: "pure",
      },
    },
  };
  assert.deepEqual(await validateReleaseLock(manifest, source), manifest);
  await assert.rejects(
    validateReleaseLock({ ...manifest, extension_digests: {} }, source),
  );
  const next = {
    ...definition,
    limits: { ...definition.limits, timeout_ms: 99 },
    version: 2,
  };
  const behavior = await compareReleases(
    releaseText(extensionWorkflow(definition)),
    releaseText(extensionWorkflow(next)),
  );
  assert.equal(behavior.status, "review_required");
  assert.deepEqual(
    behavior.changes.map(({ code }) => code),
    ["extension_changed"],
  );

  for (const variant of [
    { ...definition, effect: "write" },
    { ...definition, permissions: ["synthetic_ledger_write"] },
    { ...definition, dependencies: ["external"] },
    { ...definition, limits: { ...definition.limits, max_bytes: 1 } },
    {
      ...definition,
      implementation: { ...definition.implementation, module_base64: "we?!" },
    },
    {
      ...definition,
      inputs: [{ name: "age", type: "integer", enum: [2 ** 31] }],
    },
  ])
    await assert.rejects(
      parseReleaseContract(releaseText(extensionWorkflow(variant))),
    );

  const substituted = extensionWorkflow(definition);
  substituted.extensions[digest] = { ...definition, label: "Tampered" };
  await assert.rejects(parseReleaseContract(releaseText(substituted)));
});

test("bound children and service intent observation use exact isolated identities", async () => {
  const child = embedded(workflow(), "2");
  const source = releaseText(parent(child));
  const childRunId = "run_000000000000000000000001";
  let childDigest = child.digest;
  const { client, calls } = stub((path, { method, body }) => {
    if (path === `/api/runs/${runId}/children`)
      return [
        {
          node_id: "calculate",
          run_id: childRunId,
          release_id: child.id,
          release_digest: childDigest,
          status: "awaiting_review",
        },
      ];
    const base = `/api/logic/runs/${runId}/reconcile`;
    if (method === "GET") assert.equal(path, base + "?node_id=calculate");
    else {
      assert.equal(path, base);
      assert.deepEqual(JSON.parse(body), { node_id: "calculate" });
    }
    return {
      run_id: runId,
      node_id: "calculate",
      status: "confirmed",
      intent_key: "ext-recorded-key",
    };
  });
  const handle = bindWorkflow(client, source).reopen(runId);
  assert.equal((await handle.getChildren())[0].run_id, childRunId);
  childDigest = hash({ substituted: true });
  await assert.rejects(handle.getChildren(), /pinned release/);
  assert.equal(
    (await client.inspectServiceIntent(runId, "calculate")).intent_key,
    "ext-recorded-key",
  );
  assert.equal(
    (await client.reconcileServiceIntent(runId, "calculate")).status,
    "confirmed",
  );
  assert.deepEqual(
    calls.map(({ method }) => method),
    ["GET", "GET", "GET", "POST"],
  );
});

test("transition reasons use the shared 256 KiB canonical limit", async () => {
  const pin = frozen();
  const draft = JSON.parse(
    workflowText({ spec: workflow(pin), revision: 2, saved_at: time }),
  );
  const reasons = { [pin.digest]: {} };
  let index = 0;
  while (encoded(reasons).length + 6100 < 256 * 1024) {
    reasons[pin.digest][`case-${index++}`] = "é".repeat(1000);
  }
  while (encoded(reasons).length + 1100 < 256 * 1024) {
    reasons[pin.digest][`case-${index++}`] = "r".repeat(1000);
  }
  reasons[pin.digest].last = "r";
  const missing = 256 * 1024 - encoded(reasons).length;
  // Keep individual reasons within 1,000 characters while filling the remainder.
  reasons[pin.digest].last +=
    "é".repeat(Math.floor(missing / 6)) + "r".repeat(missing % 6);
  assert.equal(encoded(reasons).length, 256 * 1024);
  const { client } = stub((path, { method, body }) => {
    assert.equal(path, "/api/logic/workflows/ticket/qualify");
    if (method === "GET") return { revision: 2, comparisons: [] };
    assert.equal(encoded(JSON.parse(body).case_reasons).length, 256 * 1024);
    return [pin];
  });
  assert.deepEqual(await client.logicImportComparisons(draft), {
    revision: 2,
    comparisons: [],
  });
  assert.deepEqual(await client.qualifyLogicImport(draft, {}, reasons), [pin]);
  reasons[pin.digest].last += "r";
  await assert.rejects(client.qualifyLogicImport(draft, {}, reasons));
});
