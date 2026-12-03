import assert from "node:assert/strict";
import { test } from "node:test";
import { build } from "../node_modules/esbuild/lib/main.js";

const { outputFiles: [module] } = await build({
  entryPoints: [new URL("../src/active-release.ts", import.meta.url).pathname],
  bundle: true, write: false, platform: "node", format: "esm",
});
const { findActiveRelease } = await import(
  `data:text/javascript;base64,${Buffer.from(module.contents).toString("base64")}`
);

test("run selects the newest active version, including after publishing a new candidate", async () => {
  const versions = [
    { id: "mine-active", workflow_id: "pricing", version: 2 },
    { id: "other", workflow_id: "other", version: 9 },
    { id: "mine-older", workflow_id: "pricing", version: 1 },
    { id: "mine-candidate", workflow_id: "pricing", version: 3 },
  ];
  const calls = [];
  const api = async (path) => {
    calls.push(path);
    if (path === "/releases") return versions;
    return { status: path.includes("candidate") ? "published" : "active" };
  };
  assert.equal((await findActiveRelease(api, "pricing")).id, "mine-active");
  assert.deepEqual(calls, ["/releases", "/releases/mine-candidate/governance", "/releases/mine-active/governance"]);
  assert.equal(await findActiveRelease(api, "missing"), null);
});
