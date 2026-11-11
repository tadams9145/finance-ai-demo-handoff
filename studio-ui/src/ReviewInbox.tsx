import { useEffect, useRef, useState } from "react";
import {
  ArrowUpRight,
  CheckCheck,
  RefreshCw,
  ShieldCheck,
  X,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Badge, badgeVariants } from "@/components/ui/badge";
import type { ReviewRecord, Receipt, DecisionRequest } from "./types";

type Api = <T>(path: string, method?: string, body?: unknown) => Promise<T>;

const reviewTime = new Intl.DateTimeFormat("en-US", {
  dateStyle: "medium",
  timeStyle: "short",
  timeZone: "UTC",
});

const reviewStatusLabels: Record<ReviewRecord["status"], string> = {
  pending: "Pending",
  approved: "Approved",
  rejected: "Rejected",
  expired: "Expired",
};

function ReviewStatus({ status }: { status: ReviewRecord["status"] }) {
  return (
    <span
      className={badgeVariants({
        variant: "outline",
        className: "review-status",
      })}
      data-slot="badge"
      data-status={status}
    >
      {reviewStatusLabels[status]}
    </span>
  );
}

export function ReviewInbox({
  api,
  subject,
  canReview,
  activeView,
  busy,
  work,
  openRun,
}: {
  api: Api;
  subject: string;
  canReview: boolean;
  activeView: boolean;
  busy: string;
  work: (label: string, fn: () => Promise<void>) => Promise<void>;
  openRun: (id: string) => Promise<void>;
}) {
  const [items, setItems] = useState<ReviewRecord[]>([]);
  const [selected, setSelected] = useState("");
  const [loading, setLoading] = useState(true);
  const [fresh, setFresh] = useState(false);
  const [failure, setFailure] = useState("");
  const [reason, setReason] = useState("");
  const [invalid, setInvalid] = useState(false);
  const [evidence, setEvidence] = useState<Receipt | null>(null);
  const reasonRef = useRef<HTMLTextAreaElement>(null);
  const recordedDecisionRef = useRef<HTMLHeadingElement>(null);
  const acknowledgedDecision = useRef<string | null>(null);
  const sequence = useRef(0);
  const requests = useRef(new Map<string, string>());
  const active = items.find((r) => r.packet.id === selected);
  const pendingCount = items.filter((item) => item.status === "pending").length;

  const selectPacket = (id: string) => {
    if (id === selected) return;
    setSelected(id);
    setReason("");
    setInvalid(false);
    setEvidence(null);
  };

  const reload = async () => {
    const generation = ++sequence.current;
    setFailure("");
    setFresh(false);
    try {
      const results = await api<ReviewRecord[]>("/reviews");
      if (generation !== sequence.current) return;
      setItems(results);
      setFresh(true);
      if (!results.some((r) => r.packet.id === selected)) {
        selectPacket(results[0]?.packet.id ?? "");
      }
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
  }, [activeView]);
  const decisionId = active?.decision?.id;
  useEffect(() => {
    if (acknowledgedDecision.current !== decisionId) return;
    acknowledgedDecision.current = null;
    if (activeView) recordedDecisionRef.current?.focus();
  }, [activeView, decisionId]);

  const blockedReason = !canReview
    ? "This identity can read packets but cannot decide. Use an authorized reviewer fixture."
    : active?.packet.submitter === subject
      ? "The submitter cannot approve or reject their own proposal. Use a different reviewer."
      : active && Date.parse(active.packet.expires_at) <= Date.now()
        ? "This packet has expired. Start a new run with current evidence."
        : !fresh
          ? "Refresh this inbox before deciding."
          : "";

  const decide = async (decision: "approve" | "reject") => {
    if (
      !activeView ||
      !active ||
      active.status !== "pending" ||
      blockedReason ||
      busy
    )
      return;
    if (!reason.trim()) {
      setInvalid(true);
      reasonRef.current?.focus();
      return;
    }
    setInvalid(false);
    const fingerprint = JSON.stringify([
      active.packet.id,
      active.packet_digest,
      decision,
      reason,
    ]);
    const key = requests.current.get(fingerprint) || crypto.randomUUID();
    requests.current.set(fingerprint, key);
    const body: DecisionRequest = {
      packet_digest: active.packet_digest,
      decision,
      reason,
      idempotency_key: key,
    };
    await work("Recording decision", async () => {
      const result = await api<ReviewRecord>(
        `/reviews/${active.packet.id}/decisions`,
        "POST",
        body,
      );
      acknowledgedDecision.current = result.decision?.id ?? null;
      setItems((old) =>
        old.map((item) =>
          item.packet.id === result.packet.id ? result : item,
        ),
      );
      requests.current.delete(fingerprint);
      setReason("");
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
      {failure && (
        <p role="alert" className="review-error">
          {failure}
        </p>
      )}
      {loading ? (
        <p role="status" className="review-empty">
          Loading review packets…
        </p>
      ) : items.length === 0 ? (
        !failure && (
          <div className="review-empty">
            <ShieldCheck size={24} aria-hidden="true" />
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
                onClick={() => selectPacket(item.packet.id)}
              >
                <span className="review-list-item-title">
                  <strong>{item.packet.workflow_id}</strong>
                  <ReviewStatus status={item.status} />
                </span>
                <span className="review-list-item-meta">
                  {item.packet.submitter}
                </span>
                <code title={item.packet.id}>{item.packet.id}</code>
              </button>
            ))}
          </nav>
          {active && (
            <article
              className="review-packet"
              aria-label="Selected review packet"
            >
              <header className="review-packet-header">
                <h3>{active.packet.workflow_id}</h3>
                <ReviewStatus status={active.status} />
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
              </header>
              <section
                className="review-proposal"
                aria-labelledby="proposal-title"
              >
                <h4 id="proposal-title">Exact proposal</h4>
                <div className="review-proposal-fields">
                  {Object.entries(active.packet.fields).map(([key, value]) => (
                    <div className="result-field" key={key}>
                      <div>
                        <strong>{key}</strong>
                        <Badge variant="secondary">
                          {active.packet.origins[key] === "ai_draft"
                            ? "AI draft"
                            : active.packet.origins[key].replaceAll("_", " ")}
                        </Badge>
                      </div>
                      {typeof value === "object" && value !== null ? (
                        <pre
                          className="code-block"
                          tabIndex={0}
                          aria-label={`${key} proposed value`}
                        >
                          {JSON.stringify(value, null, 2)}
                        </pre>
                      ) : (
                        <p>{String(value)}</p>
                      )}
                    </div>
                  ))}
                </div>
              </section>
              <div className="review-disclosures" key={active.packet.id}>
                <details className="review-evidence">
                  <summary>
                    Source receipts (
                    {Object.keys(active.packet.receipt_digests).length})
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
                            void work("Loading evidence", async () =>
                              setEvidence(
                                await api<Receipt>(
                                  `/runs/${active.packet.run_id}/evidence/${id}`,
                                ),
                              ),
                            )
                          }
                        >
                          {id}
                        </Button>
                        <code>{hash}</code>
                      </div>
                    ),
                  )}
                  {evidence && (
                    <div className="review-evidence-body">
                      <h4>{evidence.operation_id}</h4>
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
                  <summary>Packet details</summary>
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
                <div className="review-decision" role="status">
                  {active.status === "approved" ? (
                    <CheckCheck size={20} aria-hidden="true" />
                  ) : (
                    <X size={20} aria-hidden="true" />
                  )}
                  <div>
                    <h4 ref={recordedDecisionRef} tabIndex={-1}>
                      {active.status === "approved"
                        ? "Approval recorded"
                        : "Rejection recorded"}
                    </h4>
                    <p>
                      {active.decision.reviewer} ·{" "}
                      {new Date(active.decision.decided_at).toISOString()}
                    </p>
                    <p>{active.decision.reason}</p>
                    <code>{active.decision.id}</code>
                    <p>Check run history for the execution outcome.</p>
                  </div>
                </div>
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
                    Record a decision
                  </h4>
                  <label className="field-label" htmlFor="review-reason">
                    Decision reason
                  </label>
                  <Textarea
                    ref={reasonRef}
                    id="review-reason"
                    className="resize-none disabled:opacity-100"
                    value={reason}
                    maxLength={500}
                    rows={4}
                    disabled={!!busy}
                    aria-required="true"
                    onChange={(event) => {
                      setReason(event.target.value);
                      setInvalid(false);
                    }}
                    aria-invalid={invalid}
                    aria-describedby="review-decision-help"
                  />
                  <p
                    id="review-decision-help"
                    className={invalid ? "review-error" : "section-description"}
                  >
                    {invalid
                      ? "Enter a reason before recording a decision."
                      : blockedReason ||
                        "Your decision applies to this exact proposal."}
                  </p>
                  <div className="review-actions">
                    <Button type="submit" disabled={!!busy || !!blockedReason}>
                      <CheckCheck size={16} aria-hidden="true" /> Approve packet
                    </Button>
                    <Button
                      type="button"
                      variant="outline"
                      disabled={!!busy || !!blockedReason}
                      onClick={() => void decide("reject")}
                    >
                      <X size={16} aria-hidden="true" /> Reject packet
                    </Button>
                  </div>
                </form>
              ) : (
                <div className="review-decision">
                  <div>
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
                  onClick={() =>
                    void work("Opening run", () =>
                      openRun(active.packet.run_id),
                    )
                  }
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
