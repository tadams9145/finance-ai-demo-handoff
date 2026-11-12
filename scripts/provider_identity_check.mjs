/** Offline regression for Studio's exact provider identities and data mappings. */
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { build } from "../studio-ui/node_modules/esbuild/lib/main.js";

const root = fileURLToPath(new URL("../", import.meta.url));
const src = path.join(root, "studio-ui/src");
const { spec, operations } = JSON.parse(
  execFileSync(
    path.join(root, ".venv/bin/python"),
    [
      "-B",
      "-c",
      `
import json
from studio_lab.fixtures import operations, template
print(json.dumps({
    "spec": template().model_dump(mode="json"),
    "operations": [op.model_dump(mode="json") for op in operations()],
}))`,
    ],
    { cwd: root, encoding: "utf8" },
  ),
);

const temporary = mkdtempSync(path.join(tmpdir(), "eva-provider-check-"));
try {
  const outfile = path.join(temporary, "check.cjs");
  await build({
    stdin: {
      contents: `
        import { renderToStaticMarkup } from "react-dom/server";
        import { ProviderIcon, ProviderIdentity, resolveProvider } from "./provider-identity";
        export { resolveProvider };
        import { ConnectionDetails, connectionMappings, executionConnectionId } from "./ConnectionDetails";
        export { connectionMappings, executionConnectionId };
        export const renderIcon = (connection) =>
          renderToStaticMarkup(<ProviderIcon connection={connection} />);
        export const renderIdentity = (connection) =>
          renderToStaticMarkup(<ProviderIdentity connection={connection} />);
        export const renderDetails = (props) =>
          renderToStaticMarkup(<ConnectionDetails {...props} />);
      `,
      loader: "tsx",
      resolveDir: src,
    },
    alias: { "@": src },
    tsconfig: path.join(root, "studio-ui/tsconfig.json"),
    loader: { ".svg": "file" },
    bundle: true,
    platform: "node",
    format: "cjs",
    outfile,
  });
  const {
    resolveProvider,
    renderIcon,
    renderIdentity,
    renderDetails,
    connectionMappings,
    executionConnectionId,
  } = createRequire(import.meta.url)(outfile);
  const identities = [
    [
      "azure-function-fixture",
      "Microsoft Azure",
      "Azure Functions",
      "Synthetic fixture",
      "azure-functions",
    ],
    [
      "snowflake-fixture",
      "Snowflake",
      "Snowflake",
      "Synthetic fixture",
      "snowflake",
    ],
    ["scripted-model", "Local", "Scripted model", "Scripted AI", "model"],
    ["synthetic-fixture", "Local", "Synthetic API", "Synthetic fixture", "api"],
  ];
  for (const [id, provider, service, mode, iconKey] of identities) {
    const resolved = resolveProvider(id);
    assert.deepEqual(
      [
        resolved.id,
        resolved.provider,
        resolved.service,
        resolved.mode,
        resolved.iconKey,
      ],
      [id, provider, service, mode, iconKey],
    );
    const html = renderIdentity(id);
    assert(html.includes(`data-connection="${id}"`));
    assert(html.includes(`>${service}</span>`));
    assert(html.includes(`>${mode}</span>`));
  }
  const unknown = renderIdentity("azure-function-fixture-copy");
  assert.match(unknown, />API<\/span>/);
  assert.match(unknown, />Unspecified<\/span>/);
  assert.doesNotMatch(unknown, />Azure Functions<\/span>/);
  for (const id of [
    undefined,
    "",
    "snowflake-fixture-copy",
    "Azure Functions",
    "azure-function-fixture-copy",
    "AZURE-FUNCTION-FIXTURE",
    "unrecognized-connection",
    "__proto__",
    "constructor",
  ]) {
    const {
      id: resolvedId,
      provider,
      service,
      mode,
      iconKey,
    } = resolveProvider(id);
    assert.deepEqual(
      [resolvedId, provider, service, mode, iconKey],
      [id ?? "", "Unspecified", "API", "Unspecified", "api"],
    );
    const html = renderIcon(id);
    assert.match(html, /<svg\b/);
    assert.match(html, /aria-hidden="true"/);
    assert.doesNotMatch(html, /<img\b|data-provider="azure-functions"/);
  }

  for (const iconKey of ["azure-functions", "snowflake"]) {
    const [id] = identities.find((identity) => identity[4] === iconKey);
    const html = renderIcon(id);
    const tag = html.match(/<img\b[^>]*>/)?.[0] ?? "";
    assert.match(tag, new RegExp(`data-provider="${iconKey}"`));
    assert.match(tag, /\balt=""/);
    assert.match(tag, /aria-hidden="true"/);
    const asset = tag.match(/\bsrc="\.\/([^"/]+\.svg)"/)?.[1];
    assert(asset, `${iconKey} uses a bundled relative asset URL`);
    assert(
      asset.startsWith(`${iconKey}-`),
      `${iconKey} uses its corresponding SVG`,
    );
    const svg = readFileSync(path.join(temporary, asset), "utf8");
    assert.match(svg, /<svg\b[^>]*viewBox="[^"]+"/);
    assert.match(svg, /<(?:path|polygon|rect)\b/);
    assert.doesNotMatch(svg, /<(?:script|foreignObject)\b|\b(?:href|src)\s*=/i);
  }
  for (const id of ["scripted-model", "synthetic-fixture"]) {
    const html = renderIcon(id);
    assert.match(html, /<svg\b/);
    assert.match(html, /aria-hidden="true"/);
    assert.doesNotMatch(html, /<img\b/);
  }

  const [serviceCase, customer, model] = operations;
  assert.deepEqual(
    [serviceCase, customer, model].map(
      ({ connection }) => resolveProvider(connection).iconKey,
    ),
    ["azure-functions", "snowflake", "model"],
  );
  const mappingsFor = (source, target) => {
    const edge = spec.edges.find(
      (edge) => edge.source === source && edge.target === target,
    );
    assert(edge, `${source} → ${target} is present in the service fixture`);
    return connectionMappings(
      edge,
      spec.nodes.find((node) => node.id === target),
    );
  };
  assert.deepEqual(mappingsFor("case", "customer"), [
    { input: "customer_id", outputPath: ["customer_id"] },
  ]);
  assert.deepEqual(mappingsFor("customer", "priority"), []);
  assert.deepEqual(mappingsFor("priority", "routine"), []);
  assert.deepEqual(mappingsFor("draft", "publish"), [
    { input: "summary", outputPath: ["summary"] },
  ]);
  const edge = { source: "source", target: "destination", port: "next" };
  assert.notEqual(
    executionConnectionId({ ...edge, source: "a-next-b", target: "c" }),
    executionConnectionId({ ...edge, source: "a", target: "b-next-c" }),
  );
  const nested = {
    id: "destination",
    bindings: {
      mapped: {
        source: "source",
        field: "record",
        path: ["0", "customer.name"],
      },
      unrelated: {
        source: "other",
        field: "record",
        path: ["0", "customer.name"],
      },
      caller: { source: "input", field: "case_id" },
    },
  };
  assert.deepEqual(connectionMappings(edge, nested), [
    { input: "mapped", outputPath: ["record", "0", "customer.name"] },
  ]);
  assert.deepEqual(connectionMappings(edge, undefined), []);
  const nestedDetails = renderDetails({ edge, destination: nested });
  assert.match(
    nestedDetails,
    /record\[&quot;0&quot;\]\[&quot;customer\.name&quot;\]/,
  );
  assert.match(nestedDetails, /> maps to <\/span>/);
  assert.match(nestedDetails, /<code>mapped<\/code>/);
  assert.doesNotMatch(nestedDetails, /<code>(?:unrelated|caller)<\/code>/);

  const caseEdge = spec.edges.find(
    ({ source, target }) => source === "case" && target === "customer",
  );
  const caseDetails = renderDetails({
    edge: caseEdge,
    source: spec.nodes.find(({ id }) => id === "case"),
    destination: spec.nodes.find(({ id }) => id === "customer"),
    sourceConnection: serviceCase.connection,
    destinationConnection: customer.connection,
  });
  for (const expected of [
    ">Read service case</span>",
    ">Read customer context</span>",
    'data-provider="azure-functions"',
    'data-provider="snowflake"',
  ]) {
    assert(
      caseDetails.includes(expected),
      `Connection details contain ${expected}`,
    );
  }
  assert.equal(
    (caseDetails.match(/<code>customer_id<\/code>/g) ?? []).length,
    2,
  );
  assert.match(
    renderDetails({ edge }),
    /No fields are mapped from this source to this destination\./,
  );

  console.log(
    JSON.stringify(
      {
        passed: true,
        mode: "Offline production provider and mapping logic with React server-rendered icon markup and bundled SVG inspection",
        coverage: {
          browser: false,
          viewportLayout: false,
          keyboardInteraction: false,
          axe: false,
          http: false,
        },
      },
      null,
      2,
    ),
  );
} finally {
  rmSync(temporary, { recursive: true, force: true });
}
