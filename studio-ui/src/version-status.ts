/** A version's status as the server reports it. */
export type VersionStatus = "published" | "active" | "quarantined";

const words: Record<VersionStatus, string> = {
  published: "Submitted, not active",
  active: "Active",
  quarantined: "Suspended",
};

/** The words people read for a version's status, or null when the status is not known. */
export function versionStatusWords(status: unknown): string | null {
  return typeof status === "string" && Object.hasOwn(words, status)
    ? words[status as VersionStatus]
    : null;
}

/** The builder heading's version label. Without a known status it keeps the earlier wording. */
export function versionBadge(version: number, status?: unknown): string {
  return `${versionStatusWords(status) ?? "Published"} · v${version}`;
}

const headingStates = {
  published: "submitted",
  active: "active",
  quarantined: "suspended",
} as const;

/** The builder heading's label and colour state for the open draft and its last version. */
export function headingVersion(
  dirty: boolean,
  release: { version: number } | null,
  status?: unknown,
): {
  label: string;
  state:
    "unsaved" | "draft" | "published" | "submitted" | "active" | "suspended";
} {
  if (dirty) return { label: "Unsaved draft", state: "unsaved" };
  if (!release) return { label: "Draft", state: "draft" };
  return {
    label: versionBadge(release.version, status),
    state: versionStatusWords(status)
      ? headingStates[status as VersionStatus]
      : "published",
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
 * How the pricing release panel words a version's status and its last change.
 * A version that was submitted and never changed is waiting for its first activation;
 * a submitted version with a recorded change was restored after a suspension.
 */
export function releaseStanding(governance: {
  status: VersionStatus;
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
  return changed
    ? {
        status: words.published,
        changeLabel: "Restored by",
        change: changed,
        note: "This version must be activated again before requests can run.",
      }
    : {
        status: "Submitted, waiting for activation",
        changeLabel: "Activated by",
        change: "Not yet",
        note: null,
      };
}
