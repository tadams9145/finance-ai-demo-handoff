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

  checkpoint(consumer, runId) {
    const row = this.db
      .prepare(
        "SELECT cursor, sequence FROM event_checkpoints WHERE consumer = ? AND run_id = ?",
      )
      .get(consumer, runId);
    return [row?.cursor ?? null, row?.sequence ?? null];
  }

  recordEventPage(consumer, runId, previous, events, nextCursor) {
    this.db.exec("BEGIN IMMEDIATE");
    try {
      const [cursor, savedSequence] = this.checkpoint(consumer, runId);
      if (cursor !== previous[0] || savedSequence !== previous[1]) {
        this.db.exec("ROLLBACK");
        return null;
      }
      let count = 0;
      let sequence = savedSequence;
      let lastInPage = null;
      const find = this.db.prepare(
        "SELECT sequence, event_type, status FROM event_effects WHERE consumer = ? AND run_id = ? AND event_id = ?",
      );
      const insert = this.db.prepare(
        "INSERT INTO event_effects VALUES (?, ?, ?, ?, ?, ?)",
      );
      for (const event of events) {
        if (lastInPage !== null && event.sequence !== lastInPage + 1) {
          throw new Error("The event page is not contiguous.");
        }
        lastInPage = event.sequence;
        const prior = find.get(consumer, runId, event.event_id);
        if (prior) {
          if (
            prior.sequence !== event.sequence ||
            prior.event_type !== event.type ||
            prior.status !== event.status
          ) {
            throw new Error("The event ID disagrees with the saved event.");
          }
        } else {
          if (sequence !== null && event.sequence <= sequence) {
            throw new Error("A stale event disagrees with the saved sequence.");
          }
          insert.run(
            consumer,
            runId,
            event.event_id,
            event.sequence,
            event.type,
            event.status,
          );
          count += 1;
        }
        if (sequence === null || event.sequence > sequence) {
          if (sequence !== null && event.sequence !== sequence + 1) {
            throw new Error("The event stream has a gap.");
          }
          sequence = event.sequence;
        }
      }
      if (cursor === null || sequence !== savedSequence) {
        this.db
          .prepare(
            "INSERT INTO event_checkpoints (consumer, run_id, cursor, sequence) VALUES (?, ?, ?, ?) ON CONFLICT (consumer, run_id) DO UPDATE SET cursor = excluded.cursor, sequence = excluded.sequence",
          )
          .run(consumer, runId, nextCursor, sequence);
      }
      this.db.exec("COMMIT");
      return count;
    } catch (error) {
      this.db.exec("ROLLBACK");
      throw error;
    }
  }

  reconcileEvents(consumer, runId, previous, status) {
    return (
      this.db
        .prepare(
          "UPDATE event_checkpoints SET cursor = NULL, sequence = NULL, reconciled_status = ? WHERE consumer = ? AND run_id = ? AND cursor = ? AND sequence IS ?",
        )
        .run(status, consumer, runId, ...previous).changes === 1
    );
  }
}
