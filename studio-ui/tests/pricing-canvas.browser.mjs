// S2 browser check: an analyst builds the pricing review from an empty canvas,
// and each forbidden change is refused on its block by the real validator.
// Catalog, blueprint and validation come from the Studio app in-process (FastAPI TestClient,
// no socket): a short Python helper seeds a throwaway store, signs in the
// analyst, registers one draft operation of theirs, and answers one request.
import assert from "node:assert/strict";
import { execFile } from "node:child_process";
import { fileURLToPath } from "node:url";
import { promisify } from "node:util";
import tailwindcss from "@tailwindcss/vite";
import { chromium } from "playwright";
import { build } from "vite";

const fromHere = (path) => fileURLToPath(new URL(path, import.meta.url));
const python =
  process.env.STUDIO_FIXTURE_PYTHON || fromHere("../../.venv/bin/python");
const MINE = "analyst.lookup.v1";
const helper = `
import json, os, pathlib, secrets, sys, tempfile
os.environ["EVA_STORE_MAC_KEY"] = secrets.token_hex(32)  # throwaway store only
os.environ.pop("EVA_STORE_MAC_KEY_FILE", None)
from fastapi.testclient import TestClient
from studio_lab import demo_identities, fixtures
from studio_lab.api import create_app
from studio_lab.runtime import Studio

method, path = sys.argv[1], sys.argv[2]
body = sys.stdin.read() or None
with tempfile.TemporaryDirectory() as folder:
    studio = Studio(pathlib.Path(folder) / "canvas.sqlite")
    try:
        demo_identities.seed_demo(studio, "lab")
        app = create_app(studio)
        with TestClient(app) as client:
            token, session = app.state.sessions.mint("lab", "analyst")
            client.cookies.set("studio_session", token)
            client.headers["x-studio-csrf"] = session["csrf"]
            own = fixtures.operations()[0].model_dump(mode="json")
            own.update(id=${JSON.stringify(MINE)}, label="My price lookup")
            assert client.post("/api/operations", json=own).json()["status"] == "draft"
            response = client.request(
                method, path, content=body, headers={"Content-Type": "application/json"}
            )
            print(json.dumps({"status": response.status_code, "body": response.json()}))
    finally:
        studio.close()
`;
const run = promisify(execFile);
async function server(method, path, body) {
  const child = run(python, ["-c", helper, method, path], {
    cwd: fromHere("../../"),
    encoding: "utf8",
    timeout: 60000,
    maxBuffer: 8 * 1024 * 1024,
  });
  child.child.stdin.end(body ?? "");
  const { stdout } = await child;
  return JSON.parse(stdout);
}
const [{ body: blueprint }, { body: catalog }] = await Promise.all([
  server("GET", "/api/pricing-review/blueprint"),
  server("GET", "/api/catalog"),
]);
assert.equal(
  catalog.find((item) => item.operation.id === MINE).status,
  "draft",
);

const harness = `
import { createElement as h, useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { PricingCanvas } from "/src/PricingCanvas.tsx";
import { NewWorkflowDialog } from "/src/NewWorkflowDialog.tsx";
import "/src/styles.css";

function Harness() {
  const [catalog, setCatalog] = useState(null);
  const [open, setOpen] = useState(true);
  const [started, setStarted] = useState(false);
  const api = useCallback(async (path, method = "GET", body) => {
    const response = await fetch("/api" + path, {
      method,
      headers: { "Content-Type": "application/json" },
      body: body === undefined ? undefined : typeof body === "string" ? body : JSON.stringify(body),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.message || "Request failed.");
    return data;
  }, []);
  useEffect(() => {
    void api("/catalog").then(setCatalog);
  }, [api]);
  return h("main", null,
    h(NewWorkflowDialog, {
      open, busy: false, error: "", onOpenChange: setOpen,
      restoreFocus: () => {},
      onCreate: () => { throw new Error("blank workflow chosen"); },
      onCreatePricing: () => { setOpen(false); setStarted(true); },
    }),
    started && catalog && h(PricingCanvas, {
      api, catalog, editable: true,
      onSave: (spec) => api("/workflows/" + spec.id, "PUT", { spec, revision: 0 }),
    }));
}
createRoot(document.getElementById("root")).render(h(Harness));
`;
const { output } = await build({
  root: fromHere("../"),
  configFile: false,
  plugins: [
    tailwindcss(),
    {
      name: "pricing-harness",
      resolveId: (id) =>
        id === "pricing-harness" ? "\0pricing-harness" : null,
      load: (id) => (id === "\0pricing-harness" ? harness : null),
    },
  ],
  resolve: { alias: { "@": fromHere("../src") } },
  esbuild: { jsx: "automatic" },
  logLevel: "warn",
  build: { write: false, rollupOptions: { input: "pricing-harness" } },
});
const origin = "http://127.0.0.1:45921";
const assets = new Map(output.map((file) => [`/${file.fileName}`, file]));
const tags = output.map((file) =>
  file.fileName.endsWith(".css")
    ? `<link rel="stylesheet" href="/${file.fileName}">`
    : file.type === "chunk" && file.isEntry
      ? `<script type="module" src="/${file.fileName}"></script>`
      : "",
);

const browser = await chromium.launch({
  executablePath: process.env.STUDIO_BROWSER_EXECUTABLE,
  args: [
    "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
    "--proxy-server=http://127.0.0.1:1",
    "--proxy-bypass-list=127.0.0.1",
    "--disable-quic",
  ],
});

try {
  const context = await browser.newContext({
    viewport: { width: 1440, height: 1100 },
    serviceWorkers: "block",
  });
  const unexpected = [];
  const errors = [];
  const validations = [];
  const saves = [];
  await context.routeWebSocket("**/*", (socket) => {
    unexpected.push(`WebSocket ${socket.url()}`);
    socket.close();
  });
  await context.route("**/*", async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const method = request.method();
    if (url.origin === origin && !url.search) {
      if (method === "GET" && url.pathname === "/") {
        return route.fulfill({
          contentType: "text/html",
          body: `<!doctype html><html lang="en"><meta charset="utf-8"><title>Pricing canvas fixture</title>${tags.join("")}<div id="root"></div></html>`,
        });
      }
      const file = assets.get(url.pathname);
      if (method === "GET" && file) {
        return route.fulfill({
          contentType: url.pathname.endsWith(".css")
            ? "text/css"
            : "text/javascript",
          body: file.type === "chunk" ? file.code : file.source,
        });
      }
      if (method === "GET" && url.pathname === "/api/pricing-review/blueprint")
        return route.fulfill({ json: blueprint });
      if (method === "GET" && url.pathname === "/api/catalog")
        return route.fulfill({ json: catalog });
      if (method === "POST" && url.pathname === "/api/validate") {
        const answer = await server("POST", url.pathname, request.postData());
        validations.push({ spec: request.postDataJSON(), ...answer });
        return route.fulfill({ status: answer.status, json: answer.body });
      }
      if (
        method === "PUT" &&
        url.pathname === `/api/workflows/${blueprint.workflow.id}`
      ) {
        saves.push(request.postDataJSON());
        return route.fulfill({
          json: { spec: saves.at(-1).spec, revision: 1 },
        });
      }
    }
    unexpected.push(`${method} ${request.url()}`);
    return route.abort();
  });

  const page = await context.newPage();
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto(origin);

  // The dialog offers the pricing review type and hides the free-form ID.
  const dialog = page.getByRole("dialog", { name: "New workflow" });
  await dialog.getByRole("radio", { name: "Pricing change review" }).check();
  assert.equal(await dialog.getByLabel("Workflow ID").count(), 0);
  await dialog.getByRole("button", { name: "Open pricing canvas" }).click();

  const canvas = page.getByRole("region", { name: "Pricing review canvas" });
  await canvas.getByText("The canvas is empty.").waitFor();
  const palette = canvas.getByRole("complementary", {
    name: "Blocks you can add",
  });
  assert.deepEqual(await palette.getByRole("button").allTextContents(), [
    "Add Condition",
    "Add In-flight check",
    "Add Finance rules",
    "Add AI summary (draft)",
    "Add Review",
    "Add Save result",
    "Add My price lookup",
  ]);
  const paletteText = await palette.innerText();
  for (const hidden of [
    "Custom logic",
    "Subworkflow",
    "extension",
    ".v1",
    "JSON",
  ])
    assert.ok(!paletteText.includes(hidden), hidden);
  assert.match(paletteText, /release owner must approve/);

  await canvas.getByRole("button", { name: "Check with server" }).click();
  await canvas
    .getByRole("alert")
    .getByText("Place at least one block on the canvas")
    .waitFor();
  assert.equal(validations.length, 0);

  const add = (label) =>
    palette.getByRole("button", { name: `Add ${label}` }).click();
  const inspector = canvas.getByRole("complementary", {
    name: "Block settings",
  });
  const label = (role) =>
    blueprint.workflow.nodes.find((n) =>
      role === "summary"
        ? n.operation === "model.summary.v1"
        : role === "rules"
          ? n.operation?.endsWith(".assess.v1")
          : role === "in_flight"
            ? n.operation?.endsWith("opa-in-flight.v1")
            : n.kind === (role === "save" ? "publish" : role),
    ).label;
  const select = (role, nth = 0) =>
    inspector
      .getByRole("button", {
        name: new RegExp(`^${label(role).replace(/[?.]/g, "\\$&")}`),
      })
      .nth(nth)
      .click();
  const connect = async (from, to, port) => {
    await select(from);
    if (port)
      await inspector
        .getByLabel("From", { exact: true })
        .selectOption({ label: port });
    await inspector
      .getByLabel("To", { exact: true })
      .selectOption({ label: label(to) });
    await inspector
      .getByRole("button", { name: "Connect", exact: true })
      .click();
  };
  const disconnect = async (from, to) => {
    await select(from);
    await inspector
      .getByRole("button", { name: `Remove connection to ${label(to)}` })
      .click();
  };
  const remove = async (role, nth = 0) => {
    await select(role, nth);
    await inspector.getByRole("button", { name: "Remove block" }).click();
  };
  const check = async () => {
    const before = validations.length;
    const response = page.waitForResponse((r) =>
      r.url().endsWith("/api/validate"),
    );
    await canvas.getByRole("button", { name: "Check with server" }).click();
    await response;
    await page.waitForFunction(() =>
      [...document.querySelectorAll(".pricing-actions button")].every(
        (b) => !b.disabled,
      ),
    );
    assert.equal(validations.length, before + 1);
    const answer = validations.at(-1);
    assert.equal(answer.status, 200, JSON.stringify(answer.body));
    return { spec: answer.spec, issues: answer.body.issues };
  };
  const accepted = async () => {
    const result = await check();
    assert.deepEqual(result.issues, []);
    await canvas
      .getByText("The server accepted this pricing review.")
      .waitFor();
    assert.equal(await canvas.getByRole("alert").count(), 0);
    return result.spec;
  };
  const idOf = (spec, role, nth = 0) =>
    spec.nodes.filter((n) => n.label === label(role))[nth].id;
  const block = (id) => page.locator(`[data-block-id="${id}"]`);
  // The first issue is the pricing-review refusal, named and placed by the server.
  const refused = async (code, where) => {
    const { spec, issues } = await check();
    const node_id = where && where(spec);
    assert.deepEqual([issues[0].code, issues[0].node_id], [code, node_id]);
    const message = issues[0].message;
    assert.ok(!/block-[0-9a-f]{8}|\.v1\b/.test(message), message);
    if (node_id) {
      await block(node_id).getByText(message).waitFor();
      assert.match(await block(node_id).getAttribute("class"), /is-invalid/);
      await select(
        Object.keys(roleLabels).find(
          (role) =>
            spec.nodes.find((n) => n.id === node_id).label === label(role),
        ),
        spec.nodes
          .filter(
            (n) => n.label === spec.nodes.find((m) => m.id === node_id).label,
          )
          .findIndex((n) => n.id === node_id),
      );
      await inspector.getByRole("alert").getByText(message).waitFor();
    } else {
      await canvas
        .getByRole("alert")
        .filter({ has: page.getByRole("list", { name: "Workflow problems" }) })
        .getByText(message)
        .waitFor();
    }
    return { spec, message };
  };
  const roleLabels = {
    condition: "Condition",
    in_flight: "In-flight check",
    rules: "Finance rules",
    summary: "AI summary (draft)",
    review: "Review",
    save: "Save result",
  };

  for (const role of Object.keys(roleLabels)) await add(roleLabels[role]);
  await connect("condition", "in_flight", "Yes");
  await connect("condition", "rules", "No");
  await connect("in_flight", "rules");
  await connect("rules", "summary");
  await connect("summary", "review");
  await connect("review", "save");
  assert.equal(await page.locator(".react-flow__edge").count(), 6);

  const built = await accepted();
  const blueprintIds = new Set(blueprint.workflow.nodes.map((n) => n.id));
  assert.equal(built.id, blueprint.workflow.id);
  assert.deepEqual(built.inputs, blueprint.workflow.inputs);
  assert.equal(built.nodes.length, 6);
  for (const node of built.nodes) {
    assert.match(node.id, /^block-[0-9a-f]{8}$/);
    assert.ok(!blueprintIds.has(node.id));
  }

  // The AI summary may reach only the Review. Each attempt is refused on it.
  for (const [target, code] of [
    ["rules", "cycle"],
    ["save", "pricing_connection"],
    ["condition", "cycle"],
  ]) {
    await connect("summary", target);
    const { spec, message } = await refused(code, (s) => idOf(s, "summary"));
    assert.equal(
      await canvas.getByText("Changed since the last check").count(),
      0,
    );
    await disconnect("summary", target);
    await canvas.getByText("Changed since the last check").waitFor();
    await accepted();
    assert.equal(
      await block(idOf(spec, "summary")).getByText(message).count(),
      0,
    );
  }

  await add("Review");
  await refused("pricing_block_duplicate", (s) => idOf(s, "review", 1));
  await remove("review", 1);
  await accepted();

  await connect("rules", "condition");
  await refused("cycle", (s) => idOf(s, "rules"));
  await disconnect("rules", "condition");
  await accepted();

  await remove("rules");
  await refused("pricing_block_missing", null);
  await add("Finance rules");
  await connect("condition", "rules", "No");
  await connect("in_flight", "rules");
  await connect("rules", "summary");
  const rebuilt = await accepted();
  const rules = idOf(rebuilt, "rules");
  const review = rebuilt.nodes.find((n) => n.kind === "review");
  assert.ok(Object.values(review.bindings).every((b) => b.source === rules));

  await add("My price lookup");
  {
    const { issues, spec } = await check();
    const mine = spec.nodes.find((n) => n.operation === MINE).id;
    const issue = issues.find((i) => i.code === "operation_unavailable");
    assert.equal(issue.node_id, mine);
    await block(mine).getByText(issue.message).waitFor();
    await inspector.getByRole("button", { name: /^My price lookup/ }).click();
    await inspector.getByRole("alert").getByText(issue.message).waitFor();
    await inspector.getByRole("button", { name: "Remove block" }).click();
  }
  await accepted();

  // Settings are forms, not JSON. The summary's inputs are shown, not offered.
  await select("summary");
  assert.equal(await inspector.locator("select").count(), 1, "only Connect To");
  await inspector.getByText("set by the pricing review").waitFor();
  await select("review");
  await inspector
    .getByText("Evidence older than 30 minutes is refused")
    .waitFor();
  const minutes = inspector.getByLabel("Decision window (minutes)", {
    exact: true,
  });
  assert.deepEqual(
    [await minutes.getAttribute("min"), await minutes.getAttribute("max")],
    ["1", "1440"],
  );
  await minutes.fill("30");
  await inspector
    .getByLabel("Block name", { exact: true })
    .fill("Reviewer decides");
  await inspector.getByRole("button", { name: "Apply settings" }).click();
  await inspector.getByRole("button", { name: /^Reviewer decides/ }).waitFor();
  await inspector.getByLabel("Block name", { exact: true }).fill(" ");
  await inspector.getByRole("button", { name: "Apply settings" }).click();
  await canvas.getByRole("alert").getByText("Enter a block name").waitFor();
  await inspector
    .getByLabel("Block name", { exact: true })
    .fill("Reviewer decides");
  await inspector.getByRole("button", { name: "Apply settings" }).click();
  const final = await accepted();
  const finalReview = final.nodes.find((n) => n.kind === "review");
  assert.equal(finalReview.label, "Reviewer decides");
  assert.equal(finalReview.review.expires_after_seconds, 1800);
  assert.equal(await canvas.getByText("{").count(), 0, "no JSON editor");

  await canvas.getByRole("button", { name: "Save draft" }).click();
  await canvas.getByText("Draft saved.").waitFor();
  assert.deepEqual(saves.at(-1).spec, final);

  // The AI summary is optional: without it the rules lead straight to Review.
  await remove("summary");
  await select("rules");
  await inspector
    .getByLabel("To", { exact: true })
    .selectOption({ label: "Reviewer decides" });
  await inspector.getByRole("button", { name: "Connect", exact: true }).click();
  const withoutAi = await accepted();
  assert.ok(!withoutAi.nodes.some((n) => n.operation === "model.summary.v1"));

  await page.addScriptTag({
    path: fromHere("../node_modules/axe-core/axe.min.js"),
  });
  const violations = await page.evaluate(async () => {
    const result = await window.axe.run(
      {
        include: [
          [".pricing-palette"],
          [".pricing-inspector"],
          [".pricing-toolbar"],
        ],
      },
      { runOnly: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"] },
    );
    return result.violations.map(({ id }) => id);
  });
  assert.deepEqual(violations, []);
  assert.deepEqual(unexpected, []);
  assert.deepEqual(errors, []);
  console.log(
    "PASS analyst builds the pricing review; the real validator refuses each forbidden change on its block",
  );
} finally {
  await browser.close();
}
