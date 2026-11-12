import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";
import { StudioRequestError, StudioWaitTimeout } from "@eva/workflow-client";
import { Store } from "./store.mjs";
import { execute } from "./worker.mjs";
import { manifest } from "./workflow.ts";

const runId = "run_" + "a".repeat(24);
const key = "example-001";
const inputs = JSON.parse(
  readFileSync(new URL("./example-input.json", import.meta.url), "utf8"),
);
const contract = JSON.parse(
  readFileSync(new URL("./release-contract.json", import.meta.url), "utf8"),
);
const requiresReview = contract.release.material.spec.nodes.some(
  (node) => node.kind === "review",
);

test("unknown intent survives restart and effects are recorded once", async () => {
  const directory = mkdtempSync(join(tmpdir(), "eva-worker-test-"));
  const path = join(directory, "worker.sqlite");
  const submissions = [];
  let loseAck = true;
  let state = "awaiting_review";
  let approved = false;
  const workflow = {
    validateInputs: (value) => value,
    async submit(value, { requestKey }) {
      submissions.push([requestKey, value]);
      if (loseAck) throw new StudioRequestError("Fixture lost response.");
      return { id: runId };
    },
    reopen(id) {
      assert.equal(id, runId);
      return {
        async observe() {
          if (state === "waiting") throw new StudioWaitTimeout(runId);
          return {
            state,
            run: {},
            fields: state === "completed" ? { result: "synthetic" } : undefined,
            approved,
          };
        },
      };
    },
  };
  let store = new Store(path);
  try {
    assert.equal(
      (await execute(workflow, store, "submit", key, inputs)).state,
      "unknown",
    );
    const row = store.read(key);
    assert.equal(row.release_id, manifest.release_id);
    assert.equal(row.release_digest, manifest.release_digest);
    assert.deepEqual(JSON.parse(row.inputs), inputs);
    assert.equal(row.run_id, null);
    store.close();
    store = new Store(path);

    assert.equal(
      (await execute(workflow, store, "inspect", key)).state,
      "unknown",
    );
    assert.equal(
      (await execute(workflow, store, "submit", key, inputs)).state,
      "unknown",
    );
    assert.equal(submissions.length, 1);
    await assert.rejects(
      execute(workflow, store, "submit", key, { ...inputs, different: true }),
    );

    loseAck = false;
    assert.equal(
      (await execute(workflow, store, "replay", key)).state,
      "awaiting_review",
    );
    assert.deepEqual(submissions, [
      [key, inputs],
      [key, inputs],
    ]);
    assert.equal(store.read(key).run_id, runId);

    for (const nextState of ["waiting", "rejected", "blocked"]) {
      state = nextState;
      assert.equal(
        (await execute(workflow, store, "consume", key)).state,
        state,
      );
    }

    state = "completed";
    assert.equal(
      (await execute(workflow, store, "inspect", key)).effect_recorded,
      false,
    );
    if (requiresReview) {
      assert.equal(
        (await execute(workflow, store, "consume", key)).effect_recorded,
        false,
      );
    }
    approved = true;
    assert.equal(
      (await execute(workflow, store, "consume", key)).effect_recorded,
      true,
    );
    assert.equal(
      (await execute(workflow, store, "consume", key)).effect_recorded,
      false,
    );
    assert.equal((await execute(workflow, store, "replay", key)).run_id, runId);
    assert.equal(submissions.length, 2);
    assert.equal(
      store.db.prepare("SELECT COUNT(*) AS count FROM effects").get().count,
      1,
    );
  } finally {
    store.close();
    rmSync(directory, { recursive: true, force: true });
  }
});

test("event effects and checkpoints commit together", () => {
  const directory = mkdtempSync(join(tmpdir(), "eva-event-test-"));
  const store = new Store(join(directory, "worker.sqlite"));
  try {
    store.claim(key, inputs);
    store.accept(key, runId);
    const original = store.checkpoint("audit", runId);
    const first = {
      event_id: "event1",
      sequence: 1,
      type: "submitted",
      status: "queued",
    };
    const second = {
      event_id: "event2",
      sequence: 2,
      type: "worker_started",
      status: "running",
    };
    const skipped = {
      event_id: "event4",
      sequence: 4,
      type: "completed",
      status: "completed",
    };
    assert.equal(
      store.recordEventPage("audit", runId, original, [first], "cursor1"),
      1,
    );
    const checkpoint = store.checkpoint("audit", runId);
    assert.throws(() =>
      store.recordEventPage(
        "audit",
        runId,
        checkpoint,
        [second, skipped],
        "cursor4",
      ),
    );
    assert.deepEqual(store.checkpoint("audit", runId), checkpoint);
    assert.equal(
      store.db.prepare("SELECT COUNT(*) AS count FROM event_effects").get()
        .count,
      1,
    );
    assert.equal(
      store.recordEventPage("audit", runId, original, [first], "cursor1"),
      null,
    );
    assert.equal(
      store.reconcileEvents("audit", runId, checkpoint, "running"),
      true,
    );
    assert.equal(
      store.recordEventPage(
        "audit",
        runId,
        original,
        [first, second],
        "cursor2",
      ),
      1,
    );
    assert.equal(
      store.db.prepare("SELECT COUNT(*) AS count FROM event_effects").get()
        .count,
      2,
    );
  } finally {
    store.close();
    rmSync(directory, { recursive: true, force: true });
  }
});
