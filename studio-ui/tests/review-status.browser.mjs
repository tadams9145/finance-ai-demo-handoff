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

// The viewer is five hours behind UTC, at 07:00 on 3 December. Every time is still shown in UTC.
const viewer = { timezoneId: "America/New_York" };
const now = new Date("2026-12-03T12:00:00Z");
const today = "2026-12-03T19:30:00Z";
const tomorrow = "2026-12-04T19:30:00Z";
const words = {
  suspended:
    "This version was suspended. This request cannot be decided until a release owner restores and activates the version.",
  submitted:
    "This version is not active. This request cannot be decided until a release owner activates it.",
  evidence_stale:
    "The evidence for this request is now too old to approve. The requester must submit it again.",
  review_expired:
    "This review expired. The requester must submit the request again.",
  unchecked:
    "This review's status could not be checked. Refresh reviews before deciding.",
  passed:
    "The time to decide this request has passed. Refresh reviews to check its status.",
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
const suspended = (sequence, over = {}) =>
  blocked(sequence, "release_inactive", {
    release_status: "quarantined",
    ...over,
  });

async function until(check, what, timeout = 10_000) {
  const end = Date.now() + timeout;
  while (!(await check())) {
    if (Date.now() > end) throw new Error(`Timed out waiting until ${what}`);
    await new Promise((resolve) => setTimeout(resolve, 25));
  }
}

/** One mocked Studio: its reviews, what it says about their status, and the decisions sent to it. */
function studio(entries) {
  const state = {
    // "ok", "missing" for a server without review status, or "down" for one that fails.
    mode: "ok",
    entries: new Map(entries.map((item) => [item.review_id, item])),
    recorded: new Map(),
    listReads: 0,
    ownReads: 0,
    decisions: [],
    decide: () => undefined,
  };
  const sequences = entries.map((item) => Number(item.review_id.at(-1)));
  const status = (json) =>
    state.mode === "ok"
      ? { json }
      : state.mode === "down"
        ? {
            status: 503,
            json: { code: "service_unavailable", message: "Studio is busy." },
          }
        : undefined;
  const respond = (request, path) => {
    if (path === "/api/review-status") {
      state.listReads += 1;
      return status([...state.entries.values()]);
    }
    if (path === "/api/reviews")
      return {
        json: sequences.map((n) => packetFor(n, state.recorded.get(n))),
      };
    for (const n of sequences) {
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
      if (path === `/api/reviews/${reviewId(n)}`)
        return { json: packetFor(n, state.recorded.get(n)) };
      if (path === `/api/review-status/${reviewId(n)}`) {
        state.ownReads += 1;
        return status(state.entries.get(reviewId(n)));
      }
      if (path === `/api/reviews/${reviewId(n)}/decisions`) {
        const body = request.postDataJSON();
        state.decisions.push({ review: n, ...body });
        return state.decide(n, body);
      }
    }
    return undefined;
  };
  return { state, respond };
}

await browserTest(async (newPage) => {
  const errors = [];
  const failures = [];
  // Every part runs against its own mocked Studio, so one failing part does not hide the rest.
  const part = async (name, run) => {
    try {
      await run();
    } catch (error) {
      failures.push(`${name}: ${error.message}`);
    }
  };
  const reviewerPage = async (desk, clock = "fixed") => {
    const opened = await newPage(
      "reviewer",
      ["read", "review"],
      desk.respond,
      viewer,
    );
    errors.push(opened.errors);
    if (clock === "fixed") await opened.page.clock.setFixedTime(now);
    else await opened.page.clock.install({ time: now });
    return opened.page;
  };
  const list = (page) =>
    page.getByRole("navigation", { name: "Review packets" });
  // The reads a newly opened review starts have finished once its own case state is drawn.
  const settled = async (page) => {
    const packet = page.getByRole("article", {
      name: "Selected review packet",
    });
    await packet.getByText("Current assessment", { exact: true }).waitFor();
    return packet;
  };
  const open = async (page, sequence) => {
    await page.goto(`${origin}/#/reviews/${reviewId(sequence)}`);
    await list(page)
      .locator('button[aria-current="true"]')
      .filter({ hasText: reviewId(sequence) })
      .waitFor();
    return settled(page);
  };
  const refresh = async (page, desk) => {
    const before = desk.state.listReads;
    await page.getByRole("button", { name: "Refresh reviews" }).click();
    await until(
      () => desk.state.listReads > before,
      "the review status is read again",
    );
    return settled(page);
  };
  const approve = (packet) =>
    packet.getByRole("button", { name: "Approve packet" });
  const returned = (packet) =>
    packet.getByRole("button", { name: "Return", exact: true });
  const replay = (packet) =>
    packet.getByRole("button", { name: "Replay original decision" });
  const shown = (scope, text) => scope.getByText(text, { exact: true });
  const explained = (page, text) =>
    page.getByRole("alert").filter({ hasText: text }).first();

  await part("deadlines and blockers", async () => {
    const desk = studio([
      entry(1),
      suspended(2),
      blocked(3, "evidence_stale", { decide_by: "2026-12-03T11:00:00Z" }),
      blocked(4, "review_expired", { decide_by: "2026-12-03T11:30:00Z" }),
      entry(5, { decide_by: tomorrow, evidence_valid_until: tomorrow }),
      blocked(7, "release_inactive", { release_status: "published" }),
    ]);
    const page = await reviewerPage(desk);

    // A pending review that can be decided shows its deadline in UTC, whatever the viewer's zone.
    let packet = await open(page, 1);
    await shown(packet, "Decide by 19:30 UTC").waitFor();
    assert.equal(await approve(packet).isEnabled(), true);
    assert.equal(await returned(packet).isEnabled(), true);
    for (const text of Object.values(words))
      assert.equal(await packet.getByText(text).count(), 0);
    const line = packet.locator("time", { hasText: "Decide by" });
    assert.equal(await line.getAttribute("datetime"), today);
    assert.equal(
      await line.getAttribute("title"),
      null,
      "the deadline carries no second time in a tooltip",
    );

    // The date is added when the deadline is not today in UTC, in the list as well.
    await shown(list(page), "Decide by 19:30 UTC on Dec 4").waitFor();
    assert.equal(await shown(list(page), "Decide by 19:30 UTC").count(), 1);
    assert.equal(
      await list(page)
        .getByText(/^Decide by/)
        .count(),
      2,
    );
    packet = await open(page, 5);
    await shown(packet, "Decide by 19:30 UTC on Dec 4").waitFor();
    assert.equal(await approve(packet).isEnabled(), true);

    // Each blocker is explained and the decision controls are disabled.
    for (const [sequence, blocker] of [
      [2, "suspended"],
      [7, "submitted"],
      [3, "evidence_stale"],
      [4, "review_expired"],
    ]) {
      packet = await open(page, sequence);
      await shown(packet, words[blocker]).waitFor();
      assert.equal(await approve(packet).isDisabled(), true, blocker);
      assert.equal(await returned(packet).isDisabled(), true, blocker);
      assert.equal(
        await packet.getByText(/^Decide by/).count(),
        sequence === 2 || sequence === 7 ? 1 : 0,
        `${blocker} deadline`,
      );
    }
  });

  await part("a refused decision", async () => {
    const desk = studio([entry(5, { decide_by: tomorrow })]);
    desk.state.decide = (n) => {
      // The version was suspended after the status was last checked.
      desk.state.entries.set(
        reviewId(n),
        suspended(n, { decide_by: tomorrow }),
      );
      return {
        status: 409,
        json: {
          code: "release_inactive",
          message: "This release is not active.",
        },
      };
    };
    const page = await reviewerPage(desk);
    // It is explained, the typed reason stays, and the status is read again.
    const packet = await open(page, 5);
    await packet.getByLabel("Decision reason").fill(typed);
    const before = desk.state.listReads;
    await approve(packet).click();
    await explained(page, words.suspended).waitFor();
    await shown(packet, words.suspended).waitFor();
    assert.equal(
      await packet.getByLabel("Decision reason").inputValue(),
      typed,
    );
    assert.equal(await approve(packet).isDisabled(), true);
    assert.ok(
      desk.state.listReads > before,
      "status read again after the refusal",
    );
    assert.equal(desk.state.decisions.length, 1);
    assert.equal(desk.state.decisions[0].review, 5);
    assert.equal(desk.state.decisions[0].reason, typed);
    assert.equal(
      await page.getByText("This release is not active.").count(),
      0,
      "the plain explanation replaces the server's short message",
    );
  });

  await part("the status is checked before a decision is sent", async () => {
    const desk = studio([entry(1)]);
    const page = await reviewerPage(desk);
    const packet = await open(page, 1);
    await packet.getByLabel("Decision reason").fill(typed);
    assert.equal(await approve(packet).isEnabled(), true);
    // The version is suspended after the inbox was opened; the screen has not been told.
    desk.state.entries.set(reviewId(1), suspended(1));
    await approve(packet).click();
    await shown(packet, words.suspended).waitFor({ timeout: 10_000 });
    await explained(page, words.suspended).waitFor();
    assert.equal(
      desk.state.decisions.length,
      0,
      "a decision that would be refused is not sent",
    );
    assert.equal(await approve(packet).isDisabled(), true);
    assert.equal(
      await packet.getByLabel("Decision reason").inputValue(),
      typed,
    );
  });

  await part("a status refresh that fails", async () => {
    const desk = studio([suspended(2)]);
    const page = await reviewerPage(desk);
    let packet = await open(page, 2);
    await shown(packet, words.suspended).waitFor();
    desk.state.mode = "down";
    packet = await refresh(page, desk);
    assert.equal(
      await shown(packet, words.suspended).count(),
      1,
      "a blocked review stays blocked after a failed status read",
    );
    assert.equal(await approve(packet).isDisabled(), true);
    assert.equal(await returned(packet).isDisabled(), true);
    assert.equal(await shown(packet, "Decide by 19:30 UTC").count(), 1);
    // Once the status can be read again the screen follows it.
    desk.state.mode = "ok";
    desk.state.entries.set(reviewId(2), entry(2));
    packet = await refresh(page, desk);
    await shown(packet, words.suspended).waitFor({ state: "detached" });
    assert.equal(await approve(packet).isEnabled(), true);
  });

  await part("a first status read that fails", async () => {
    const desk = studio([entry(1)]);
    desk.state.mode = "down";
    const page = await reviewerPage(desk);
    // With no earlier status to fall back on the review cannot be decided, and the screen says so.
    let packet = await open(page, 1);
    assert.equal(
      await shown(packet, words.unchecked).count(),
      1,
      "the reviewer is told the status could not be checked",
    );
    assert.equal(await approve(packet).isDisabled(), true);
    assert.equal(await returned(packet).isDisabled(), true);
    assert.equal(await page.getByText(/Decide by/).count(), 0);
    desk.state.mode = "ok";
    packet = await refresh(page, desk);
    await shown(packet, "Decide by 19:30 UTC").waitFor();
    assert.equal(await shown(packet, words.unchecked).count(), 0);
    assert.equal(await approve(packet).isEnabled(), true);
  });

  await part("a deadline passing", async () => {
    // The evidence deadline is a minute away although the packet itself expires in 2099.
    const soon = "2026-12-03T12:01:00Z";
    const later = "2026-12-03T12:02:00Z";
    const desk = studio([
      entry(8, { decide_by: later, evidence_valid_until: later }),
      entry(9, { decide_by: soon, evidence_valid_until: soon }),
    ]);
    const page = await reviewerPage(desk, "running");
    let packet = await open(page, 9);
    await shown(packet, "Decide by 12:01 UTC").waitFor();
    assert.equal(await approve(packet).isEnabled(), true);
    assert.equal(
      await list(page)
        .getByText(/^Decide by/)
        .count(),
      2,
    );
    desk.state.entries.set(
      reviewId(9),
      blocked(9, "evidence_stale", { decide_by: soon }),
    );
    const before = desk.state.listReads;
    await page.clock.fastForward("01:01");
    await shown(packet, words.evidence_stale).waitFor({ timeout: 10_000 });
    assert.ok(
      desk.state.listReads > before,
      "the status is read again when the deadline passes",
    );
    assert.equal(await approve(packet).isDisabled(), true);
    assert.equal(await returned(packet).isDisabled(), true);
    assert.equal(await packet.getByText(/^Decide by/).count(), 0);
    assert.equal(
      await list(page)
        .getByText(/^Decide by/)
        .count(),
      1,
    );
    // If the status cannot be read when a deadline passes, the review still stops being decidable.
    packet = await open(page, 8);
    await shown(packet, "Decide by 12:02 UTC").waitFor();
    assert.equal(await approve(packet).isEnabled(), true);
    desk.state.mode = "down";
    await page.clock.fastForward("01:00");
    await shown(packet, words.passed).waitFor({ timeout: 10_000 });
    assert.equal(await approve(packet).isDisabled(), true);
    assert.equal(await packet.getByText(/^Decide by/).count(), 0);
    assert.equal(
      await list(page)
        .getByText(/^Decide by/)
        .count(),
      0,
    );
  });

  await part("a decision whose acknowledgement was lost", async () => {
    const desk = studio([entry(1)]);
    const uncertain = () => ({ status: 500, json: { code: "interrupted" } });
    desk.state.decide = uncertain;
    const page = await reviewerPage(desk);
    let packet = await open(page, 1);
    await packet.getByLabel("Decision reason").fill(typed);
    await approve(packet).click();
    await replay(packet).waitFor();
    await packet.getByText(/The acknowledgement is unknown/).waitFor();
    assert.equal(desk.state.decisions.length, 1);
    // Once the review is known to be blocked the replay is not offered.
    desk.state.entries.set(reviewId(1), suspended(1));
    packet = await refresh(page, desk);
    await shown(packet, words.suspended).waitFor();
    assert.equal(
      await replay(packet).isDisabled(),
      true,
      "the replay is not offered for a review that is known to be blocked",
    );
    assert.equal(
      await packet.getByLabel("Decision reason").inputValue(),
      typed,
    );
    // When it can be decided again the replay is offered, and it is checked again before it is sent.
    desk.state.entries.set(reviewId(1), entry(1));
    packet = await refresh(page, desk);
    await shown(packet, words.suspended).waitFor({ state: "detached" });
    assert.equal(await replay(packet).isEnabled(), true);
    desk.state.entries.set(reviewId(1), suspended(1));
    await replay(packet).click();
    await shown(packet, words.suspended).waitFor({ timeout: 10_000 });
    assert.equal(
      desk.state.decisions.length,
      1,
      "a replay that would be refused is not sent",
    );
    assert.equal(await replay(packet).isDisabled(), true);
    // After another lost acknowledgement the recorded outcome is read again without being asked.
    desk.state.entries.set(reviewId(1), entry(1));
    packet = await refresh(page, desk);
    desk.state.decide = (n) => {
      desk.state.entries.set(reviewId(n), suspended(n));
      return uncertain();
    };
    const before = desk.state.listReads;
    await replay(packet).click();
    await until(
      () => desk.state.listReads > before,
      "the recorded outcome is read again after a lost acknowledgement",
    );
    await shown(packet, words.suspended).waitFor();
    assert.equal(await replay(packet).isDisabled(), true);
    assert.equal(desk.state.decisions.length, 2);
    // The replay carries the original packet, reason and request key, and its outcome is shown.
    desk.state.entries.set(reviewId(1), entry(1));
    desk.state.decide = (n) => {
      desk.state.recorded.set(n, "approved");
      desk.state.entries.set(
        reviewId(n),
        blocked(n, "not_pending", { status: "approved" }),
      );
      return { json: packetFor(n, "approved") };
    };
    packet = await refresh(page, desk);
    await replay(packet).click();
    await packet.getByRole("heading", { name: "Approval recorded" }).waitFor();
    assert.equal(desk.state.decisions.length, 3);
    assert.equal(desk.state.decisions[0].reason, typed);
    assert.ok(desk.state.decisions[0].idempotency_key);
    assert.deepEqual(desk.state.decisions[1], desk.state.decisions[0]);
    assert.deepEqual(desk.state.decisions[2], desk.state.decisions[0]);
  });

  await part("a server that does not report review status", async () => {
    const desk = studio([
      entry(1),
      suspended(2),
      blocked(3, "evidence_stale"),
      blocked(4, "review_expired"),
    ]);
    desk.state.mode = "missing";
    desk.state.decide = (n) => {
      desk.state.recorded.set(n, "approved");
      return { json: packetFor(n, "approved") };
    };
    const page = await reviewerPage(desk);
    // Nothing on the screen changes.
    let packet;
    for (const sequence of [1, 2, 3, 4]) {
      packet = await open(page, sequence);
      assert.equal(
        await approve(packet).isEnabled(),
        true,
        `review ${sequence}`,
      );
      assert.equal(
        await returned(packet).isEnabled(),
        true,
        `review ${sequence}`,
      );
      assert.equal(await page.getByText(/Decide by/).count(), 0);
      for (const text of Object.values(words))
        assert.equal(await page.getByText(text).count(), 0);
    }
    // A decision is sent as before, with no status read in front of it.
    await packet.getByLabel("Decision reason").fill(typed);
    await approve(packet).click();
    await packet.getByRole("heading", { name: "Approval recorded" }).waitFor();
    assert.equal(desk.state.ownReads, 0);
    assert.equal(desk.state.decisions.length, 1);
  });

  await part("the requester's own request", async () => {
    const desk = studio([entry(6)]);
    let runReads = 0;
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
        if (
          path.startsWith("/api/finance/cases/") &&
          request.method() === "PUT"
        )
          return { json: { generation: 1 } };
        if (path === "/api/submissions")
          return { status: 202, json: runFor(6) };
        if (path === `/api/runs/${runId(6)}`) {
          runReads += 1;
          return { json: runFor(6) };
        }
        return desk.respond(request, path);
      },
      viewer,
    );
    errors.push(requester.errors);
    await requester.page.clock.setFixedTime(now);
    await requester.page.goto(`${origin}/#/workflows/${workflowId}`);
    const form = requester.page.getByRole("region", {
      name: "Pricing request",
      exact: true,
    });
    await form.getByRole("button", { name: "Submit pricing request" }).click();
    await form.getByRole("heading", { name: "Awaiting review" }).waitFor();
    const refreshed = async (next, mode = "ok") => {
      desk.state.entries.set(reviewId(6), next);
      desk.state.mode = mode;
      await form.getByRole("button", { name: "Refresh status" }).click();
    };
    const startNew = form.getByRole("button", { name: "Start a new request" });
    const deadline = form.getByText(/A reviewer must decide by/);
    const dueToday = shown(form, "A reviewer must decide by 19:30 UTC.");
    const dueTomorrow = shown(
      form,
      "A reviewer must decide by 19:30 UTC on Dec 4.",
    );

    // The requester follows the same deadline, in UTC.
    await dueToday.waitFor();

    // A read that fails does not end the deadline display, and the next poll asks again.
    let asked = desk.state.ownReads;
    await refreshed(entry(6, { decide_by: tomorrow }), "down");
    await until(
      () => desk.state.ownReads > asked + 1,
      "the status is asked for again on the next poll after a failed read",
    );
    assert.equal(
      await dueToday.count(),
      1,
      "the last known deadline stays after a failed read",
    );
    desk.state.mode = "ok";
    await dueTomorrow.waitFor();

    await refreshed(suspended(6));
    await shown(
      form,
      "This version was suspended. Your request is on hold until a release owner restores and activates the version.",
    ).waitFor();
    await dueToday.waitFor();
    await refreshed(
      blocked(6, "release_inactive", { release_status: "published" }),
    );
    await shown(
      form,
      "This version is not active. Your request is on hold until a release owner activates it.",
    ).waitFor();
    await refreshed(blocked(6, "release_inactive", { release_status: null }));
    await shown(
      form,
      "This version is not active. Your request is on hold until a release owner makes it active.",
    ).waitFor();
    assert.equal(await dueToday.count(), 1);

    await refreshed(blocked(6, "evidence_stale"));
    await shown(
      form,
      "The evidence for this request is now too old, so it can no longer be approved. Start a new request.",
    ).waitFor();
    assert.equal(await deadline.count(), 0);
    assert.equal(await startNew.isEnabled(), true);

    await refreshed(blocked(6, "review_expired", { status: "expired" }));
    await shown(
      form,
      "This review expired before a reviewer decided, so the request can no longer be approved. Start a new request.",
    ).waitFor();
    assert.equal(await deadline.count(), 0);
    assert.equal(await startNew.isEnabled(), true);

    // Without review status the request screen is as it was, and the server is not polled for it.
    asked = desk.state.ownReads;
    await refreshed(entry(6), "missing");
    await form.getByText(/review expired/).waitFor({ state: "detached" });
    await form.getByRole("heading", { name: "Awaiting review" }).waitFor();
    assert.equal(await deadline.count(), 0);
    assert.equal(await form.getByText(/on hold|too old/).count(), 0);
    const polls = runReads;
    await until(() => runReads > polls + 1, "the run is polled again");
    assert.equal(
      desk.state.ownReads,
      asked + 1,
      "a server without review status is asked once for each refresh",
    );
  });

  assert.deepEqual(failures, []);
  assert.deepEqual(errors.flat(), []);
  console.log(
    "PASS reviewer and requester see deadlines and blocked reviews; a failed status read enables nothing; a server without review status changes nothing",
  );
});
