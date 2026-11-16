import type {
  Assessment,
  FinanceFields,
  Inputs,
  RunStatus,
  Session,
} from "./api";

const date = new Intl.DateTimeFormat("en-US", {
  dateStyle: "medium",
  timeStyle: "short",
  timeZone: "UTC",
});

export function utc(value: string | null | undefined) {
  if (!value) return "Unavailable";
  const time = Date.parse(value);
  return Number.isFinite(time) ? date.format(time) + " UTC" : "Unavailable";
}

export function recommendation(value: FinanceFields["recommendation"]) {
  return value === "return" ? "Return for changes" : "Continue";
}

export function confirmRequestText(input: Inputs, activeVersion?: number) {
  const release =
    activeVersion === undefined
      ? "The Desk uses its active workflow release when it records this request."
      : `The active workflow release is version ${activeVersion}.`;
  return `${input.acr_id} · Revision ${input.revision} · Agreement ${input.agreement_id}. ${release}`;
}

export function role(session: Session) {
  if (
    session.permissions.includes("submit") &&
    session.permissions.includes("review")
  ) {
    return "Analyst / COE reviewer";
  }
  if (session.permissions.includes("review")) return "COE reviewer";
  if (session.permissions.includes("submit")) return "Analyst";
  return "Observer";
}

export function words(value: string) {
  const label = value.replaceAll("_", " ").replaceAll("-", " ");
  return label.charAt(0).toUpperCase() + label.slice(1);
}

const executions: Record<RunStatus, string> = {
  queued: "Queued",
  running: "Running",
  recovering: "Recovering",
  awaiting_review: "Paused for review",
  completed: "Completed",
  blocked: "Blocked",
  rejected: "Ended after rejection",
};

export function execution(item: Assessment | null) {
  const status = item?.run?.status ?? item?.last_observed_status;
  if (status) return executions[status];
  if (!item) return "Not started";
  const labels = {
    prepared: "Acknowledgement pending",
    accepted: "Accepted",
    unknown: "Acknowledgement unknown",
    not_sent: "Not sent",
    denied: "Submission denied",
  };
  return labels[item.intent_state];
}

export function freshness(
  item: Assessment | null,
  loaded: boolean,
  now: number,
) {
  const review = item?.review;
  const code = item?.run?.reason?.code;
  if (code === "stale_source" || code === "review_evidence_stale")
    return "Stale source evidence";
  if (
    review?.status === "expired" ||
    (review?.status === "pending" &&
      Date.parse(review.packet.expires_at) <= now)
  )
    return "Review packet expired";
  if (!loaded) return item ? "Refresh required" : "Not assessed";
  if (review?.status === "pending") return "Packet within review window";
  if (review?.decision) return "Review recorded";
  return "Not assessed";
}

export function fieldsOf(item: Assessment | null) {
  return (
    item?.handoff?.fields ??
    item?.review?.packet.fields ??
    item?.run?.result?.fields ??
    null
  );
}

export function reviewStatus(item: Assessment | null, now: number) {
  const status =
    item?.review?.status ??
    item?.run?.approval?.status ??
    item?.review_summary?.status ??
    item?.last_observed_review_status;
  if (
    status === "pending" &&
    item?.review &&
    Date.parse(item.review.packet.expires_at) <= now
  ) {
    return "Expired";
  }
  if (status === "pending") return "Awaiting independent review";
  if (status) return words(status);
  return "Not requested";
}

const active = new Set<RunStatus>(["queued", "running", "recovering"]);

export function activeRun(status: RunStatus | null | undefined) {
  return status != null && active.has(status);
}

export function reviewCandidate(item: Assessment) {
  if (
    item.review ||
    item.run?.approval ||
    item.review_summary ||
    item.last_observed_review_status
  )
    return true;
  const status = item.run?.status ?? item.last_observed_status;
  return Boolean(
    item.run_id &&
    (!status || status === "awaiting_review" || activeRun(status)),
  );
}
