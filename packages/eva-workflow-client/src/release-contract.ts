import {
  canonicalJson,
  parseWireJson,
  sha256,
  wireFloat,
} from "./canonical.js";
import { StudioRequestError } from "./errors.js";
import { jsonData, reviewTime } from "./wire.js";
import type {
  Binding,
  FieldSpec,
  Operation,
  Release,
  Step,
  ValueSchema,
  Workflow,
} from "./types.js";

export type ReleaseContract = {
  schema_version: 1;
  release: Release & {
    material: {
      spec: Workflow;
      operations: Record<string, Operation>;
      team: string;
    };
  };
};

export type ReleaseManifest = {
  schema_version: 1;
  workflow_id: string;
  release_id: string;
  release_digest: string;
  release_version: number;
  operation_digests: Record<string, string>;
  generator_version: string;
};

export const releaseIdPattern = /^rel_[a-f0-9]{24}$/;
const namePattern = /^[a-z][a-z0-9_.-]{0,63}$/;
const outputPattern = /^[a-z][a-z0-9_]{0,63}$/;
const timestampPattern =
  /^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?(?:Z|[+-][0-9]{2}:[0-5][0-9])$/;
const maxReleaseBytes = 5 * 1024 * 1024;
const encoder = new TextEncoder();
type Data = Record<string, unknown>;

export function matches(value: unknown, pattern: RegExp): value is string {
  return typeof value === "string" && pattern.exec(value)?.[0] === value;
}

export function invalidRelease(
  message = "Invalid Studio release contract.",
): StudioRequestError {
  return new StudioRequestError(
    message,
    undefined,
    undefined,
    "invalid_response",
    "read_only",
  );
}

function requireValid(condition: unknown): asserts condition {
  if (!condition) throw invalidRelease();
}

function object(value: unknown, keys?: string, optional = ""): Data {
  requireValid(value && typeof value === "object" && !Array.isArray(value));
  const data = value as Data;
  if (keys !== undefined) {
    const required = keys.split(" ");
    const allowed = new Set([
      ...required,
      ...optional.split(" ").filter(Boolean),
    ]);
    requireValid(required.every((key) => Object.hasOwn(data, key)));
    requireValid(Object.keys(data).every((key) => allowed.has(key)));
  }
  return data;
}

function array(value: unknown, max: number, min = 0): unknown[] {
  requireValid(
    Array.isArray(value) && value.length >= min && value.length <= max,
  );
  return value;
}

function integer(
  data: object,
  key: string,
  value: unknown,
  min: number,
  max: number,
): boolean {
  return (
    typeof value === "number" &&
    Number.isSafeInteger(value) &&
    value >= min &&
    value <= max &&
    !wireFloat(data, key)
  );
}

function boundedText(value: unknown, max: number, min = 0): boolean {
  return (
    typeof value === "string" &&
    [...value].length >= min &&
    [...value].length <= max
  );
}

function scalar(value: unknown): boolean {
  return ["string", "number", "boolean"].includes(typeof value);
}

// JSON.parse preserves number tokens through its reviver but cannot detect duplicate keys.
export function parseReleaseJson(source: string): unknown {
  requireValid(
    typeof source === "string" &&
      encoder.encode(source).length <= maxReleaseBytes,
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
    requireValid(depth <= 24 && next);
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

function validDate(value: string): boolean {
  if (
    !matches(value, /^[0-9]{4}-[0-9]{2}-[0-9]{2}$/) ||
    value.startsWith("0000")
  )
    return false;
  const parsed = Date.parse(value);
  return (
    Number.isFinite(parsed) &&
    new Date(parsed).toISOString().slice(0, 10) === value
  );
}

export class PayloadError extends Error {
  constructor(readonly field?: string) {
    super("Payload does not match its declared schema.");
  }
}

function checkValue(
  schema: ValueSchema,
  value: unknown,
  floating: boolean,
  field?: string,
): void {
  if (value === null && schema.nullable) return;
  let valid = false;
  switch (schema.type) {
    case "string":
      valid =
        typeof value === "string" &&
        boundedText(value, 2000) &&
        (schema.format !== "date" || validDate(value)) &&
        (schema.format !== "decimal" ||
          matches(value, /^-?(0|[1-9][0-9]{0,17})\.[0-9]{1,6}$/));
      break;
    case "integer":
      valid = !floating && Number.isSafeInteger(value);
      break;
    case "number":
      valid =
        typeof value === "number" && Math.abs(value) <= Number.MAX_SAFE_INTEGER;
      break;
    case "boolean":
      valid = typeof value === "boolean";
      break;
    case "object":
      checkPayload(schema.properties ?? [], value, field);
      valid = true;
      break;
    case "array":
      valid = Array.isArray(value) && value.length <= (schema.max_items ?? 50);
      if (valid && Array.isArray(value))
        value.forEach((item, index) =>
          checkValue(
            schema.items!,
            item,
            wireFloat(value, String(index)),
            field,
          ),
        );
      break;
  }
  if (!valid || (schema.enum?.length && !schema.enum.includes(value as never)))
    throw new PayloadError(field);
}

function schemaSize(schema: ValueSchema): number {
  return (
    1 +
    (schema.properties ?? []).reduce(
      (count, field) => count + schemaSize(field),
      0,
    ) +
    (schema.items ? schemaSize(schema.items) : 0)
  );
}

export function checkPayload(
  fields: readonly FieldSpec[],
  value: unknown,
  parent?: string,
): void {
  if (!value || typeof value !== "object" || Array.isArray(value))
    throw new PayloadError(parent);
  const data = value as Data;
  const declared = new Map(fields.map((field) => [field.name, field]));
  if (Object.keys(data).some((key) => !declared.has(key)))
    throw new PayloadError(parent);
  for (const field of fields) {
    if (Object.hasOwn(data, field.name))
      checkValue(
        field,
        data[field.name],
        wireFloat(data, field.name),
        parent ?? field.name,
      );
    else if (field.required !== false)
      throw new PayloadError(parent ?? field.name);
  }
  if (
    fields.reduce((count, field) => count + schemaSize(field), 0) > 64 ||
    encoder.encode(canonicalJson(data)).length > 16000
  )
    throw new PayloadError(parent);
}

function fieldList(value: unknown, depth = 0, min = 0): number {
  const names = new Set<unknown>();
  let count = 0;
  for (const field of array(value, 12, min)) {
    const data = object(field);
    requireValid(!names.has(data.name));
    names.add(data.name);
    count += schema(field, depth, true);
  }
  requireValid(count <= 64);
  return count;
}

function schema(value: unknown, depth: number, field: boolean): number {
  requireValid(depth <= 4);
  const data = object(
    value,
    "type nullable enum format properties items max_items" +
      (field ? " name required" : ""),
  );
  if (field)
    requireValid(
      matches(data.name, namePattern) &&
        !["constructor", "prototype"].includes(data.name) &&
        typeof data.required === "boolean",
    );
  const type = data.type;
  requireValid(
    ["string", "number", "integer", "boolean", "object", "array"].includes(
      String(type),
    ) &&
      typeof type === "string" &&
      typeof data.nullable === "boolean",
  );
  requireValid(
    integer(data, "max_items", data.max_items, 1, 50) &&
      (type === "array" || data.max_items === 50),
  );
  requireValid((type === "array") === (data.items !== null));
  requireValid(
    data.format === null ||
      (type === "string" &&
        ["date", "decimal"].includes(data.format as string)),
  );
  const properties = fieldList(data.properties, depth + 1);
  requireValid(type === "object" || properties === 0);
  const choices = array(data.enum, 24);
  requireValid(new Set(choices).size === choices.length);
  if (choices.length) {
    requireValid(type !== "object" && type !== "array");
    choices.forEach((choice, index) => {
      requireValid(scalar(choice));
      checkValue(
        { type, format: data.format } as ValueSchema,
        choice,
        wireFloat(choices, String(index)),
      );
    });
  }
  const count =
    1 +
    properties +
    (data.items === null ? 0 : schema(data.items, depth + 1, false));
  requireValid(count <= 64);
  return count;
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
  const data = object(
    value,
    "schema_version id name description inputs example_input nodes edges",
  );
  requireValid(
    data.id === workflowId &&
      boundedText(data.name, 80, 1) &&
      boundedText(data.description, 400) &&
      integer(data, "schema_version", data.schema_version, 1, 3),
  );
  fieldList(data.inputs);
  const spec = data as unknown as Workflow;
  checkPayload(spec.inputs, spec.example_input);
  if (spec.schema_version === 1) requireValid(legacy(spec.inputs));
  for (const item of array(spec.nodes, 20, 1)) {
    const node = object(
      item,
      "id kind label operation bindings equals position",
      "review",
    );
    requireValid(
      matches(node.id, namePattern) &&
        boundedText(node.label, 60, 1) &&
        ["operation", "condition", "publish", "review"].includes(
          node.kind as string,
        ),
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
      requireValid(spec.schema_version === 3);
      const review = object(
        node.review,
        "expires_after_seconds evidence_max_age_seconds",
      );
      for (const key of Object.keys(review))
        requireValid(integer(review, key, review[key], 60, 86400));
    } else requireValid(node.review === undefined);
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
      condition: "no yes",
      publish: "",
      review: "approved",
    };
    requireValid(ports === requiredPorts[node.kind]);
    const op = node.operation ? operations.get(node.operation) : undefined;
    if (node.kind === "operation") {
      requireValid(op);
      used.add(op.id);
      requireValid(
        op.inputs.every(
          (field) =>
            !field.required || Object.hasOwn(node.bindings, field.name),
        ),
      );
    }
    if (node.kind === "condition")
      requireValid(Object.keys(node.bindings).join() === "value");
    if (node.kind === "review")
      requireValid(nodes.get(edges[0].target)?.kind === "publish");
    const result: FieldSpec[] = [];
    for (const [name, binding] of Object.entries(node.bindings)) {
      requireValid(
        requiredSources.has(binding.source) && outputs.has(binding.source),
      );
      const sourceOperation = nodes.get(binding.source)?.operation;
      if (
        sourceOperation &&
        operations.get(sourceOperation)?.connection === "scripted-model"
      )
        requireValid(node.kind === "review" || node.kind === "publish");
      const field = resolve(outputs.get(binding.source)!, binding);
      if (op) {
        const target = op.inputs.find((field) => field.name === name);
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
    if (node.kind === "condition")
      outputs.set(node.id, fieldMap([{ name: "outcome", type: "string" }]));
  }
  requireValid(used.size === operations.size && publishes.size);
  return { publishes, review };
}

const verified = new WeakMap<ReleaseContract, WorkflowShape>();

function freeze(value: unknown): void {
  if (value && typeof value === "object" && !Object.isFrozen(value)) {
    for (const item of Object.values(value)) freeze(item);
    Object.freeze(value);
  }
}

export function prepareReleaseContract(value: unknown): {
  contract: ReleaseContract;
  shape: WorkflowShape;
} {
  try {
    jsonData(value);
    const envelope = object(value, "schema_version release");
    requireValid(
      integer(envelope, "schema_version", envelope.schema_version, 1, 1),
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
        matches(release.created_at, timestampPattern) &&
        reviewTime(release.created_at) !== undefined,
    );
    const material = object(release.material, "spec operations team");
    requireValid(boundedText(material.team, 128, 1));
    requireValid(
      encoder.encode(canonicalJson(value)).length <= maxReleaseBytes,
    );
    const spec = workflow(material.spec, release.workflow_id);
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
    return await checkReleaseContract(parseReleaseJson(source));
  } catch (error) {
    if (error instanceof StudioRequestError) throw error;
    throw invalidRelease();
  }
}
