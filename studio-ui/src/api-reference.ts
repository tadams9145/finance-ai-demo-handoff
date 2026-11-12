type JsonObject = Record<string, unknown>;

const methods = [
  "get",
  "post",
  "put",
  "patch",
  "delete",
  "head",
  "options",
  "trace",
];

export type ApiOperation = {
  method: string;
  path: string;
  summary: string;
  description: string;
  searchText: string;
  request: JsonObject;
  responses: JsonObject;
  schemas: JsonObject;
};

function object(value: unknown): JsonObject | undefined {
  return value && typeof value === "object" && !Array.isArray(value)
    ? (value as JsonObject)
    : undefined;
}

function text(value: unknown): string {
  return typeof value === "string" ? value : "";
}

function referencedSchemas(
  operation: JsonObject,
  schemas: JsonObject,
): JsonObject {
  const references = new Map<string, unknown>();
  const pending: unknown[] = [operation];
  const prefix = "#/components/schemas/";
  while (pending.length) {
    const value = pending.pop();
    if (Array.isArray(value)) {
      pending.push(...value);
      continue;
    }
    const record = object(value);
    if (!record) continue;
    const reference = text(record.$ref);
    if (reference.startsWith(prefix)) {
      const name = reference
        .slice(prefix.length)
        .replaceAll("~1", "/")
        .replaceAll("~0", "~");
      if (Object.hasOwn(schemas, name) && !references.has(name)) {
        references.set(name, schemas[name]);
        pending.push(schemas[name]);
      }
    }
    pending.push(...Object.values(record));
  }
  return Object.fromEntries(references);
}

export function readApiReference(value: unknown): ApiOperation[] {
  const document = object(value);
  const paths = object(document?.paths);
  if (!text(document?.openapi).startsWith("3.") || !paths) {
    throw new Error("Invalid OpenAPI document.");
  }
  const schemas = object(object(document?.components)?.schemas) ?? {};
  const operations: ApiOperation[] = [];
  for (const [path, declaration] of Object.entries(paths)) {
    const pathItem = object(declaration);
    if (!path.startsWith("/api/") || !pathItem) continue;
    for (const method of methods) {
      const operation = object(pathItem[method]);
      const responses = object(operation?.responses);
      if (!operation || !responses) continue;
      const summary = text(operation.summary);
      const description = text(operation.description);
      const references = referencedSchemas(operation, schemas);
      operations.push({
        method: method.toUpperCase(),
        path,
        summary,
        description,
        searchText: [
          method,
          path,
          summary,
          description,
          text(operation.operationId),
          ...Object.keys(references),
        ]
          .join(" ")
          .toLowerCase(),
        request: {
          ...(pathItem.parameters
            ? { pathParameters: pathItem.parameters }
            : {}),
          ...(operation.parameters ? { parameters: operation.parameters } : {}),
          ...(operation.requestBody
            ? { requestBody: operation.requestBody }
            : {}),
        },
        responses,
        schemas: references,
      });
    }
  }
  if (!operations.length) throw new Error("No API operations are documented.");
  return operations;
}

export function searchApiReference(
  operations: ApiOperation[],
  query: string,
): ApiOperation[] {
  const terms = query.toLowerCase().trim().split(/\s+/).filter(Boolean);
  return operations.filter((operation) =>
    terms.every((term) => operation.searchText.includes(term)),
  );
}
