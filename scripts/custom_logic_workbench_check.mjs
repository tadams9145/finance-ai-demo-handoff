import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFile, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { integrationArchive } from "../studio-ui/src/integration-archive.ts";
import { verifyIntegrationProject } from "../studio-ui/src/integration-project.ts";

const [root, evidence] = process.argv.slice(2);
const projects = JSON.parse(await readFile(evidence, "utf8"));
const snippets = {};
for (const [project, record] of Object.entries(projects)) {
  const files = Object.fromEntries(
    await Promise.all(
      Object.keys(record.project_sha256).map(async (name) => {
        const bytes = await readFile(join(root, project, name));
        const actual = createHash("sha256").update(bytes).digest("hex");
        assert.equal(actual, record.project_sha256[name]);
        return [name, bytes.toString("utf8")];
      }),
    ),
  );
  const manifest = JSON.parse(files["consumer-lock.json"]);
  const expected = JSON.parse(files["release-contract.json"]).release;
  const verified = await verifyIntegrationProject({ files, manifest }, expected);
  assert.deepEqual(verified, files);
  await assert.rejects(
    verifyIntegrationProject(
      { files, manifest: { ...manifest, release_digest: "0".repeat(64) } },
      expected,
    ),
  );
  const sourceNames = project.startsWith("python-")
    ? ["worker.py", "workflow.py"]
    : ["worker.mjs", "workflow.ts"];
  snippets[project] = Object.fromEntries(
    sourceNames.map((name) => [
      name,
      createHash("sha256").update(verified[name]).digest("hex"),
    ]),
  );
  assert.deepEqual(
    snippets[project],
    Object.fromEntries(sourceNames.map((name) => [name, record.project_sha256[name]])),
  );
  await writeFile(join(root, project + ".zip"), integrationArchive(verified));
}
console.log(JSON.stringify(snippets));
