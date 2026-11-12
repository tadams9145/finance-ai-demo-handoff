/** Render real Studio views with synthetic initial state and no browser or listener. */
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import fs from "node:fs";
import { createRequire } from "node:module";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { build } from "../studio-ui/node_modules/esbuild/lib/main.js";
import typescript from "../studio-ui/node_modules/prettier/plugins/typescript.mjs";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const src = path.join(root, "studio-ui/src");
const read = (name) => fs.readFileSync(path.join(root, name), "utf8");
const stateModule = "eva-apple-polish-offline-state";
const stateKeys = {
  App: [
    "identity",
    "workflows",
    "draft",
    "catalog",
    "loading",
    "busy",
    "error",
    "run",
    "receipt",
    "history",
    "view",
    "search",
    "libraryOpen",
    "inspectorOpen",
    "runOpen",
  ],
  ReviewInbox: [
    "items",
    "selected",
    "loading",
    "fresh",
    "failure",
    "reason",
    "invalid",
    "evidence",
  ],
};

// Substitute just the first render's state arguments in a disposable bundle.
// Component logic, JSX, props, control primitives, and hook ordering are retained.
function seedState(file, component) {
  const source = fs.readFileSync(file, "utf8");
  const ast = typescript.parsers.typescript.parse(source, { filepath: file });
  const substitutions = [];
  const visit = (node) => {
    if (!node?.type) return;
    if (node.type === "VariableDeclarator" && node.id.type === "ArrayPattern") {
      const name = node.id.elements[0]?.name;
      const call = node.init;
      if (
        stateKeys[component].includes(name) &&
        call?.type === "CallExpression" &&
        call.callee.name === "useState"
      ) {
        const [start, end] = call.arguments[0].range;
        substitutions.push({ name, start, end });
      }
    }
    for (const child of Object.values(node)) {
      if (Array.isArray(child)) child.forEach(visit);
      else visit(child);
    }
  };
  visit(ast);
  assert.deepEqual(
    substitutions.map(({ name }) => name).sort(),
    [...stateKeys[component]].sort(),
    `${component} fixture state`,
  );
  let updated = source;
  for (const { name, start, end } of substitutions.sort(
    (a, b) => b.start - a.start,
  )) {
    updated = `${updated.slice(0, start)}fixtureValue("${component}", "${name}", ${updated.slice(start, end)})${updated.slice(end)}`;
  }
  return `import { fixtureValue } from "${stateModule}";\n${updated}`;
}

const temporary = fs.mkdtempSync(path.join(os.tmpdir(), "eva-apple-polish-"));
try {
  const output = path.join(temporary, "render.cjs");
  await build({
    stdin: {
      contents: `
        import { renderToStaticMarkup } from "react-dom/server";
        import App from "./App";
        import { setFixture } from "${stateModule}";
        export function render(fixture) {
          setFixture(fixture);
          try { return renderToStaticMarkup(<App />); }
          finally { setFixture(null); }
        }
      `,
      loader: "tsx",
      resolveDir: src,
    },
    plugins: [
      {
        name: "apple-polish-offline-state",
        setup(builder) {
          builder.onResolve(
            { filter: /^eva-apple-polish-offline-state$/ },
            () => ({ path: stateModule, namespace: "fixture" }),
          );
          builder.onLoad({ filter: /.*/, namespace: "fixture" }, () => ({
            contents: `
          let state;
          export function setFixture(value) { state = value; }
          export function fixtureValue(component, key, fallback) {
            const values = state?.[component];
            return values && Object.hasOwn(values, key) ? values[key] : fallback;
          }
        `,
          }));
          builder.onLoad(
            { filter: /\/(?:App|ReviewInbox)\.tsx$/ },
            ({ path: file }) => ({
              contents: seedState(file, path.basename(file, ".tsx")),
              loader: "tsx",
              resolveDir: path.dirname(file),
            }),
          );
        },
      },
    ],
    alias: { "@": src },
    tsconfig: path.join(root, "studio-ui/tsconfig.json"),
    loader: { ".svg": "dataurl" },
    bundle: true,
    platform: "node",
    format: "cjs",
    outfile: output,
    logLevel: "silent",
  });
  const { render } = createRequire(import.meta.url)(output);
  const { workflows, catalog } = JSON.parse(
    execFileSync(
      path.join(root, ".venv/bin/python"),
      [
        "-B",
        "-c",
        `
import json
from studio_lab.fixtures import operations, review_template, template
timestamp = "2026-11-11T00:00:00Z"
print(json.dumps({
    "workflows": [dict(spec=spec.model_dump(mode="json"), revision=1, saved_at=timestamp) for spec in (template(), review_template())],
    "catalog": [dict(operation=op.model_dump(mode="json"), status="approved") for op in operations()],
}))
  `,
      ],
      { cwd: root, encoding: "utf8" },
    ),
  );
  const { before, after } = JSON.parse(
    read("provenance/milestone2b/approval-demo.json"),
  ).cases[0];
  const author = {
    subject: "author",
    team: "lab",
    permissions: ["read", "author", "submit"],
    fixture_sign_in: true,
  };
  const reviewer = {
    ...author,
    subject: "reviewer",
    permissions: ["read", "review"],
  };
  const initial = {
    identity: author,
    draft: workflows[0],
    workflows,
    catalog,
    loading: false,
  };
  const view = (App = {}, ReviewInbox = {}) =>
    render({ App: { ...initial, ...App }, ReviewInbox });
  const checks = [];
  const check = (name, html, patterns) => {
    for (const pattern of patterns)
      assert(pattern.test(html), `${name}: missing ${pattern}`);
    checks.push(name);
  };
  const disabled = (html, name) => {
    const match = [...html.matchAll(/<button\b([^>]*)>(.*?)<\/button>/gs)].find(
      ([, , body]) => body.replace(/<[^>]*>/g, "").trim() === name,
    );
    assert(match, `Missing button: ${name}`);
    return /\sdisabled=""/.test(match[1]);
  };

  const builder = view();
  check("Builder landmark and named editor controls", builder, [
    /<nav[^>]*aria-label="Workspace views"/,
    /aria-label="Builder"[^>]*aria-current="page"/,
    /aria-label="Visual workflow editor"/,
    /<aside[^>]*aria-labelledby="step-library-heading"/,
    /id="step-library-heading">Step library/,
    /aria-label="Step configuration"/,
    /<label[^>]*for="step-name"[^>]*>Step name/,
    /<input[^>]*id="step-name"/,
    /<textarea[^>]*aria-labelledby="test-run-inputs"/,
    /id="test-run-inputs">Run inputs/,
  ]);
  assert.equal((builder.match(/aria-current="page"/g) ?? []).length, 1);
  check("Builder empty search", view({ search: "no-such-step-fixture" }), [
    /No matching steps/,
  ]);
  check(
    "Builder collapsed panels",
    view({ libraryOpen: false, inspectorOpen: false, runOpen: false }),
    [
      /aria-label="Show step library"[^>]*aria-expanded="false"/,
      /aria-label="Show step inspector"[^>]*aria-expanded="false"/,
      /aria-expanded="false"[^>]*aria-controls="run-panel-content"/,
    ],
  );
  check("Loading workspace", view({ loading: true, draft: null }), [
    /Opening your workspace/,
    /Loading the local workflow catalog/,
  ]);
  check(
    "Unavailable workspace and retry",
    view({ draft: null, error: "The local server is unavailable." }),
    [
      /Workspace unavailable/,
      /role="alert"[^>]*>The local server is unavailable\./,
      /Try again/,
    ],
  );
  check("Empty run history", view({ view: "history" }), [
    /data-view="history"/,
    /No runs yet/,
  ]);
  check(
    "API and SDK inputs and keyboard-reachable definition",
    view({ view: "contract" }),
    [
      /data-view="contract"/,
      /aria-label="Saved workflows"/,
      /Import workflow/,
      /<pre[^>]*tabindex="0"[^>]*aria-label="Workflow definition JSON"/,
    ],
  );
  check("Empty Review inbox", view({ view: "reviews" }, { loading: false }), [
    /No review packets yet/,
  ]);
  check("Loading Review inbox", view({ view: "reviews" }), [
    /role="status"[^>]*>Loading review packets/,
  ]);

  const pending = structuredClone(before.review);
  pending.packet.expires_at = "2099-01-01T00:00:00Z";
  const longProposal =
    "LongSyntheticIdentifier".repeat(10) + " <retained value>";
  pending.packet.fields.long_fixture = { value: longProposal };
  pending.packet.origins.long_fixture = "caller";
  const packet = {
    items: [pending],
    selected: pending.packet.id,
    loading: false,
    fresh: true,
    evidence: before.trace[0],
  };
  const reviewerPacket = view({ view: "reviews", identity: reviewer }, packet);
  check(
    "Pending exact proposal, full digests and focusable JSON",
    reviewerPacket,
    [
      /Exact proposal/,
      /<pre[^>]*tabindex="0"[^>]*aria-label="long_fixture proposed value"/,
      /<pre[^>]*tabindex="0"[^>]*aria-label="Source receipt JSON"/,
      /Decision reason/,
      /aria-required="true"/,
      new RegExp(pending.packet_digest),
      new RegExp(pending.packet.release_digest),
      new RegExp(
        longProposal.replace("<retained value>", "&lt;retained value&gt;"),
      ),
    ],
  );
  assert(!disabled(reviewerPacket, "Approve packet"));
  const authorPacket = view({ view: "reviews" }, packet);
  assert(disabled(authorPacket, "Approve packet"));
  assert(disabled(authorPacket, "Reject packet"));
  check("Author sees blocked decision actions", authorPacket, [
    /This identity can read packets but cannot decide/,
  ]);
  const reason = "Keep this reason when refresh fails.";
  const failedRefresh = view(
    { view: "reviews", identity: reviewer },
    {
      ...packet,
      fresh: false,
      reason,
      failure: "Reviews could not be refreshed.",
    },
  );
  assert(disabled(failedRefresh, "Approve packet"));
  check(
    "Failed refresh retains review reason and disables decisions",
    failedRefresh,
    [
      /role="alert"[^>]*>Reviews could not be refreshed\./,
      /Refresh this inbox before deciding/,
      /Keep this reason when refresh fails\./,
    ],
  );
  check(
    "Invalid decision reason remains associated with its error",
    view({ view: "reviews", identity: reviewer }, { ...packet, invalid: true }),
    [/aria-invalid="true"/, /Enter a reason before recording a decision/],
  );
  check(
    "Recorded decision remains distinct from execution",
    view(
      { view: "reviews", identity: reviewer },
      { ...packet, items: [after.review] },
    ),
    [
      /tabindex="-1"[^>]*>Approval recorded/,
      /Check run history for the execution outcome/,
    ],
  );
  check(
    "Completed history with verified receipt and provenance",
    view({
      view: "history",
      run: after.run,
      history: [after.run],
      receipt: after.trace.at(-1),
    }),
    [
      /Run completed/,
      /Review approved/,
      /Saved after independent review/,
      /Verified/,
      /Input provenance/,
      /<pre[^>]*tabindex="0"[^>]*aria-label="Receipt output JSON"/,
    ],
  );

  const css = read("studio-ui/src/styles.css");
  for (const query of [
    "prefers-reduced-motion: reduce",
    "prefers-reduced-transparency: reduce",
    "prefers-contrast: more",
    "forced-colors: active",
  ]) {
    assert(css.includes(`@media (${query})`), `Source declares ${query}`);
  }
  assert.match(css, /:focus-visible\s*\{[^}]*outline/);

  const sources = [
    "App.tsx",
    "ReviewInbox.tsx",
    "WorkspaceFrame.tsx",
    "styles.css",
    "tokens.css",
  ];
  console.log(
    JSON.stringify(
      {
        passed: true,
        mode: "Offline React server rendering with seeded synthetic state and stylesheet source assertions",
        checks,
        stylesheetAssertions: [
          "visible focus rule",
          "reduced motion",
          "reduced transparency",
          "increased contrast",
          "forced colors",
        ],
        sources: Object.fromEntries(
          sources.map((file) => [
            file,
            createHash("sha256")
              .update(fs.readFileSync(path.join(src, file)))
              .digest("hex"),
          ]),
        ),
        coverage: {
          browser: false,
          screenshots: false,
          viewportLayout: false,
          computedStyles: false,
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
  fs.rmSync(temporary, { recursive: true, force: true });
}
