import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import type { Run } from "./types";
import type { LogicApi } from "./custom-logic";

type ChildRun = {
  node_id: string;
  run_id: string;
  release_id: string;
  release_digest: string;
  status: Run["status"];
};

type LedgerStatus = {
  run_id: string;
  node_id: string;
  status: "confirmed" | "unconfirmed";
  intent_key: string;
};

export function RunLogicEvidence({
  run,
  api,
  openRun,
  refresh,
}: {
  run: Run;
  api: LogicApi;
  openRun?: (id: string) => void;
  refresh: () => void;
}) {
  const [children, setChildren] = useState<ChildRun[]>([]);
  const [ledger, setLedger] = useState<LedgerStatus | null>(null);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [uncertain, setUncertain] = useState(false);
  const [busy, setBusy] = useState(false);
  const request = useRef(false);
  const runId = run.id;
  const state = run.status;
  const node =
    run.status === "blocked" && run.reason?.code === "outcome_unknown"
      ? run.execution?.next_node
      : undefined;
  const endpoint = `/logic/runs/${runId}/reconcile`;
  const nextNode = run.execution?.next_node;
  const read = () =>
    api<LedgerStatus>(`${endpoint}?node_id=${encodeURIComponent(node ?? "")}`);

  useEffect(() => {
    if (!run.execution) return;
    let active = true;
    void api<ChildRun[]>(`/runs/${runId}/children`).then(
      (rows) => {
        if (active) setChildren(rows);
      },
      () => {
        if (active) setChildren([]);
      },
    );
    return () => {
      active = false;
    };
  }, [api, runId, state, nextNode, !!run.execution]);

  useEffect(() => {
    setLedger(null);
    if (!node) return;
    let active = true;
    void read().then(
      (value) => {
        if (active && value.run_id === runId && value.node_id === node)
          setLedger(value);
      },
      () => {
        /* The route only admits eligible submitters and synthetic writes. */
      },
    );
    return () => {
      active = false;
    };
  }, [api, runId, node]);

  const verify = (continueRun = false) => {
    if (request.current || !ledger || ledger.run_id !== runId || !node) return;
    request.current = true;
    setBusy(true);
    setError("");
    setNotice("");
    void (async () => {
      try {
        const state = continueRun
          ? await api<LedgerStatus>(endpoint, "POST", { node_id: node })
          : await read();
        if (
          state.run_id !== runId ||
          state.node_id !== node ||
          state.intent_key !== ledger.intent_key
        )
          throw new Error(
            "Reconciliation did not match the saved operation intent.",
          );
        setLedger(state);
        if (!continueRun && uncertain) {
          setUncertain(false);
          refresh();
        }
        if (continueRun && state.status === "confirmed") {
          setNotice(
            "Confirmed write. Continuation was queued using the retained intent.",
          );
          refresh();
        }
      } catch {
        if (continueRun) setUncertain(true);
        setError(
          continueRun
            ? "Continuation could not be confirmed. Refresh the run and check the retained write before trying again."
            : "The retained write could not be checked.",
        );
      } finally {
        request.current = false;
        setBusy(false);
      }
    })();
  };

  return (
    <>
      {children.length > 0 && (
        <section className="logic-subgroup logic-run-evidence">
          <h3>Child runs</h3>
          <ul className="logic-value-list">
            {children.map((child) => (
              <li key={child.run_id}>
                <strong>
                  {run.steps.find((step) => step.node_id === child.node_id)
                    ?.label ?? child.node_id}
                </strong>
                {" · "}
                {child.status.replaceAll("_", " ")}
                <p>
                  <code>{child.release_id}</code> ·{" "}
                  <code>{child.release_digest}</code>
                </p>
                {openRun && (
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => openRun(child.run_id)}
                  >
                    Open child run
                  </Button>
                )}
              </li>
            ))}
          </ul>
        </section>
      )}
      {ledger && ledger.run_id === runId && ledger.node_id === node && (
        <section className="logic-subgroup logic-run-evidence">
          <h3>Reconcile local ledger write</h3>
          <p role="status">
            {ledger.status === "confirmed"
              ? "The ledger contains a matching write. Continue using the saved intent."
              : "The ledger has no confirmed write for this intent. The run remains blocked."}
          </p>
          <p className="field-hint">
            Retained intent <code>{ledger.intent_key}</code>
          </p>
          <div className="logic-controls">
            <Button
              size="sm"
              variant="outline"
              disabled={busy}
              onClick={() => verify()}
            >
              Check retained write
            </Button>
            <Button
              size="sm"
              disabled={
                busy || ledger.status !== "confirmed" || !!notice || uncertain
              }
              onClick={() => verify(true)}
            >
              Continue confirmed run
            </Button>
          </div>
        </section>
      )}
      {notice && <p role="status">{notice}</p>}
      {error && (
        <p role="alert" className="inline-error">
          {error}
        </p>
      )}
    </>
  );
}
