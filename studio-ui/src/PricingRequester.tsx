import { useEffect, useRef, useState } from "react";
import { StudioRequestError } from "../../packages/eva-workflow-client/src/errors";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  createPricingIntent,
  submitPricingIntent,
  type OpaStatus,
  type PricingApi,
} from "./pricing-request";
import {
  afterOwnRead,
  afterStatusRead,
  nothingHeld,
  requesterStatus,
  sinceOpened,
  statusNotReported,
  type ReviewStatusEntry,
} from "./review-status";
import type { ReviewRecord, Run } from "./types";

const statusLabels: Record<Run["status"], string> = {
  queued: "Queued",
  running: "Running checks",
  recovering: "Recovering",
  awaiting_review: "Awaiting review",
  completed: "Completed",
  blocked: "Held",
  rejected: "Returned",
};

export function PricingRequester({
  api,
  canSubmit,
  activeReleaseId,
  openRun,
}: {
  api: PricingApi;
  canSubmit: boolean;
  activeReleaseId?: string;
  openRun: (id: string) => void;
}) {
  const [price, setPrice] = useState("120.00");
  const [opaStatus, setOpaStatus] = useState<OpaStatus>("none");
  const [intent, setIntent] = useState<ReturnType<
    typeof createPricingIntent
  > | null>(null);
  const [run, setRun] = useState<Run | null>(null);
  const [review, setReview] = useState<ReviewRecord | null>(null);
  const [reviewStatus, setReviewStatus] = useState<ReviewStatusEntry | null>(
    null,
  );
  const [progress, setProgress] = useState("");
  const [error, setError] = useState("");
  const [readError, setReadError] = useState("");
  const [canRestart, setCanRestart] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const submitting = useRef(false);
  // What the status reads made on this screen have established, and how many have started.
  const statuses = useRef(nothingHeld);
  const statusReads = useRef(0);
  const runId = run?.id;

  useEffect(() => {
    if (!runId) return;
    let current = true;
    let timer: ReturnType<typeof setTimeout>;
    // Review status is optional. A server without it is not asked again until the requester
    // refreshes. Any other failed read keeps what was last shown and is tried again on the
    // next poll.
    let statusOffered = true;
    const settled = (reading: Promise<unknown>) =>
      reading.then(
        (value) => ({ value }),
        (error: unknown) => ({ error }),
      );
    const read = async () => {
      try {
        const next = await api<Run>(`/runs/${runId}`);
        if (!current) return;
        setRun(next);
        if (next.approval) {
          const packet = await api<ReviewRecord>(
            `/reviews/${next.approval.review_id}`,
          );
          if (!current) return;
          setReview(packet);
        }
        const waiting = next.status === "awaiting_review" && next.approval;
        if (!waiting) setReviewStatus(null);
        else if (statusOffered) {
          const id = waiting.review_id;
          const number = ++statusReads.current;
          const own = await settled(api<unknown>(`/review-status/${id}`));
          if (!current) return;
          statuses.current = afterOwnRead(
            statuses.current,
            id,
            own,
            number,
            sinceOpened,
          );
          // Before any status read has succeeded, a review that is not found may mean a server
          // without review status. Only the list tells: it is missing there too.
          if (
            "error" in own &&
            statusNotReported(own.error) &&
            !statuses.current.answered
          ) {
            const number = ++statusReads.current;
            const list = await settled(api<unknown>("/review-status"));
            if (!current) return;
            statuses.current = afterStatusRead(
              statuses.current,
              list,
              number,
              sinceOpened,
            );
            statusOffered = statuses.current.reported;
          }
          setReviewStatus(statuses.current.entries.get(id) ?? null);
        }
        setReadError("");
        if (
          ["queued", "running", "recovering", "awaiting_review"].includes(
            next.status,
          )
        ) {
          timer = setTimeout(read, 2000);
        }
      } catch {
        if (current)
          setReadError(
            "Status could not be refreshed. Your submitted run remains available in Run history.",
          );
      }
    };
    void read();
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [api, runId, refresh]);

  const submit = async () => {
    if (
      submitting.current ||
      !canSubmit ||
      run ||
      (!intent && !activeReleaseId)
    )
      return;
    const requested = price.trim();
    const normalized = requested.includes(".") ? requested : `${requested}.00`;
    if (!intent && !/^(0|[1-9][0-9]{0,17})\.[0-9]{1,6}$/.test(normalized)) {
      setError("Enter a nonnegative price with up to six decimal places.");
      return;
    }
    const current =
      intent ??
      (activeReleaseId &&
        createPricingIntent(activeReleaseId, normalized, opaStatus));
    if (!current) return;
    submitting.current = true;
    setIntent(current);
    setError("");
    setCanRestart(false);
    try {
      setRun(await submitPricingIntent(api, current, setProgress));
    } catch (failure) {
      const refused =
        failure instanceof StudioRequestError && failure.outcome === "rejected";
      setCanRestart(refused);
      setError(
        refused
          ? failure.message
          : "The request acknowledgement is unavailable. Retry the same request to recover its status.",
      );
    } finally {
      submitting.current = false;
      setProgress("");
    }
  };

  const startNew = () => {
    setIntent(null);
    setRun(null);
    setReview(null);
    setReviewStatus(null);
    setReadError("");
    setError("");
    setCanRestart(false);
  };

  const waiting =
    run?.status === "awaiting_review"
      ? requesterStatus(reviewStatus, sinceOpened)
      : null;

  return (
    <section
      className="review-workspace"
      aria-labelledby="pricing-request-heading"
    >
      <div className="review-toolbar">
        <div>
          <h2 id="pricing-request-heading">Pricing request</h2>
          <p>Submit a synthetic price change for independent review.</p>
        </div>
      </div>
      {canSubmit && !run && (
        <form
          className="review-decision-form"
          onSubmit={(event) => {
            event.preventDefault();
            void submit();
          }}
        >
          <label className="field-label" htmlFor="pricing-requested">
            Requested price (USD)
          </label>
          <Input
            id="pricing-requested"
            inputMode="decimal"
            value={price}
            disabled={!!intent}
            onChange={(event) => setPrice(event.target.value)}
            required
          />
          <label className="field-label" htmlFor="pricing-opa-status">
            OPA status
          </label>
          <select
            className="input"
            id="pricing-opa-status"
            value={opaStatus}
            disabled={!!intent}
            onChange={(event) =>
              setOpaStatus(
                event.target.value === "in_flight" ? "in_flight" : "none",
              )
            }
          >
            <option value="none">None</option>
            <option value="in_flight">In flight</option>
          </select>
          <div className="review-actions">
            <Button
              type="submit"
              disabled={!!progress || (!intent && !activeReleaseId)}
            >
              {intent ? "Retry same request" : "Submit pricing request"}
            </Button>
            {canRestart && (
              <Button type="button" variant="outline" onClick={startNew}>
                Start a new request
              </Button>
            )}
          </div>
        </form>
      )}
      {!canSubmit && (
        <p>This identity needs submit permission to start a pricing request.</p>
      )}
      {canSubmit && !intent && !activeReleaseId && (
        <p>
          A release owner must activate a pricing review release before you can
          submit.
        </p>
      )}
      {progress && <p role="status">{progress}</p>}
      {error && (
        <p className="review-error" role="alert">
          {error}
        </p>
      )}
      {run && (
        <section
          className="review-decision"
          aria-label="Pricing request status"
        >
          <div className="review-decision-body">
            <h3 aria-live="polite">
              {run.status === "completed" && review?.status === "approved"
                ? "Approved"
                : statusLabels[run.status]}
            </h3>
            <p className="section-description">
              Case {intent?.example?.dossier.acr_id} · Run {run.id}
            </p>
            {run.reason && <p>{run.reason.message}</p>}
            {waiting?.deadline && <p>{waiting.deadline}</p>}
            {waiting?.blocked && (
              <p
                className={waiting.startNew ? "review-error" : undefined}
                role="status"
              >
                {waiting.blocked}
              </p>
            )}
            {review?.status === "rejected" && review.decision && (
              <p>
                <strong>Return reason</strong> {review.decision.reason}
              </p>
            )}
            {readError && (
              <p className="review-error" role="alert">
                {readError}
              </p>
            )}
            <div className="review-actions">
              <Button
                variant="outline"
                onClick={() => setRefresh((value) => value + 1)}
              >
                Refresh status
              </Button>
              <Button variant="outline" onClick={() => openRun(run.id)}>
                Open run history
              </Button>
              {canSubmit && (
                <Button onClick={startNew}>Start a new request</Button>
              )}
            </div>
          </div>
        </section>
      )}
    </section>
  );
}
