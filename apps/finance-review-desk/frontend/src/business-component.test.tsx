import assert from "node:assert/strict";
import { test } from "node:test";
import { renderToStaticMarkup } from "react-dom/server";
import type { Session } from "./api";
import type {
  BusinessAssessment,
  BusinessPolicy,
  CaseSnapshot,
  Proposal,
  SourceFreshness,
} from "./business-api";
import {
  simulatorContext,
  sourceDeadline,
  sourceFreshness,
} from "./business-api";
import {
  BusinessAssessmentPanel,
  BusinessProposal,
} from "./BusinessAssessment";
import { queueMetrics } from "./BusinessDesk";
import {
  BusinessDossier,
  exampleDossier,
  validateDossier,
} from "./BusinessDossier";
import {
  BusinessOperations,
  eventReconciliationRequired,
  simulatorDraftValues,
  updateSimulatorDraft,
} from "./BusinessOperations";

const now = new Date("2026-11-16T12:05:00Z");
const dossier = exampleDossier(now);
const proposal: Proposal = {
  acr_id: dossier.acr_id,
  revision: dossier.revision,
  agreement_id: dossier.agreement_id,
  policy_id: dossier.policy_id,
  policy_digest: "demo-policy-digest",
  recommendation: "return",
  findings: [
    {
      id: "LINE-1",
      kind: "machine_price",
      outcome: "below_reference",
      rule_id: "demo-price-reference-v1",
      citation: {
        document_id: "DOC-1",
        document_digest: "document-content-digest",
        line: 2,
      },
      comparison: {
        current: "100.00",
        requested: "105.00",
        pc1: "110.00",
        preferred: "115.00",
        currency: "USD",
        unit: "each",
        delta: "5.00",
        meets_pc1: false,
        meets_preferred: false,
      },
    },
  ],
  route: {
    action: "return",
    change_type: "machine_price",
    approval_level: null,
    recipient_role: "Demo sales admin",
    corrections: ["Revise the requested price."],
  },
  note: "Fictional example.",
  source_as_of: dossier.source_as_of,
  synthetic: true,
  context: {
    division: dossier.division,
    effective_on: dossier.effective_on,
    opa_status: dossier.opa_status,
  },
};
const item: BusinessAssessment = {
  id: "asm_0123456789abcdef0123456789abcdef",
  request_key: "request-key",
  inputs: { generation: 1, dossier },
  subject: "author",
  team: "demo",
  intent_state: "accepted",
  release_id: "release",
  release_digest: "release-digest",
  release_version: 1,
  run_id: "run",
  created_at: now.toISOString(),
  supersedes: null,
  run: null,
  handoff: null,
  error: null,
  events: {
    cursor: null,
    count: 0,
    has_more: false,
    reconciliation_required: false,
    items: [],
  },
  current: true,
  review: {
    status: "pending",
    packet_digest: "packet-digest",
    decision: null,
    packet: {
      id: "review",
      submitter: "author",
      fields: proposal,
      origins: {},
      receipt_digests: {},
      created_at: now.toISOString(),
      expires_at: "2026-11-16T12:10:00Z",
      evidence_max_age_seconds: 1800,
    },
  },
};
const snapshot: CaseSnapshot = {
  acr_id: dossier.acr_id,
  generation: 1,
  revision: dossier.revision,
  division: dossier.division,
  agreement_id: dossier.agreement_id,
  source_as_of: dossier.source_as_of,
  source_fresh: true,
  updated_at: now.toISOString(),
  age_seconds: 0,
  current_run: {
    run_id: "run",
    generation: 1,
    status: "awaiting_review",
    release_id: "release",
    created_at: now.toISOString(),
    finished_at: null,
    review_id: "review",
  },
  current_disposition: null,
  assignment: null,
  downstream: null,
  dossier,
  history: [],
  history_truncated: false,
  policy_disclaimer: "Fictional example.",
  sla: "not_configured",
  risk: "not_configured",
};
const reviewer: Session = {
  authenticated: true,
  subject: "reviewer",
  team: "demo",
  permissions: ["read", "review"],
  csrf: "",
  synthetic: true,
  workspace_mode: "business",
};
const policy: BusinessPolicy = {
  policy: {
    id: dossier.policy_id,
    approval_level: "review-level-from-policy",
    freshness_max_age_seconds: 1800,
  },
  digest: proposal.policy_digest,
  disclaimer: "Fictional example.",
  unresolved_decisions: [],
  roles: [
    {
      subject: "reviewer",
      role: "independent_coe",
      divisions: [dossier.division],
      approval_levels: ["review-level-from-policy"],
    },
  ],
};
const noop = () => {};

function review(
  current = snapshot,
  reviewerSession = reviewer,
  assessment = item,
  fresh = true,
  sourceStatus: SourceFreshness = current.source_fresh ? "fresh" : "stale",
  currentPolicy: BusinessPolicy | null = policy,
) {
  return renderToStaticMarkup(
    <BusinessAssessmentPanel
      assessment={assessment}
      snapshot={current}
      session={reviewerSession}
      policy={currentPolicy}
      reason="Review reason retained"
      onReason={noop}
      onDecide={noop}
      onConsume={noop}
      onReplayAssessment={noop}
      onReplayDecision={noop}
      onRefresh={noop}
      onError={noop}
      pending={false}
      busy={false}
      fresh={fresh}
      sourceStatus={sourceStatus}
      loading={false}
      now={now.getTime()}
    />,
  );
}

test("the explicit demo example has a matching source timestamp and preserves zero distinctly from missing", () => {
  assert.equal(dossier.source_as_of, "2026-11-16T12:05:00Z");
  assert.match(
    dossier.documents[0].text,
    /DEMO\|2026-11-16T12:05:00Z\|2026-11-16\|none/,
  );
  assert.deepEqual(validateDossier(dossier, "", 0), {});
  assert.equal(dossier.changes[0].requested, "120.00");
  const amounts = {
    ...dossier,
    changes: [{ ...dossier.changes[0], current: "0.00", pc1: null }],
  };
  assert.deepEqual(validateDossier(amounts, "", 0), {});
  const markup = renderToStaticMarkup(
    <BusinessProposal
      proposal={{
        ...proposal,
        findings: [
          {
            ...proposal.findings[0],
            comparison: {
              ...proposal.findings[0].comparison!,
              current: "0.00",
              pc1: null,
            },
          },
        ],
      }}
      dossier={amounts}
    />,
  );
  assert.match(markup, /<dt>Current<\/dt><dd>0\.00<\/dd>/);
  assert.match(markup, /<dt>PC1<\/dt><dd>Missing<\/dd>/);
});

test("the dossier form renders all editable controls inert during a pending save", () => {
  const initial = {
    ...dossier,
    documents: [
      ...dossier.documents,
      { id: "DOC-2", text: "Second source document" },
    ],
    changes: [
      ...dossier.changes,
      { ...dossier.changes[0], id: "LINE-2", document_id: "DOC-2" },
    ],
  };
  const editor = (saving: boolean) =>
    renderToStaticMarkup(
      <BusinessDossier
        initial={initial}
        generation={1}
        locked={saving}
        saving={saving}
        onSave={noop}
        onClose={noop}
        onDirty={noop}
      />,
    );
  const markup = editor(true);
  const fieldsets: boolean[] = [];
  for (const tag of markup.match(
    /<\/?fieldset\b[^>]*>|<(?:input|textarea|button)\b[^>]*>/g,
  ) ?? []) {
    const disabled = tag.includes('disabled=""');
    if (tag.startsWith("<fieldset")) fieldsets.push(disabled);
    else if (tag === "</fieldset>") fieldsets.pop();
    else assert.ok(disabled || fieldsets.includes(true), tag);
  }
  assert.match(markup, /Remove document 2/);
  assert.match(markup, /Remove change line 2/);
  assert.match(markup, /aria-busy="true"/);
  assert.doesNotMatch(editor(false), /disabled=""/);
  for (const result of [markup, editor(false)]) {
    assert.match(result, /Second source document/);
    assert.match(result, /value="120.00"/);
  }
});

test("business review displays proposal, rule evidence and matched source without conflating return and rejection", () => {
  const markup = review();
  assert.match(markup, /Approve return for changes/);
  assert.match(markup, /Reject assessment/);
  assert.match(markup, /<dt>Delta<\/dt><dd>5\.00<\/dd>/);
  assert.match(markup, /Source DOC-1, line 2/);
  assert.match(markup, /document-content-digest/);
  assert.match(markup, /demo-price-reference-v1/);
  assert.match(markup, /Revise the requested price/);
});

test("review and replay require the fixture grant for the active policy level even on a return", () => {
  assert.equal(proposal.route.approval_level, null);
  assert.doesNotMatch(review(), /disabled=""/);
  const revoked = {
    ...policy,
    roles: [{ ...policy.roles[0], approval_levels: ["another-level"] }],
  };
  const wrongDivision = {
    ...policy,
    roles: [{ ...policy.roles[0], divisions: ["OTHER"] }],
  };
  for (const grant of [revoked, wrongDivision, null]) {
    const markup = review(snapshot, reviewer, item, true, "fresh", grant);
    assert.match(markup, /readOnly=""[^>]*>Review reason retained/);
    assert.equal((markup.match(/disabled=""/g) ?? []).length, 2);
    assert.match(
      markup,
      grant ? /lacks review eligibility/ : /verify the current review grant/,
    );
  }
  const replay = {
    ...item,
    decision_intents: [
      {
        subject: reviewer.subject!,
        intent_state: "unknown" as const,
        request_key: "original-key",
        packet_digest: item.review!.packet_digest,
        decision: "approve" as const,
        reason: "Original reason",
        created_at: now.toISOString(),
        error: null,
      },
    ],
  };
  assert.match(
    review(snapshot, reviewer, replay, true, "fresh", revoked),
    /<button[^>]*disabled=""[^>]*><span[^>]*>Replay original decision/,
  );
  assert.doesNotMatch(review(snapshot, reviewer, replay), /disabled=""/);
});

test("assessment execution history is a named keyboard-focusable list", () => {
  const markup = review(snapshot, reviewer, {
    ...item,
    run: {
      id: "run",
      status: "awaiting_review",
      release_id: "release",
      release_digest: "release-digest",
      version: 1,
      result: null,
      approval: { status: "pending" },
      reason: null,
      steps: [
        {
          node_id: "step",
          sequence: 1,
          label: "Check source",
          status: "completed",
          time: now.toISOString(),
        },
      ],
    },
  });
  assert.match(
    markup,
    /<ol class="timeline" tabindex="0" aria-label="Assessment execution steps">/,
  );
});

test("historical, stale and same-identity packets keep their reason and disable a fresh decision", () => {
  for (const [markup, explanation] of [
    [review({ ...snapshot, generation: 2 }), /This generation was superseded/],
    [
      review({ ...snapshot, source_fresh: false }, reviewer, {
        ...item,
        current: false,
      }),
      /The case source is stale or incomplete/,
    ],
    [
      review(snapshot, { ...reviewer, subject: "author" }),
      /An independent COE reviewer must decide this packet/,
    ],
    [
      review(snapshot, reviewer, item, false),
      /Refresh the case and assessment before recording a decision/,
    ],
  ] as const) {
    assert.match(markup, explanation);
    assert.match(markup, /<textarea[^>]+readOnly[^>]*>Review reason retained/);
    assert.equal((markup.match(/disabled=""/g) ?? []).length, 2);
  }
});

test("a rejected run cannot hide a prior authoritative return from the metrics", () => {
  const saved = {
    run_id: "previous",
    generation: 1,
    review_id: "previous-review",
    decision_id: "decision",
    packet_digest: "packet-digest",
    result_digest: "result-digest",
    recommendation: "return" as const,
    published_at: now.toISOString(),
    current: true,
  };
  const laterRejected: CaseSnapshot = {
    ...snapshot,
    current_run: { ...snapshot.current_run!, status: "rejected" },
    current_disposition: saved,
  };
  assert.deepEqual(
    queueMetrics([
      laterRejected,
      { ...snapshot, current_disposition: { ...saved, current: false } },
    ]),
    { total: 2, pending: 1, continue: 0, returned: 1 },
  );
});

test("the simulator shows an earlier generation's posting success as historical even when its revision matches", () => {
  const downstream = {
    generation: 1,
    current: true,
    revision: snapshot.revision,
    sequence: 5,
    status: "posting_succeeded",
    source_time: now.toISOString(),
    received_at: now.toISOString(),
  };
  const operations = (caseSnapshot: CaseSnapshot, fresh = true) =>
    renderToStaticMarkup(
      <BusinessOperations
        snapshot={caseSnapshot}
        policy={null}
        session={reviewer}
        fresh={fresh}
        busy={false}
        mutate={noop}
        onRefreshCase={async () => {}}
        onError={noop}
      />,
    );
  const current = operations({ ...snapshot, downstream });
  assert.match(
    current,
    /<dt>Current simulation status<\/dt><dd>Posting success reported<\/dd>/,
  );
  assert.match(
    operations({ ...snapshot, downstream }, false),
    /Last checked simulation status/,
  );
  const historical = operations({
    ...snapshot,
    generation: 2,
    downstream: { ...downstream, current: false },
  });
  assert.match(
    historical,
    /<dt>Historical simulation report<\/dt><dd>Posting success reported<\/dd>/,
  );
  assert.match(historical, /<dt>Reported generation<\/dt><dd>1<\/dd>/);
  assert.match(
    historical.replaceAll("<!-- -->", ""),
    /The report belongs to generation 1\. The current case is generation 2\./,
  );
  assert.doesNotMatch(historical, /Current simulation status/);
});

test("a pending review loses source eligibility at the conservative server cutoff", () => {
  const serverDate = new Date(
    Date.parse(snapshot.source_as_of) + 1_798_000,
  ).toUTCString();
  const observation = { date: serverDate, sentAt: 10, receivedAt: 60 };
  const deadline = sourceDeadline(snapshot, 1800, observation);
  assert.equal(deadline, 1010);
  const before = sourceFreshness(
    snapshot,
    deadline,
    observation.receivedAt,
    true,
  );
  assert.equal(before, "fresh");
  assert.doesNotMatch(
    review(snapshot, reviewer, item, true, before),
    /disabled=""/,
  );
  const atCutoff = sourceFreshness(snapshot, deadline, 1010, true);
  assert.equal(atCutoff, "stale");
  const markup = review(snapshot, reviewer, item, true, atCutoff);
  assert.match(markup, /Source freshness blocked/);
  assert.match(markup, /The case source is stale or incomplete/);
  assert.match(markup, /<textarea[^>]+readOnly[^>]*>Review reason retained/);
  assert.equal((markup.match(/disabled=""/g) ?? []).length, 2);
  assert.doesNotMatch(markup, /The review window expired/);

  const noServerDate = sourceDeadline(snapshot, 1800, {
    ...observation,
    date: null,
  });
  assert.equal(noServerDate, null);
  assert.equal(
    sourceFreshness(snapshot, noServerDate, 60, true),
    "refresh_required",
  );
  assert.match(
    review(snapshot, reviewer, item, true, "refresh_required"),
    /Refresh the case and assessment before recording a decision/,
  );
});

test("an expired cursor stays blocked until the case and reloaded event snapshot agree", () => {
  const report = {
    generation: 2,
    current: true,
    revision: snapshot.revision,
    sequence: 101,
    status: "approved",
    source_time: now.toISOString(),
    received_at: now.toISOString(),
  };
  const page = { events: [], next_cursor: null, snapshot: report };
  assert.equal(
    eventReconciliationRequired(report, page, true),
    true,
    "an expired cursor needs an explicit read",
  );
  assert.equal(
    eventReconciliationRequired({ ...report, sequence: 100 }, page, false),
    true,
    "the parent case must catch up after the cursorless read",
  );
  assert.equal(
    eventReconciliationRequired({ ...report, generation: 1 }, page, false),
    true,
    "the same sequence from another generation cannot unlock writes",
  );
  assert.equal(
    eventReconciliationRequired({ ...report, current: false }, page, false),
    true,
    "the case can become historical while the event page loads",
  );
  assert.equal(
    eventReconciliationRequired(report, page, false),
    false,
    "a matching case refresh unlocks the next sequence",
  );
  assert.equal(
    eventReconciliationRequired(null, { ...page, snapshot: null }, false),
    false,
    "an empty report stream can accept its first event",
  );
});

test("a simulator draft retains typed facts and its defaults across intervening case changes", () => {
  const current = simulatorContext(snapshot);
  const opened = {
    id: "",
    sequence: null,
    revision: null,
    status: "submitted" as const,
    sourceTime: "",
    context: null,
  };
  const firstEdit = updateSimulatorDraft(opened, { id: "event-1" }, current);
  const refreshed = {
    generation: 2,
    revision: snapshot.revision + 1,
    nextSequence: 8,
  };
  const edited = updateSimulatorDraft(
    firstEdit,
    { sequence: "", sourceTime: now.toISOString() },
    refreshed,
  );
  assert.equal(edited.id, "event-1");
  assert.equal(edited.sourceTime, now.toISOString());
  assert.deepEqual(simulatorDraftValues(firstEdit, refreshed), {
    sequence: "1",
    revision: String(snapshot.revision),
    contextChanged: true,
  });
  assert.deepEqual(simulatorDraftValues(edited, refreshed), {
    sequence: "",
    revision: String(snapshot.revision),
    contextChanged: true,
  });
  assert.deepEqual(
    simulatorDraftValues({ ...edited, context: refreshed }, refreshed),
    {
      sequence: "",
      revision: String(refreshed.revision),
      contextChanged: false,
    },
  );
  assert.equal(
    simulatorDraftValues(firstEdit, {
      ...current,
      generation: current.generation + 1,
    }).contextChanged,
    true,
    "a new generation could otherwise adopt the event even at the same source revision",
  );
});
