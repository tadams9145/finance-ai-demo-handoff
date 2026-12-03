import assert from "node:assert/strict";
import { mock, test } from "node:test";
import {
  afterOwnRead,
  afterStatusRead,
  confirmedSince,
  deadlineWords,
  knownStatus,
  nextDeadline,
  nothingHeld,
  packetExpired,
  readReviewStatus,
  readReviewStatuses,
  refusalWords,
  requesterStatus,
  reviewerStatus,
  serverTime,
  statusNotReported,
} from "../src/review-status.ts";

const noon = new Date("2026-12-03T12:00:00Z");
const minute = 60_000;
// Every entry here arrives when the clock reads 0, checked by the server at noon unless it says
// otherwise. A clock reading of n minutes then puts the server's time n minutes after the check.
const later = (minutes) => () => minutes * minute;
const now = later(0);
const at = (time) => () => Date.parse(time) - noon.getTime();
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
  received: 0,
  ...over,
});
// The same entry as the server sends it, before this screen notes when it arrived.
const sent = (over = {}) => {
  const { received: _received, ...wire } = entry(over);
  return wire;
};
const blocked = (blocker, over = {}) =>
  entry({ can_decide: false, blocker, ...over });
const inactive = (release_status) =>
  blocked("release_inactive", { release_status });
const failure = (statusCode) =>
  Object.assign(new Error("failed"), { statusCode });
const unchecked =
  "This review's status could not be checked. Refresh reviews before deciding.";
const suspended =
  "This version was suspended. This request cannot be decided until a release owner restores and activates the version.";
const submitted =
  "This version is not active. This request cannot be decided until a release owner activates it.";
const notActive =
  "This version is not active. This request cannot be decided until a release owner makes it active.";

test("a deadline reads as a UTC time today and adds the date on any other day", () => {
  assert.equal(deadlineWords("2026-12-03T19:30:00Z", noon), "19:30 UTC");
  assert.equal(deadlineWords("2026-12-03T09:05:00Z", noon), "09:05 UTC");
  assert.equal(
    deadlineWords("2026-12-04T14:30:00Z", noon),
    "14:30 UTC on Dec 4",
  );
  assert.equal(
    deadlineWords("2099-01-01T00:00:00Z", noon),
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
        deadlineWords("2026-12-04T03:30:00Z", noon),
        "03:30 UTC on Dec 4",
        viewer,
      );
      assert.equal(
        deadlineWords("2026-12-03T23:30:00Z", noon),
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
    assert.equal(deadlineWords(value, noon), null, String(value));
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
  // Checked at 05:00 as decidable until 06:00; the packet itself expires much later.
  const read = entry({
    decide_by: "2026-12-03T06:00:00Z",
    evidence_valid_until: "2026-12-03T06:00:00Z",
    expires_at: "2099-01-01T00:00:00Z",
    checked_at: "2026-12-03T05:00:00Z",
  });
  assert.deepEqual(reviewerStatus(read, later(59.99)), {
    deadline: "Decide by 06:00 UTC",
    blocked: null,
  });
  for (const minutes of [60, 120]) {
    const view = reviewerStatus(read, later(minutes));
    assert.equal(view.deadline, null, String(minutes));
    assert.equal(
      view.blocked,
      "The time to decide this request has passed. Refresh reviews to check its status.",
      String(minutes),
    );
  }
  const waiting = requesterStatus(read, later(120));
  assert.equal(waiting.deadline, null);
  assert.equal(
    waiting.blocked,
    "The time for a reviewer to decide this request has passed. Refresh status to check what happens next.",
  );
  assert.equal(waiting.startNew, false);
  // A suspended version's deadline is not shown once it has passed either.
  assert.equal(
    reviewerStatus(inactive("quarantined"), at("2026-12-03T14:30:00Z"))
      .deadline,
    null,
  );
});

test("the next deadline to watch is the soonest one still ahead", () => {
  // It is given as the clock reading at which it passes, so a timer can be set for it.
  const reading = (time) => at(time)();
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
  assert.equal(nextDeadline(entries, now), reading("2026-12-03T12:30:00Z"));
  assert.equal(
    nextDeadline(entries, at("2026-12-03T12:30:00Z")),
    reading("2026-12-03T14:30:00Z"),
  );
  assert.equal(nextDeadline(entries, at("2026-12-05T00:00:00Z")), null);
  assert.equal(nextDeadline([], now), null);
  // An entry that arrived later is measured from its own arrival.
  const arrivedLater = entry({
    review_id: "arrived-later",
    decide_by: "2026-12-03T12:40:00Z",
    checked_at: "2026-12-03T12:20:00Z",
    received: 20 * minute,
  });
  assert.equal(nextDeadline([arrivedLater], later(25)), 40 * minute);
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

// Status reads are numbered in the order they start. `list` and `own` apply one read each.
const list = (held, number, read, clock = now) =>
  afterStatusRead(held, read, number, clock);
const own = (held, number, read, id = "rev_1", clock = now) =>
  afterOwnRead(held, id, read, number, clock);

test("a server without review status holds nothing and blocks nothing", () => {
  // Nothing has been read yet, or every earlier read failed.
  for (const before of [
    nothingHeld,
    list(nothingHeld, 1, { error: failure(503) }),
  ]) {
    const held = list(before, 2, { error: failure(404) });
    assert.equal(held.reported, false);
    assert.equal(held.entries.size, 0);
    assert.equal(knownStatus(held, "rev_1"), null);
    assert.equal(reviewerStatus(knownStatus(held, "rev_1"), now).blocked, null);
  }
});

test("once a status read has succeeded, a missing list is a read that failed", () => {
  const read = list(nothingHeld, 1, {
    value: [sent(inactive("quarantined")), sent({ review_id: "rev_2" })],
  });
  const held = list(read, 2, { error: failure(404) });
  assert.equal(held.reported, true, "the feature is not switched off");
  assert.equal(held.current, false);
  assert.equal(
    reviewerStatus(knownStatus(held, "rev_1"), now).blocked,
    suspended,
  );
  assert.equal(knownStatus(held, "rev_3"), "unchecked");
  // One review read on its own is enough to know the server reports review status.
  const single = own(nothingHeld, 1, { value: sent() });
  assert.equal(single.reported, true);
  assert.equal(list(single, 2, { error: failure(404) }).reported, true);
});

test("a missing answer for one review never switches review status off", () => {
  const read = list(nothingHeld, 1, {
    value: [sent(), sent({ review_id: "rev_2" })],
  });
  for (const statusCode of [404, 409, 503]) {
    const held = own(read, 2, { error: failure(statusCode) });
    assert.equal(held.reported, true, String(statusCode));
    // What was held is kept, for this review and for every other.
    assert.deepEqual(knownStatus(held, "rev_1"), entry());
    assert.deepEqual(knownStatus(held, "rev_2"), entry({ review_id: "rev_2" }));
  }
  // Before any read has succeeded it says nothing about the server either way.
  const first = own(nothingHeld, 1, { error: failure(404) });
  assert.equal(first.reported, false);
  assert.equal(first.answered, false);
  // A review the list leaves out, whose own read is refused, could not be checked.
  const leftOut = own(
    list(read, 2, { value: [sent({ review_id: "rev_2" })] }),
    3,
    { error: failure(404) },
  );
  assert.equal(knownStatus(leftOut, "rev_1"), "unchecked");
  assert.equal(
    reviewerStatus(knownStatus(leftOut, "rev_1"), now).blocked,
    unchecked,
  );
  assert.equal(
    reviewerStatus(knownStatus(leftOut, "rev_2"), now).blocked,
    null,
  );
});

test("a failed status read never makes a blocked review decidable", () => {
  const read = list(nothingHeld, 1, {
    value: [sent(inactive("quarantined")), sent({ review_id: "rev_2" })],
  });
  assert.equal(read.reported, true);
  assert.equal(read.current, true);
  for (const error of [
    failure(503),
    failure(500),
    new Error("Studio is unavailable."),
  ]) {
    const held = list(read, 2, { error });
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
  const held = list(nothingHeld, 1, { error: failure(503) });
  assert.equal(held.reported, true);
  assert.equal(knownStatus(held, "rev_1"), "unchecked");
  assert.equal(reviewerStatus("unchecked", now).blocked, unchecked);
});

test("an answer that is not a list of entries is a failed read", () => {
  const before = list(nothingHeld, 1, {
    value: [sent(blocked("evidence_stale"))],
  });
  for (const value of [null, {}, { code: "unavailable" }, "none"]) {
    const held = list(before, 2, { value });
    assert.equal(held.reported, true);
    assert.equal(held.current, false);
    assert.equal(knownStatus(held, "rev_1").blocker, "evidence_stale");
    assert.equal(knownStatus(held, "rev_9"), "unchecked");
  }
});

test("a listed review whose entry is missing or unreadable is not decidable", () => {
  const held = list(nothingHeld, 1, {
    value: [
      { review_id: "rev_1", can_decide: "yes" },
      sent({ review_id: "rev_2" }),
      // Without the time it was checked there is no server time to judge its deadline by.
      { ...sent({ review_id: "rev_3" }), checked_at: undefined },
      sent({ review_id: "rev_4", checked_at: "soon" }),
    ],
  });
  for (const id of ["rev_1", "rev_3", "rev_4"])
    assert.equal(knownStatus(held, id), "unchecked", id);
  assert.equal(reviewerStatus(knownStatus(held, "rev_2"), now).blocked, null);
});

test("an older status read never replaces what a newer one established", () => {
  const eligible = { value: [sent()] };
  const nowSuspended = { value: sent(inactive("quarantined")) };
  const down = { error: failure(503) };
  const words = (held) =>
    reviewerStatus(knownStatus(held, "rev_1"), now).blocked;
  const opened = list(nothingHeld, 1, eligible);
  assert.equal(words(opened), null);

  // Read 2 of the list fails and read 3, this review's own, is started for it. Read 4, made
  // before a decision is sent, finds the version suspended and completes first.
  let held = list(opened, 2, down);
  held = own(held, 4, nowSuspended);
  assert.equal(words(held), suspended);
  // Read 3 then fails. It is older than read 4, so nothing it knew is put back.
  assert.equal(words(own(held, 3, down)), suspended);
  assert.equal(own(held, 3, down), held, "the older result changes nothing");
  // An older success is dropped as well, whether it read the review alone or the list.
  assert.equal(words(own(held, 3, { value: sent() })), suspended);
  assert.equal(words(list(held, 3, eligible)), suspended);
  // A newer read of either kind is held.
  assert.equal(words(own(held, 5, { value: sent() })), null);
  assert.equal(words(list(held, 5, eligible)), null);

  // An older read of the list still brings what it knows about every other review.
  const others = list(held, 3, {
    value: [sent(), sent({ review_id: "rev_2" })],
  });
  assert.equal(words(others), suspended);
  assert.deepEqual(knownStatus(others, "rev_2"), entry({ review_id: "rev_2" }));
  // A review read on its own before a newer read of the list completed is not put back.
  const relisted = list(opened, 6, { value: [sent(inactive("quarantined"))] });
  assert.equal(words(own(relisted, 5, { value: sent() })), suspended);
  // Two reads of the list that complete out of order leave the newer one's answer.
  assert.equal(words(list(relisted, 4, eligible)), suspended);
});

test("a review's status counts as checked again only by a read that began afterwards and succeeded", () => {
  const opened = list(nothingHeld, 1, { value: [sent()] });
  const down = { error: failure(503) };
  // A decision is sent after read 2; its acknowledgement is lost.
  const sentAfter = 2;
  let held = own(opened, 2, { value: sent() });
  assert.equal(confirmedSince(held, "rev_1", sentAfter), false);
  // The list and the review's own status both fail to read: the entry held is from before.
  held = own(list(held, 3, down), 4, down);
  assert.equal(reviewerStatus(knownStatus(held, "rev_1"), now).blocked, null);
  assert.equal(confirmedSince(held, "rev_1", sentAfter), false);
  // A list that leaves the review out does not check it either.
  assert.equal(
    confirmedSince(
      list(held, 5, { value: [sent({ review_id: "rev_2" })] }),
      "rev_1",
      sentAfter,
    ),
    false,
  );
  // Either kind of read that succeeds for this review does.
  assert.equal(
    confirmedSince(list(held, 5, { value: [sent()] }), "rev_1", sentAfter),
    true,
  );
  assert.equal(
    confirmedSince(own(held, 5, { value: sent() }), "rev_1", sentAfter),
    true,
  );
  assert.equal(confirmedSince(held, "rev_2", sentAfter), false);
});

test("an entry with a status this screen does not know is kept and is not decidable", () => {
  const odd = entry({ status: "waiting" });
  assert.deepEqual(readReviewStatus(sent({ status: "waiting" }), now), odd);
  const held = list(nothingHeld, 1, { value: [sent({ status: "waiting" })] });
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
  assert.deepEqual(readReviewStatus(sent(), now), entry());
  // It is held with the clock's reading when it arrived.
  assert.equal(readReviewStatus(sent(), later(7)).received, 7 * minute);
  const unverified = {
    release_status: null,
    evidence_valid_until: null,
    decide_by: null,
    can_decide: false,
  };
  assert.deepEqual(readReviewStatus(sent(unverified), now), entry(unverified));
  for (const bad of [
    null,
    "pending",
    [],
    {},
    { code: "unavailable" },
    { ...sent(), review_id: 7 },
    { ...sent(), can_decide: "yes" },
    { ...sent(), checked_at: null },
    { ...sent(), checked_at: "soon" },
  ])
    assert.equal(readReviewStatus(bad, now), null, JSON.stringify(bad));
});

test("a status list is indexed by review and tolerates anything else", () => {
  const second = sent({
    review_id: "rev_2",
    can_decide: false,
    blocker: "evidence_stale",
  });
  const index = readReviewStatuses(
    [sent(), { code: "unavailable" }, second],
    now,
  );
  assert.deepEqual([...index.keys()], ["rev_1", "rev_2"]);
  assert.equal(index.get("rev_2").blocker, "evidence_stale");
  for (const other of [null, undefined, {}, { code: "unavailable" }, "none"])
    assert.equal(readReviewStatuses(other, now).size, 0);
});

// The viewer's own clock, set wrong in either direction. Nothing may follow it.
const viewerClocks = {
  "two hours fast": "2026-12-03T14:00:00Z",
  "a day fast": "2026-12-04T12:00:00Z",
  "two hours slow": "2026-12-03T10:00:00Z",
  "a day slow": "2026-12-02T12:00:00Z",
};
function withViewerClock(run) {
  for (const [name, time] of Object.entries(viewerClocks)) {
    mock.timers.enable({ apis: ["Date"], now: new Date(time) });
    try {
      run(name);
    } finally {
      mock.timers.reset();
    }
  }
}

test("the server's time is when an entry was checked plus the time since it arrived", () => {
  const read = entry({ checked_at: "2026-12-03T12:00:00Z", received: 5000 });
  withViewerClock((viewer) => {
    assert.equal(
      serverTime(read, () => 5000),
      noon.getTime(),
      viewer,
    );
    assert.equal(
      serverTime(read, () => 5000 + 90 * minute),
      Date.parse("2026-12-03T13:30:00Z"),
      viewer,
    );
  });
});

test("a viewer clock that runs fast does not disable a decision that is still valid", () => {
  // Checked at noon as decidable until 12:30. Ten minutes later it still is.
  const read = entry({ decide_by: "2026-12-03T12:30:00Z" });
  withViewerClock((viewer) => {
    assert.deepEqual(
      reviewerStatus(read, later(10)),
      { deadline: "Decide by 12:30 UTC", blocked: null },
      viewer,
    );
    assert.deepEqual(
      requesterStatus(read, later(10)),
      {
        deadline: "A reviewer must decide by 12:30 UTC.",
        blocked: null,
        startNew: false,
      },
      viewer,
    );
    assert.equal(nextDeadline([read], later(10)), 30 * minute, viewer);
  });
});

test("a viewer clock that runs slow does not leave an expired decision enabled", () => {
  const read = entry({ decide_by: "2026-12-03T12:30:00Z" });
  withViewerClock((viewer) => {
    for (const minutes of [30, 31, 600]) {
      const view = reviewerStatus(read, later(minutes));
      assert.equal(view.deadline, null, viewer);
      assert.equal(
        view.blocked,
        "The time to decide this request has passed. Refresh reviews to check its status.",
        viewer,
      );
      assert.match(
        requesterStatus(read, later(minutes)).blocked,
        /The time for a reviewer to decide this request has passed/,
        viewer,
      );
      assert.equal(nextDeadline([read], later(minutes)), null, viewer);
    }
  });
});

test("a deadline's date is left out only when it falls on the server's day", () => {
  const today = entry({ decide_by: "2026-12-03T19:30:00Z" });
  const tomorrow = entry({ decide_by: "2026-12-04T19:30:00Z" });
  withViewerClock((viewer) => {
    assert.equal(
      reviewerStatus(today, now).deadline,
      "Decide by 19:30 UTC",
      viewer,
    );
    assert.equal(
      reviewerStatus(tomorrow, now).deadline,
      "Decide by 19:30 UTC on Dec 4",
      viewer,
    );
    // Once the server's day is the 4th, that deadline is today's.
    assert.equal(
      reviewerStatus(tomorrow, at("2026-12-04T00:00:00Z")).deadline,
      "Decide by 19:30 UTC",
      viewer,
    );
  });
});

test("a packet's own expiry follows the server's clock", () => {
  const read = entry();
  withViewerClock((viewer) => {
    assert.equal(
      packetExpired("2026-12-03T13:00:00Z", read, later(59)),
      false,
      viewer,
    );
    assert.equal(
      packetExpired("2026-12-03T13:00:00Z", read, later(60)),
      true,
      viewer,
    );
    assert.equal(
      packetExpired("2026-12-03T11:00:00Z", read, now),
      true,
      viewer,
    );
  });
  // Without an entry the server's time is not known, and only the viewer's clock is left.
  for (const known of [null, undefined, "unchecked"]) {
    mock.timers.enable({ apis: ["Date"], now: noon });
    try {
      assert.equal(packetExpired("2026-12-03T13:00:00Z", known, now), false);
      assert.equal(packetExpired("2026-12-03T11:00:00Z", known, now), true);
    } finally {
      mock.timers.reset();
    }
  }
});
