import assert from "node:assert/strict";
import { mkdtemp, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { integrationArchive } from "../studio-ui/src/integration-archive.ts";
import {
  archiveContents,
  encodedFiles,
  workbenchFixtures,
} from "./dx_ui_fixtures.mjs";

const files = {
  ".gitignore": "__pycache__/\n",
  "README.md": "Synthetic contract · Ω\n\n",
  "nested/example-input.json": '{"checked":true}\r\n',
  "consumer-lock.json": '{"schema_version":1}\n',
  "empty.txt": "",
};
const directory = await mkdtemp(join(tmpdir(), "eva-archive-"));
try {
  const path = join(directory, "project.zip");
  const python = process.argv[2] ?? ".venv/bin/python";
  const { projects } = workbenchFixtures(python);
  for (const fixture of [
    files,
    projects.python.files,
    projects.typescript.files,
  ]) {
    const archive = integrationArchive(fixture);
    assert.deepEqual(integrationArchive(fixture), archive);
    await writeFile(path, archive);
    assert.deepEqual(archiveContents(python, path), encodedFiles(fixture));
  }
  for (const invalid of [
    "/escape",
    "../escape",
    "nested/../escape",
    "C:/escape",
    "dir\\escape",
    "dir//file",
    "dir/LPT1.txt",
    "dir/file.",
  ]) {
    assert.throws(
      () => integrationArchive({ [invalid]: "unsafe" }),
      /invalid file entry/,
    );
  }
  assert.throws(
    () => integrationArchive({ same: "", SAME: "" }),
    /invalid file entry/,
  );
  assert.throws(
    () => integrationArchive({ dir: "", "DIR/nested": "" }),
    /invalid file entry/,
  );
  assert.throws(() => integrationArchive({}), /invalid number/);
  console.log(
    "PASS ZIP integrity, both generated project byte mappings, deterministic output and unsafe path rejection",
  );
} finally {
  await rm(directory, { recursive: true, force: true });
}
