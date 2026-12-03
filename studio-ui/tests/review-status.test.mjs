import assert from "node:assert/strict";
import { test } from "node:test";
import {
  afterStatusRead,
  deadlineWords,
  knownStatus,
  nextDeadline,
  readReviewStatus,
  readReviewStatuses,
  refusalWords,
  requesterStatus,
  reviewerStatus,
  statusNotReported,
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
const inactive = (release_status) =>
  blocked("release_inactive", { release_status });
const failure = (statusCode) =>
  Object.assign(new Error("failed"), { statusCode });
const nothingHeld = { reported: false, current: false, entries: new Map() };
const unchecked =
  "This review's status could not be checked. Refresh reviews before deciding.";
const suspended =
  "This version was suspended. This request cannot be decided until a release owner restores and activates the version.";
const submitted =
  "This version is not active. This request cannot be decided until a release owner activates it.";
const notActive =
  "This version is not active. This request cannot be decided until a release owner makes it active.";

test("a deadline reads as a UTC time today and adds the date on any other day", () => {
  assert.equal(deadlineWords("2026-12-03T19:30:00Z", now), "19:30 UTC");
  assert.equal(deadlineWords("2026-12-03T09:05:00Z", now), "09:05 UTC");
  assert.equal(
    deadlineWords("2026-12-04T14:30:00Z", now),
    "14:30 UTC on Dec 4",
  );
  assert.equal(
    deadlineWords("2099-01-01T00:00:00Z", now),
    "00:00 UTC on Jan 1, 2099",
  );
});

test("a deadline is never shown in the viewer's own time zone", () => {
  const zone = process.env.TZ;
  try {
    for (const viewer of ["America/New_York", "Asia/Tokyo"]) {
      process.env.TZ = viewer;
      // 03:30 UTC on the 4th is the evening of the 3rd in New York; "today" is the UTC day.
      assert.equal(
        deadlineWords("2026-12-04T03:30:00Z", now),
        "03:30 UTC on Dec 4",
        viewer,
      );
      assert.equal(
        deadlineWords("2026-12-03T23:30:00Z", now),
        "23:30 UTC",
        viewer,
      );
    }
  } finally {
    if (zone === undefined) delete process.env.TZ;
    else process.env.TZ = zone;
  }
});

test("a missing or unreadable deadline has no words", () => {
  for (const value of [null, undefined, "", "soon", 5])
    assert.equal(deadlineWords(value, now), null, String(value));
});

test("a reviewer sees when a pending review must be decided", () => {
  assert.deepEqual(reviewerStatus(entry(), now), {
    deadline: "Decide by 14:30 UTC",
    blocked: null,
  });
  assert.deepEqual(
    reviewerStatus(entry({ decide_by: "2026-12-05T08:00:00Z" }), now),
    { deadline: "Decide by 08:00 UTC on Dec 5", blocked: null },
  );
  assert.deepEqual(reviewerStatus(entry({ decide_by: null }), now), {
    deadline: null,
    blocked: null,
  });
});

test("a reviewer is told in plain words why a review cannot be decided", () => {
  assert.deepEqual(reviewerStatus(inactive("quarantined"), now), {
    deadline: "Decide by 14:30 UTC",
    blocked: suspended,
  });
  assert.deepEqual(reviewerStatus(blocked("evidence_stale"), now), {
    deadline: null,
    blocked:
      "The evidence for this request is now too old to approve. The requester must submit it again.",
  });
  assert.deepEqual(
    reviewerStatus(blocked("review_expired", { status: "expired" }), now),
    {
      deadline: null,
      blocked:
        "This review expired. The requester must submit the request again.",
    },
  );
  const settled = reviewerStatus(
    blocked("not_pending", { status: "approved" }),
    now,
  );
  assert.equal(settled.deadline, null);
  assert.match(settled.blocked, /no longer waiting for a decision/);
});

test("a version that is not active is explained by what a release owner must do next", () => {
  assert.equal(reviewerStatus(inactive("quarantined"), now).blocked, suspended);
  assert.equal(reviewerStatus(inactive("published"), now).blocked, submitted);
  for (const other of [null, undefined, "active", "retired"])
    assert.equal(
      reviewerStatus(inactive(other), now).blocked,
      notActive,
      String(other),
    );
  const held = (release_status) =>
    requesterStatus(inactive(release_status), now);
  assert.equal(
    held("quarantined").blocked,
    "This version was suspended. Your request is on hold until a release owner restores and activates the version.",
  );
  assert.equal(
    held("published").blocked,
    "This version is not active. Your request is on hold until a release owner activates it.",
  );
  for (const other of [null, undefined, "active", "retired"])
    assert.equal(
      held(other).blocked,
      "This version is not active. Your request is on hold until a release owner makes it active.",
      String(other),
    );
  for (const status of ["quarantined", "published", null]) {
    assert.equal(held(status).startNew, false);
    assert.equal(held(status).deadline, "A reviewer must decide by 14:30 UTC.");
  }
});

test("a blocker this screen does not know still blocks, without naming the code", () => {
  for (const blocker of [null, "policy_hold", "toString"]) {
    const view = reviewerStatus(blocked(blocker), now);
    assert.match(view.blocked, /cannot be decided right now/);
    assert.ok(!view.blocked.includes("policy_hold"));
    assert.equal(view.deadline, null);
  }
});

test("a review is not decidable once its deadline has passed, whatever was last read", () => {
  // Read at 05:00 as decidable until 06:00; the packet itself expires much later.
  const read = entry({
    decide_by: "2026-12-03T06:00:00Z",
    evidence_valid_until: "2026-12-03T06:00:00Z",
    expires_at: "2099-01-01T00:00:00Z",
    checked_at: "2026-12-03T05:00:00Z",
  });
  const before = new Date("2026-12-03T05:59:59Z");
  assert.deepEqual(reviewerStatus(read, before), {
    deadline: "Decide by 06:00 UTC",
    blocked: null,
  });
  for (const later of ["2026-12-03T06:00:00Z", "2026-12-03T07:00:00Z"]) {
    const view = reviewerStatus(read, new Date(later));
    assert.equal(view.deadline, null, later);
    assert.equal(
      view.blocked,
      "The time to decide this request has passed. Refresh reviews to check its status.",
      later,
    );
  }
  const waiting = requesterStatus(read, new Date("2026-12-03T07:00:00Z"));
  assert.equal(waiting.deadline, null);
  assert.equal(
    waiting.blocked,
    "The time for a reviewer to decide this request has passed. Refresh status to check what happens next.",
  );
  assert.equal(waiting.startNew, false);
  // A suspended version's deadline is not shown once it has passed either.
  assert.equal(
    reviewerStatus(inactive("quarantined"), new Date("2026-12-03T14:30:00Z"))
      .deadline,
    null,
  );
});

test("the next deadline to watch is the soonest one still ahead", () => {
  const at = (value) => Date.parse(value);
  const entries = [
    entry({ review_id: "passed", decide_by: "2026-12-03T11:00:00Z" }),
    entry({ review_id: "later", decide_by: "2026-12-04T09:00:00Z" }),
    entry({ review_id: "soonest", decide_by: "2026-12-03T12:30:00Z" }),
    inactive("quarantined"),
    entry({ review_id: "none", decide_by: null }),
    entry({ review_id: "unreadable", decide_by: "soon" }),
    blocked("not_pending", {
      review_id: "decided",
      status: "approved",
      decide_by: "2026-12-03T12:05:00Z",
    }),
  ];
  assert.equal(nextDeadline(entries, now), at("2026-12-03T12:30:00Z"));
  assert.equal(
    nextDeadline(entries, new Date("2026-12-03T12:30:00Z")),
    at("2026-12-03T14:30:00Z"),
  );
  assert.equal(nextDeadline(entries, new Date("2026-12-05T00:00:00Z")), null);
  assert.equal(nextDeadline([], now), null);
});

test("without review status from the server nothing is shown and nothing is blocked", () => {
  for (const missing of [null, undefined]) {
    assert.deepEqual(reviewerStatus(missing, now), {
      deadline: null,
      blocked: null,
    });
    assert.deepEqual(requesterStatus(missing, now), {
      deadline: null,
      blocked: null,
      startNew: false,
    });
  }
});

test("only a missing endpoint means the server does not report review status", () => {
  assert.equal(statusNotReported(failure(404)), true);
  for (const other of [
    failure(503),
    failure(500),
    failure(403),
    failure(undefined),
    new Error("Studio is unavailable."),
    new TypeError("Failed to fetch"),
    null,
    undefined,
    "404",
  ])
    assert.equal(statusNotReported(other), false, String(other));
});

test("a server without review status holds nothing and blocks nothing", () => {
  const held = afterStatusRead(
    { reported: true, current: true, entries: new Map([["rev_1", entry()]]) },
    { error: failure(404) },
  );
  assert.equal(held.reported, false);
  assert.equal(held.entries.size, 0);
  assert.equal(knownStatus(held, "rev_1"), null);
  assert.equal(reviewerStatus(knownStatus(held, "rev_1"), now).blocked, null);
});

test("a failed status read never makes a blocked review decidable", () => {
  const read = afterStatusRead(nothingHeld, {
    value: [inactive("quarantined"), entry({ review_id: "rev_2" })],
  });
  assert.equal(read.reported, true);
  assert.equal(read.current, true);
  for (const error of [
    failure(503),
    failure(500),
    new Error("Studio is unavailable."),
  ]) {
    const held = afterStatusRead(read, { error });
    assert.equal(held.reported, true);
    assert.equal(held.current, false, "the entries are from an earlier read");
    // The last known entries are kept as they were.
    assert.deepEqual(knownStatus(held, "rev_1"), inactive("quarantined"));
    assert.equal(
      reviewerStatus(knownStatus(held, "rev_1"), now).blocked,
      suspended,
    );
    assert.equal(reviewerStatus(knownStatus(held, "rev_2"), now).blocked, null);
    // A review with no earlier entry stays blocked and says why.
    assert.equal(knownStatus(held, "rev_3"), "unchecked");
    assert.deepEqual(reviewerStatus(knownStatus(held, "rev_3"), now), {
      deadline: null,
      blocked: unchecked,
    });
  }
});

test("a first status read that fails leaves every review blocked", () => {
  const held = afterStatusRead(nothingHeld, { error: failure(503) });
  assert.equal(held.reported, true);
  assert.equal(knownStatus(held, "rev_1"), "unchecked");
  assert.equal(reviewerStatus("unchecked", now).blocked, unchecked);
});

test("an answer that is not a list of entries is a failed read", () => {
  const before = afterStatusRead(nothingHeld, {
    value: [blocked("evidence_stale")],
  });
  for (const value of [null, {}, { code: "unavailable" }, "none"]) {
    const held = afterStatusRead(before, { value });
    assert.equal(held.reported, true);
    assert.equal(held.current, false);
    assert.equal(knownStatus(held, "rev_1").blocker, "evidence_stale");
    assert.equal(knownStatus(held, "rev_9"), "unchecked");
  }
});

test("a listed review whose entry is missing or unreadable is not decidable", () => {
  const held = afterStatusRead(nothingHeld, {
    value: [
      { review_id: "rev_1", can_decide: "yes" },
      entry({ review_id: "rev_2" }),
    ],
  });
  assert.equal(knownStatus(held, "rev_1"), "unchecked");
  assert.equal(reviewerStatus(knownStatus(held, "rev_2"), now).blocked, null);
});

test("an entry with a status this screen does not know is kept and is not decidable", () => {
  const odd = entry({ status: "waiting" });
  assert.deepEqual(readReviewStatus(odd), odd);
  const held = afterStatusRead(nothingHeld, { value: [odd] });
  assert.deepEqual(knownStatus(held, "rev_1"), odd);
  const view = reviewerStatus(odd, now);
  assert.match(view.blocked, /cannot be decided right now/);
  assert.equal(view.deadline, null);
  assert.ok(!view.blocked.includes("waiting"));
  const requester = requesterStatus(odd, now);
  assert.equal(requester.deadline, null);
  assert.match(requester.blocked, /cannot decide this request right now/);
  assert.equal(requester.startNew, false);
  // A decided review that still claims to be decidable is not.
  assert.match(
    reviewerStatus(entry({ status: "approved" }), now).blocked,
    /no longer waiting for a decision/,
  );
});

test("a decided review shows no deadline", () => {
  for (const status of ["approved", "rejected", "expired"])
    assert.equal(reviewerStatus(entry({ status }), now).deadline, null, status);
});

test("a requester sees the deadline, and what to do once it cannot be decided", () => {
  assert.deepEqual(requesterStatus(entry(), now), {
    deadline: "A reviewer must decide by 14:30 UTC.",
    blocked: null,
    startNew: false,
  });
  assert.equal(
    requesterStatus(entry({ decide_by: "2026-12-04T14:30:00Z" }), now).deadline,
    "A reviewer must decide by 14:30 UTC on Dec 4.",
  );
  const stale = requesterStatus(blocked("evidence_stale"), now);
  assert.equal(stale.deadline, null);
  assert.equal(stale.startNew, true);
  assert.match(stale.blocked, /too old/);
  assert.match(stale.blocked, /can no longer be approved/);
  assert.match(stale.blocked, /Start a new request/);
  const expired = requesterStatus(blocked("review_expired"), now);
  assert.equal(expired.startNew, true);
  assert.match(expired.blocked, /expired/);
  assert.match(expired.blocked, /can no longer be approved/);
  assert.match(expired.blocked, /Start a new request/);
  assert.deepEqual(
    requesterStatus(blocked("not_pending", { status: "approved" }), now),
    { deadline: null, blocked: null, startNew: false },
  );
});

test("a refused decision is explained in the same words as the status", () => {
  const words = (blocker, over) =>
    reviewerStatus(blocked(blocker, over), now).blocked;
  for (const release_status of ["quarantined", "published", null, undefined])
    assert.equal(
      refusalWords("release_inactive", release_status),
      words("release_inactive", { release_status }),
      String(release_status),
    );
  assert.equal(refusalWords("release_inactive"), notActive);
  assert.equal(refusalWords("stale_source"), words("evidence_stale"));
  assert.equal(refusalWords("review_evidence_stale"), words("evidence_stale"));
  assert.equal(refusalWords("review_expired"), words("review_expired"));
  for (const other of ["permission_denied", "request_failed", undefined, null])
    assert.equal(refusalWords(other), null, String(other));
});

test("only a well-formed status entry is used", () => {
  assert.deepEqual(readReviewStatus(entry()), entry());
  const unverified = entry({
    release_status: null,
    evidence_valid_until: null,
    decide_by: null,
    can_decide: false,
  });
  assert.deepEqual(readReviewStatus(unverified), unverified);
  for (const bad of [
    null,
    "pending",
    [],
    {},
    { code: "unavailable" },
    { ...entry(), review_id: 7 },
    { ...entry(), can_decide: "yes" },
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
