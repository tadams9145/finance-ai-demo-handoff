/**
 * A clock that only moves forward, in milliseconds. It measures the time since an entry arrived
 * and does not follow the date and time set on the viewer's device.
 */
export type Clock = () => number;

/** The clock every screen uses: the time since the page was opened. */
export const sinceOpened: Clock = () => performance.now();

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
  /** The server's own time when it checked. */
  checked_at: string;
  /** Not sent by the server: the clock's reading when this entry arrived. */
  received: number;
}

/**
 * What is held about every review after the status reads so far. Reads are numbered in the
 * order they start, and a result is held for a review only when no newer read for that review
 * has completed, so an answer that arrives late never replaces a newer one.
 */
export interface ReviewStatuses {
  /** False for a server that does not report review status: nothing is shown or blocked. */
  reported: boolean;
  /** False when the latest read of the list failed and the entries are from an earlier one. */
  current: boolean;
  entries: Map<string, ReviewStatusEntry>;
  /** True once any status read has succeeded. A missing answer is then a read that failed. */
  answered: boolean;
  /** The number of the latest read of the list that has completed. */
  listRead: number;
  /** For each review read on its own, the number of the latest such read that has completed. */
  ownRead: Map<string, number>;
  /** For each review, the number of the latest read that gave its status. */
  confirmed: Map<string, number>;
}

/** What is held before any status has been read. */
export const nothingHeld: ReviewStatuses = {
  reported: false,
  current: false,
  entries: new Map(),
  answered: false,
  listRead: 0,
  ownRead: new Map(),
  confirmed: new Map(),
};

/**
 * What is held about one review: its last entry, "unchecked" when the server reports review
 * status but this review's could not be read, or nothing when the server does not report it.
 */
export type KnownReviewStatus =
  ReviewStatusEntry | "unchecked" | null | undefined;

/**
 * One status entry as it arrives, or null when the response is not one. An entry that does
 * not say when it was checked gives no server time to judge its deadline by, so it is not one.
 */
export function readReviewStatus(
  value: unknown,
  clock: Clock,
): ReviewStatusEntry | null {
  if (!value || typeof value !== "object" || Array.isArray(value)) return null;
  const entry = value as Record<string, unknown>;
  return typeof entry.review_id === "string" &&
    typeof entry.can_decide === "boolean" &&
    typeof entry.checked_at === "string" &&
    !Number.isNaN(Date.parse(entry.checked_at))
    ? { ...(value as ReviewStatusEntry), received: clock() }
    : null;
}

/** Status entries by review. Anything that is not a list of entries yields none. */
export function readReviewStatuses(
  value: unknown,
  clock: Clock,
): Map<string, ReviewStatusEntry> {
  const index = new Map<string, ReviewStatusEntry>();
  for (const item of Array.isArray(value) ? value : []) {
    const entry = readReviewStatus(item, clock);
    if (entry) index.set(entry.review_id, entry);
  }
  return index;
}

/**
 * The server's time now, as one entry gives it: when the server checked, plus the time since
 * the entry arrived. The viewer's own clock plays no part.
 */
export function serverTime(entry: ReviewStatusEntry, clock: Clock): number {
  return Date.parse(entry.checked_at) + (clock() - entry.received);
}

/** A read that found nothing at its address. What that means depends on which read it was. */
export function statusNotReported(failure: unknown): boolean {
  return (
    !!failure &&
    typeof failure === "object" &&
    (failure as { statusCode?: unknown }).statusCode === 404
  );
}

/** The outcome of one read: the body of its answer, or why it failed. */
export type StatusRead = { value: unknown } | { error: unknown };

/**
 * What is held after read `number` of the status list. A read that fails, or answers with
 * anything but a list, keeps the entries already held, so it can never make a review
 * decidable. Only a list that is missing before any status read has succeeded means the server
 * does not report review status; after that it is a read that failed.
 */
export function afterStatusRead(
  held: ReviewStatuses,
  read: StatusRead,
  number: number,
  clock: Clock,
): ReviewStatuses {
  if (number <= held.listRead) return held;
  const failed = { ...held, reported: true, current: false, listRead: number };
  if ("error" in read)
    return statusNotReported(read.error) && !held.answered
      ? { ...nothingHeld, current: true, listRead: number }
      : failed;
  if (!Array.isArray(read.value)) return failed;
  // A review read on its own since this read began keeps what that read established.
  const newer = (id: string) => (held.ownRead.get(id) ?? 0) > number;
  const entries = new Map([...held.entries].filter(([id]) => newer(id)));
  const confirmed = new Map(held.confirmed);
  for (const [id, entry] of readReviewStatuses(read.value, clock)) {
    if (newer(id)) continue;
    entries.set(id, entry);
    confirmed.set(id, number);
  }
  return {
    ...held,
    reported: true,
    current: true,
    answered: true,
    entries,
    listRead: number,
    confirmed,
  };
}

/**
 * What is held after read `number` of one review's own status. A read that fails, whatever
 * its answer, means only that this review could not be checked: what is held stays as it was.
 */
export function afterOwnRead(
  held: ReviewStatuses,
  id: string,
  read: StatusRead,
  number: number,
  clock: Clock,
): ReviewStatuses {
  if (number <= Math.max(held.listRead, held.ownRead.get(id) ?? 0)) return held;
  const ownRead = new Map(held.ownRead).set(id, number);
  const entry = "value" in read ? readReviewStatus(read.value, clock) : null;
  if (entry?.review_id !== id) return { ...held, ownRead };
  return {
    ...held,
    reported: true,
    answered: true,
    entries: new Map(held.entries).set(id, entry),
    ownRead,
    confirmed: new Map(held.confirmed).set(id, number),
  };
}

/** True when a read that began after read `number` has given this review's status. */
export function confirmedSince(
  held: ReviewStatuses,
  id: string,
  number: number,
): boolean {
  return (held.confirmed.get(id) ?? 0) > number;
}

/** What is held about one review. */
export function knownStatus(
  held: ReviewStatuses,
  reviewId: string,
): KnownReviewStatus {
  return held.entries.get(reviewId) ?? (held.reported ? "unchecked" : null);
}

/**
 * A deadline in UTC: the time alone when it falls today in UTC, with the date on any other day.
 * `now` is the server's time, so "today" is the server's day.
 */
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

/** The deadline has passed since the entry was read, by the server's time. */
function overdue(entry: ReviewStatusEntry, clock: Clock): boolean {
  return deadlineAt(entry) <= serverTime(entry, clock);
}

function decidable(entry: ReviewStatusEntry, clock: Clock): boolean {
  return (
    entry.status === "pending" && entry.can_decide && !overdue(entry, clock)
  );
}

/** The deadline still matters while a review waits, including while its version is not active. */
function deadline(entry: ReviewStatusEntry, clock: Clock): string | null {
  const waiting =
    entry.status === "pending" &&
    (entry.can_decide || entry.blocker === "release_inactive") &&
    !overdue(entry, clock);
  return waiting
    ? deadlineWords(entry.decide_by, new Date(serverTime(entry, clock)))
    : null;
}

/**
 * The clock reading at which the soonest deadline still ahead passes, among reviews that
 * wait, or null. The status is read again when the clock reaches it.
 */
export function nextDeadline(
  entries: Iterable<ReviewStatusEntry>,
  clock: Clock,
): number | null {
  const reading = clock();
  let soonest: number | null = null;
  for (const entry of entries) {
    if (entry.status !== "pending") continue;
    const due =
      entry.received + deadlineAt(entry) - Date.parse(entry.checked_at);
    if (!(due > reading)) continue;
    if (soonest === null || due < soonest) soonest = due;
  }
  return soonest;
}

/**
 * Whether a packet's own expiry has passed. The server's time is used when the review's
 * status gives it. Without an entry only the viewer's clock is left.
 */
export function packetExpired(
  expiresAt: string,
  known: KnownReviewStatus,
  clock: Clock,
): boolean {
  const now =
    known && known !== "unchecked" ? serverTime(known, clock) : Date.now();
  return Date.parse(expiresAt) <= now;
}

/** Why a review cannot be decided, in the words for one audience; null when it can. */
function blockedWords(
  entry: ReviewStatusEntry,
  clock: Clock,
  words: Record<string, string>,
  audience: Audience,
  passed: string,
  other: string,
): string | null {
  if (decidable(entry, clock)) return null;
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
  clock: Clock,
): { deadline: string | null; blocked: string | null } {
  if (!known) return { deadline: null, blocked: null };
  if (known === "unchecked")
    return {
      deadline: null,
      blocked:
        "This review's status could not be checked. Refresh reviews before deciding.",
    };
  const by = deadline(known, clock);
  return {
    deadline: by && `Decide by ${by}`,
    blocked: blockedWords(
      known,
      clock,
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
  clock: Clock,
): { deadline: string | null; blocked: string | null; startNew: boolean } {
  if (!entry) return { deadline: null, blocked: null, startNew: false };
  const by = deadline(entry, clock);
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
            clock,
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
