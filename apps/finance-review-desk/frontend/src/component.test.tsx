import assert from "node:assert/strict";
import { test } from "node:test";
import { createRef } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import type { ACR, Assessment, FinanceFields, Session } from "./api";
import { DeskDetails } from "./DeskDetails";
import { Queue } from "./Queue";
import { SyntheticBanner } from "./ui";

const now = Date.parse("2026-11-13T17:00:00Z");
const record: ACR = {
  acr_id: "ACR-F02",
  revision: 4,
  agreement_id: "AGR-F02",
  customer: "Fictional Alder Packaging",
  title: "Scope description change",
  source_as_of: "2026-11-13T08:15:00Z",
  scenario: "return",
};
const fields: FinanceFields = {
  acr_id: record.acr_id,
  revision: record.revision,
  agreement_id: record.agreement_id,
  recommendation: "return",
  guideline_version: "2026.1",
  findings: ["Clarify the scope."],
  source_as_of: record.source_as_of!,
  synthetic: true,
};
const item: Assessment = {
  id: "asm_12345678901234567890123456789012",
  request_key: "original-key",
  inputs: fields,
  subject: "fixture-analyst",
  team: "fixture-team",
  intent_state: "accepted",
  run_id: "run",
  created_at: "2026-11-13T16:55:00Z",
  supersedes: null,
  error: null,
  run: null,
  handoff: null,
  review: {
    packet: {
      id: "packet",
      submitter: "fixture-analyst",
      fields,
      origins: {},
      receipt_digests: {},
      created_at: "2026-11-13T16:55:00Z",
      expires_at: "2026-11-13T17:15:00Z",
      evidence_max_age_seconds: 3600,
    },
    packet_digest: "digest",
    status: "pending",
    decision: null,
  },
  events: {
    cursor: null,
    count: 0,
    has_more: false,
    reconciliation_required: false,
    items: [],
  },
};
const reviewer: Session = {
  authenticated: true,
  subject: "fixture-reviewer",
  team: "fixture-team",
  permissions: ["read", "review"],
  csrf: "",
  synthetic: true,
};
const noop = () => {};

function details(assessment = item, session = reviewer, fresh = true) {
  return renderToStaticMarkup(
    <DeskDetails
      record={record}
      item={assessment}
      history={[]}
      session={session}
      now={now}
      fresh={fresh}
      loading={false}
      error=""
      actionError=""
      busy={null}
      localCreatePending={false}
      onAction={noop}
      onRefresh={noop}
      onOpen={noop}
      onDraft={noop}
      draft={undefined}
      pendingDecision={undefined}
      evidence={null}
      evidenceLoading={false}
      evidenceError=""
      onEvidence={noop}
      headingRef={createRef<HTMLHeadingElement>()}
      acknowledged={null}
    />,
  );
}

test("review detail renders separate approval and rejection controls with the exact business facts", () => {
  const markup = details();
  assert.match(markup, /<textarea[^>]+id="decision-reason"[^>]+required/);
  assert.match(markup, /Approve return for changes/);
  assert.match(markup, /Reject assessment/);
  assert.match(markup, /Clarify the scope/);
  assert.match(markup, /Not connected/);
  assert.equal((markup.match(/disabled=""/g) ?? []).length, 0);
});

test("a submitting identity sees the review with disabled decision controls", () => {
  const markup = details(item, { ...reviewer, subject: item.subject });
  assert.match(markup, /An independent COE reviewer must decide this packet/);
  assert.match(markup, /<textarea[^>]+readOnly/);
  assert.equal((markup.match(/disabled=""/g) ?? []).length, 2);
  assert.match(
    details(item, reviewer, false),
    /Refresh the assessment before recording a decision/,
  );
});

test("event reconciliation and saved disposition render their separate receipts", () => {
  const markup = details({
    ...item,
    review: null,
    handoff: {
      fields,
      run_id: "run",
      release_id: "release",
      release_digest: "release-hash",
      packet_digest: "packet-hash",
      decision: "approve",
      publication_receipt_id: "receipt",
      saved_at: item.created_at,
      springboard_status: "not_connected",
      record_type: "local_coe",
      synthetic: true,
    },
    events: { ...item.events, reconciliation_required: true },
  });
  assert.match(markup, /Reconcile events/);
  assert.doesNotMatch(markup, /Pull events/);
  assert.match(markup, /Local COE disposition/);
  assert.match(
    markup,
    /<dt>Publication receipt<\/dt><dd><code>receipt<\/code>/,
  );
});

test("queue and fixture boundary use semantic markup", () => {
  const markup = renderToStaticMarkup(
    <>
      <SyntheticBanner />
      <Queue
        view="queue"
        rows={[{ key: "queue-key", record, assessment: null }]}
        total={1}
        query="ACR"
        selected="queue-key"
        loading={false}
        error=""
        now={now}
        locked={false}
        onQuery={noop}
        onSelect={noop}
        onRefresh={noop}
      />
    </>,
  );
  assert.match(markup, /Synthetic data only/);
  assert.match(
    markup,
    /<ul class="queue-list"><li><button[^>]+aria-current="true"/,
  );
  assert.match(markup, /aria-label="Clear search"/);
  assert.match(markup, /Scope description change/);
});
