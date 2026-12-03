import assert from "node:assert/strict";
import { test } from "node:test";
import {
  deadlineWords,
  readReviewStatus,
  readReviewStatuses,
  refusalWords,
  requesterStatus,
  reviewerStatus,
} from "../src/review-status.ts";

const now = new Date("2026-12-03T12:00:00Z");
const entry = (over = {}) => ({
  review_id: "rev_1",
  run_id: "run_1",
  status: "pending",
  release_status: "active",
  expires_at: "2026-12-03T15:00:00Z",
  evidence_valid_until: "2026-12-03T14:30:00Z",
  decide_by: "2026-12-03T14:30:00Z",
  can_decide: true,
  blocker: null,
  checked_at: "2026-12-03T12:00:00Z",
  ...over,
});
const blocked = (blocker, over = {}) =>
  entry({ can_decide: false, blocker, ...over });

test("a deadline reads as a time today and adds the date on any other day", () => {
  assert.equal(deadlineWords("2026-12-03T14:30:00Z", now, "UTC"), "14:30");
  assert.equal(deadlineWords("2026-12-03T09:05:00Z", now, "UTC"), "09:05");
  assert.equal(
    deadlineWords("2026-12-04T14:30:00Z", now, "UTC"),
    "14:30 on Dec 4",
  );
  assert.equal(
    deadlineWords("2099-01-01T00:00:00Z", now, "UTC"),
    "00:00 on Jan 1, 2099",
  );
});

test("a deadline is shown in the viewer's own time zone", () => {
  assert.equal(
    deadlineWords("2026-12-03T19:30:00Z", now, "America/New_York"),
    "14:30",
  );
  // 03:30 UTC on the 4th is still the evening of the 3rd in New York.
  assert.equal(
    deadlineWords("2026-12-04T03:30:00Z", now, "America/New_York"),
    "22:30",
  );
  assert.equal(
    deadlineWords("2026-12-03T23:30:00Z", now, "Asia/Tokyo"),
    "08:30 on Dec 4",
  );
});

test("a missing or unreadable deadline has no words", () => {
  for (const value of [null, undefined, "", "soon", 5])
    assert.equal(deadlineWords(value, now, "UTC"), null, String(value));
});

test("a reviewer sees when a pending review must be decided", () => {
  assert.deepEqual(reviewerStatus(entry(), now, "UTC"), {
    deadline: "Decide by 14:30",
    blocked: null,
  });
  assert.deepEqual(
    reviewerStatus(entry({ decide_by: "2026-12-05T08:00:00Z" }), now, "UTC"),
    { deadline: "Decide by 08:00 on Dec 5", blocked: null },
  );
  assert.deepEqual(reviewerStatus(entry({ decide_by: null }), now, "UTC"), {
    deadline: null,
    blocked: null,
  });
});

test("a reviewer is told in plain words why a review cannot be decided", () => {
  assert.deepEqual(reviewerStatus(blocked("release_inactive"), now, "UTC"), {
    deadline: "Decide by 14:30",
    blocked:
      "This version was suspended. This request cannot be decided until a release owner restores and activates the version.",
  });
  assert.deepEqual(reviewerStatus(blocked("evidence_stale"), now, "UTC"), {
    deadline: null,
    blocked:
      "The evidence for this request is now too old to approve. The requester must submit it again.",
  });
  assert.deepEqual(
    reviewerStatus(
      blocked("review_expired", { status: "expired" }),
      now,
      "UTC",
    ),
    {
      deadline: null,
      blocked:
        "This review expired. The requester must submit the request again.",
    },
  );
  const settled = reviewerStatus(
    blocked("not_pending", { status: "approved" }),
    now,
    "UTC",
  );
  assert.equal(settled.deadline, null);
  assert.match(settled.blocked, /no longer waiting for a decision/);
});

test("a blocker this screen does not know still blocks, without naming the code", () => {
  for (const blocker of [null, "policy_hold"]) {
    const view = reviewerStatus(blocked(blocker), now, "UTC");
    assert.match(view.blocked, /cannot be decided right now/);
    assert.ok(!view.blocked.includes("policy_hold"));
    assert.equal(view.deadline, null);
  }
});

test("without a status entry nothing is shown and nothing is blocked", () => {
  for (const missing of [null, undefined]) {
    assert.deepEqual(reviewerStatus(missing, now, "UTC"), {
      deadline: null,
      blocked: null,
    });
    assert.deepEqual(requesterStatus(missing, now, "UTC"), {
      deadline: null,
      blocked: null,
      startNew: false,
    });
  }
});

test("a decided review shows no deadline", () => {
  for (const status of ["approved", "rejected", "expired"])
    assert.equal(
      reviewerStatus(entry({ status }), now, "UTC").deadline,
      null,
      status,
    );
});

test("a requester sees the deadline, and what to do once it cannot be decided", () => {
  assert.deepEqual(requesterStatus(entry(), now, "UTC"), {
    deadline: "A reviewer must decide by 14:30.",
    blocked: null,
    startNew: false,
  });
  const stale = requesterStatus(blocked("evidence_stale"), now, "UTC");
  assert.equal(stale.deadline, null);
  assert.equal(stale.startNew, true);
  assert.match(stale.blocked, /too old/);
  assert.match(stale.blocked, /can no longer be approved/);
  assert.match(stale.blocked, /Start a new request/);
  const expired = requesterStatus(blocked("review_expired"), now, "UTC");
  assert.equal(expired.startNew, true);
  assert.match(expired.blocked, /expired/);
  assert.match(expired.blocked, /can no longer be approved/);
  assert.match(expired.blocked, /Start a new request/);
  const held = requesterStatus(blocked("release_inactive"), now, "UTC");
  assert.equal(held.startNew, false);
  assert.equal(held.deadline, "A reviewer must decide by 14:30.");
  assert.match(held.blocked, /version was suspended/);
  assert.match(held.blocked, /on hold until a release owner restores/);
  assert.deepEqual(
    requesterStatus(blocked("not_pending", { status: "approved" }), now, "UTC"),
    { deadline: null, blocked: null, startNew: false },
  );
});

test("a refused decision is explained in the same words as the status", () => {
  const words = (blocker) => reviewerStatus(blocked(blocker), now).blocked;
  assert.equal(refusalWords("release_inactive"), words("release_inactive"));
  assert.equal(refusalWords("stale_source"), words("evidence_stale"));
  assert.equal(refusalWords("review_evidence_stale"), words("evidence_stale"));
  assert.equal(refusalWords("review_expired"), words("review_expired"));
  for (const other of ["permission_denied", "request_failed", undefined, null])
    assert.equal(refusalWords(other), null, String(other));
});

test("only a well-formed status entry is used", () => {
  assert.deepEqual(readReviewStatus(entry()), entry());
  for (const bad of [
    null,
    "pending",
    [],
    {},
    { code: "unavailable" },
    { ...entry(), review_id: 7 },
    { ...entry(), can_decide: "yes" },
    { ...entry(), status: "waiting" },
  ])
    assert.equal(readReviewStatus(bad), null, JSON.stringify(bad));
});

test("a status list is indexed by review and tolerates anything else", () => {
  const second = entry({
    review_id: "rev_2",
    can_decide: false,
    blocker: "evidence_stale",
  });
  const index = readReviewStatuses([entry(), { code: "unavailable" }, second]);
  assert.deepEqual([...index.keys()], ["rev_1", "rev_2"]);
  assert.equal(index.get("rev_2").blocker, "evidence_stale");
  for (const other of [null, undefined, {}, { code: "unavailable" }, "none"])
    assert.equal(readReviewStatuses(other).size, 0);
});
