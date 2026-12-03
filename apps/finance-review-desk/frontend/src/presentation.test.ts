import assert from "node:assert/strict";
import { test } from "node:test";
import type { Assessment, FinanceFields, Review } from "./api";
import {
  activeRun,
  confirmRequestText,
  execution,
  fieldsOf,
  freshness,
  recommendation,
  reviewCandidate,
  reviewStatus,
  utc,
} from "./presentation";

const inputs = { acr_id: "ACR-F01", revision: 2, agreement_id: "AGR-F01" };
const fields: FinanceFields = {
  ...inputs,
  recommendation: "return",
  guideline_version: "2026.1",
  findings: ["Correct the scope."],
  source_as_of: "2026-11-13T08:15:00Z",
  synthetic: true,
};
const created_at = "2026-11-13T10:00:00Z";
const expires_at = "2026-11-13T10:15:00Z";
const review: Review = {
  packet: {
    id: "packet",
    submitter: "analyst",
    fields,
    origins: {},
    receipt_digests: {},
    created_at,
    expires_at,
    evidence_max_age_seconds: 900,
  },
  packet_digest: "digest",
  status: "pending",
  decision: null,
};
const assessment: Assessment = {
  id: "assessment",
  inputs,
  request_key: "desk-original",
  subject: "analyst",
  team: "team",
  intent_state: "accepted",
  release_id: "finance-v1-release",
  release_digest: "finance-v1-digest",
  release_version: 1,
  run_id: "run",
  created_at,
  supersedes: null,
  run: null,
  review,
  handoff: null,
  error: null,
  events: {
    cursor: null,
    count: 0,
    has_more: false,
    reconciliation_required: false,
    items: [],
  },
};

test("an expiring packet changes freshness and review while preserving the recommendation", () => {
  const before = Date.parse(expires_at) - 1;
  const after = Date.parse(expires_at);
  assert.equal(
    freshness(assessment, true, before),
    "Packet within review window",
  );
  assert.equal(freshness(assessment, false, before), "Refresh required");
  assert.equal(freshness(assessment, true, after), "Review packet expired");
  assert.equal(reviewStatus(assessment, before), "Awaiting independent review");
  assert.equal(reviewStatus(assessment, after), "Expired");
  assert.equal(
    recommendation(fieldsOf(assessment)!.recommendation),
    "Return for changes",
  );
});

test("approved return stays approved after the decision window", () => {
  const approved: Assessment = {
    ...assessment,
    review: {
      ...review,
      status: "approved",
      decision: {
        decision: "approve",
        reviewer: "reviewer",
        reason: "Clarify scope",
        decided_at: created_at,
      },
    },
  };
  assert.equal(reviewStatus(approved, Date.parse(expires_at)), "Approved");
  assert.equal(
    freshness(approved, true, Date.parse(expires_at)),
    "Review recorded",
  );
  assert.equal(
    recommendation(fieldsOf(approved)!.recommendation),
    "Return for changes",
  );
});

test("review discovery uses safe summaries and excludes blocked runs without review", () => {
  const summary: Assessment = {
    ...assessment,
    review: null,
    last_observed_status: "queued",
  };
  assert.equal(reviewCandidate(summary), true);
  assert.equal(
    reviewCandidate({ ...summary, last_observed_status: null }),
    true,
  );
  assert.equal(
    reviewCandidate({ ...summary, last_observed_status: "blocked" }),
    false,
  );
  assert.equal(
    reviewCandidate({ ...summary, run_id: null, last_observed_status: null }),
    false,
  );
  assert.equal(
    reviewCandidate({
      ...summary,
      last_observed_status: "completed",
      review_summary: {
        review_id: "packet",
        packet_digest: "digest",
        status: "approved",
      },
    }),
    true,
  );
  assert.equal(execution(summary), "Queued");
  assert.equal(
    execution({
      ...summary,
      run_id: null,
      last_observed_status: null,
      intent_state: "unknown",
    }),
    "Acknowledgement unknown",
  );
  assert.equal(activeRun("queued"), true);
  assert.equal(activeRun("awaiting_review"), false);
});

test("dates display as UTC and incomplete values remain unavailable", () => {
  assert.equal(utc("2026-11-13T03:00:00-05:00"), "Nov 13, 2026, 8:00 AM UTC");
  assert.equal(utc("not-a-date"), "Unavailable");
  assert.equal(utc(null), "Unavailable");
});

test("new request confirmation describes the verified active release when available", () => {
  assert.equal(
    confirmRequestText(inputs, 2),
    "ACR-F01 · Revision 2 · Agreement AGR-F01. The active workflow release is version 2.",
  );
  assert.equal(
    confirmRequestText(inputs),
    "ACR-F01 · Revision 2 · Agreement AGR-F01. The Desk uses its active workflow release when it records this request.",
  );
});
