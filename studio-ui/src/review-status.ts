/** Whether one review can still be decided, as the server last checked it. */
export interface ReviewStatusEntry {
  review_id: string;
  run_id: string;
  status: "pending" | "approved" | "rejected" | "expired";
  release_status: "published" | "active" | "quarantined";
  expires_at: string;
  evidence_valid_until: string | null;
  /** While pending: the moment after which the review can no longer be decided. */
  decide_by: string | null;
  can_decide: boolean;
  blocker:
    | null
    | "not_pending"
    | "release_inactive"
    | "review_expired"
    | "evidence_stale";
  checked_at: string;
}

const statuses = ["pending", "approved", "rejected", "expired"];

/** One status entry, or null when the response is not one. */
export function readReviewStatus(value: unknown): ReviewStatusEntry | null {
  if (!value || typeof value !== "object" || Array.isArray(value)) return null;
  const entry = value as Record<string, unknown>;
  return typeof entry.review_id === "string" &&
    typeof entry.can_decide === "boolean" &&
    statuses.includes(entry.status as string)
    ? (value as ReviewStatusEntry)
    : null;
}

/** Status entries by review. Anything that is not a list of entries yields none. */
export function readReviewStatuses(
  value: unknown,
): Map<string, ReviewStatusEntry> {
  const index = new Map<string, ReviewStatusEntry>();
  for (const item of Array.isArray(value) ? value : []) {
    const entry = readReviewStatus(item);
    if (entry) index.set(entry.review_id, entry);
  }
  return index;
}

/**
 * A deadline in the viewer's time zone: the time alone today, with the date on any other day.
 * `timeZone` is for callers that must not depend on the machine's zone.
 */
export function deadlineWords(
  decideBy: unknown,
  now: Date,
  timeZone?: string,
): string | null {
  if (typeof decideBy !== "string" || !decideBy) return null;
  const at = new Date(decideBy);
  if (Number.isNaN(at.getTime())) return null;
  const format = (date: Date, options: Intl.DateTimeFormatOptions) =>
    new Intl.DateTimeFormat("en-US", { timeZone, ...options }).format(date);
  const day = { year: "numeric", month: "numeric", day: "numeric" } as const;
  const time = format(at, {
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  });
  if (format(at, day) === format(now, day)) return time;
  const sameYear =
    format(at, { year: "numeric" }) === format(now, { year: "numeric" });
  return `${time} on ${format(at, {
    month: "short",
    day: "numeric",
    ...(sameYear ? {} : { year: "numeric" }),
  })}`;
}

const reviewerWords: Record<string, string> = {
  release_inactive:
    "This version was suspended. This request cannot be decided until a release owner restores and activates the version.",
  evidence_stale:
    "The evidence for this request is now too old to approve. The requester must submit it again.",
  review_expired:
    "This review expired. The requester must submit the request again.",
  not_pending:
    "This review is no longer waiting for a decision. Refresh reviews to see what was recorded.",
};

const requesterWords: Record<string, string> = {
  release_inactive:
    "This version was suspended. Your request is on hold until a release owner restores and activates the version.",
  evidence_stale:
    "The evidence for this request is now too old, so it can no longer be approved. Start a new request.",
  review_expired:
    "This review expired before a reviewer decided, so the request can no longer be approved. Start a new request.",
};

/** The deadline still matters while a review waits, including while its version is suspended. */
function deadline(
  entry: ReviewStatusEntry,
  now: Date,
  timeZone?: string,
): string | null {
  const waiting =
    entry.status === "pending" &&
    (entry.can_decide || entry.blocker === "release_inactive");
  return waiting ? deadlineWords(entry.decide_by, now, timeZone) : null;
}

/**
 * What a reviewer is shown for one review. Without an entry nothing is shown and nothing is
 * blocked, so a server that does not report review status changes nothing.
 */
export function reviewerStatus(
  entry: ReviewStatusEntry | null | undefined,
  now: Date,
  timeZone?: string,
): { deadline: string | null; blocked: string | null } {
  if (!entry) return { deadline: null, blocked: null };
  const by = deadline(entry, now, timeZone);
  return {
    deadline: by && `Decide by ${by}`,
    blocked: entry.can_decide
      ? null
      : ((entry.blocker && reviewerWords[entry.blocker]) ??
        "This request cannot be decided right now. Refresh reviews to check again."),
  };
}

/** What the requester is shown while their request waits for review. */
export function requesterStatus(
  entry: ReviewStatusEntry | null | undefined,
  now: Date,
  timeZone?: string,
): { deadline: string | null; blocked: string | null; startNew: boolean } {
  if (!entry) return { deadline: null, blocked: null, startNew: false };
  const by = deadline(entry, now, timeZone);
  const settled = entry.blocker === "not_pending";
  return {
    deadline: by && `A reviewer must decide by ${by}.`,
    blocked:
      entry.can_decide || settled
        ? null
        : ((entry.blocker && requesterWords[entry.blocker]) ??
          "A reviewer cannot decide this request right now. Refresh status to check again."),
    startNew:
      !entry.can_decide &&
      (entry.blocker === "evidence_stale" ||
        entry.blocker === "review_expired"),
  };
}

const refusals: Record<string, string> = {
  release_inactive: reviewerWords.release_inactive,
  stale_source: reviewerWords.evidence_stale,
  review_evidence_stale: reviewerWords.evidence_stale,
  review_expired: reviewerWords.review_expired,
};

/** The explanation for a decision the server refused, or null for any other refusal. */
export function refusalWords(code: unknown): string | null {
  return typeof code === "string" && Object.hasOwn(refusals, code)
    ? refusals[code]
    : null;
}
