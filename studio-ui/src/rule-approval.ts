export type ApprovalEntry = {
  logic_id: string;
  version: number;
  digest: string;
  status: "approved" | "unapproved";
  approved_by: string | null;
  approved_at: string | null;
};

export type ApprovalContext = ApprovalEntry & {
  is_author: boolean;
  shared: boolean;
};

export function approvalAction(
  entry: ApprovalContext | undefined,
  canApprove: boolean,
) {
  if (entry?.status !== "unapproved") return "status";
  if (entry.is_author) return entry.shared ? "author" : "share";
  return canApprove && entry.shared ? "approve" : "status";
}

export function approvalLabel(entry?: ApprovalEntry) {
  if (!entry) return "Approval status unavailable";
  if (entry.status === "unapproved") return "Waiting for approval";
  const time = Date.parse(entry.approved_at ?? "");
  if (!Number.isFinite(time)) return "Approval status unavailable";
  return (
    "Approved by a second person · " +
    new Date(time).toISOString().slice(0, 19).replace("T", " ") +
    " UTC"
  );
}

export function approvalRefusal(error: unknown) {
  if (typeof error !== "object" || !error)
    return "The approval could not be confirmed. Check the version again.";
  const code = "code" in error ? error.code : undefined;
  if (code === "independent_approver_required")
    return "A different person must approve this version.";
  if (code === "unavailable")
    return "This rule version is no longer available to you.";
  if (
    code === "rule_approval_mismatch" ||
    (code === "request_failed" &&
      "statusCode" in error &&
      error.statusCode === 409)
  )
    return "Reload and read this rule version again before approving it.";
  if (code === "permission_denied")
    return "Your current role cannot approve this version.";
  return "The approval could not be confirmed. Check the version again.";
}
