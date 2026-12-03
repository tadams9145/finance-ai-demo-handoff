import { useEffect, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { headingVersion } from "./version-status";

/**
 * The builder heading's draft and version label. While a release panel is on screen the
 * label describes the version that panel shows, with the status the panel has read or else
 * the release list's, so the two never disagree; with neither it says the status is
 * unavailable. Otherwise the status of the last version is read once per version; while it is
 * not known the label keeps its earlier wording.
 */
export function VersionBadge({
  api,
  release,
  dirty,
  panel,
}: {
  api: <T>(path: string) => Promise<T>;
  release: { id: string; version: number } | null;
  dirty: boolean;
  /** The version a release panel shows, and its status as that panel or the list gives it. */
  panel?: { release: { id: string; version: number }; status: unknown } | null;
}) {
  const [known, setKnown] = useState<{ id: string; status: string }>();
  const id = panel ? undefined : release?.id;
  useEffect(() => {
    if (!id) return;
    let current = true;
    api<{ status: string }>(
      `/releases/${encodeURIComponent(id)}/governance`,
    ).then(
      (record) => {
        if (current) setKnown({ id, status: record?.status });
      },
      () => {
        /* The label keeps its earlier wording when the status cannot be read. */
      },
    );
    return () => {
      current = false;
    };
  }, [api, id]);
  const { label, state } = panel
    ? headingVersion(dirty, panel.release, panel.status, true)
    : headingVersion(
        dirty,
        release,
        known?.id === id ? known?.status : undefined,
      );
  return (
    <Badge variant="outline" data-draft-state={state}>
      {label}
    </Badge>
  );
}
