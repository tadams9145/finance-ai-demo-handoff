import type { Release } from "./types";

export async function findActiveRelease(
  api: <T>(path: string) => Promise<T>,
  workflowId: string,
): Promise<Release | null> {
  const versions = (await api<Release[]>("/releases"))
    .filter((version) => version.workflow_id === workflowId)
    .sort((a, b) => b.version - a.version);
  for (const version of versions) {
    const record = await api<{ status: string }>(`/releases/${version.id}/governance`);
    if (record.status === "active") return version;
  }
  return null;
}
