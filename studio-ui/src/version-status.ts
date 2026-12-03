/** A version's status as the server reports it. */
export type VersionStatus = "published" | "active" | "quarantined";

const words: Record<VersionStatus, string> = {
  published: "Submitted, waiting for activation",
  active: "Active",
  quarantined: "Suspended",
};

/** What is shown for a status the server reported that this screen does not know. */
const unavailable = "Status unavailable";

/** The words people read for a version's status, or null when the status is not known. */
export function versionStatusWords(status: unknown): string | null {
  return typeof status === "string" && Object.hasOwn(words, status)
    ? words[status as VersionStatus]
    : null;
}

/** True while no status has been read for the version at all. */
function unread(status: unknown): boolean {
  return status === undefined || status === null;
}

/**
 * The builder heading's version label. While the status has not been read it keeps the
 * earlier wording; a status that was read but is not known is called unavailable.
 */
export function versionBadge(version: number, status?: unknown): string {
  const label =
    versionStatusWords(status) ?? (unread(status) ? "Published" : unavailable);
  return `${label} · v${version}`;
}

const headingStates = {
  published: "submitted",
  active: "active",
  quarantined: "suspended",
} as const;

/** The builder heading's label and colour state for the open draft and the version shown. */
export function headingVersion(
  dirty: boolean,
  release: { version: number } | null,
  status?: unknown,
): {
  label: string;
  state:
    | "unsaved"
    | "draft"
    | "published"
    | "submitted"
    | "active"
    | "suspended"
    | "unavailable";
} {
  if (dirty) return { label: "Unsaved draft", state: "unsaved" };
  if (!release) return { label: "Draft", state: "draft" };
  return {
    label: versionBadge(release.version, status),
    state: versionStatusWords(status)
      ? headingStates[status as VersionStatus]
      : unread(status)
        ? "published"
        : "unavailable",
  };
}

/** The control offered to a person who may suspend and restore versions. */
export function suspensionControl(
  canManage: boolean,
  status: unknown,
): "suspend" | "restore" | null {
  if (!canManage) return null;
  if (status === "published" || status === "active") return "suspend";
  return status === "quarantined" ? "restore" : null;
}

export interface ReleaseStanding {
  status: string;
  changeLabel: string;
  change: string;
  note: string | null;
}

/**
 * How the pricing release panel words a version's status and its last change. The status
 * label is the heading's. A version that was submitted and never changed is waiting for its
 * first activation; a submitted version with a recorded change was restored after a
 * suspension, which its own lines say.
 */
export function releaseStanding(governance: {
  status: unknown;
  changed_by?: string | null;
  changed_at?: string | null;
}): ReleaseStanding {
  const changed = governance.changed_by
    ? `${governance.changed_by} at ${governance.changed_at}`
    : null;
  if (governance.status === "quarantined")
    return {
      status: words.quarantined,
      changeLabel: "Suspended by",
      change: changed ?? "Not recorded",
      note: "New requests are refused and waiting requests cannot be decided until this version is restored and activated again.",
    };
  if (governance.status === "active")
    return {
      status: words.active,
      changeLabel: "Activated by",
      change: changed ?? "Not yet",
      note: null,
    };
  if (governance.status !== "published")
    return {
      status: unavailable,
      changeLabel: "Last changed by",
      change: changed ?? "Not recorded",
      note: "This version's status could not be read, so it cannot be changed here.",
    };
  return changed
    ? {
        status: words.published,
        changeLabel: "Restored by",
        change: changed,
        note: "This version was restored. It must be activated again before requests can run.",
      }
    : {
        status: words.published,
        changeLabel: "Activated by",
        change: "Not yet",
        note: null,
      };
}

/** One version as the release list gives it. Its status is absent when it cannot be verified. */
export interface ListedVersion {
  id: string;
  workflow_id: string;
  version: number;
  status?: string;
}

/**
 * Every version of one workflow, newest first. A version submitted in this session is
 * included even when the list does not have it yet.
 */
export function orderVersions<T extends ListedVersion>(
  listed: readonly T[],
  workflowId: string,
  submitted: T | null,
): T[] {
  const versions = listed.filter((item) => item.workflow_id === workflowId);
  if (
    submitted?.workflow_id === workflowId &&
    !versions.some((item) => item.id === submitted.id)
  )
    versions.unshift(submitted);
  return versions.sort((a, b) => b.version - a.version);
}

/**
 * The version the release panel shows: the one chosen, else the one submitted in this
 * session, else the newest.
 */
export function shownVersion<T extends ListedVersion>(
  versions: readonly T[],
  chosen: string | undefined,
  submitted: { id: string } | null,
): T | null {
  return (
    versions.find((item) => item.id === chosen) ??
    versions.find((item) => item.id === submitted?.id) ??
    versions[0] ??
    null
  );
}
