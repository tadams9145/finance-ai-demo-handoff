import { useEffect, useRef, useState } from "react";
import {
  ArrowUpRight,
  ReceiptText,
  FileJson,
  ClipboardList,
  CheckCheck,
  Clock3,
  RefreshCw,
  CircleCheck,
  CircleX,
  TimerOff,
  X,
} from "lucide-react";
import { WorkflowGlyph } from "./workflow-icons";
import {
  AcrBusinessEvidence,
  AcrCaseState,
  acrBusinessWorkflow,
  useAcrCase,
} from "./AcrBusinessEvidence";
import { StudioRequestError } from "../../packages/eva-workflow-client/src/errors";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { badgeVariants } from "@/components/ui/badge";
import { ReviewPacketField } from "./ReviewPacketField";
import { pricingWorkflowId } from "./pricing-request";
import { ReviewPacketPreview } from "./ReviewPacketPreview";
import {
  readReviewStatus,
  readReviewStatuses,
  refusalWords,
  reviewerStatus,
  type ReviewStatusEntry,
} from "./review-status";
import type { ReviewRecord, Receipt, DecisionRequest } from "./types";

type Api = <T>(path: string, method?: string, body?: unknown) => Promise<T>;

const reviewTime = new Intl.DateTimeFormat("en-US", {
  dateStyle: "medium",
  timeStyle: "medium",
  timeZone: "UTC",
});

const reviewStatusLabels: Record<ReviewRecord["status"], string> = {
  pending: "Pending",
  approved: "Approved",
  rejected: "Rejected",
  expired: "Expired",
};

function ReviewStatus({
  status,
  pricing = false,
}: {
  status: ReviewRecord["status"];
  pricing?: boolean;
}) {
  const StatusIcon = {
    pending: Clock3,
    approved: CircleCheck,
    rejected: CircleX,
    expired: TimerOff,
  }[status];
  return (
    <span
      className={badgeVariants({
        variant: "outline",
        className: "review-status",
      })}
      data-slot="badge"
      data-status={status}
    >
      <StatusIcon size={12} aria-hidden="true" />
      {pricing && status === "rejected"
        ? "Returned"
        : reviewStatusLabels[status]}
    </span>
  );
}

export function ReviewInbox({
  api,
  subject,
  canReview,
  activeView,
  reviewId,
  onSelect,
  busy,
  work,
  openRun,
}: {
  api: Api;
  subject: string;
  canReview: boolean;
  activeView: boolean;
  reviewId?: string;
  onSelect: (id: string) => void;
  busy: string;
  work: (label: string, fn: () => Promise<void>) => Promise<void>;
  openRun: (id: string) => void;
}) {
  const [items, setItems] = useState<ReviewRecord[]>([]);
  const [statuses, setStatuses] = useState(
    new Map<string, ReviewStatusEntry>(),
  );
  const selected = reviewId ?? items[0]?.packet.id ?? "";
  const [detail, setDetail] = useState<{
    id: string;
    available: boolean;
  } | null>(null);
  const [loading, setLoading] = useState(true);
  const [fresh, setFresh] = useState(false);
  const [failure, setFailure] = useState("");
  const [drafts, setDrafts] = useState<
    Record<string, { reason: string; invalid: boolean }>
  >({});
  const { reason = "", invalid = false } = drafts[selected] ?? {};
  const setDraft = (id: string, reason: string, invalid = false) =>
    setDrafts((current) => ({ ...current, [id]: { reason, invalid } }));
  const [openedEvidence, setOpenedEvidence] = useState<{
    packet: string;
    receipt: Receipt;
  } | null>(null);
  const evidence =
    openedEvidence?.packet === selected ? openedEvidence.receipt : null;
  const reasonRef = useRef<HTMLTextAreaElement>(null);
  const recordedDecisionRef = useRef<HTMLHeadingElement>(null);
  const acknowledgedDecision = useRef<string | null>(null);
  const sequence = useRef(0);
  const requests = useRef(new Map<string, string>());
  const [decisionReplays, setDecisionReplays] = useState<
    Record<string, DecisionRequest>
  >({});
  const detailReady = !reviewId || detail?.id === reviewId;
  const detailUnavailable = reviewId && detailReady && !detail?.available;
  const active =
    detailReady && !detailUnavailable
      ? items.find((r) => r.packet.id === selected)
      : undefined;
  const pendingCount = items.filter((item) => item.status === "pending").length;
  const business = active?.packet.workflow_id === acrBusinessWorkflow;
  const pricing = active?.packet.workflow_id === pricingWorkflowId;
  const guardedDecision = business || pricing;
  const businessCase = useAcrCase(
    api,
    guardedDecision ? active.packet.fields.acr_id : undefined,
    activeView && fresh && guardedDecision ? active : null,
  );
  const decisionReplay = active && decisionReplays[active.packet_digest];

  const reload = async () => {
    const generation = ++sequence.current;
    setFailure("");
    setFresh(false);
    try {
      const [list, packet, status] = await Promise.allSettled([
        api<ReviewRecord[]>("/reviews"),
        reviewId
          ? api<ReviewRecord>(`/reviews/${reviewId}`)
          : Promise.resolve(null),
        api<unknown>("/review-status"),
      ]);
      if (generation !== sequence.current) return;
      if (list.status === "rejected") throw list.reason;
      const results = list.value;
      // A server that does not report review status leaves this empty: no deadline, no block.
      const entries =
        status.status === "fulfilled"
          ? readReviewStatuses(status.value)
          : new Map<string, ReviewStatusEntry>();
      if (reviewId && status.status === "fulfilled" && !entries.has(reviewId)) {
        const entry = readReviewStatus(
          await api<unknown>(`/review-status/${reviewId}`).catch(() => null),
        );
        if (generation !== sequence.current) return;
        if (entry) entries.set(entry.review_id, entry);
      }
      setStatuses(entries);
      if (reviewId) {
        if (
          packet.status === "fulfilled" &&
          packet.value?.packet.id === reviewId
        ) {
          const record = packet.value;
          const index = results.findIndex((r) => r.packet.id === reviewId);
          if (index === -1) results.push(record);
          else results[index] = record;
          setDetail({ id: reviewId, available: true });
        } else {
          setDetail({ id: reviewId, available: false });
        }
      }
      setItems((previous) => {
        const recorded = new Map(
          previous
            .filter((item) => item.decision)
            .map((item) => [item.packet.id, item]),
        );
        return results.map((item) =>
          item.decision ? item : (recorded.get(item.packet.id) ?? item),
        );
      });
      setFresh(true);
    } catch {
      if (generation === sequence.current)
        setFailure(
          "Reviews could not be refreshed. Reconnect and refresh before deciding. Your reason is retained.",
        );
    } finally {
      if (generation === sequence.current) setLoading(false);
    }
  };
  useEffect(() => {
    if (!activeView) {
      setFresh(false);
      setLoading(true);
      return;
    }
    void reload();
    return () => {
      sequence.current++;
    };
  }, [activeView, reviewId]);
  const decisionId = active?.decision?.id;
  useEffect(() => {
    if (acknowledgedDecision.current !== decisionId) return;
    acknowledgedDecision.current = null;
    if (activeView) recordedDecisionRef.current?.focus();
  }, [activeView, decisionId]);

  const checkedStatus = (item?: ReviewRecord) =>
    item?.status === "pending"
      ? reviewerStatus(statuses.get(item.packet.id), new Date())
      : null;
  const checked = checkedStatus(active);
  /** The list shows a deadline only for a review that can still be decided. */
  const openDeadline = (item: ReviewRecord) => {
    const status = checkedStatus(item);
    return status && !status.blocked ? status.deadline : null;
  };
  const blockedReason = !canReview
    ? "This identity can read packets but cannot decide. Use an authorized reviewer fixture."
    : active?.packet.submitter === subject
      ? "The submitter cannot approve or reject their own proposal. Use a different reviewer."
      : checked?.blocked
        ? checked.blocked
        : active && Date.parse(active.packet.expires_at) <= Date.now()
          ? "This packet has expired. Start a new run with current evidence."
          : !fresh
            ? "Refresh this inbox before deciding."
            : guardedDecision && !businessCase.snapshot
              ? "Refresh the case to verify current eligibility."
              : guardedDecision &&
                  businessCase.snapshot?.current_run?.run_id !==
                    active.packet.run_id
                ? "This assessment is historical. Open the current assessment to record a decision."
                : guardedDecision && !businessCase.snapshot?.source_fresh
                  ? "The case source is stale or incomplete. Review requires a current source dossier."
                  : "";

  const decide = async (
    decision: "approve" | "reject",
    replay?: DecisionRequest,
  ) => {
    if (
      !activeView ||
      !active ||
      active.status !== "pending" ||
      (!replay && Boolean(blockedReason || decisionReplay)) ||
      (replay && (!canReview || active.packet.submitter === subject)) ||
      busy
    )
      return;
    if (!replay && !reason.trim()) {
      setDraft(selected, reason, true);
      reasonRef.current?.focus();
      return;
    }
    setDraft(selected, reason);
    const fingerprint = JSON.stringify([
      active.packet.id,
      active.packet_digest,
      decision,
      reason,
    ]);
    const key = requests.current.get(fingerprint) || crypto.randomUUID();
    requests.current.set(fingerprint, key);
    const body: DecisionRequest = replay ?? {
      packet_digest: active.packet_digest,
      decision,
      reason,
      idempotency_key: key,
    };
    await work("Recording decision", async () => {
      let result: ReviewRecord;
      try {
        result = await api<ReviewRecord>(
          `/reviews/${active.packet.id}/decisions`,
          "POST",
          body,
        );
      } catch (error) {
        // A refusal for a suspended version, old evidence or an expired review is explained
        // in plain words, and the status is read again. The typed reason is kept.
        const explained =
          error instanceof StudioRequestError ? refusalWords(error.code) : null;
        if (
          guardedDecision &&
          (!(error instanceof StudioRequestError) ||
            error.outcome === "unknown")
        ) {
          setDecisionReplays((current) => ({
            ...current,
            [active.packet_digest]: body,
          }));
        } else if (guardedDecision) {
          setDecisionReplays((current) =>
            Object.fromEntries(
              Object.entries(current).filter(
                ([digest]) => digest !== active.packet_digest,
              ),
            ),
          );
          void reload();
        } else if (explained) {
          void reload();
        }
        throw explained ? new Error(explained) : error;
      }
      acknowledgedDecision.current = result.decision?.id ?? null;
      setItems((old) =>
        old.map((item) =>
          item.packet.id === result.packet.id ? result : item,
        ),
      );
      requests.current.delete(fingerprint);
      if (guardedDecision)
        setDecisionReplays((current) =>
          Object.fromEntries(
            Object.entries(current).filter(
              ([digest]) => digest !== active.packet_digest,
            ),
          ),
        );
      setDraft(active.packet.id, "");
    });
  };
  return (
    <section className="review-workspace" aria-label="Review inbox">
      <div className="review-toolbar">
        <div>
          <h2>Review inbox</h2>
          <p>
            Inspect proposals and source evidence from synthetic workflow runs.
          </p>
        </div>
        <Button
          variant="outline"
          disabled={!!busy || loading}
          onClick={() => void work("Refreshing reviews", reload)}
        >
          <RefreshCw size={15} aria-hidden="true" /> Refresh reviews
        </Button>
      </div>
      {activeView && !reviewId && <ReviewPacketPreview />}
      {failure && (
        <p role="alert" className="review-error">
          {failure}
        </p>
      )}
      {detailUnavailable && !loading && !failure && (
        <p role="alert" className="review-error">
          This review could not be opened with the current workspace and
          identity.
        </p>
      )}
      {loading ? (
        <p role="status" className="review-empty">
          Loading review packets…
        </p>
      ) : items.length === 0 ? (
        !failure &&
        !detailUnavailable && (
          <div className="review-empty">
            <WorkflowGlyph kind="review" size={24} />
            <h3>No review packets yet</h3>
            <p>
              Queue a workflow with a Review step. Its proposal will appear here
              when it pauses.
            </p>
          </div>
        )
      ) : (
        <div className="review-layout">
          <nav className="review-list" aria-label="Review packets">
            <div className="review-list-header">
              <h3>Packets</h3>
              <span>{pendingCount} pending</span>
            </div>
            {items.map((item) => (
              <button
                key={item.packet.id}
                type="button"
                disabled={!!busy}
                className={selected === item.packet.id ? "selected" : ""}
                aria-current={selected === item.packet.id ? "true" : undefined}
                onClick={() => onSelect(item.packet.id)}
              >
                <span className="review-list-item-title">
                  <strong>{item.packet.workflow_id}</strong>
                  <ReviewStatus
                    status={item.status}
                    pricing={item.packet.workflow_id === pricingWorkflowId}
                  />
                </span>
                <span className="review-list-item-meta">
                  <span>{item.packet.submitter}</span>
                  <time
                    dateTime={item.packet.created_at}
                    title={item.packet.created_at}
                  >
                    {reviewTime.format(new Date(item.packet.created_at))} UTC
                  </time>
                </span>
                {openDeadline(item) && (
                  <span className="review-list-item-meta">
                    {openDeadline(item)}
                  </span>
                )}
                <code title={item.packet.id}>{item.packet.id}</code>
              </button>
            ))}
          </nav>
          {!detailReady && !failure && (
            <p role="status" className="review-empty">
              Opening review packet…
            </p>
          )}
          {active && (
            <article
              className="review-packet"
              aria-label="Selected review packet"
            >
              <header className="review-packet-header">
                <h3>{active.packet.workflow_id}</h3>
                <ReviewStatus status={active.status} pricing={pricing} />
                <dl className="review-packet-context">
                  <div>
                    <dt>Submitted by</dt>
                    <dd>{active.packet.submitter}</dd>
                  </div>
                  <div>
                    <dt>Expires (UTC)</dt>
                    <dd>
                      <time dateTime={active.packet.expires_at}>
                        {reviewTime.format(new Date(active.packet.expires_at))}
                      </time>
                    </dd>
                  </div>
                </dl>
                {checked?.deadline && (
                  <p className="review-packet-context">
                    <time
                      dateTime={statuses.get(active.packet.id)?.decide_by ?? ""}
                      title={statuses.get(active.packet.id)?.decide_by ?? ""}
                    >
                      {checked.deadline}
                    </time>
                  </p>
                )}
              </header>
              {guardedDecision && (
                <AcrCaseState {...businessCase} runId={active.packet.run_id} />
              )}
              <section
                className="review-proposal"
                aria-labelledby="proposal-title"
              >
                <h4 id="proposal-title">
                  <ClipboardList size={16} aria-hidden="true" /> Exact proposal
                </h4>
                {guardedDecision ? (
                  <>
                    <AcrBusinessEvidence fields={active.packet.fields} />
                    {pricing &&
                      active.packet.origins.ai_summary === "ai_draft" &&
                      typeof active.packet.fields.ai_summary === "string" && (
                        <ReviewPacketField
                          label="Request summary"
                          origin="AI draft"
                          value={active.packet.fields.ai_summary}
                        />
                      )}
                    <details className="review-evidence acr-exact-fields">
                      <summary>Exact field values and origins</summary>
                      <pre
                        className="code-block"
                        tabIndex={0}
                        aria-label="Exact packet fields and origins"
                      >
                        {JSON.stringify(
                          {
                            fields: active.packet.fields,
                            origins: active.packet.origins,
                          },
                          null,
                          2,
                        )}
                      </pre>
                    </details>
                  </>
                ) : (
                  <div className="review-proposal-fields">
                    {Object.entries(active.packet.fields).map(
                      ([key, value]) => (
                        <ReviewPacketField
                          key={key}
                          label={key}
                          origin={
                            active.packet.origins[key] === "ai_draft"
                              ? "AI draft"
                              : active.packet.origins[key].replaceAll("_", " ")
                          }
                          value={value}
                        />
                      ),
                    )}
                  </div>
                )}
              </section>
              <div className="review-disclosures" key={active.packet.id}>
                <details className="review-evidence">
                  <summary>
                    <ReceiptText size={15} aria-hidden="true" /> Source receipts
                    ({Object.keys(active.packet.receipt_digests).length})
                  </summary>
                  {Object.entries(active.packet.receipt_digests).map(
                    ([id, hash]) => (
                      <div className="review-evidence-row" key={id}>
                        <Button
                          variant="outline"
                          disabled={!!busy}
                          aria-current={
                            evidence?.id === id ? "true" : undefined
                          }
                          onClick={() =>
                            void work("Loading evidence", async () => {
                              const receipt = await api<Receipt>(
                                `/runs/${active.packet.run_id}/evidence/${id}`,
                              );
                              setOpenedEvidence({
                                packet: active.packet.id,
                                receipt,
                              });
                            })
                          }
                        >
                          {id}
                        </Button>
                        <dl className="review-evidence-digest">
                          <dt>Receipt digest</dt>
                          <dd>
                            <code>{hash}</code>
                          </dd>
                        </dl>
                      </div>
                    ),
                  )}
                  {evidence && (
                    <div className="review-evidence-body">
                      <h4>{evidence.operation_id}</h4>
                      <p className="review-evidence-meta">
                        <span>Verified</span>
                        <time dateTime={evidence.captured_at}>
                          Captured{" "}
                          {reviewTime.format(new Date(evidence.captured_at))}{" "}
                          UTC
                        </time>
                      </p>
                      <pre
                        className="code-block"
                        tabIndex={0}
                        aria-label="Source receipt JSON"
                      >
                        {JSON.stringify(evidence, null, 2)}
                      </pre>
                    </div>
                  )}
                </details>
                <details className="review-packet-details">
                  <summary>
                    <FileJson size={15} aria-hidden="true" /> Packet details
                  </summary>
                  <dl className="review-metadata">
                    <div>
                      <dt>Packet ID</dt>
                      <dd>
                        <code>{active.packet.id}</code>
                      </dd>
                    </div>
                    <div>
                      <dt>Run ID</dt>
                      <dd>
                        <code>{active.packet.run_id}</code>
                      </dd>
                    </div>
                    <div>
                      <dt>Review step</dt>
                      <dd>
                        <code>{active.packet.node_id}</code>
                      </dd>
                    </div>
                    <div>
                      <dt>Submitted (UTC)</dt>
                      <dd>
                        <time dateTime={active.packet.created_at}>
                          {reviewTime.format(
                            new Date(active.packet.created_at),
                          )}
                        </time>
                      </dd>
                    </div>
                    <div>
                      <dt>Published release</dt>
                      <dd>
                        <code>{active.packet.release_id}</code>
                      </dd>
                    </div>
                    <div>
                      <dt>Release digest</dt>
                      <dd>
                        <code>{active.packet.release_digest}</code>
                      </dd>
                    </div>
                    <div>
                      <dt>Exact expiry (UTC)</dt>
                      <dd>
                        {new Date(active.packet.expires_at).toISOString()}
                      </dd>
                    </div>
                  </dl>
                </details>
              </div>
              {active.decision ? (
                <div
                  className="review-decision"
                  data-status={active.status}
                  role="status"
                >
                  {active.status === "approved" ? (
                    <CheckCheck size={20} aria-hidden="true" />
                  ) : (
                    <X size={20} aria-hidden="true" />
                  )}
                  <div className="review-decision-body">
                    <h4 ref={recordedDecisionRef} tabIndex={-1}>
                      {business
                        ? active.status === "approved"
                          ? active.packet.fields.recommendation === "return"
                            ? "Return for changes approved"
                            : "Continue approved"
                          : "Assessment rejected"
                        : active.status === "approved"
                          ? "Approval recorded"
                          : pricing
                            ? "Return recorded"
                            : "Rejection recorded"}
                    </h4>
                    <dl className="review-decision-meta">
                      <div>
                        <dt>Reviewed by</dt>
                        <dd>{active.decision.reviewer}</dd>
                      </div>
                      <div>
                        <dt>Recorded (UTC)</dt>
                        <dd>
                          <time
                            dateTime={active.decision.decided_at}
                            title={active.decision.decided_at}
                          >
                            {reviewTime.format(
                              new Date(active.decision.decided_at),
                            )}
                          </time>
                        </dd>
                      </div>
                    </dl>
                    <p className="review-decision-reason">
                      {active.decision.reason}
                    </p>
                    <p className="section-description">
                      {guardedDecision && active.status === "rejected"
                        ? "This assessment ended without publishing its proposal."
                        : "Check run history for the execution outcome."}
                    </p>
                    <dl className="review-decision-reference">
                      <dt>Decision ID</dt>
                      <dd>
                        <code>{active.decision.id}</code>
                      </dd>
                    </dl>
                  </div>
                </div>
              ) : active.status === "pending" && pricing && !canReview ? (
                <p className="review-decision-description">{blockedReason}</p>
              ) : active.status === "pending" ? (
                <form
                  className="review-decision-form"
                  aria-labelledby="review-decision-title"
                  noValidate
                  onSubmit={(event) => {
                    event.preventDefault();
                    void decide("approve");
                  }}
                >
                  <h4
                    id="review-decision-title"
                    className="review-decision-heading"
                  >
                    <WorkflowGlyph kind="review" size={16} /> Record a decision
                  </h4>
                  {blockedReason && (
                    <p
                      id="review-decision-access"
                      className="review-decision-description"
                    >
                      {blockedReason}
                    </p>
                  )}
                  <div className="review-decision-label">
                    <label className="field-label" htmlFor="review-reason">
                      Decision reason
                    </label>
                    <span aria-hidden="true">Required</span>
                  </div>
                  <Textarea
                    ref={reasonRef}
                    id="review-reason"
                    className="resize-none disabled:opacity-100"
                    value={reason}
                    maxLength={500}
                    rows={4}
                    disabled={!!busy}
                    readOnly={Boolean(decisionReplay)}
                    aria-required="true"
                    onChange={(event) => setDraft(selected, event.target.value)}
                    aria-invalid={invalid}
                    aria-describedby={
                      blockedReason
                        ? "review-decision-access review-decision-help"
                        : "review-decision-help"
                    }
                  />
                  <p
                    id="review-decision-help"
                    className={invalid ? "review-error" : "section-description"}
                  >
                    {invalid
                      ? "Enter a reason before recording a decision."
                      : "Your decision applies to this exact proposal."}
                  </p>
                  {decisionReplay ? (
                    <div className="review-actions">
                      <p className="section-description">
                        The acknowledgement is unknown. Refresh to check the
                        saved decision or replay the original packet, reason and
                        key.
                      </p>
                      <Button
                        type="button"
                        disabled={!!busy || !canReview}
                        onClick={() =>
                          void decide(decisionReplay.decision, decisionReplay)
                        }
                      >
                        Replay original decision
                      </Button>
                    </div>
                  ) : (
                    <div className="review-actions">
                      <Button
                        type="submit"
                        disabled={!!busy || !!blockedReason}
                      >
                        <CheckCheck size={16} aria-hidden="true" />{" "}
                        {business
                          ? active.packet.fields.recommendation === "return"
                            ? "Approve return for changes"
                            : "Approve continue"
                          : "Approve packet"}
                      </Button>
                      <Button
                        type="button"
                        variant="outline"
                        disabled={!!busy || !!blockedReason}
                        onClick={() => void decide("reject")}
                      >
                        <X size={16} aria-hidden="true" />{" "}
                        {pricing
                          ? "Return"
                          : business
                            ? "Reject assessment"
                            : "Reject packet"}
                      </Button>
                    </div>
                  )}
                </form>
              ) : (
                <div className="review-decision" data-status="expired">
                  <Clock3 size={20} aria-hidden="true" />
                  <div className="review-decision-body">
                    <h4>Review expired</h4>
                    <p>
                      Start a new run with current evidence to request another
                      review.
                    </p>
                  </div>
                </div>
              )}
              <footer className="review-packet-footer">
                <dl className="review-packet-digest">
                  <dt>Packet digest</dt>
                  <dd>
                    <code>{active.packet_digest}</code>
                  </dd>
                </dl>
                <Button
                  variant="outline"
                  disabled={!!busy}
                  onClick={() => openRun(active.packet.run_id)}
                >
                  Open run history <ArrowUpRight size={15} aria-hidden="true" />
                </Button>
              </footer>
            </article>
          )}
        </div>
      )}
    </section>
  );
}
