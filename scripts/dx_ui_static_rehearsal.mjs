/** Build a file-based visual rehearsal from the production Studio components. */
import assert from "node:assert/strict";
import { readFile, readdir, writeFile } from "node:fs/promises";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { build } from "../studio-ui/node_modules/esbuild/lib/main.js";
import { responses, workbenchFixtures } from "./dx_ui_fixtures.mjs";

const [builtStudio, output, python = ".venv/bin/python"] =
  process.argv.slice(2);
assert.ok(
  builtStudio && output,
  "Pass the built Studio directory and new output HTML path.",
);
const assets = join(resolve(builtStudio), "assets");
const styles = (await readdir(assets)).filter((name) => name.endsWith(".css"));
assert.equal(styles.length, 1, "Expected one built Studio stylesheet.");
const css = await readFile(join(assets, styles[0]), "utf8");
const axe = (
  await readFile(
    new URL("../studio-ui/node_modules/axe-core/axe.min.js", import.meta.url),
    "utf8",
  )
).replace(/<\/script/gi, "<\\/script");
const fixture = workbenchFixtures(python);
const bundledOpenApi = await readFile(
  join(resolve(builtStudio), "api-docs", "openapi.json"),
  "utf8",
).catch((error) => {
  if (error.code !== "ENOENT") throw error;
  return null;
});
const responseBodies = new Map([
  ...Array.from(responses, ([path, value]) => [path, JSON.stringify(value)]),
  ...fixture.responses,
  ...(bundledOpenApi ? [["/api-docs/openapi.json", bundledOpenApi]] : []),
  [
    `/api/runs/${fixture.acknowledgement.id}`,
    JSON.stringify(fixture.acknowledgement),
  ],
]);
let script = `
  import { createRoot } from "react-dom/client";
  import App from "./src/App";

  const bodies = new Map(${JSON.stringify([...responseBodies])});
  const acknowledgement = ${JSON.stringify(fixture.acknowledgement)};
  const runs = JSON.parse(bodies.get("/api/runs"));
  const requests = new Map();
  let lostAcknowledgement = false;
  let failedReferenceLoad = false;
  const json = (body, status = 200) => new Response(body, {
    status,
    headers: { "Content-Type": "application/json" },
  });
  globalThis.fetch = async (resource, init) => {
    const url = new URL(String(resource), document.baseURI);
    const method = init?.method ?? "GET";
    if (method === "POST" && url.pathname === "/api/submissions") {
      const request = JSON.parse(init.body);
      let accepted = requests.get(request.idempotency_key);
      if (!accepted) {
        accepted = { ...acknowledgement, inputs: request.inputs };
        requests.set(request.idempotency_key, accepted);
        bodies.set("/api/runs", JSON.stringify([accepted, ...runs]));
        bodies.set("/api/runs/" + accepted.id, JSON.stringify(accepted));
      }
      if (!lostAcknowledgement) {
        lostAcknowledgement = true;
        throw new TypeError("Rehearsal lost its first acknowledgement.");
      }
      return json(JSON.stringify(accepted), 202);
    }
    if (method === "GET" && url.pathname === "/api-docs/openapi.json" && bodies.has(url.pathname) && !failedReferenceLoad) {
      failedReferenceLoad = true;
      await new Promise((resolve) => setTimeout(resolve, 1600));
      return json(JSON.stringify({ code: "unavailable" }), 503);
    }
    const body = bodies.get(url.pathname + url.search);
    if (method === "GET" && body !== undefined) return json(body);
    return json(JSON.stringify({ code: "unavailable", message: "This record is unavailable in the visual rehearsal." }), 404);
  };
  if (!location.hash) location.hash = "#/api";
  createRoot(document.getElementById("root")).render(<App />);
`;
const source = fileURLToPath(new URL("../studio-ui/", import.meta.url));
const result = await build({
  stdin: {
    contents: script,
    resolveDir: source,
    sourcefile: "rehearsal.tsx",
    loader: "tsx",
  },
  absWorkingDir: source,
  alias: { "@": join(source, "src") },
  bundle: true,
  define: { "process.env.NODE_ENV": JSON.stringify("production") },
  format: "iife",
  jsx: "automatic",
  loader: { ".svg": "dataurl" },
  minify: true,
  write: false,
});
script = result.outputFiles[0].text.replace(/<\/script/gi, "<\\/script");
assert.ok(
  !css.includes("</style"),
  "Unexpected closing tag in compiled stylesheet.",
);
const appDocument = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:; connect-src 'none'">
<title>EVA Studio visual rehearsal</title>
<style>${css}</style>
</head>
<body><div id="root"></div><script>${axe}</script><script>${script}</script></body>
</html>`;
const frameSource = JSON.stringify(appDocument).replace(
  /<\/script/gi,
  "<\\/script",
);
await writeFile(
  output,
  `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>EVA Studio visual rehearsal</title>
<style>
body { margin: 0; color: #202632; background: #f4f6f9; font: 14px system-ui, sans-serif; }
header { display: flex; flex-wrap: wrap; gap: .75rem; align-items: center; padding: .75rem 1rem; }
p { margin: 0; }
button { font: inherit; padding: .3rem .55rem; cursor: pointer; }
button[aria-pressed="true"] { border-color: #2a60bc; color: #214e95; }
button:focus-visible { outline: 2px solid #2a60bc; outline-offset: 2px; }
#metrics { font: 12px ui-monospace, monospace; }
#a11y-report { padding: .5rem 1rem; }
#a11y-report pre { overflow: auto; max-height: 12rem; }
#stage { overflow: auto; border-top: 1px solid #dce1e8; }
iframe { display: block; width: 1024px; height: calc(100vh - 5.5rem); min-height: 520px; border: 0; }
</style>
</head>
<body>
<header>
<p><strong>Visual rehearsal</strong> · Mocked API</p>
<div aria-label="Studio viewport">
  <button type="button" data-width="1440" aria-pressed="false">Desktop 1440</button>
  <button type="button" data-width="1024" aria-pressed="true">Laptop 1024</button>
  <button type="button" data-width="390" aria-pressed="false">Narrow 390</button>
</div>
<output id="metrics" aria-live="off">Opening Studio…</output>
<button type="button" id="scan" disabled>Run accessibility checks</button>
<output id="a11y-status" role="status"></output>
</header>
<details id="a11y-report" hidden><summary>Accessibility report</summary><pre></pre></details>
<div id="stage"><iframe id="studio" title="EVA Studio visual rehearsal"></iframe></div>
<script>
const frame = document.getElementById("studio");
const metrics = document.getElementById("metrics");
const widths = [...document.querySelectorAll("[data-width]")];
const scan = document.getElementById("scan");
const report = document.getElementById("a11y-report");
const scanStatus = document.getElementById("a11y-status");
function measure() {
  const page = frame.contentDocument;
  const width = frame.contentWindow.innerWidth;
  const overflow = Math.max(0, page.documentElement.scrollWidth - width);
  const focus = page.activeElement;
  const name = focus === page.body ? "Studio body" :
    focus?.getAttribute("aria-label") || focus?.id ||
    focus?.textContent?.trim().slice(0, 60) || "none";
  metrics.textContent = width + "px viewport · " + overflow + "px document overflow · focus " + name;
}
frame.addEventListener("load", () => {
  const page = frame.contentDocument;
  page.addEventListener("focusin", measure);
  page.addEventListener("focusout", () => requestAnimationFrame(measure));
  frame.contentWindow.addEventListener("hashchange", () => requestAnimationFrame(measure));
  frame.contentWindow.addEventListener("resize", measure);
  new ResizeObserver(measure).observe(page.documentElement);
  scan.disabled = !frame.contentWindow.axe;
  measure();
});
for (const button of widths) {
  button.addEventListener("click", () => {
    frame.style.width = button.dataset.width + "px";
    for (const choice of widths) choice.setAttribute("aria-pressed", String(choice === button));
    requestAnimationFrame(measure);
  });
}
scan.addEventListener("click", async () => {
  scan.disabled = true;
  scanStatus.textContent = "Checking the mocked Studio view…";
  try {
    const result = await frame.contentWindow.axe.run(frame.contentDocument, {
      runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa", "best-practice"] },
    });
    scanStatus.textContent = result.violations.length + " rule violations · " +
      result.incomplete.length + " manual-review rules";
    const describe = (rules) => rules.map((rule) => ({
      id: rule.id, impact: rule.impact, targets: rule.nodes.map((node) => node.target),
    }));
    report.querySelector("pre").textContent = JSON.stringify({
      viewport: frame.contentWindow.innerWidth,
      route: frame.contentWindow.location.hash,
      passedRules: result.passes.length,
      violations: describe(result.violations),
      manualReview: describe(result.incomplete),
    }, null, 2);
    report.hidden = false;
  } catch {
    scanStatus.textContent = "Accessibility checks could not run in this preview.";
  } finally {
    scan.disabled = false;
  }
});
frame.srcdoc = ${frameSource};
</script>
</body>
</html>
`,
  { flag: "wx" },
);
console.log(resolve(output));
