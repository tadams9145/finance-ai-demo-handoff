import type { Release } from "./types";

/**
 * The newest active version of a workflow. The release list's own status is used when it is
 * present; a release listed without one is checked with its governance read. A release whose
 * governance cannot be read is passed over, so an older active version is still found.
 */
export async function findActiveRelease(
  api: <T>(path: string) => Promise<T>,
  workflowId: string,
): Promise<Release | null> {
  const versions = (await api<(Release & { status?: string })[]>("/releases"))
    .filter((version) => version.workflow_id === workflowId)
    .sort((a, b) => b.version - a.version);
  for (const version of versions) {
    let status: unknown = version.status;
    if (typeof status !== "string") {
      try {
        status = (
          await api<{ status: string }>(`/releases/${version.id}/governance`)
        ).status;
      } catch {
        continue;
      }
    }
    if (status === "active") return version;
  }
  return null;
}
