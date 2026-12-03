import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import {
  readApiReference,
  searchApiReference,
} from "../studio-ui/src/api-reference.ts";
import { openApiFixture } from "./dx_ui_fixtures.mjs";

const [python = ".venv/bin/python", packagedSpec] = process.argv.slice(2);
const spec = JSON.parse(openApiFixture(python));
if (packagedSpec)
  assert.deepEqual(JSON.parse(await readFile(packagedSpec, "utf8")), spec);
const endpoints = readApiReference(spec);
const methods = /^(get|post|put|patch|delete|head|options|trace)$/;
assert.deepEqual(
  endpoints.map(({ method, path }) => `${method} ${path}`).sort(),
  Object.entries(spec.paths)
    .flatMap(([path, pathItem]) =>
      Object.keys(pathItem)
        .filter((method) => methods.test(method))
        .map((method) => `${method.toUpperCase()} ${path}`),
    )
    .sort(),
);

const [contract, ...otherContracts] = searchApiReference(
  endpoints,
  " GET /contract ",
);
assert.equal(otherContracts.length, 0);
assert.equal(contract.path, "/api/releases/{release_id}/contract");
assert.deepEqual(contract.responses, spec.paths[contract.path].get.responses);
assert.ok(Object.hasOwn(contract.schemas, "ReleaseContract"));
const [submission] = searchApiReference(endpoints, "post /api/submissions");
assert.equal(submission.path, "/api/submissions");
assert.deepEqual(
  submission.request.requestBody,
  spec.paths[submission.path].post.requestBody,
);
assert.ok(searchApiReference(endpoints, "RunRequest").includes(submission));
assert.deepEqual(searchApiReference(endpoints, "not-an-eva-endpoint"), []);
assert.deepEqual(searchApiReference(endpoints, ""), endpoints);

assert.throws(
  () => readApiReference({ openapi: "2.0", paths: spec.paths }),
  /Invalid OpenAPI/,
);
assert.throws(
  () => readApiReference({ openapi: "3.1.0", paths: {} }),
  /No API operations/,
);
console.log(
  `PASS ${endpoints.length} OpenAPI operations, exact schemas, references and local search`,
);
