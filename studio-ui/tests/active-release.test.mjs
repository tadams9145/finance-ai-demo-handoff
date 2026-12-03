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

test("the list's status selects the active version without a read per release", async () => {
  const versions = [
    { id: "mine-suspended", workflow_id: "pricing", version: 4, status: "quarantined" },
    { id: "mine-candidate", workflow_id: "pricing", version: 3, status: "published" },
    { id: "mine-active", workflow_id: "pricing", version: 2, status: "active" },
    { id: "mine-older", workflow_id: "pricing", version: 1, status: "active" },
    { id: "other", workflow_id: "other", version: 9, status: "active" },
  ];
  const calls = [];
  const api = async (path) => {
    calls.push(path);
    if (path === "/releases") return versions;
    throw new Error(`unexpected read ${path}`);
  };
  assert.equal((await findActiveRelease(api, "pricing")).id, "mine-active");
  assert.deepEqual(calls, ["/releases"]);
});

test("a suspended or submitted version is never selected from the list's status", async () => {
  const api = async () => [
    { id: "suspended", workflow_id: "pricing", version: 2, status: "quarantined" },
    { id: "submitted", workflow_id: "pricing", version: 1, status: "published" },
  ];
  assert.equal(await findActiveRelease(api, "pricing"), null);
});

test("a release listed without a status falls back to its own governance read", async () => {
  const versions = [
    { id: "no-status-candidate", workflow_id: "pricing", version: 3 },
    { id: "listed-suspended", workflow_id: "pricing", version: 2, status: "quarantined" },
    { id: "no-status-active", workflow_id: "pricing", version: 1 },
  ];
  const calls = [];
  const api = async (path) => {
    calls.push(path);
    if (path === "/releases") return versions;
    return { status: path.includes("candidate") ? "published" : "active" };
  };
  assert.equal((await findActiveRelease(api, "pricing")).id, "no-status-active");
  assert.deepEqual(calls, [
    "/releases",
    "/releases/no-status-candidate/governance",
    "/releases/no-status-active/governance",
  ]);
});

test("a release whose governance cannot be read is skipped, and an older active version is still found", async () => {
  const versions = [
    { id: "unverified-newest", workflow_id: "pricing", version: 4 },
    { id: "unverified-older", workflow_id: "pricing", version: 3 },
    { id: "listed-active", workflow_id: "pricing", version: 2, status: "active" },
  ];
  const calls = [];
  const api = async (path) => {
    calls.push(path);
    if (path === "/releases") return versions;
    throw new Error("The governance record could not be verified.");
  };
  assert.equal((await findActiveRelease(api, "pricing")).id, "listed-active");
  assert.deepEqual(calls, [
    "/releases",
    "/releases/unverified-newest/governance",
    "/releases/unverified-older/governance",
  ]);
});

test("after a failed governance read the search goes on to releases that must be read themselves", async () => {
  const versions = [
    { id: "unreadable", workflow_id: "pricing", version: 3 },
    { id: "readable-submitted", workflow_id: "pricing", version: 2 },
    { id: "readable-active", workflow_id: "pricing", version: 1 },
  ];
  const api = async (path) => {
    if (path === "/releases") return versions;
    if (path.includes("unreadable")) throw new Error("unavailable");
    return { status: path.includes("submitted") ? "published" : "active" };
  };
  assert.equal((await findActiveRelease(api, "pricing")).id, "readable-active");
});

test("no version is active when none can be verified", async () => {
  const api = async (path) => {
    if (path === "/releases")
      return [{ id: "unverified", workflow_id: "pricing", version: 1 }];
    throw new Error("unavailable");
  };
  assert.equal(await findActiveRelease(api, "pricing"), null);
});
