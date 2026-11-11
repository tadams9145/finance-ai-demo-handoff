import { useEffect, useRef, useState } from "react";
import { CheckCheck, RefreshCw, ShieldCheck, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
import type { ReviewRecord, Receipt, DecisionRequest } from "./types";

type Api = <T>(path: string, method?: string, body?: unknown) => Promise<T>;
export function ReviewInbox({
  api,
  subject,
  canReview,
  busy,
  work,
  openRun,
}: {
  api: Api;
  subject: string;
  canReview: boolean;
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
  const sequence = useRef(0);
  const requests = useRef(new Map<string, string>());
  const active = items.find((r) => r.packet.id === selected);
  const reload = async () => {
    const generation = ++sequence.current;
    setFailure("");
    setFresh(false);
    try {
      const results = await api<ReviewRecord[]>("/reviews");
      if (generation !== sequence.current) return;
      setItems(results);
      setFresh(true);
      setSelected((old) =>
        results.some((r) => r.packet.id === old)
          ? old
          : results[0]?.packet.id || "",
      );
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
    void reload();
    return () => {
      sequence.current++;
    };
  }, []);
  const decide = async (decision: "approve" | "reject") => {
    if (!active) return;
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
      setItems((old) =>
        old.map((item) =>
          item.packet.id === result.packet.id ? result : item,
        ),
      );
      requests.current.delete(fingerprint);
      setReason("");
    });
  };
  const blockedReason = !canReview
    ? "This identity can read packets but cannot decide. Use an authorized reviewer fixture."
    : active?.packet.submitter === subject
      ? "The submitter cannot approve or reject their own proposal. Use a different reviewer."
      : active && Date.parse(active.packet.expires_at) <= Date.now()
        ? "This packet has expired. Start a new run with current evidence."
        : !fresh
          ? "Refresh this inbox before deciding."
          : "";
  return (
    <section className="review-workspace" aria-label="Review inbox">
      <div className="review-toolbar">
        <div>
          <h2>Review inbox</h2>
          <p>
            Decide on an exact proposal and its retained evidence. No external
            action is sent.
          </p>
        </div>
        <Button
          variant="outline"
          disabled={!!busy || loading}
          onClick={() => void work("Refreshing reviews", reload)}
        >
          <RefreshCw size={15} /> Refresh reviews
        </Button>
      </div>
      {failure && (
        <p role="alert" className="review-error">
          {failure}
        </p>
      )}
      {loading ? (
        <p role="status">Loading review packets…</p>
      ) : items.length === 0 ? (
        <div className="review-empty">
          <ShieldCheck size={28} />
          <h3>No review packets yet</h3>
          <p>
            Queue a workflow with a Review step. Its proposal will appear here
            when it pauses.
          </p>
        </div>
      ) : (
        <div className="review-layout">
          <nav className="review-list" aria-label="Review packets">
            {items.map((item) => (
              <button
                key={item.packet.id}
                disabled={!!busy}
                className={selected === item.packet.id ? "selected" : ""}
                aria-current={selected === item.packet.id ? "true" : undefined}
                onClick={() => {
                  setSelected(item.packet.id);
                  setReason("");
                  setInvalid(false);
                  setEvidence(null);
                }}
              >
                <strong>{item.packet.workflow_id}</strong>
                <Badge variant="outline">{item.status}</Badge>
                <code>{item.packet.id}</code>
                <span>Submitted by {item.packet.submitter}</span>
              </button>
            ))}
          </nav>
          {active && (
            <article
              className="review-packet"
              aria-label="Selected review packet"
            >
              <div className="review-toolbar">
                <div>
                  <span className="eyebrow">EXACT PROPOSAL</span>
                  <h3>{active.packet.workflow_id}</h3>
                </div>
                <Badge variant="outline">{active.status}</Badge>
              </div>
              <dl className="review-metadata">
                <div>
                  <dt>Submitted by</dt>
                  <dd>{active.packet.submitter}</dd>
                </div>
                <div>
                  <dt>Expires (UTC)</dt>
                  <dd>{new Date(active.packet.expires_at).toISOString()}</dd>
                </div>
                <div>
                  <dt>Packet digest</dt>
                  <dd>
                    <code>{active.packet_digest}</code>
                  </dd>
                </div>
                <div>
                  <dt>Published release</dt>
                  <dd>
                    <code>{active.packet.release_id}</code>
                  </dd>
                </div>
              </dl>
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
              <details className="review-evidence">
                <summary>
                  Source receipts (
                  {Object.keys(active.packet.receipt_digests).length})
                </summary>
                {Object.entries(active.packet.receipt_digests).map(
                  ([id, hash]) => (
                    <div key={id}>
                      <Button
                        variant="outline"
                        disabled={!!busy}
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
                  <div>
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
              {active.decision ? (
                <div className="review-decision" role="status">
                  <CheckCheck size={20} />
                  <div>
                    <h4>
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
                    <p>
                      The decision is recorded. Run history shows whether
                      continuation completed or was blocked.
                    </p>
                  </div>
                </div>
              ) : active.status === "pending" ? (
                <form
                  noValidate
                  onSubmit={(event) => {
                    event.preventDefault();
                    void decide("approve");
                  }}
                >
                  <label htmlFor="review-reason">Decision reason</label>
                  <Textarea
                    ref={reasonRef}
                    id="review-reason"
                    className="resize-none disabled:opacity-100"
                    value={reason}
                    maxLength={500}
                    rows={4}
                    disabled={!!busy}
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
                        "Your decision acknowledges this exact packet. Changed proposals need a new review."}
                  </p>
                  <div className="review-actions">
                    <Button type="submit" disabled={!!busy || !!blockedReason}>
                      <CheckCheck size={16} /> Approve packet
                    </Button>
                    <Button
                      type="button"
                      variant="outline"
                      disabled={!!busy || !!blockedReason}
                      onClick={() => void decide("reject")}
                    >
                      <X size={16} /> Reject packet
                    </Button>
                  </div>
                </form>
              ) : (
                <p>
                  This review has expired. Its evidence remains available; a new
                  run requires a new decision.
                </p>
              )}
              <Button
                variant="outline"
                disabled={!!busy}
                onClick={() =>
                  void work("Opening run", () => openRun(active.packet.run_id))
                }
              >
                Open run history
              </Button>
            </article>
          )}
        </div>
      )}
    </section>
  );
}
