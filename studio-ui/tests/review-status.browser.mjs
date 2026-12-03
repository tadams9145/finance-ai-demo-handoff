// Review deadlines and blocked reviews, as the reviewer and the requester see them.
import assert from "node:assert/strict";
import {
  browserTest,
  origin,
  workflowId,
  runId,
  reviewId,
  packetFor,
  runFor,
} from "./pricing-request-fixtures.mjs";

// The viewer is five hours behind UTC, at 07:00 on 3 December.
const viewer = { timezoneId: "America/New_York" };
const now = new Date("2026-12-03T12:00:00Z");
const today = "2026-12-03T19:30:00Z";
const tomorrow = "2026-12-04T19:30:00Z";
const words = {
  release_inactive:
    "This version was suspended. This request cannot be decided until a release owner restores and activates the version.",
  evidence_stale:
    "The evidence for this request is now too old to approve. The requester must submit it again.",
  review_expired:
    "This review expired. The requester must submit the request again.",
};
const typed = "The proposal meets both references.";

const entry = (sequence, over = {}) => ({
  review_id: reviewId(sequence),
  run_id: runId(sequence),
  status: "pending",
  release_status: "active",
  expires_at: "2099-01-01T00:00:00Z",
  evidence_valid_until: today,
  decide_by: today,
  can_decide: true,
  blocker: null,
  checked_at: now.toISOString(),
  ...over,
});
const blocked = (sequence, blocker, over = {}) =>
  entry(sequence, { can_decide: false, blocker, ...over });

await browserTest(async (newPage) => {
  let statusAvailable = true;
  let statusReads = 0;
  const decisions = [];
  const entries = new Map(
    [
      entry(1),
      blocked(2, "release_inactive", { release_status: "quarantined" }),
      blocked(3, "evidence_stale", { decide_by: "2026-12-03T11:00:00Z" }),
      blocked(4, "review_expired", { decide_by: "2026-12-03T11:30:00Z" }),
      entry(5, { decide_by: tomorrow, evidence_valid_until: tomorrow }),
    ].map((item) => [item.review_id, item]),
  );
  const respond = (request, path) => {
    if (path === "/api/review-status") {
      statusReads += 1;
      return statusAvailable ? { json: [...entries.values()] } : undefined;
    }
    if (path === "/api/reviews")
      return { json: [1, 2, 3, 4, 5].map((n) => packetFor(n)) };
    for (const n of [1, 2, 3, 4, 5]) {
      if (path === `/api/finance/cases/ACR-830${n}`)
        return {
          json: {
            acr_id: `ACR-830${n}`,
            generation: 1,
            source_fresh: true,
            current_run: { run_id: runId(n), generation: 1 },
            current_disposition: null,
            history: [],
          },
        };
      if (path === `/api/reviews/${reviewId(n)}`) return { json: packetFor(n) };
      if (path === `/api/review-status/${reviewId(n)}`)
        return statusAvailable ? { json: entries.get(reviewId(n)) } : undefined;
      if (path === `/api/reviews/${reviewId(n)}/decisions`) {
        decisions.push({ review: n, ...request.postDataJSON() });
        // The version was suspended after the inbox last checked.
        entries.set(
          reviewId(n),
          blocked(n, "release_inactive", { decide_by: tomorrow }),
        );
        return {
          status: 409,
          json: {
            code: "release_inactive",
            message: "This release is not active.",
          },
        };
      }
    }
    return undefined;
  };
  const open = async (page, sequence) => {
    await page.goto(`${origin}/#/reviews/${reviewId(sequence)}`);
    const packet = page.getByRole("article", {
      name: "Selected review packet",
    });
    await packet.getByRole("heading", { name: "Record a decision" }).waitFor();
    // The case check has finished once the pricing finding is drawn.
    await packet.getByText("Meets both references", { exact: false }).waitFor();
    return packet;
  };
  const approve = (packet) =>
    packet.getByRole("button", { name: "Approve packet" });
  const returned = (packet) =>
    packet.getByRole("button", { name: "Return", exact: true });

  const { page, errors } = await newPage(
    "reviewer",
    ["read", "review"],
    respond,
    viewer,
  );
  await page.clock.setFixedTime(now);

  // A pending review that can be decided shows its deadline in the viewer's time.
  let packet = await open(page, 1);
  await packet.getByText("Decide by 14:30", { exact: true }).waitFor();
  await approve(packet).waitFor();
  assert.equal(await approve(packet).isEnabled(), true);
  assert.equal(await returned(packet).isEnabled(), true);
  for (const text of Object.values(words))
    assert.equal(await packet.getByText(text).count(), 0);

  // The date is added when the deadline is not today, in the list as well.
  const list = page.getByRole("navigation", { name: "Review packets" });
  await list.getByText("Decide by 14:30 on Dec 4", { exact: true }).waitFor();
  assert.equal(
    await list.getByText("Decide by 14:30", { exact: true }).count(),
    1,
  );
  assert.equal(await list.getByText(/^Decide by/).count(), 2);
  packet = await open(page, 5);
  await packet.getByText("Decide by 14:30 on Dec 4", { exact: true }).waitFor();
  assert.equal(await approve(packet).isEnabled(), true);

  // Each blocker is explained and the decision controls are disabled.
  for (const [sequence, blocker] of [
    [2, "release_inactive"],
    [3, "evidence_stale"],
    [4, "review_expired"],
  ]) {
    packet = await open(page, sequence);
    await packet.getByText(words[blocker], { exact: true }).waitFor();
    assert.equal(await approve(packet).isDisabled(), true, blocker);
    assert.equal(await returned(packet).isDisabled(), true, blocker);
    assert.equal(
      await packet.getByText(/^Decide by/).count(),
      blocker === "release_inactive" ? 1 : 0,
      `${blocker} deadline`,
    );
  }

  // A refused decision is explained, the typed reason stays, and the status is read again.
  packet = await open(page, 5);
  await packet.getByLabel("Decision reason").fill(typed);
  const before = statusReads;
  await approve(packet).click();
  await page
    .getByRole("alert")
    .filter({ hasText: words.release_inactive })
    .first()
    .waitFor();
  await packet.getByText(words.release_inactive, { exact: true }).waitFor();
  assert.equal(await packet.getByLabel("Decision reason").inputValue(), typed);
  assert.equal(await approve(packet).isDisabled(), true);
  assert.ok(statusReads > before, "status read again after the refusal");
  assert.equal(decisions.length, 1);
  assert.equal(decisions[0].review, 5);
  assert.equal(decisions[0].reason, typed);
  assert.equal(
    await page.getByText("This release is not active.").count(),
    0,
    "the plain explanation replaces the server's short message",
  );

  // A server that does not report review status changes nothing on the screen.
  statusAvailable = false;
  const legacy = await newPage("reviewer", ["read", "review"], respond, viewer);
  await legacy.page.clock.setFixedTime(now);
  for (const sequence of [1, 2, 3, 4]) {
    packet = await open(legacy.page, sequence);
    assert.equal(await approve(packet).isEnabled(), true, `review ${sequence}`);
    assert.equal(
      await returned(packet).isEnabled(),
      true,
      `review ${sequence}`,
    );
    assert.equal(await legacy.page.getByText(/Decide by/).count(), 0);
    for (const text of Object.values(words))
      assert.equal(await legacy.page.getByText(text).count(), 0);
  }

  // The requester follows the same deadline on the request they submitted.
  statusAvailable = true;
  let requested = entry(6);
  const requester = await newPage(
    "requester",
    ["read", "submit"],
    (request, path) => {
      if (path === "/api/pricing-review/example-input")
        return {
          json: {
            dossier: { acr_id: packetFor(6).packet.fields.acr_id },
            generation: 1,
          },
        };
      if (path.startsWith("/api/finance/cases/") && request.method() === "PUT")
        return { json: { generation: 1 } };
      if (path === "/api/submissions") return { status: 202, json: runFor(6) };
      if (path === `/api/runs/${runId(6)}`) return { json: runFor(6) };
      if (path === `/api/reviews/${reviewId(6)}`) return { json: packetFor(6) };
      if (path === `/api/review-status/${reviewId(6)}`)
        return statusAvailable ? { json: requested } : undefined;
      return undefined;
    },
    viewer,
  );
  await requester.page.clock.setFixedTime(now);
  await requester.page.goto(`${origin}/#/workflows/${workflowId}`);
  const form = requester.page.getByRole("region", {
    name: "Pricing request",
    exact: true,
  });
  await form.getByRole("button", { name: "Submit pricing request" }).click();
  await form.getByRole("heading", { name: "Awaiting review" }).waitFor();
  const refreshed = async (next, available = true) => {
    requested = next;
    statusAvailable = available;
    await form.getByRole("button", { name: "Refresh status" }).click();
  };
  const startNew = form.getByRole("button", { name: "Start a new request" });
  const deadline = form.getByText(/A reviewer must decide by/);

  await form
    .getByText("A reviewer must decide by 14:30.", { exact: true })
    .waitFor();
  await refreshed(entry(6, { decide_by: tomorrow }));
  await form
    .getByText("A reviewer must decide by 14:30 on Dec 4.", { exact: true })
    .waitFor();

  await refreshed(blocked(6, "release_inactive"));
  await form
    .getByText(
      "This version was suspended. Your request is on hold until a release owner restores and activates the version.",
      { exact: true },
    )
    .waitFor();
  await form
    .getByText("A reviewer must decide by 14:30.", { exact: true })
    .waitFor();

  await refreshed(blocked(6, "evidence_stale"));
  await form
    .getByText(
      "The evidence for this request is now too old, so it can no longer be approved. Start a new request.",
      { exact: true },
    )
    .waitFor();
  assert.equal(await deadline.count(), 0);
  assert.equal(await startNew.isEnabled(), true);

  await refreshed(blocked(6, "review_expired", { status: "expired" }));
  await form
    .getByText(
      "This review expired before a reviewer decided, so the request can no longer be approved. Start a new request.",
      { exact: true },
    )
    .waitFor();
  assert.equal(await deadline.count(), 0);
  assert.equal(await startNew.isEnabled(), true);

  // Without review status the request screen is as it was.
  await refreshed(entry(6), false);
  await form.getByText(/review expired/).waitFor({ state: "detached" });
  await form.getByRole("heading", { name: "Awaiting review" }).waitFor();
  assert.equal(await deadline.count(), 0);
  assert.equal(await form.getByText(/on hold|too old/).count(), 0);

  assert.deepEqual([...errors, ...legacy.errors, ...requester.errors], []);
  console.log(
    "PASS reviewer and requester see deadlines and blocked reviews; a server without review status changes nothing",
  );
});
