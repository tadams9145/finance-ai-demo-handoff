import { useEffect, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { headingVersion } from "./version-status";

/**
 * The builder heading's draft and version label. The version's status is read once per
 * version; while it is not known the label keeps its earlier wording.
 */
export function VersionBadge({
  api,
  release,
  dirty,
}: {
  api: <T>(path: string) => Promise<T>;
  release: { id: string; version: number } | null;
  dirty: boolean;
}) {
  const [known, setKnown] = useState<{ id: string; status: string }>();
  const id = release?.id;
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
  const { label, state } = headingVersion(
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
