/** Whether one review can still be decided, as the server last checked it. */
export interface ReviewStatusEntry {
  review_id: string;
  run_id: string;
  /** "pending", "approved", "rejected" or "expired". Any other value is not decidable. */
  status: string;
  release_status: "published" | "active" | "quarantined" | null;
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

/** What is held about every review after the latest read of their status. */
export interface ReviewStatuses {
  /** False for a server that does not report review status: nothing is shown or blocked. */
  reported: boolean;
  /** False when the latest read failed and the entries are from an earlier one. */
  current: boolean;
  entries: Map<string, ReviewStatusEntry>;
}

/**
 * What is held about one review: its last entry, "unchecked" when the server reports review
 * status but this review's could not be read, or nothing when the server does not report it.
 */
export type KnownReviewStatus =
  ReviewStatusEntry | "unchecked" | null | undefined;

/** One status entry, or null when the response is not one. */
export function readReviewStatus(value: unknown): ReviewStatusEntry | null {
  if (!value || typeof value !== "object" || Array.isArray(value)) return null;
  const entry = value as Record<string, unknown>;
  return typeof entry.review_id === "string" &&
    typeof entry.can_decide === "boolean"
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

/** Only a missing endpoint means the server does not report review status. */
export function statusNotReported(failure: unknown): boolean {
  return (
    !!failure &&
    typeof failure === "object" &&
    (failure as { statusCode?: unknown }).statusCode === 404
  );
}

/**
 * What is held after one read of the status list. A read that fails, or answers with anything
 * but a list, keeps the entries already held, so it can never make a review decidable.
 */
export function afterStatusRead(
  held: ReviewStatuses,
  read: { value: unknown } | { error: unknown },
): ReviewStatuses {
  if ("error" in read)
    return statusNotReported(read.error)
      ? { reported: false, current: true, entries: new Map() }
      : { reported: true, current: false, entries: held.entries };
  return Array.isArray(read.value)
    ? { reported: true, current: true, entries: readReviewStatuses(read.value) }
    : { reported: true, current: false, entries: held.entries };
}

/** What is held about one review. */
export function knownStatus(
  held: ReviewStatuses,
  reviewId: string,
): KnownReviewStatus {
  return held.entries.get(reviewId) ?? (held.reported ? "unchecked" : null);
}

/** A deadline in UTC: the time alone when it falls today in UTC, with the date on any other day. */
export function deadlineWords(decideBy: unknown, now: Date): string | null {
  if (typeof decideBy !== "string" || !decideBy) return null;
  const at = new Date(decideBy);
  if (Number.isNaN(at.getTime())) return null;
  const format = (date: Date, options: Intl.DateTimeFormatOptions) =>
    new Intl.DateTimeFormat("en-US", { timeZone: "UTC", ...options }).format(
      date,
    );
  const day = { year: "numeric", month: "numeric", day: "numeric" } as const;
  const time = `${format(at, {
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  })} UTC`;
  if (format(at, day) === format(now, day)) return time;
  const sameYear =
    format(at, { year: "numeric" }) === format(now, { year: "numeric" });
  return `${time} on ${format(at, {
    month: "short",
    day: "numeric",
    ...(sameYear ? {} : { year: "numeric" }),
  })}`;
}

type Audience = "reviewer" | "requester";

const consequence: Record<Audience, string> = {
  reviewer: "This request cannot be decided",
  requester: "Your request is on hold",
};

/** Why a version that is not active holds a request, and what a release owner must do next. */
function inactiveWords(releaseStatus: unknown, audience: Audience): string {
  const held = consequence[audience];
  if (releaseStatus === "quarantined")
    return `This version was suspended. ${held} until a release owner restores and activates the version.`;
  if (releaseStatus === "published")
    return `This version is not active. ${held} until a release owner activates it.`;
  return `This version is not active. ${held} until a release owner makes it active.`;
}

const reviewerWords: Record<string, string> = {
  evidence_stale:
    "The evidence for this request is now too old to approve. The requester must submit it again.",
  review_expired:
    "This review expired. The requester must submit the request again.",
  not_pending:
    "This review is no longer waiting for a decision. Refresh reviews to see what was recorded.",
};

const requesterWords: Record<string, string> = {
  evidence_stale:
    "The evidence for this request is now too old, so it can no longer be approved. Start a new request.",
  review_expired:
    "This review expired before a reviewer decided, so the request can no longer be approved. Start a new request.",
};

const settled = ["approved", "rejected", "expired"];

function deadlineAt(entry: ReviewStatusEntry): number {
  return typeof entry.decide_by === "string"
    ? Date.parse(entry.decide_by)
    : Number.NaN;
}

/** The deadline has passed since the entry was read. */
function overdue(entry: ReviewStatusEntry, now: Date): boolean {
  return deadlineAt(entry) <= now.getTime();
}

function decidable(entry: ReviewStatusEntry, now: Date): boolean {
  return entry.status === "pending" && entry.can_decide && !overdue(entry, now);
}

/** The deadline still matters while a review waits, including while its version is not active. */
function deadline(entry: ReviewStatusEntry, now: Date): string | null {
  const waiting =
    entry.status === "pending" &&
    (entry.can_decide || entry.blocker === "release_inactive") &&
    !overdue(entry, now);
  return waiting ? deadlineWords(entry.decide_by, now) : null;
}

/**
 * The soonest deadline still ahead among reviews that wait, in milliseconds, or null.
 * The status is read again when it passes.
 */
export function nextDeadline(
  entries: Iterable<ReviewStatusEntry>,
  now: Date,
): number | null {
  let soonest: number | null = null;
  for (const entry of entries) {
    const at = deadlineAt(entry);
    if (entry.status !== "pending" || !(at > now.getTime())) continue;
    if (soonest === null || at < soonest) soonest = at;
  }
  return soonest;
}

/** Why a review cannot be decided, in the words for one audience; null when it can. */
function blockedWords(
  entry: ReviewStatusEntry,
  now: Date,
  words: Record<string, string>,
  audience: Audience,
  passed: string,
  other: string,
): string | null {
  if (decidable(entry, now)) return null;
  if (entry.status === "pending" && entry.can_decide) return passed;
  if (entry.blocker === "release_inactive")
    return inactiveWords(entry.release_status, audience);
  if (entry.blocker && Object.hasOwn(words, entry.blocker))
    return words[entry.blocker];
  return settled.includes(entry.status) && Object.hasOwn(words, "not_pending")
    ? words.not_pending
    : other;
}

/**
 * What a reviewer is shown for one review. With nothing held nothing is shown and nothing is
 * blocked, so a server that does not report review status changes nothing. A review whose
 * status could not be checked is blocked.
 */
export function reviewerStatus(
  known: KnownReviewStatus,
  now: Date,
): { deadline: string | null; blocked: string | null } {
  if (!known) return { deadline: null, blocked: null };
  if (known === "unchecked")
    return {
      deadline: null,
      blocked:
        "This review's status could not be checked. Refresh reviews before deciding.",
    };
  const by = deadline(known, now);
  return {
    deadline: by && `Decide by ${by}`,
    blocked: blockedWords(
      known,
      now,
      reviewerWords,
      "reviewer",
      "The time to decide this request has passed. Refresh reviews to check its status.",
      "This request cannot be decided right now. Refresh reviews to check again.",
    ),
  };
}

/** What the requester is shown while their request waits for review. */
export function requesterStatus(
  entry: ReviewStatusEntry | null | undefined,
  now: Date,
): { deadline: string | null; blocked: string | null; startNew: boolean } {
  if (!entry) return { deadline: null, blocked: null, startNew: false };
  const by = deadline(entry, now);
  // A decided request is described by its run, not here.
  const decided =
    entry.blocker === "not_pending" || settled.includes(entry.status);
  const ended =
    entry.blocker === "evidence_stale" || entry.blocker === "review_expired";
  return {
    deadline: by && `A reviewer must decide by ${by}.`,
    blocked:
      decided && !ended
        ? null
        : blockedWords(
            entry,
            now,
            requesterWords,
            "requester",
            "The time for a reviewer to decide this request has passed. Refresh status to check what happens next.",
            "A reviewer cannot decide this request right now. Refresh status to check again.",
          ),
    startNew: !entry.can_decide && ended,
  };
}

const refusals: Record<string, string> = {
  stale_source: reviewerWords.evidence_stale,
  review_evidence_stale: reviewerWords.evidence_stale,
  review_expired: reviewerWords.review_expired,
};

/**
 * The explanation for a decision the server refused, or null for any other refusal.
 * `releaseStatus` is the version's status as read after the refusal, when it is known.
 */
export function refusalWords(
  code: unknown,
  releaseStatus?: unknown,
): string | null {
  if (code === "release_inactive")
    return inactiveWords(releaseStatus, "reviewer");
  return typeof code === "string" && Object.hasOwn(refusals, code)
    ? refusals[code]
    : null;
}
