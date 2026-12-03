/** Offline rendering of actual RunInspector states; does not replace browser/a11y checks. */
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
import { build } from "../studio-ui/node_modules/esbuild/lib/main.js";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const temporary = fs.mkdtempSync(path.join(os.tmpdir(), "eva-pilot-ui-"));
const evidence = (name) =>
  JSON.parse(
    fs.readFileSync(path.join(root, "provenance/milestone2b", name), "utf8"),
  );
try {
  // Keep the component private in production; expose a renderer only in this
  // disposable bundle. This renders the actual shared component and its controls.
  const source = fs.readFileSync(
    path.join(root, "studio-ui/src/App.tsx"),
    "utf8",
  );
  const output = path.join(temporary, "render.cjs");
  await build({
    stdin: {
      contents: `${source}\nimport { renderToStaticMarkup } from "react-dom/server";\nexport function renderRun(run: Run) { return renderToStaticMarkup(<RunInspector run={run} refresh={() => {}} receipt={null} inspect={() => {}} busy="" />); }`,
      loader: "tsx",
      resolveDir: path.join(root, "studio-ui/src"),
    },
    alias: { "@": path.join(root, "studio-ui/src") },
    tsconfig: path.join(root, "studio-ui/tsconfig.json"),
    loader: { ".svg": "dataurl" },
    bundle: true,
    platform: "node",
    format: "cjs",
    outfile: output,
    logLevel: "silent",
  });
  const { renderRun } = createRequire(import.meta.url)(output);
  const approval = evidence("approval-demo.json");
  const completed = approval.cases[0].after.run;
  const waiting = approval.cases[0].before.run;
  assert.equal(completed.status, "completed");
  assert.equal(waiting.status, "awaiting_review");
  const text = (run) =>
    renderRun(run)
      .replace(/<[^>]+>/g, " ")
      .replace(/\s+/g, " ");
  const approved = text(completed);
  assert.match(approved, /Review approved/);
  assert.match(approved, /Saved after independent review\./);
  assert.doesNotMatch(approved, /Saved for review\./);
  assert.doesNotMatch(approved, /Next step:|Restart recovery requires/);
  const pending = structuredClone(completed);
  pending.result.review = "pending";
  delete pending.approval;
  assert.match(text(pending), /Review pending/);
  assert.match(text(pending), /Saved for review\./);
  const paused = text(waiting);
  assert.match(paused, /Awaiting review/);
  assert.match(paused, /Open Review inbox/);
  assert.match(paused, /No result has been saved yet/);
  assert.doesNotMatch(paused, /Next step:|Restart recovery requires/);
  const expired = structuredClone(waiting);
  expired.status = "blocked";
  expired.approval.status = "expired";
  expired.reason = {
    code: "review_expired",
    message: "The review expired. Start a new run with current evidence.",
  };
  const expiredText = text(expired);
  assert.match(expiredText, /Review expired/);
  assert.doesNotMatch(expiredText, /The decision remains in Review inbox/);
  assert.match(
    expiredText,
    /The proposal and its evidence remain available in Review inbox/,
  );
  assert.match(expiredText, /A blocked run does not have a saved result/);
  const approvedBlocked = structuredClone(waiting);
  approvedBlocked.status = "blocked";
  approvedBlocked.approval.status = "approved";
  approvedBlocked.reason = {
    code: "recovery_limit",
    message: "The continuation reached its recovery limit.",
  };
  const approvedBlockedText = text(approvedBlocked);
  assert.match(approvedBlockedText, /The decision remains in Review inbox/);
  assert.match(
    approvedBlockedText,
    /A blocked run does not have a saved result/,
  );
  const rejected = structuredClone(waiting);
  rejected.status = "rejected";
  rejected.approval.status = "rejected";
  assert.match(
    text(rejected),
    /The reviewer rejected this proposal\. No result was saved\./,
  );
  assert.doesNotMatch(text(rejected), /Next step:|Execution has not finished/);
  const blocked = structuredClone(waiting);
  blocked.status = "blocked";
  blocked.reason = {
    code: "stale_source",
    message: "The synthetic source is stale.",
  };
  assert.match(
    text(blocked),
    /Correct the source condition and start a new run/,
  );
  assert.match(text(blocked), /A blocked run does not have a saved result/);
  assert.doesNotMatch(text(blocked), /Next step:|Execution has not finished/);
  blocked.reason = {
    code: "outcome_unknown",
    message: "The operation outcome is uncertain.",
  };
  assert.match(
    text(blocked),
    /Inspect the retained evidence before starting another run/,
  );
  assert.doesNotMatch(text(blocked), /Correct the source condition/);
  console.log(
    JSON.stringify(
      {
        passed: true,
        mode: "offline React server rendering",
        cases: [
          "approved",
          "legacy pending",
          "awaiting review",
          "expired without a decision",
          "approved with blocked continuation",
          "rejected",
          "stale blocked",
          "unknown outcome",
        ],
        browserCoverage: false,
      },
      null,
      2,
    ),
  );
} finally {
  fs.rmSync(temporary, { recursive: true, force: true });
}
