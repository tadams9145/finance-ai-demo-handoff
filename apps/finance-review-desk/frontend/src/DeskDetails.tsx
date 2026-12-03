import { useEffect, useRef, useState } from "react";
import {
  Archive,
  ArrowUpRight,
  BookOpenCheck,
  Check,
  CircleHelp,
  ClipboardCheck,
  FileCheck2,
  FileText,
  GitBranch,
  History,
  Link2Off,
  ListChecks,
  Play,
  RefreshCw,
  UserRoundCheck,
  X,
} from "lucide-react";
import type {
  ACR,
  Assessment,
  Decision,
  DecisionBody,
  Evidence,
  FinanceFields,
  Session,
} from "./api";
import {
  execution,
  fieldsOf,
  freshness,
  recommendation,
  reviewStatus,
  utc,
  words,
} from "./presentation";
import {
  Badge,
  Button,
  Diagnostics,
  Disclosure,
  Loading,
  Notice,
  SectionTitle,
} from "./ui";

export type DeskAction =
  | "submit"
  | "reassess"
  | "replay"
  | "decide"
  | "consume"
  | "events"
  | "reconcile";
export type DecisionDraft = { reason: string; invalid: boolean };
const emptyDraft: DecisionDraft = { reason: "", invalid: false };

function InputFacts({
  inputs,
  customer,
  source,
  releaseVersion,
}: {
  inputs: ACR | Assessment["inputs"];
  customer?: string;
  source?: string | null;
  releaseVersion?: number;
}) {
  return (
    <dl className="facts">
      <div>
        <dt>ACR ID</dt>
        <dd className="mono">{inputs.acr_id}</dd>
      </div>
      <div>
        <dt>Revision</dt>
        <dd>{inputs.revision}</dd>
      </div>
      <div>
        <dt>Agreement ID</dt>
        <dd className="mono">{inputs.agreement_id}</dd>
      </div>
      {releaseVersion !== undefined && (
        <div>
          <dt>Assessment release</dt>
          <dd>Version {releaseVersion}</dd>
        </div>
      )}
      {customer && (
        <div>
          <dt>Customer</dt>
          <dd>{customer}</dd>
        </div>
      )}
      {source !== undefined && (
        <div>
          <dt>Source as of</dt>
          <dd>{utc(source)}</dd>
        </div>
      )}
    </dl>
  );
}

function Findings({ fields }: { fields: FinanceFields }) {
  return (
    <>
      <dl className="facts">
        <div>
          <dt>Recommendation</dt>
          <dd>
            <Badge
              tone={fields.recommendation === "return" ? "warning" : "success"}
            >
              {recommendation(fields.recommendation)}
            </Badge>
          </dd>
        </div>
        <div>
          <dt>Guideline version</dt>
          <dd className="mono">{fields.guideline_version}</dd>
        </div>
        <div>
          <dt>Source as of</dt>
          <dd>{utc(fields.source_as_of)}</dd>
        </div>
        <div>
          <dt>Data classification</dt>
          <dd>{fields.synthetic ? "Synthetic fixture" : "Unavailable"}</dd>
        </div>
      </dl>
      <div className="findings">
        <h4>Findings</h4>
        {fields.findings.length ? (
          <ul>
            {fields.findings.map((finding, index) => (
              <li key={index}>{finding}</li>
            ))}
          </ul>
        ) : (
          <p>No findings were recorded.</p>
        )}
      </div>
    </>
  );
}

function StatusStrip({
  item,
  fresh,
  now,
}: {
  item: Assessment | null;
  fresh: boolean;
  now: number;
}) {
  const fields = fieldsOf(item);
  const review = reviewStatus(item, now);
  const source = freshness(item, fresh, now);
  return (
    <dl className="status-strip" aria-label="Assessment status">
      <div>
        <dt>
          <ListChecks aria-hidden="true" /> Recommendation
        </dt>
        <dd>
          {fields
            ? recommendation(fields.recommendation)
            : "Pending assessment"}
        </dd>
      </div>
      <div>
        <dt>
          <Play aria-hidden="true" /> Execution
        </dt>
        <dd>{execution(item)}</dd>
      </div>
      <div>
        <dt>
          <UserRoundCheck aria-hidden="true" /> COE review
        </dt>
        <dd>{review}</dd>
      </div>
      <div>
        <dt>
          <History aria-hidden="true" /> Freshness
        </dt>
        <dd>{source}</dd>
      </div>
      <div>
        <dt>
          <Link2Off aria-hidden="true" /> Springboard
        </dt>
        <dd>Not connected</dd>
      </div>
    </dl>
  );
}

type ActionHandler = (
  action: DeskAction,
  decision?: Decision | DecisionBody,
) => void;

function ReviewPanel({
  item,
  fresh,
  now,
  session,
  draft = emptyDraft,
  onDraft,
  onAction,
  pendingDecision,
  busy,
  acknowledged,
}: {
  item: Assessment;
  fresh: boolean;
  now: number;
  session: Session;
  draft?: DecisionDraft;
  onDraft: (value: DecisionDraft) => void;
  onAction: ActionHandler;
  pendingDecision: DecisionBody | undefined;
  busy: DeskAction | null;
  acknowledged: string | null;
}) {
  const field = useRef<HTMLTextAreaElement>(null);
  const outcome = useRef<HTMLHeadingElement>(null);
  const [focusId, setFocusId] = useState<string | null>(null);
  useEffect(() => {
    if (
      acknowledged === item.id &&
      focusId !== acknowledged &&
      item.review?.decision
    ) {
      outcome.current?.focus();
      setFocusId(acknowledged);
    }
  }, [acknowledged, item.id, item.review?.decision, focusId]);

  const review = item.review;
  if (!review) return null;
  const expiration = Date.parse(review.packet.expires_at);
  const ownPacket = session.subject === review.packet.submitter;
  const permitted = session.permissions.includes("review");
  const status = reviewStatus(item, now);
  const expired =
    review.status === "expired" ||
    (review.status === "pending" && expiration <= now);
  const canDecide =
    fresh &&
    permitted &&
    !ownPacket &&
    !expired &&
    !pendingDecision &&
    review.status === "pending" &&
    !busy;
  const approveLabel =
    review.packet.fields.recommendation === "return"
      ? "Approve return for changes"
      : "Approve continue";
  const decide = (decision: Decision) => {
    if (!canDecide) return;
    if (!draft.reason.trim() || draft.reason.trim().length > 500) {
      onDraft({ ...draft, invalid: true });
      field.current?.focus();
      return;
    }
    onAction("decide", decision);
  };

  return (
    <section className="detail-card review-card">
      <SectionTitle
        icon={<UserRoundCheck aria-hidden="true" />}
        title="Independent COE review"
      >
        <Badge
          tone={
            review.status === "approved"
              ? "success"
              : review.status === "rejected" || expired
                ? "warning"
                : "info"
          }
        >
          {status}
        </Badge>
      </SectionTitle>
      <p>
        Review the exact recommendation and source evidence. Approval confirms
        the local COE disposition.
      </p>
      <InputFacts inputs={review.packet.fields} />
      <Findings fields={review.packet.fields} />
      <dl className="facts packet-times">
        <div>
          <dt>Submitted by</dt>
          <dd>{review.packet.submitter}</dd>
        </div>
        <div>
          <dt>Packet created</dt>
          <dd>{utc(review.packet.created_at)}</dd>
        </div>
        <div>
          <dt>Packet expires</dt>
          <dd>{utc(review.packet.expires_at)}</dd>
        </div>
        <div>
          <dt>Maximum evidence age at review</dt>
          <dd>{review.packet.evidence_max_age_seconds / 60} min</dd>
        </div>
      </dl>
      <Disclosure title="Packet digest and source origins">
        <dl className="metadata">
          <dt>Packet ID</dt>
          <dd>
            <code>{review.packet.id}</code>
          </dd>
          <dt>Packet digest</dt>
          <dd>
            <code>{review.packet_digest}</code>
          </dd>
        </dl>
        <dl className="metadata">
          {Object.entries(review.packet.origins).map(([key, origin]) => (
            <div key={key}>
              <dt>{words(key)}</dt>
              <dd>
                <code>{origin}</code>
              </dd>
            </div>
          ))}
        </dl>
        <dl className="metadata">
          {Object.entries(review.packet.receipt_digests).map(([id, digest]) => (
            <div key={id}>
              <dt>
                <code>{id}</code>
              </dt>
              <dd>
                <code>{digest}</code>
              </dd>
            </div>
          ))}
        </dl>
      </Disclosure>
      {review.decision ? (
        <div className="decision-outcome">
          <h4 tabIndex={-1} ref={outcome}>
            {review.decision.decision === "approve"
              ? `Approved: ${recommendation(review.packet.fields.recommendation)}`
              : "Assessment rejected"}
          </h4>
          <p>
            {review.decision.reviewer} · {utc(review.decision.decided_at)}
          </p>
          <p className="reason">{review.decision.reason}</p>
          {review.decision.decision === "reject" && (
            <p>The run ended without a published disposition.</p>
          )}
        </div>
      ) : expired ? (
        <Notice tone="warning">
          The review window closed. An analyst can request a reassessment.
        </Notice>
      ) : (
        <form
          className="review-form"
          noValidate
          onSubmit={(event) => {
            event.preventDefault();
          }}
        >
          {ownPacket ? (
            <Notice>
              An independent COE reviewer must decide this packet. Switch to a
              different authorized fixture identity.
            </Notice>
          ) : !permitted ? (
            <Notice>
              This identity can read the packet. A COE reviewer can record a
              decision.
            </Notice>
          ) : pendingDecision ? (
            <Notice tone="warning">
              <strong>Decision acknowledgement is pending.</strong>
              <p>
                Replay the same{" "}
                {pendingDecision.decision === "approve"
                  ? "approval"
                  : "rejection"}{" "}
                with its original reason and request key.
              </p>
              <Button
                disabled={Boolean(busy)}
                pending={busy === "decide"}
                onClick={() => onAction("decide", pendingDecision)}
              >
                <RefreshCw aria-hidden="true" /> Replay original decision
              </Button>
            </Notice>
          ) : (
            !fresh && (
              <Notice tone="warning">
                Refresh the assessment before recording a decision.
              </Notice>
            )
          )}
          <label htmlFor="decision-reason">Decision reason</label>
          <textarea
            ref={field}
            id="decision-reason"
            required
            maxLength={500}
            readOnly={Boolean(pendingDecision) || !permitted || ownPacket}
            aria-invalid={draft.invalid || undefined}
            aria-describedby="reason-help"
            value={pendingDecision?.reason ?? draft.reason}
            onChange={(event) =>
              onDraft({ reason: event.target.value, invalid: false })
            }
          />
          <p
            id="reason-help"
            className={draft.invalid ? "field-error" : "helper"}
          >
            {draft.invalid
              ? "Enter a reason between 1 and 500 characters."
              : "Required. Up to 500 characters."}
          </p>
          <div className="actions review-actions">
            <Button
              tone="primary"
              disabled={!canDecide}
              onClick={() => decide("approve")}
            >
              <Check aria-hidden="true" /> {approveLabel}
            </Button>
            <Button
              tone="danger"
              disabled={!canDecide}
              onClick={() => decide("reject")}
            >
              <X aria-hidden="true" /> Reject assessment
            </Button>
          </div>
          <p className="helper">
            An approved return asks for changes. Rejecting ends the run without
            a disposition.
          </p>
        </form>
      )}
    </section>
  );
}

const payloadLabels: Record<string, string> = {
  acr_id: "ACR ID",
  revision: "Revision",
  agreement_id: "Agreement ID",
  source_as_of: "Source as of",
  guideline_version: "Guideline version",
  agreement_status: "Agreement status",
  synthetic: "Synthetic data",
};
function EvidencePanel({
  evidence,
  error,
  loading,
  disabled,
  item,
  onLoad,
}: {
  evidence: Evidence | null;
  error: string;
  loading: boolean;
  disabled: boolean;
  item: Assessment;
  onLoad: () => void;
}) {
  return (
    <section className="detail-card">
      <SectionTitle
        icon={<BookOpenCheck aria-hidden="true" />}
        title="Source evidence"
      >
        <Button
          onClick={onLoad}
          disabled={disabled || loading}
          pending={loading}
        >
          {evidence ? "Refresh evidence" : "Load evidence"}
        </Button>
      </SectionTitle>
      <p>
        Verified receipts identify the recorded source, captured values and
        field lineage.
      </p>
      {error && <Notice tone="danger">{error}</Notice>}
      {evidence?.trace?.receipts.map((receipt) => (
        <Disclosure
          key={receipt.id}
          title={`${words(receipt.node_id)} · Verified receipt`}
        >
          <dl className="facts">
            <div>
              <dt>Source origin</dt>
              <dd>{words(receipt.origin)}</dd>
            </div>
            <div>
              <dt>Captured at</dt>
              <dd>{utc(receipt.captured_at)}</dd>
            </div>
            {Object.entries(receipt.payload).map(([key, value]) => (
              <div key={key}>
                <dt>{payloadLabels[key] ?? words(key)}</dt>
                <dd>
                  {key === "source_as_of" && typeof value === "string"
                    ? utc(value)
                    : Array.isArray(value)
                      ? value.map(String).join(", ")
                      : typeof value === "object" && value !== null
                        ? JSON.stringify(value)
                        : typeof value === "boolean"
                          ? value
                            ? "Yes"
                            : "No"
                          : String(value ?? "Unavailable")}
                </dd>
              </div>
            ))}
          </dl>
          <Disclosure title="Receipt identifiers and lineage">
            <dl className="metadata">
              <dt>Receipt ID</dt>
              <dd>
                <code>{receipt.id}</code>
              </dd>
              <dt>Operation</dt>
              <dd>
                <code>{receipt.operation_id}</code>
              </dd>
              <dt>Content digest</dt>
              <dd>
                <code>{receipt.content_digest}</code>
              </dd>
            </dl>
            <dl className="metadata">
              {Object.entries(receipt.lineage).map(([key, lineage]) => (
                <div key={key}>
                  <dt>{words(key)}</dt>
                  <dd>
                    <code>
                      {[lineage.source, lineage.field, ...lineage.path].join(
                        ".",
                      )}
                    </code>{" "}
                    · {words(lineage.origin)}
                    {lineage.receipt_id && (
                      <>
                        {" "}
                        · <code>{lineage.receipt_id}</code>
                      </>
                    )}
                  </dd>
                </div>
              ))}
            </dl>
          </Disclosure>
        </Disclosure>
      ))}
      {evidence && !evidence.trace?.receipts.length && (
        <Notice>No verified receipts are available for this run yet.</Notice>
      )}
      {evidence?.trace?.truncated && (
        <Notice tone="warning">
          The verified trace reached its collection limit.
        </Notice>
      )}
      {Boolean(evidence?.trace?.cycles.length) && (
        <Notice tone="warning">
          The trace contains cyclic receipt references.
        </Notice>
      )}
      <Disclosure title="Execution diagnostics">
        {item.run?.steps.length ? (
          <ol className="timeline">
            {item.run.steps.map((step) => (
              <li key={step.sequence}>
                <strong>{step.label}</strong>
                <span>
                  {words(step.status)} · {utc(step.time)}
                </span>
              </li>
            ))}
          </ol>
        ) : (
          <p>No execution steps are recorded yet.</p>
        )}
        {evidence?.diagnostics != null && (
          <Diagnostics value={evidence.diagnostics} />
        )}
      </Disclosure>
    </section>
  );
}

function EventPanel({
  item,
  busy,
  onAction,
}: {
  item: Assessment;
  busy: DeskAction | null;
  onAction: ActionHandler;
}) {
  const events = item.events;
  return (
    <section className="detail-card">
      <SectionTitle
        icon={<History aria-hidden="true" />}
        title="Execution events"
      >
        {events.reconciliation_required ? (
          <Button
            pending={busy === "reconcile"}
            disabled={Boolean(busy)}
            onClick={() => onAction("reconcile")}
          >
            <GitBranch aria-hidden="true" /> Reconcile events
          </Button>
        ) : (
          <Button
            pending={busy === "events"}
            disabled={Boolean(busy)}
            onClick={() => onAction("events")}
          >
            <RefreshCw aria-hidden="true" />
            {events.has_more
              ? "Load next page"
              : events.cursor
                ? "Reconnect events"
                : "Pull events"}
          </Button>
        )}
      </SectionTitle>
      {events.reconciliation_required && (
        <Notice tone="warning">
          The event cursor expired. Reconcile against the current run to
          establish a new checkpoint.
        </Notice>
      )}
      {events.snapshot && (
        <p>
          Reconciled {utc(events.snapshot.reconciled_at)} ·{" "}
          {words(events.snapshot.status)}
        </p>
      )}
      <p>
        {events.count} {events.count === 1 ? "event" : "events"} saved locally.{" "}
        {events.cursor ? "Checkpoint recorded." : "No checkpoint yet."}
      </p>
      {events.items.length > 0 && (
        <Disclosure title="Recorded event timeline">
          <ol className="timeline">
            {events.items.map((event) => (
              <li key={event.event_id} value={event.sequence}>
                <strong>{words(event.type)}</strong>
                <span>
                  {words(event.status)} · {utc(event.time)}
                </span>
              </li>
            ))}
          </ol>
        </Disclosure>
      )}
    </section>
  );
}

function HandoffPanel({
  item,
  busy,
  fresh,
  onAction,
}: {
  item: Assessment;
  busy: DeskAction | null;
  fresh: boolean;
  onAction: ActionHandler;
}) {
  const handoff = item.handoff;
  if (
    !handoff &&
    (item.run?.status !== "completed" || item.review?.status !== "approved")
  )
    return null;
  return (
    <section className="detail-card saved-card">
      <SectionTitle
        icon={<Archive aria-hidden="true" />}
        title="Local COE disposition"
      >
        <Badge tone={handoff ? "success" : "info"}>
          {handoff ? "Saved locally" : "Ready to verify"}
        </Badge>
      </SectionTitle>
      <p>
        Springboard is disconnected. This record stays in the local desk and
        performs no SAP posting.
      </p>
      {handoff ? (
        <>
          <InputFacts inputs={handoff.fields} />
          <Findings fields={handoff.fields} />
          <dl className="facts">
            <div>
              <dt>COE decision</dt>
              <dd>Approved</dd>
            </div>
            <div>
              <dt>Saved at</dt>
              <dd>{utc(handoff.saved_at)}</dd>
            </div>
            <div>
              <dt>Springboard</dt>
              <dd>Not connected</dd>
            </div>
          </dl>
          <Disclosure title="Disposition and publication evidence">
            <dl className="metadata">
              <dt>Run ID</dt>
              <dd>
                <code>{handoff.run_id}</code>
              </dd>
              <dt>Immutable release ID</dt>
              <dd>
                <code>{handoff.release_id}</code>
              </dd>
              <dt>Release digest</dt>
              <dd>
                <code>{handoff.release_digest}</code>
              </dd>
              <dt>Review packet digest</dt>
              <dd>
                <code>{handoff.packet_digest}</code>
              </dd>
              <dt>Publication receipt</dt>
              <dd>
                <code>{handoff.publication_receipt_id}</code>
              </dd>
            </dl>
          </Disclosure>
        </>
      ) : (
        <>
          <p>
            Verify the completed result against the exact approved packet and
            save a local disposition.
          </p>
          <Button
            tone="primary"
            disabled={!fresh || Boolean(busy)}
            pending={busy === "consume"}
            onClick={() => onAction("consume")}
          >
            <FileCheck2 aria-hidden="true" /> Save local disposition
          </Button>
        </>
      )}
    </section>
  );
}

export function DeskDetails({
  record,
  item,
  history,
  session,
  now,
  fresh,
  loading,
  error,
  actionError,
  busy,
  localCreatePending,
  onAction,
  onRefresh,
  onOpen,
  onDraft,
  draft,
  pendingDecision,
  evidence,
  evidenceLoading,
  evidenceError,
  onEvidence,
  headingRef,
  acknowledged,
}: {
  record: ACR | undefined;
  item: Assessment | null;
  history: Assessment[];
  session: Session;
  now: number;
  fresh: boolean;
  loading: boolean;
  error: string;
  actionError: string;
  busy: DeskAction | null;
  localCreatePending: boolean;
  onAction: ActionHandler;
  onRefresh: () => void;
  onOpen: (id: string) => void;
  onDraft: (draft: DecisionDraft) => void;
  draft: DecisionDraft | undefined;
  pendingDecision: DecisionBody | undefined;
  evidence: Evidence | null;
  evidenceLoading: boolean;
  evidenceError: string;
  onEvidence: () => void;
  headingRef: React.RefObject<HTMLHeadingElement | null>;
  acknowledged: string | null;
}) {
  const canSubmit = session.permissions.includes("submit");
  const input = item?.inputs ?? record;
  const run = item?.run;
  const canReassess =
    item &&
    (item.intent_state === "denied" ||
      run?.status === "blocked" ||
      run?.status === "rejected" ||
      run?.status === "completed" ||
      reviewStatus(item, now) === "Expired" ||
      (item.intent_state === "not_sent" && item.subject !== session.subject));
  const hasUncertain =
    item && ["prepared", "unknown", "not_sent"].includes(item.intent_state);
  return (
    <section
      className="detail panel"
      aria-labelledby="detail-heading"
      aria-busy={loading}
    >
      <div className="detail-header">
        <div>
          <div className="detail-context">
            <FileText aria-hidden="true" />{" "}
            {input
              ? `${input.acr_id} · Revision ${input.revision}`
              : "Assessment details"}
          </div>
          <h2 tabIndex={-1} ref={headingRef} id="detail-heading">
            {record?.title ??
              (input ? "Finance assessment" : "Select an ACR or assessment")}
          </h2>
          {record && <p>{record.customer}</p>}
        </div>
        {item && (
          <Button
            onClick={onRefresh}
            disabled={loading || Boolean(busy)}
            pending={loading}
          >
            <RefreshCw aria-hidden="true" /> Refresh assessment
          </Button>
        )}
      </div>
      <StatusStrip item={item} fresh={fresh} now={now} />
      <div className="detail-body">
        {loading && (
          <Loading>
            {item ? "Refreshing assessment" : "Opening assessment"}
          </Loading>
        )}
        {error && (
          <Notice tone="danger">
            {error}{" "}
            <Button onClick={onRefresh} disabled={loading}>
              Retry
            </Button>
          </Notice>
        )}
        {actionError && <Notice tone="danger">{actionError}</Notice>}
        {!input && !loading && !error && (
          <div className="detail-empty">
            <CircleHelp aria-hidden="true" />
            <p>
              Choose a record to see its revision, agreement and review history.
            </p>
          </div>
        )}
        {input && (
          <section className="detail-card">
            <SectionTitle
              icon={<ClipboardCheck aria-hidden="true" />}
              title={item ? "Assessment inputs" : "Confirm assessment inputs"}
            />
            <InputFacts
              inputs={input}
              customer={record?.customer}
              source={record?.source_as_of}
              releaseVersion={item?.release_version}
            />
            {!item && !loading && !error && (
              <>
                <p>
                  {localCreatePending
                    ? "The acknowledgement is unknown. Replay the exact original request or refresh the queue to look for the persisted assessment."
                    : "Confirm the ACR ID, revision and agreement to request a synthetic assessment."}
                </p>
                {!canSubmit && (
                  <p className="helper">
                    An analyst fixture identity can request an assessment.
                  </p>
                )}
                <Button
                  tone="primary"
                  disabled={!canSubmit || Boolean(busy) || loading}
                  pending={busy === "submit"}
                  onClick={() => onAction("submit")}
                >
                  {localCreatePending ? (
                    <RefreshCw aria-hidden="true" />
                  ) : (
                    <Play aria-hidden="true" />
                  )}
                  {localCreatePending
                    ? "Replay original request"
                    : "Request assessment"}
                </Button>
              </>
            )}
            {item?.supersedes && (
              <Button
                tone="ghost"
                disabled={Boolean(busy)}
                onClick={() => {
                  if (item.supersedes) onOpen(item.supersedes);
                }}
              >
                <ArrowUpRight aria-hidden="true" /> Open previous assessment
              </Button>
            )}
            {item?.error && (
              <Notice tone="warning">{item.error.message}</Notice>
            )}
            {run?.reason && (
              <Notice tone="warning">
                <strong>{words(run.reason.code)}</strong> · {run.reason.message}
              </Notice>
            )}
            {hasUncertain && (
              <Notice tone="warning">
                <strong>
                  {item.intent_state === "not_sent"
                    ? "Submission not sent."
                    : "Submission acknowledgement is pending."}
                </strong>
                <p>
                  {item.subject === session.subject && canSubmit
                    ? "Replay the exact stored inputs with the original request key."
                    : "Only the original analyst can replay this request."}
                </p>
                {item.subject === session.subject && canSubmit && (
                  <Button
                    disabled={Boolean(busy)}
                    pending={busy === "replay"}
                    onClick={() => onAction("replay")}
                  >
                    <RefreshCw aria-hidden="true" /> Replay original request
                  </Button>
                )}
              </Notice>
            )}
            {canReassess && canSubmit && (
              <div className="actions">
                <Button
                  disabled={Boolean(busy) || !fresh}
                  pending={busy === "reassess"}
                  onClick={() => onAction("reassess")}
                >
                  <RefreshCw aria-hidden="true" />
                  {localCreatePending
                    ? "Replay original reassessment"
                    : "Request reassessment"}
                </Button>
                <p className="helper">
                  {localCreatePending
                    ? "Replay the original reassessment with its original request key."
                    : "A reassessment creates a linked request using the active Desk release."}
                </p>
              </div>
            )}
            {item && (
              <Disclosure title="Assessment and release identifiers">
                <dl className="metadata">
                  <dt>Assessment ID</dt>
                  <dd>
                    <code>{item.id}</code>
                  </dd>
                  {item.run_id && (
                    <>
                      <dt>Run ID</dt>
                      <dd>
                        <code>{item.run_id}</code>
                      </dd>
                    </>
                  )}
                  <dt>Release ID</dt>
                  <dd>
                    <code>{item.release_id}</code>
                  </dd>
                  <dt>Release digest</dt>
                  <dd>
                    <code>{item.release_digest}</code>
                  </dd>
                  <dt>Requested at</dt>
                  <dd>{utc(item.created_at)}</dd>
                </dl>
              </Disclosure>
            )}
          </section>
        )}
        {item?.handoff && (
          <HandoffPanel
            item={item}
            fresh={fresh}
            busy={busy}
            onAction={onAction}
          />
        )}
        {item?.review && (
          <ReviewPanel
            item={item}
            session={session}
            fresh={fresh}
            now={now}
            draft={draft}
            pendingDecision={pendingDecision}
            busy={busy}
            onDraft={onDraft}
            onAction={onAction}
            acknowledged={acknowledged}
          />
        )}
        {item && !item.handoff && (
          <HandoffPanel
            item={item}
            fresh={fresh}
            busy={busy}
            onAction={onAction}
          />
        )}
        {item?.run_id && (
          <>
            <EvidencePanel
              item={item}
              evidence={evidence}
              error={evidenceError}
              loading={evidenceLoading}
              disabled={Boolean(busy)}
              onLoad={onEvidence}
            />
            <EventPanel item={item} busy={busy} onAction={onAction} />
          </>
        )}
        {history.length > 0 && (
          <section className="detail-card">
            <SectionTitle
              icon={<History aria-hidden="true" />}
              title="Assessment history"
            />
            <ul className="history-list">
              {history.map((entry) => (
                <li key={entry.id}>
                  <Button
                    tone="ghost"
                    onClick={() => onOpen(entry.id)}
                    disabled={Boolean(busy) || entry.id === item?.id}
                  >
                    {utc(entry.created_at)}{" "}
                    <span>· Release v{entry.release_version}</span>
                    <span>· {execution(entry)}</span>
                    {entry.id !== item?.id && (
                      <ArrowUpRight aria-hidden="true" />
                    )}
                  </Button>
                </li>
              ))}
            </ul>
          </section>
        )}
      </div>
    </section>
  );
}
