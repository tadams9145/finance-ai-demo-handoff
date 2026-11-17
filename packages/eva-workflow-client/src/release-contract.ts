import {
  canonicalJson,
  parseWireJson,
  sha256,
  wireFloat,
} from "./canonical.js";
import {
  array,
  boundedText,
  checkPayload,
  checkValue,
  fieldList,
  integer,
  invalidRelease,
  matches,
  namePattern,
  object,
  outputPattern,
  requireValid,
  scalar,
} from "./schema-wire.js";
import { StudioRequestError } from "./errors.js";
import {
  digestPattern,
  logicPin,
  prepareFrozenLogic,
  verifyFrozenLogicDigest,
} from "./logic-contract.js";
import { logicFieldList } from "./schema-wire.js";
import { isWireTimestamp, jsonData } from "./wire.js";
import type {
  Binding,
  FieldSpec,
  Operation,
  LogicFrozen,
  WorkflowBundle,
  Release,
  Step,
  ValueSchema,
  Workflow,
} from "./types.js";

export type ReleaseContract = {
  schema_version: 1 | 2;
  release: Release & {
    material: {
      spec: Workflow;
      operations: Record<string, Operation>;
      team: string;
    };
  };
};

export type LogicManifestDigest = Pick<LogicFrozen, "id" | "version"> &
  Pick<LogicFrozen["definition"], "evaluator" | "language" | "profile">;

export type ReleaseManifest = {
  schema_version: 1 | 2;
  logic_digests?: Record<string, LogicManifestDigest>;
  workflow_id: string;
  release_id: string;
  release_digest: string;
  release_version: number;
  operation_digests: Record<string, string>;
  generator_version: string;
};

export {
  matches,
  invalidRelease,
  checkPayload,
  PayloadError,
} from "./schema-wire.js";
export const releaseIdPattern = /^rel_[a-f0-9]{24}$/;
const maxReleaseBytes = 5 * 1024 * 1024;
export const maxExtendedReleaseBytes = 8 * 1024 * 1024;
const encoder = new TextEncoder();

// JSON.parse preserves number tokens through its reviver but cannot detect duplicate keys.
export function parseReleaseJson(
  source: string,
  maxBytes = maxReleaseBytes,
  maxDepth = 24,
): unknown {
  requireValid(
    typeof source === "string" && encoder.encode(source).length <= maxBytes,
  );
  const token =
    /"(?:[^"\\\u0000-\u001f]|\\(?:["\\/bfnrt]|u[0-9a-fA-F]{4}))*"|[-+0-9.eE]+|true|false|null|[{}\[\],:]|[ \t\r\n]+/y;
  let next = "";
  function advance(): void {
    do {
      if (token.lastIndex === source.length) {
        next = "";
        return;
      }
      const match = token.exec(source);
      requireValid(match);
      next = match[0];
    } while (/^[ \t\r\n]/.test(next));
  }
  function take(expected: string): void {
    requireValid(next === expected);
    advance();
  }
  function scan(depth: number): void {
    requireValid(depth <= maxDepth && next);
    if (next === "{") {
      const names = new Set<string>();
      advance();
      if (next !== ("}" as string)) {
        do {
          requireValid(next.startsWith('"'));
          const key = JSON.parse(next) as string;
          requireValid(!names.has(key));
          names.add(key);
          advance();
          take(":");
          scan(depth + 1);
          if (next !== ("," as string)) break;
          advance();
        } while (true);
      }
      take("}");
    } else if (next === "[") {
      advance();
      if (next !== ("]" as string)) {
        do {
          scan(depth + 1);
          if (next !== ("," as string)) break;
          advance();
        } while (true);
      }
      take("]");
    } else {
      requireValid(!"}],:".includes(next));
      advance();
    }
  }
  advance();
  scan(0);
  requireValid(!next);
  return parseWireJson(source);
}

export function parseReleaseDocument(source: string): unknown {
  const data = parseReleaseJson(source, maxExtendedReleaseBytes, 64);
  requireValid(
    object(data).schema_version === 2 ||
      encoder.encode(source).length <= maxReleaseBytes,
  );
  return data;
}

function legacy(fields: FieldSpec[]): boolean {
  return fields.every(
    (field) =>
      field.type !== "object" &&
      field.type !== "array" &&
      !field.nullable &&
      field.required &&
      !field.enum?.length &&
      field.format === null,
  );
}

function operation(value: unknown, key: string): Operation {
  const data = object(
    value,
    "schema_version id label description connection inputs outputs example_input fixture_response fixture_cases",
  );
  requireValid(
    data.id === key &&
      matches(key, namePattern) &&
      boundedText(data.label, 60, 1) &&
      boundedText(data.description, 300) &&
      integer(data, "schema_version", data.schema_version, 1, 2),
  );
  requireValid(
    [
      "snowflake-fixture",
      "azure-function-fixture",
      "scripted-model",
      "synthetic-fixture",
    ].includes(data.connection as string) &&
      (data.connection !== "scripted-model" || key === "model.summary.v1"),
  );
  fieldList(data.inputs);
  fieldList(data.outputs, 0, 1);
  const op = data as unknown as Operation;
  checkPayload(op.inputs, data.example_input);
  checkPayload(op.outputs, data.fixture_response);
  const cases = array(data.fixture_cases, 12);
  requireValid(!cases.length || data.connection === "synthetic-fixture");
  if (op.schema_version === 1)
    requireValid(
      legacy([...op.inputs, ...op.outputs]) &&
        data.connection !== "synthetic-fixture",
    );
  const seen = new Set<string>();
  for (const item of cases) {
    const fixture = object(item, "inputs response error");
    checkPayload(op.inputs, fixture.inputs);
    if (fixture.error === null) checkPayload(op.outputs, fixture.response);
    else
      requireValid(
        fixture.response === null &&
          ["fixture_unavailable", "stale_source"].includes(
            fixture.error as string,
          ),
      );
    const identity = canonicalJson(fixture.inputs, false);
    requireValid(!seen.has(identity));
    seen.add(identity);
  }
  return op;
}

function workflow(value: unknown, workflowId: string): Workflow {
  const v4 = object(value).schema_version === 4;
  const data = object(
    value,
    "schema_version id name description inputs example_input nodes edges" +
      (v4 ? " logic_definitions" : ""),
  );
  requireValid(
    data.id === workflowId &&
      boundedText(data.name, 80, 1) &&
      boundedText(data.description, 400) &&
      integer(data, "schema_version", data.schema_version, 1, 4),
  );
  fieldList(data.inputs);
  const spec = data as unknown as Workflow;
  checkPayload(spec.inputs, spec.example_input);
  if (spec.schema_version === 1) requireValid(legacy(spec.inputs));
  const usedLogic = new Set<string>();
  for (const item of array(spec.nodes, 20, 1)) {
    const node = object(
      item,
      "id kind label operation bindings equals position",
      v4 ? "review logic" : "review",
    );
    requireValid(
      matches(node.id, namePattern) &&
        boundedText(node.label, 60, 1) &&
        [
          "operation",
          "condition",
          "publish",
          "review",
          ...(v4 ? ["logic"] : []),
        ].includes(node.kind as string),
    );
    requireValid(
      node.kind === "operation"
        ? matches(node.operation, namePattern)
        : node.operation === null,
    );
    requireValid(
      node.kind === "condition" ? scalar(node.equals) : node.equals === null,
    );
    const position = object(node.position, "x y");
    for (const [key, coordinate] of Object.entries(position))
      requireValid(
        typeof coordinate === "number" &&
          Math.abs(coordinate) <= 10000 &&
          (!Number.isInteger(coordinate) || wireFloat(position, key)),
      );
    if (node.kind === "review") {
      requireValid(spec.schema_version >= 3);
      const review = object(
        node.review,
        "expires_after_seconds evidence_max_age_seconds",
      );
      for (const key of Object.keys(review))
        requireValid(integer(review, key, review[key], 60, 86400));
    } else requireValid(node.review === undefined);
    if (node.kind === "logic") {
      const pin = logicPin(node.logic);
      const frozen = spec.logic_definitions?.[pin.digest];
      requireValid(
        frozen &&
          frozen.digest === pin.digest &&
          frozen.id === pin.id &&
          frozen.version === pin.version,
      );
      usedLogic.add(pin.digest);
    } else requireValid(!Object.hasOwn(node, "logic"));
    const bindings = Object.entries(object(node.bindings));
    requireValid(bindings.length <= 12);
    if (node.kind === "publish" || node.kind === "review")
      requireValid(bindings.length > 0);
    for (const [key, item] of bindings) {
      if (node.kind === "publish" || node.kind === "review")
        requireValid(matches(key, outputPattern));
      const binding = object(item, "source field path");
      requireValid(
        matches(binding.source, namePattern) &&
          matches(binding.field, namePattern),
      );
      requireValid(
        array(binding.path, spec.schema_version === 1 ? 0 : 4).every((part) =>
          matches(part, namePattern),
        ),
      );
    }
  }
  for (const item of array(spec.edges, 30)) {
    const edge = object(item, "source target port");
    requireValid(
      matches(edge.source, namePattern) &&
        matches(edge.target, namePattern) &&
        ["next", "yes", "no", "approved"].includes(edge.port as string),
    );
  }
  if (v4) {
    const pins = Object.entries(object(spec.logic_definitions));
    requireValid(pins.length === usedLogic.size && pins.length <= 20);
    const identities = new Set<string>();
    for (const [key, item] of pins) {
      const frozen = prepareFrozenLogic(item);
      const identity = `${frozen.id}/${frozen.version}`;
      requireValid(
        usedLogic.has(key) &&
          key === frozen.digest &&
          !identities.has(identity),
      );
      identities.add(identity);
    }
  }
  return spec;
}

function fieldMap(fields: FieldSpec[]): Map<string, FieldSpec> {
  return new Map(fields.map((field) => [field.name, field]));
}

function resolve(source: Map<string, FieldSpec>, binding: Binding): FieldSpec {
  let field = source.get(binding.field);
  requireValid(field);
  let required = field.required !== false;
  for (const segment of binding.path ?? []) {
    requireValid(field.type === "object" && !field.nullable);
    field = field.properties?.find((item) => item.name === segment);
    requireValid(field);
    required &&= field.required !== false;
  }
  return { ...field, required };
}

function assignable(source: ValueSchema, target: ValueSchema): boolean {
  if (
    source.type !== target.type ||
    (source.nullable && !target.nullable) ||
    (target.format && target.format !== source.format)
  )
    return false;
  if (
    target.enum?.length &&
    (!source.enum?.length ||
      !source.enum.every((value) => target.enum!.includes(value)))
  )
    return false;
  if (source.type === "array")
    return (
      source.max_items! <= target.max_items! &&
      assignable(source.items!, target.items!)
    );
  if (source.type === "object") {
    const expected = fieldMap(target.properties ?? []);
    const actual = fieldMap(source.properties ?? []);
    return (
      [...actual.keys()].every((key) => expected.has(key)) &&
      [...expected].every(([key, schema]) => {
        const field = actual.get(key);
        return field
          ? (!schema.required || !!field.required) && assignable(field, schema)
          : !schema.required;
      })
    );
  }
  return true;
}

export type WorkflowShape = {
  publishes: Map<string, FieldSpec[]>;
  review?: Step;
};

function graph(
  spec: Workflow,
  operations: Map<string, Operation>,
): WorkflowShape {
  const nodes = new Map(spec.nodes.map((node) => [node.id, node]));
  requireValid(nodes.size === spec.nodes.length && !nodes.has("input"));
  const parents = new Map(
    spec.nodes.map((node) => [node.id, new Set<string>()]),
  );
  const outgoing = new Map(
    spec.nodes.map((node) => [
      node.id,
      spec.edges.filter((edge) => edge.source === node.id),
    ]),
  );
  for (const edge of spec.edges) {
    requireValid(
      nodes.has(edge.source) &&
        nodes.has(edge.target) &&
        edge.source !== edge.target,
    );
    parents.get(edge.target)!.add(edge.source);
  }
  requireValid(
    [...parents.values()].filter((set) => set.size === 0).length === 1,
  );
  const dominators = new Map<string, Set<string>>();
  const outputs = new Map([["input", fieldMap(spec.inputs)]]);
  const publishes = new Map<string, FieldSpec[]>();
  const reviews = spec.nodes.filter((node) => node.kind === "review");
  requireValid(reviews.length <= 1);
  const review = reviews[0];
  const used = new Set<string>();
  const drafts = new Set<string>();
  const derivedDrafts = new Set<string>();
  while (dominators.size < nodes.size) {
    const node = spec.nodes.find(
      ({ id }) =>
        !dominators.has(id) &&
        [...parents.get(id)!].every((parent) => dominators.has(parent)),
    );
    requireValid(node);
    const before = [...parents.get(node.id)!].map(
      (parent) => new Set([parent, ...dominators.get(parent)!]),
    );
    const requiredSources = new Set(
      before.length
        ? [...before[0]].filter((source) =>
            before.every((set) => set.has(source)),
          )
        : ["input"],
    );
    dominators.set(node.id, requiredSources);
    const edges = outgoing.get(node.id)!;
    const ports = edges
      .map((edge) => edge.port)
      .sort()
      .join(" ");
    const requiredPorts = {
      operation: "next",
      logic: "next",
      condition: "no yes",
      publish: "",
      review: "approved",
    };
    requireValid(ports === requiredPorts[node.kind]);
    const op = node.operation ? operations.get(node.operation) : undefined;
    const logic = node.logic
      ? spec.logic_definitions?.[node.logic.digest]?.definition
      : undefined;
    if (node.kind === "operation") {
      requireValid(op);
      used.add(op.id);
      if (op.connection === "scripted-model") drafts.add(node.id);
    }
    const inputs = logic ? logicFieldList(logic.inputs) : op?.inputs;
    if (inputs)
      requireValid(
        inputs.every(
          (field) =>
            !field.required || Object.hasOwn(node.bindings, field.name),
        ),
      );
    if (node.kind === "condition")
      requireValid(Object.keys(node.bindings).join() === "value");
    if (node.kind === "review")
      requireValid(nodes.get(edges[0].target)?.kind === "publish");
    const result: FieldSpec[] = [];
    for (const [name, binding] of Object.entries(node.bindings)) {
      requireValid(
        requiredSources.has(binding.source) && outputs.has(binding.source),
      );
      const draft = drafts.has(binding.source);
      const derivedDraft = derivedDrafts.has(binding.source);
      if (draft || derivedDraft) {
        requireValid(
          node.kind === "publish" ||
            node.kind === "logic" ||
            (draft && node.kind === "review"),
        );
        if (node.kind === "logic") derivedDrafts.add(node.id);
      }
      const field = resolve(outputs.get(binding.source)!, binding);
      if (inputs) {
        const target = inputs.find((field) => field.name === name);
        requireValid(
          target &&
            (!target.required || field.required) &&
            assignable(field, target),
        );
      }
      if (node.kind === "condition") {
        requireValid(
          field.required &&
            !field.nullable &&
            field.type !== "object" &&
            field.type !== "array",
        );
        checkValue(field, node.equals, wireFloat(node, "equals"));
      }
      result.push({ ...field, name });
    }
    if (node.kind === "publish") {
      if (review)
        requireValid(
          requiredSources.has(review.id) &&
            canonicalJson(node.bindings) === canonicalJson(review.bindings),
        );
      publishes.set(node.id, result);
    }
    if (op) outputs.set(node.id, fieldMap(op.outputs));
    if (logic)
      outputs.set(node.id, fieldMap(logicFieldList(logic.output_fields)));
    if (node.kind === "condition")
      outputs.set(node.id, fieldMap([{ name: "outcome", type: "string" }]));
  }
  requireValid(used.size === operations.size && publishes.size);
  return { publishes, review };
}

const verified = new WeakMap<ReleaseContract, WorkflowShape>();

function freeze(value: unknown): void {
  if (value && typeof value === "object") {
    for (const item of Object.values(value)) freeze(item);
    if (!Object.isFrozen(value)) Object.freeze(value);
  }
}

export function prepareReleaseContract(value: unknown): {
  contract: ReleaseContract;
  shape: WorkflowShape;
} {
  try {
    const v2 =
      Object.getOwnPropertyDescriptor(value ?? {}, "schema_version")?.value ===
      2;
    jsonData(value, 0, v2 ? 64 : 24);
    const envelope = object(value, "schema_version release");
    requireValid(
      integer(envelope, "schema_version", envelope.schema_version, 1, 2),
    );
    const release = object(
      envelope.release,
      "id workflow_id version digest material created_at",
    );
    requireValid(
      matches(release.id, releaseIdPattern) &&
        matches(release.workflow_id, namePattern) &&
        matches(release.digest, /^[a-f0-9]{64}$/) &&
        integer(
          release,
          "version",
          release.version,
          1,
          Number.MAX_SAFE_INTEGER,
        ) &&
        isWireTimestamp(release.created_at),
    );
    const material = object(release.material, "spec operations team");
    requireValid(boundedText(material.team, 128, 1));
    requireValid(
      canonicalJson(value).length <=
        (v2 ? maxExtendedReleaseBytes : maxReleaseBytes),
    );
    const spec = workflow(material.spec, release.workflow_id);
    requireValid(v2 === (spec.schema_version === 4));
    const entries = Object.entries(object(material.operations));
    requireValid(entries.length <= 20);
    const operations = new Map(
      entries.map(([id, item]) => [id, operation(item, id)]),
    );
    const shape = graph(spec, operations);
    return { contract: value as ReleaseContract, shape };
  } catch {
    throw invalidRelease();
  }
}

export async function verifyReleaseContract(
  contract: ReleaseContract,
  shape: WorkflowShape,
): Promise<ReleaseContract> {
  freeze(contract);
  if ((await sha256(contract.release.material)) !== contract.release.digest)
    throw invalidRelease("Studio release material digest mismatch.");
  await verifyWorkflowPins(contract.release.material.spec);
  verified.set(contract, shape);
  return contract;
}

export async function checkReleaseContract(
  value: unknown,
  releaseId?: string,
): Promise<ReleaseContract> {
  const { contract, shape } = prepareReleaseContract(value);
  if (releaseId !== undefined && contract.release.id !== releaseId)
    throw invalidRelease(
      "The Studio release contract did not match the requested release.",
    );
  return verifyReleaseContract(contract, shape);
}

export function getVerifiedShape(contract: ReleaseContract): WorkflowShape {
  const shape = verified.get(contract);
  requireValid(shape);
  return shape;
}

export async function parseReleaseContract(
  source: string,
): Promise<ReleaseContract> {
  try {
    return await checkReleaseContract(parseReleaseDocument(source));
  } catch (error) {
    if (error instanceof StudioRequestError) throw error;
    throw invalidRelease();
  }
}

async function verifyWorkflowPins(spec: Workflow): Promise<void> {
  await Promise.all(
    Object.values(spec.logic_definitions ?? {}).map(verifyFrozenLogicDigest),
  );
}

// V4 authoring accepts omitted workflow defaults. Frozen artifacts are checked
// separately against the complete canonical workflow shape.
export async function validateWorkflowPins(spec: Workflow): Promise<void> {
  requireValid(spec.schema_version === 4);
  const used = new Set<string>();
  const pins = object(spec.logic_definitions);
  for (const node of array(spec.nodes, 20, 1)) {
    const entry = object(node);
    if (entry.kind !== "logic") {
      requireValid(!Object.hasOwn(entry, "logic"));
      continue;
    }
    const pin = logicPin(entry.logic);
    const frozen = prepareFrozenLogic(pins[pin.digest]);
    requireValid(
      frozen.id === pin.id &&
        frozen.version === pin.version &&
        frozen.digest === pin.digest,
    );
    used.add(pin.digest);
  }
  const identities = new Set<string>();
  requireValid(used.size === Object.keys(pins).length);
  for (const digest of used) {
    const frozen = pins[digest] as LogicFrozen;
    const identity = `${frozen.id}/${frozen.version}`;
    requireValid(!identities.has(identity));
    identities.add(identity);
  }
  await verifyWorkflowPins(spec);
}

async function validateBundle(
  value: unknown,
  workflowId?: string,
): Promise<WorkflowBundle> {
  const v2 =
    Object.getOwnPropertyDescriptor(value ?? {}, "version")?.value === 2;
  jsonData(value, 0, v2 ? 64 : 24);
  requireValid(
    canonicalJson(value).length <= (v2 ? maxExtendedReleaseBytes : 65536),
  );
  const envelope = object(value, "format version content digest");
  requireValid(
    envelope.format === "eva.workflow.bundle" &&
      integer(envelope, "version", envelope.version, 1, 2) &&
      matches(envelope.digest, digestPattern),
  );
  const content = object(envelope.content, "workflow operations tests");
  const workflowData = object(content.workflow);
  requireValid(
    matches(workflowData.id, namePattern) &&
      (workflowData.schema_version === 4) === v2 &&
      (workflowId === undefined || workflowId === workflowData.id),
  );
  const spec = workflow(content.workflow, workflowData.id);
  const operations = new Map<string, Operation>();
  for (const item of array(content.operations, 20)) {
    const data = object(item);
    requireValid(matches(data.id, namePattern) && !operations.has(data.id));
    operations.set(data.id, operation(data, data.id));
  }
  graph(spec, operations);
  const scenarios = new Set<string>();
  for (const item of array(content.tests, 12)) {
    const scenario = object(item, "name inputs status expected_fields reason");
    const expected = object(scenario.expected_fields);
    requireValid(
      matches(scenario.name, namePattern) &&
        !scenarios.has(scenario.name) &&
        canonicalJson(expected).length <= 16000,
    );
    scenarios.add(scenario.name);
    const hasResult = Object.keys(expected).length > 0;
    const validOutcome =
      scenario.status === "blocked"
        ? !hasResult &&
          [
            "fixture_unavailable",
            "stale_source",
            "case_unavailable",
            "customer_unavailable",
          ].includes(scenario.reason as string)
        : scenario.reason === null &&
          (scenario.status === "completed"
            ? hasResult
            : scenario.status === "awaiting_review" && !hasResult);
    requireValid(validOutcome);
    checkPayload(spec.inputs, scenario.inputs);
  }
  await verifyWorkflowPins(spec);
  requireValid((await sha256(content)) === envelope.digest);
  return value as WorkflowBundle;
}

export async function validateExtendedBundle(
  value: unknown,
  workflowId?: string,
): Promise<WorkflowBundle> {
  requireValid(object(value).version === 2);
  return validateBundle(value, workflowId);
}

export async function parseWorkflowBundle(
  source: string,
): Promise<WorkflowBundle> {
  try {
    const value = parseReleaseJson(source, maxExtendedReleaseBytes, 64);
    requireValid(
      object(value).version === 2 || encoder.encode(source).length <= 65536,
    );
    return await validateBundle(value);
  } catch {
    throw invalidRelease("Invalid Studio workflow bundle.");
  }
}
