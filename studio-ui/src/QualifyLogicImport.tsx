import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { LogicApproval, useRuleApprovals } from "./LogicApproval";
import { approvalLabel } from "./rule-approval";
import { LogicText, LogicToggle } from "./LogicFields";
import { LogicBatchResults, LogicValueDisplay } from "./LogicExamples";
import {
  logicAccessDenied,
  type LogicApi,
  type LogicBatch,
} from "./custom-logic";
import type {
  Draft,
  LogicAcknowledgement,
  LogicCase,
  LogicFrozen,
} from "./types";

type Preview = Omit<LogicBatch, "digest" | "evaluator" | "revision">;

type Comparison = {
  id: string;
  version: number;
  digest: string;
  previous_version: number;
  previous_digest: string;
  cases: { id: string; before: LogicCase | null; after: LogicCase | null }[];
};
type Qualification = { revision: number; comparisons: Comparison[] };

export function QualifyLogicImport({
  api,
  draft,
  onClose,
  onSuccess,
  trigger,
  canApprove,
}: {
  api: LogicApi;
  canApprove: boolean;
  draft: Draft;
  onClose: () => void;
  onSuccess: () => void;
  trigger: HTMLButtonElement | null;
}) {
  const approvals = useRuleApprovals(api);
  const frozen = Object.values(draft.spec.logic_definitions ?? {});
  const [results, setResults] = useState<Record<string, Preview>>({});
  const [acknowledgements, setAcknowledgements] = useState<
    Record<string, LogicAcknowledgement>
  >({});
  const [comparison, setComparison] = useState<Qualification | null>(null);
  const [caseReasons, setCaseReasons] = useState<
    Record<string, Record<string, string>>
  >({});
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [denied, setDenied] = useState(false);
  const heading = useRef<HTMLHeadingElement>(null);
  const running = useRef(false);
  const route = `/logic/workflows/${draft.spec.id}/qualify`;
  const clearEvidence = () => {
    setResults({});
    setAcknowledgements({});
    setComparison(null);
    setCaseReasons({});
    setDenied(true);
    setError("Access to this workflow's rules changed.");
  };
  useEffect(() => {
    let active = true;
    void api<Qualification>(route).then(
      (value) => {
        if (!active) return;
        if (value.revision !== draft.revision) {
          setError(
            "The saved workflow changed. Reopen the draft before qualifying its pins.",
          );
          return;
        }
        setComparison(value);
      },
      (reason) => {
        if (!active) return;
        if (logicAccessDenied(reason)) clearEvidence();
        else setError("The imported expectations could not be loaded.");
      },
    );
    return () => {
      active = false;
    };
  }, [api, route, draft.revision]);
  const reasonsComplete = comparison?.comparisons.every((change) =>
    change.cases.every(
      (item) => !!caseReasons[change.digest]?.[item.id]?.trim(),
    ),
  );
  const eligible =
    comparison?.revision === draft.revision &&
    reasonsComplete &&
    frozen.length > 0 &&
    frozen.every((item) => {
      const result = results[item.digest];
      if (
        !item.definition.cases.length ||
        !result?.passed ||
        result.analysis.status === "defect"
      )
        return false;
      if (
        item.definition.table &&
        (!item.definition.table.rows.every((row) =>
          result.coverage.rows.includes(row.id),
        ) ||
          (result.analysis.otherwise_reachable !== false &&
            !result.coverage.otherwise))
      )
        return false;
      return (
        result.analysis.status !== "inconclusive" ||
        !!acknowledgements[item.digest]
      );
    });
  const action = (label: string, task: () => Promise<void>) => {
    if (running.current) return;
    running.current = true;
    setBusy(label);
    setError("");
    void (async () => {
      try {
        await task();
      } catch (reason) {
        if (logicAccessDenied(reason)) {
          clearEvidence();
        } else
          setError(
            reason instanceof Error
              ? reason.message
              : "Qualification could not be confirmed.",
          );
      } finally {
        running.current = false;
        setBusy("");
      }
    })();
  };
  const test = (item: LogicFrozen) =>
    action("Running examples", async () => {
      const result = await api<Preview>("/logic/assistance/test", "POST", {
        definition: item.definition,
      });
      setResults((old) => ({ ...old, [item.digest]: result }));
      setAcknowledgements((old) =>
        Object.fromEntries(
          Object.entries(old).filter(([digest]) => digest !== item.digest),
        ),
      );
    });
  const qualify = () =>
    action("Qualifying pinned rules", async () => {
      const result = await api<LogicFrozen[]>(route, "POST", {
        revision: draft.revision,
        acknowledgements,
        case_reasons: caseReasons,
      });
      if (
        result.length !== frozen.length ||
        frozen.some(
          (pin) =>
            !result.some(
              (item) =>
                item.digest === pin.digest &&
                item.id === pin.id &&
                item.version === pin.version,
            ),
        )
      )
        throw new Error(
          "The qualification response did not match the saved workflow pins.",
        );
      onSuccess();
    });
  return (
    <Dialog
      open
      onOpenChange={(open) => {
        if (!open && !running.current) onClose();
      }}
    >
      <DialogContent
        className="logic-dialog"
        onOpenAutoFocus={(event) => {
          event.preventDefault();
          heading.current?.focus();
        }}
        onCloseAutoFocus={(event) => {
          event.preventDefault();
          trigger?.focus();
        }}
      >
        <DialogHeader>
          <DialogTitle ref={heading} tabIndex={-1}>
            Qualify pinned rules
          </DialogTitle>
          <DialogDescription>
            Run the saved independent examples against imported rule versions.
            The server qualifies the exact pins before you publish the workflow.
          </DialogDescription>
        </DialogHeader>
        {busy && <p role="status">{busy}…</p>}
        {!comparison && !denied && !error && (
          <p role="status">Loading inherited expectations…</p>
        )}
        {error && (
          <p role="alert" className="inline-error">
            {error}
          </p>
        )}
        {!denied &&
          comparison?.comparisons.map((change) => (
            <section className="logic-subgroup logic-card" key={change.digest}>
              <h3>
                {change.id} · Version {change.previous_version} to{" "}
                {change.version}
              </h3>
              {approvals.find(
                change.id,
                change.previous_version,
                change.previous_digest,
              ) && (
                <p>
                  Previous version ·{" "}
                  {approvalLabel(
                    approvals.find(
                      change.id,
                      change.previous_version,
                      change.previous_digest,
                    ),
                  )}
                </p>
              )}
              <p className="field-hint">
                Review each changed, removed or restored example before
                qualifying this version.
              </p>
              {change.cases.map((item) => (
                <div className="logic-subgroup" key={item.id}>
                  <h4>{item.id}</h4>
                  <div className="logic-columns">
                    <div>
                      <strong>Previous example</strong>
                      {item.before ? (
                        <LogicValueDisplay
                          value={{
                            inputs: item.before.inputs,
                            expectation: item.before.expect,
                          }}
                        />
                      ) : (
                        <p>Absent</p>
                      )}
                    </div>
                    <div>
                      <strong>Imported example</strong>
                      {item.after ? (
                        <LogicValueDisplay
                          value={{
                            inputs: item.after.inputs,
                            expectation: item.after.expect,
                          }}
                        />
                      ) : (
                        <p>Removed</p>
                      )}
                    </div>
                  </div>
                  <LogicText
                    label={`Reason for changing ${item.id}`}
                    value={caseReasons[change.digest]?.[item.id] ?? ""}
                    onChange={(reason) =>
                      setCaseReasons((old) => ({
                        ...old,
                        [change.digest]: {
                          ...old[change.digest],
                          [item.id]: reason,
                        },
                      }))
                    }
                  />
                </div>
              ))}
            </section>
          ))}
        {!denied &&
          frozen.map((item) => {
            const result = results[item.digest];
            const entry = approvals.find(item.id, item.version, item.digest);
            return (
              <section className="logic-subgroup logic-card" key={item.digest}>
                <h3>
                  {item.definition.label} · Version {item.version}
                </h3>
                <code>{item.digest}</code>
                {entry && (
                  <LogicApproval
                    api={api}
                    entry={entry}
                    canApprove={canApprove}
                    label={item.definition.label}
                    loading={approvals.checking}
                    onApproval={approvals.update}
                    onUnavailable={() => {
                      clearEvidence();
                      setError(
                        "This rule version is no longer available to you.",
                      );
                    }}
                  />
                )}
                <Button
                  variant="outline"
                  size="sm"
                  disabled={!!busy}
                  onClick={() => test(item)}
                >
                  Run {item.definition.label} examples
                </Button>
                {result && (
                  <LogicBatchResults
                    batch={result}
                    title="Pinned rule results"
                    qualification
                  />
                )}
                {result?.analysis.status === "inconclusive" && (
                  <LogicToggle
                    label="Acknowledge inconclusive decision analysis for this digest."
                    checked={!!acknowledgements[item.digest]}
                    onChange={(checked) =>
                      setAcknowledgements((old) =>
                        checked
                          ? {
                              ...old,
                              [item.digest]: {
                                digest: item.digest,
                                analyzer: result.analysis.analyzer,
                              },
                            }
                          : Object.fromEntries(
                              Object.entries(old).filter(
                                ([digest]) => digest !== item.digest,
                              ),
                            ),
                      )
                    }
                  />
                )}
              </section>
            );
          })}
        <DialogFooter>
          <Button variant="outline" disabled={!!busy} onClick={onClose}>
            Close
          </Button>
          {!denied && (
            <Button disabled={!!busy || !eligible} onClick={qualify}>
              Qualify saved pins
            </Button>
          )}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
