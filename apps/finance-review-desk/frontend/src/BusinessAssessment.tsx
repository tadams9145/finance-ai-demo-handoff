import { useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import { Archive, FileText, RefreshCw, ShieldCheck } from "lucide-react";
import { DeskRequestError, request } from "./api";
import type { Decision, Evidence, Session } from "./api";
import { businessAssessmentPath, unresolved } from "./business-api";
import type {
  BusinessAssessment as Assessment,
  CaseSnapshot,
  Dossier,
  Proposal,
  SourceFreshness,
} from "./business-api";
import { recommendation, utc, words } from "./presentation";
import {
  Badge,
  Button,
  Diagnostics,
  Disclosure,
  Loading,
  Notice,
  SectionTitle,
} from "./ui";

export function Facts({
  items,
  className = "facts",
}: {
  items: [string, ReactNode][];
  className?: string;
}) {
  return (
    <dl className={className}>
      {items.map(([label, value]) => (
        <div key={label}>
          <dt>{label}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  );
}

const outcomeLabel: Record<Proposal["findings"][number]["outcome"], string> = {
  passes: "Meets both references",
  below_reference: "Below a reference",
  opa_in_flight: "Return · OPA in flight",
};

export function BusinessProposal({
  proposal,
  dossier,
}: {
  proposal: Proposal;
  dossier: Dossier;
}) {
  return (
    <div className="business-proposal">
      <div className="business-route">
        <div className="business-row">
          <h4>Proposed local disposition</h4>
          <Badge
            tone={proposal.recommendation === "return" ? "warning" : "success"}
          >
            {recommendation(proposal.recommendation)}
          </Badge>
        </div>
        <Facts
          items={[
            [
              "Action",
              proposal.route.action === "route"
                ? "Route for approval"
                : "Return for changes",
            ],
            ["Change type", words(proposal.route.change_type)],
            ["Recipient", proposal.route.recipient_role],
            [
              "Approval level",
              proposal.route.approval_level ?? "Does not apply",
            ],
          ]}
        />
        {proposal.route.corrections.length > 0 && (
          <div className="findings">
            <h4>Requested corrections</h4>
            <ul>
              {proposal.route.corrections.map((correction, index) => (
                <li key={index}>{correction}</li>
              ))}
            </ul>
          </div>
        )}
        <div className="findings">
          <h4>Specialist note</h4>
          <p>{proposal.note}</p>
        </div>
      </div>
      <Facts
        items={[
          ["Division", proposal.context.division],
          ["Effective date", proposal.context.effective_on],
          [
            "OPA status",
            proposal.context.opa_status === "in_flight"
              ? "In flight"
              : "No in-flight OPA",
          ],
          ["Source as of", utc(proposal.source_as_of)],
          ["Demo policy", <code>{proposal.policy_id}</code>],
        ]}
      />
      <h4>Findings by change line</h4>
      <ul className="business-findings">
        {proposal.findings.map((finding) => {
          const { citation, comparison } = finding;
          const source = dossier.documents
            .find((document) => document.id === citation.document_id)
            ?.text.split("\n")[citation.line - 1];
          return (
            <li className="business-finding" key={finding.id}>
              <div className="business-row">
                <h4>
                  <code>{finding.id}</code> · {words(finding.kind)}
                </h4>
                <Badge
                  tone={finding.outcome === "passes" ? "success" : "warning"}
                >
                  {outcomeLabel[finding.outcome]}
                </Badge>
              </div>
              <p className="helper">
                Demo rule <code>{finding.rule_id}</code>
              </p>
              {comparison ? (
                <>
                  <Facts
                    items={[
                      ["Current", comparison.current ?? "Missing"],
                      ["Requested", comparison.requested ?? "Missing"],
                      ["Delta", comparison.delta],
                      ["PC1", comparison.pc1 ?? "Missing"],
                      ["Preferred", comparison.preferred ?? "Missing"],
                      [
                        "Currency / unit",
                        `${comparison.currency} / ${comparison.unit}`,
                      ],
                    ]}
                  />
                  <p className="helper">
                    PC1 threshold {comparison.meets_pc1 ? "met" : "missed"} ·
                    Preferred threshold{" "}
                    {comparison.meets_preferred ? "met" : "missed"}
                  </p>
                </>
              ) : (
                <p className="helper">
                  The demo OPA rule bypassed price comparison for this change.
                </p>
              )}
              <Disclosure
                title={`Source ${citation.document_id}, line ${citation.line}`}
              >
                {source !== undefined && (
                  <pre
                    tabIndex={0}
                    aria-label={`Cited source line ${citation.line}`}
                  >
                    {source}
                  </pre>
                )}
                <Facts
                  className="metadata"
                  items={[
                    [
                      "Document digest",
                      <code>{citation.document_digest}</code>,
                    ],
                  ]}
                />
              </Disclosure>
            </li>
          );
        })}
      </ul>
      <Disclosure title="Policy identity">
        <Facts
          className="metadata"
          items={[
            ["Policy digest", <code>{proposal.policy_digest}</code>],
            ["Data", "Synthetic demonstration"],
          ]}
        />
      </Disclosure>
    </div>
  );
}

function RunEvidence({
  assessmentId,
  onError,
}: {
  assessmentId: string;
  onError: (error: unknown) => void;
}) {
  const [evidence, setEvidence] = useState<Evidence | null>(null);
  const [loading, setLoading] = useState(false);
  const [failure, setFailure] = useState("");
  const pending = useRef<AbortController | null>(null);
  useEffect(() => () => pending.current?.abort(), [assessmentId]);
  async function load() {
    if (pending.current) return;
    const controller = new AbortController();
    pending.current = controller;
    setLoading(true);
    setFailure("");
    try {
      const next = await request<Evidence>(
        businessAssessmentPath(assessmentId) + "/evidence",
        { signal: controller.signal },
      );
      if (!controller.signal.aborted) setEvidence(next);
    } catch (error) {
      if (!controller.signal.aborted) {
        onError(error);
        setFailure(
          error instanceof DeskRequestError
            ? error.message
            : "The Desk could not load run evidence.",
        );
      }
    } finally {
      pending.current = null;
      if (!controller.signal.aborted) setLoading(false);
    }
  }
  return (
    <Disclosure title="Run receipts and diagnostics">
      <Button disabled={loading} pending={loading} onClick={() => void load()}>
        <FileText aria-hidden="true" />{" "}
        {evidence ? "Refresh run evidence" : "Load run evidence"}
      </Button>
      {failure && <Notice tone="danger">{failure}</Notice>}
      {evidence?.trace?.receipts.map((receipt) => (
        <Disclosure
          title={`${receipt.operation_id} · ${receipt.integrity}`}
          key={receipt.id}
        >
          <Facts
            className="metadata"
            items={[
              ["Receipt", <code>{receipt.id}</code>],
              ["Captured", utc(receipt.captured_at)],
              ["Digest", <code>{receipt.content_digest}</code>],
            ]}
          />
          <Diagnostics value={receipt} />
        </Disclosure>
      ))}
      {evidence && <Diagnostics value={evidence.diagnostics} />}
    </Disclosure>
  );
}

export function BusinessAssessmentPanel({
  assessment,
  snapshot,
  session,
  reason,
  onReason,
  onDecide,
  onConsume,
  onReplayAssessment,
  onReplayDecision,
  onRefresh,
  onError,
  pending,
  busy,
  fresh,
  sourceStatus,
  loading,
  now,
}: {
  assessment: Assessment;
  snapshot: CaseSnapshot;
  session: Session;
  reason: string;
  onReason: (reason: string) => void;
  onDecide: (decision: Decision) => void;
  onConsume: () => void;
  onReplayAssessment: () => void;
  onReplayDecision: (
    decision: NonNullable<Assessment["decision_intents"]>[number],
  ) => void;
  onRefresh: () => void;
  onError: (error: unknown) => void;
  pending: boolean;
  busy: boolean;
  fresh: boolean;
  sourceStatus: SourceFreshness;
  loading: boolean;
  now: number;
}) {
  const [invalid, setInvalid] = useState(false);
  const reasonRef = useRef<HTMLTextAreaElement>(null);
  const { run, review, handoff, inputs } = assessment;
  const proposal =
    review?.packet.fields ?? run?.result?.fields ?? handoff?.fields;
  const decision = review?.decision;
  const canSubmit = session.permissions.includes("submit");
  const superseded = inputs.generation !== snapshot.generation;
  const olderRun = Boolean(
    assessment.run_id &&
    snapshot.current_run &&
    assessment.run_id !== snapshot.current_run.run_id,
  );
  const reviewReplay =
    !decision &&
    assessment.decision_intents?.find(
      (intent) =>
        intent.subject === session.subject &&
        intent.packet_digest === review?.packet_digest &&
        unresolved(intent.intent_state),
    );
  const reviewBlock = superseded
    ? "This generation was superseded. Its packet remains available in case history."
    : olderRun
      ? "A newer assessment governs review for this case. This packet is historical."
      : !session.permissions.includes("review")
        ? "An independent COE reviewer with current eligibility can record a decision."
        : review?.packet.submitter === session.subject
          ? "An independent COE reviewer must decide this packet."
          : !fresh || sourceStatus === "refresh_required"
            ? "Refresh the case and assessment before recording a decision."
            : sourceStatus === "stale"
              ? "The case source is stale or incomplete. Update the dossier and request a new assessment."
              : review && Date.parse(review.packet.expires_at) <= now
                ? "The review window expired. Request a new assessment with current evidence."
                : assessment.current !== true
                  ? "Current review eligibility could not be verified. Refresh the assessment."
                  : "";
  const assessmentReplay =
    unresolved(assessment.intent_state) &&
    assessment.subject === session.subject;
  const canSave =
    canSubmit &&
    fresh &&
    sourceStatus === "fresh" &&
    snapshot.current_disposition?.current === true &&
    snapshot.current_disposition.run_id === assessment.run_id &&
    run?.status === "completed" &&
    Boolean(run.result);
  const outcomeTitle =
    decision?.decision === "reject"
      ? "Assessment rejected"
      : `Approved ${proposal ? recommendation(proposal.recommendation).toLowerCase() : "proposal"}`;

  function decide(value: Decision) {
    if (busy || pending || reviewBlock || review?.status !== "pending") return;
    if (!reason.trim()) {
      setInvalid(true);
      reasonRef.current?.focus();
      return;
    }
    onDecide(value);
  }

  return (
    <section
      className="detail-card review-card"
      aria-label="Assessment and review"
    >
      <SectionTitle
        icon={<ShieldCheck aria-hidden="true" />}
        title="Assessment and review"
      >
        <Button
          disabled={busy || loading}
          pending={loading}
          onClick={onRefresh}
        >
          <RefreshCw aria-hidden="true" /> Refresh assessment
        </Button>
      </SectionTitle>
      <Facts
        items={[
          [
            "Review eligibility",
            <Badge tone={superseded || olderRun ? "warning" : "info"}>
              {superseded
                ? "Superseded generation"
                : olderRun
                  ? "Historical assessment"
                  : fresh && sourceStatus === "fresh" && assessment.current
                    ? "Current generation"
                    : fresh && sourceStatus === "stale"
                      ? "Source freshness blocked"
                      : "Last checked"}
            </Badge>,
          ],
          [
            "Execution",
            words(
              run?.status ??
                assessment.last_observed_status ??
                assessment.intent_state,
            ),
          ],
          ["Run generation", inputs.generation],
          ["Assessment release", `Version ${assessment.release_version}`],
        ]}
      />
      {(run?.reason ?? assessment.error) && (
        <Notice tone="warning">
          {(run?.reason ?? assessment.error)?.message}
        </Notice>
      )}
      {assessmentReplay && (
        <Notice tone="warning">
          The assessment acknowledgement needs confirmation. Checking the case
          only reads the saved state.
          <br />
          <Button disabled={busy || !canSubmit} onClick={onReplayAssessment}>
            Replay original assessment request
          </Button>
        </Notice>
      )}
      {proposal && (
        <BusinessProposal proposal={proposal} dossier={inputs.dossier} />
      )}
      {review && (
        <Disclosure title="Immutable review packet">
          <Facts
            className="metadata"
            items={[
              ["Packet", <code>{review.packet.id}</code>],
              ["Packet digest", <code>{review.packet_digest}</code>],
              ["Submitted by", review.packet.submitter],
              ["Opened", utc(review.packet.created_at)],
              ["Expires", utc(review.packet.expires_at)],
            ]}
          />
          <Diagnostics
            value={{
              origins: review.packet.origins,
              receipts: review.packet.receipt_digests,
            }}
          />
        </Disclosure>
      )}
      {decision && (
        <div className="decision-outcome">
          <h4>{outcomeTitle}</h4>
          <p className="helper">
            {decision.reviewer} · {utc(decision.decided_at)}
          </p>
          <p className="reason">{decision.reason}</p>
          {decision.decision === "reject" && (
            <p className="helper">
              This assessment ended without publishing a disposition.
            </p>
          )}
        </div>
      )}
      {review?.status === "pending" && !decision && (
        <section
          className="review-form"
          aria-label="Independent review decision"
        >
          {reviewBlock && (
            <p className="helper" id="business-review-eligibility">
              {reviewBlock}
            </p>
          )}
          <label htmlFor="business-review-reason">Decision reason</label>
          <textarea
            id="business-review-reason"
            ref={reasonRef}
            maxLength={500}
            required
            readOnly={Boolean(reviewBlock || reviewReplay || pending || busy)}
            aria-invalid={invalid || undefined}
            aria-describedby={
              invalid
                ? "business-review-error"
                : reviewBlock
                  ? "business-review-eligibility"
                  : undefined
            }
            value={reviewReplay ? reviewReplay.reason : reason}
            onChange={(event) => {
              onReason(event.target.value);
              setInvalid(false);
            }}
          />
          {invalid && (
            <p className="field-error" id="business-review-error">
              Enter a reason before recording the decision.
            </p>
          )}
          {reviewReplay ? (
            <Notice tone="warning">
              Replay uses the original packet, reason and request key.
              <br />
              <Button
                onClick={() => onReplayDecision(reviewReplay)}
                disabled={busy || !session.permissions.includes("review")}
              >
                Replay original decision
              </Button>
            </Notice>
          ) : (
            <div className="actions review-actions">
              <Button
                tone="primary"
                disabled={Boolean(reviewBlock || pending || busy)}
                onClick={() => decide("approve")}
              >
                Approve{" "}
                {proposal?.recommendation === "return"
                  ? "return for changes"
                  : "continue"}
              </Button>
              <Button
                tone="danger"
                disabled={Boolean(reviewBlock || pending || busy)}
                onClick={() => decide("reject")}
              >
                Reject assessment
              </Button>
            </div>
          )}
        </section>
      )}
      {review?.status === "expired" && (
        <Notice tone="warning">
          The review window expired. Request a new assessment with current
          evidence.
        </Notice>
      )}
      {handoff ? (
        <div className="decision-outcome" aria-label="Saved local disposition">
          <div className="business-row">
            <h4>Saved local disposition</h4>
            <Badge
              tone={
                fresh && sourceStatus === "fresh" && handoff.current
                  ? "success"
                  : "warning"
              }
            >
              {!fresh || sourceStatus === "refresh_required"
                ? "Last checked"
                : handoff.current
                  ? sourceStatus === "fresh"
                    ? "Current"
                    : "Source freshness blocked"
                  : "Historical"}
            </Badge>
          </div>
          <Facts
            className="metadata"
            items={[
              ["Action", recommendation(handoff.recommendation)],
              ["Saved", utc(handoff.claimed_at)],
              ["Claim", <code>{handoff.claim_id}</code>],
              ["Result digest", <code>{handoff.result_digest}</code>],
              ["Downstream connection", "Local simulation only"],
            ]}
          />
        </div>
      ) : (
        canSave && (
          <div className="actions">
            <Button
              tone="primary"
              disabled={pending || busy}
              onClick={onConsume}
            >
              <Archive aria-hidden="true" /> Save local disposition
            </Button>
          </div>
        )
      )}
      {run && (
        <Disclosure title="Assessment identity and executed steps">
          <Facts
            className="metadata"
            items={[
              ["Run", <code>{run.id}</code>],
              ["Release", <code>{run.release_id}</code>],
              ["Release digest", <code>{run.release_digest}</code>],
            ]}
          />
          <ol className="timeline">
            {run.steps.map((step) => (
              <li key={step.sequence}>
                <strong>{step.label}</strong>
                <span>
                  {words(step.status)} · {utc(step.time)}
                </span>
              </li>
            ))}
          </ol>
        </Disclosure>
      )}
      {assessment.run_id && (
        <RunEvidence
          key={assessment.id}
          assessmentId={assessment.id}
          onError={onError}
        />
      )}
      {loading && <Loading>Checking committed assessment state</Loading>}
    </section>
  );
}
