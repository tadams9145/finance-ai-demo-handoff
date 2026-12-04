import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { logicPath, type LogicApi } from "./custom-logic";
import {
  approvalAction,
  approvalLabel,
  approvalRefusal,
  type ApprovalContext,
  type ApprovalEntry,
} from "./rule-approval";

export function useRuleApprovals(api: LogicApi) {
  const [entries, setEntries] = useState<ApprovalContext[]>([]);
  const [checking, setChecking] = useState(true);
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    let current = true;
    setChecking(true);
    void api<ApprovalContext[]>("/logic/approvals?include_context=true")
      .then(
        (rows) => {
          if (current) setEntries(rows);
        },
        () => {
          if (current) setEntries([]);
        },
      )
      .finally(() => {
        if (current) setChecking(false);
      });
    return () => {
      current = false;
    };
  }, [api, revision]);

  function find(id: string, version: number, digest: string) {
    return entries.find(
      (row) =>
        row.logic_id === id && row.version === version && row.digest === digest,
    );
  }
  function update(entry: ApprovalContext) {
    setEntries((rows) =>
      rows.map((row) =>
        row.logic_id === entry.logic_id &&
        row.version === entry.version &&
        row.digest === entry.digest
          ? entry
          : row,
      ),
    );
  }
  return {
    find,
    update,
    checking,
    refresh: () => setRevision((value) => value + 1),
  };
}

export function LogicApproval({
  entry,
  label,
  canApprove,
  api,
  onApproval,
  loading,
  onUnavailable,
}: {
  entry?: ApprovalContext;
  label: string;
  canApprove: boolean;
  api: LogicApi;
  onApproval: (value: ApprovalContext) => void;
  loading: boolean;
  onUnavailable: () => void;
}) {
  const [confirm, setConfirm] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const submitting = useRef(false);
  const action = approvalAction(entry, canApprove);
  const approve = async () => {
    if (!entry || action !== "approve" || submitting.current) return;
    submitting.current = true;
    setSaving(true);
    setError("");
    try {
      const result = await api<ApprovalEntry>(
        logicPath(entry.logic_id) + "/versions/" + entry.version + "/approval",
        "POST",
        { digest: entry.digest },
      );
      if (
        result.logic_id !== entry.logic_id ||
        result.version !== entry.version ||
        result.digest !== entry.digest ||
        result.status !== "approved" ||
        !result.approved_at
      )
        throw new Error();
      onApproval({ ...entry, ...result });
      setConfirm(false);
    } catch (failure) {
      if (
        failure &&
        typeof failure === "object" &&
        "statusCode" in failure &&
        failure.statusCode === 404
      ) {
        onUnavailable();
        return;
      }
      setError(approvalRefusal(failure));
      setConfirm(false);
    } finally {
      submitting.current = false;
      setSaving(false);
    }
  };
  return (
    <section aria-label="Version approval">
      <p role="status">
        {loading ? "Checking approval…" : approvalLabel(entry)}
      </p>
      {(action === "author" || action === "share") && (
        <p>A different person must approve this version.</p>
      )}
      {action === "share" && <p>Share this rule before it can be approved.</p>}
      {!loading &&
        action === "approve" &&
        (confirm ? (
          <div className="logic-card">
            <p>
              Approve {label}, version {entry?.version}?
            </p>
            <div className="logic-controls">
              <Button
                disabled={saving}
                variant="outline"
                onClick={() => setConfirm(false)}
              >
                Cancel
              </Button>
              <Button disabled={saving} onClick={() => void approve()}>
                {saving ? "Approving…" : "Confirm approval"}
              </Button>
            </div>
          </div>
        ) : (
          <Button
            variant="outline"
            onClick={() => {
              setConfirm(true);
              setError("");
            }}
          >
            Approve this version
          </Button>
        ))}
      {error && (
        <p className="inline-error" role="alert">
          {error}
        </p>
      )}
    </section>
  );
}
