import { readFileSync } from "node:fs";
import { DatabaseSync } from "node:sqlite";
import { manifest } from "./workflow.ts";

function sorted(value) {
  if (Array.isArray(value)) return value.map(sorted);
  if (value !== null && typeof value === "object") {
    return Object.fromEntries(
      Object.keys(value)
        .sort()
        .map((key) => [key, sorted(value[key])]),
    );
  }
  return value;
}

export class Store {
  constructor(path) {
    this.db = new DatabaseSync(path);
    this.db.exec(
      "PRAGMA busy_timeout = 5000; PRAGMA foreign_keys = ON; PRAGMA synchronous = FULL;",
    );
    this.db.exec(readFileSync(new URL("./store.sql", import.meta.url), "utf8"));
  }

  close() {
    this.db.close();
  }

  read(key) {
    const row = this.db
      .prepare("SELECT * FROM intents WHERE request_key = ?")
      .get(key);
    if (
      row &&
      (row.release_id !== manifest.release_id ||
        row.release_digest !== manifest.release_digest)
    ) {
      throw new Error("This intent belongs to another release.");
    }
    return row;
  }

  claim(key, inputs) {
    const serialized = JSON.stringify(sorted(inputs));
    const inserted = this.db
      .prepare(
        "INSERT INTO intents (request_key, release_id, release_digest, inputs) VALUES (?, ?, ?, ?) ON CONFLICT(request_key) DO NOTHING",
      )
      .run(key, manifest.release_id, manifest.release_digest, serialized);
    const row = this.read(key);
    if (!row || row.inputs !== serialized) {
      throw new Error("The request key already belongs to different inputs.");
    }
    return [row, inserted.changes === 1];
  }

  accept(key, runId) {
    const updated = this.db
      .prepare(
        "UPDATE intents SET run_id = ? WHERE request_key = ? AND (run_id IS NULL OR run_id = ?)",
      )
      .run(runId, key, runId);
    if (updated.changes !== 1)
      throw new Error("Admission disagrees with the saved intent.");
  }

  recordEffect(runId, fields) {
    return (
      this.db
        .prepare(
          "INSERT INTO effects (run_id, fields) VALUES (?, ?) ON CONFLICT(run_id) DO NOTHING",
        )
        .run(runId, JSON.stringify(sorted(fields))).changes === 1
    );
  }
}
