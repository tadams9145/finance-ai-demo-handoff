import type { Run, RunStep, Workflow } from "./types";

type HistoryRow = {
  id: string;
  label: string;
  status: string;
  step?: RunStep;
};

export function pricingStepHistory(
  run: Pick<Run, "status" | "steps">,
  spec: Workflow | undefined,
): HistoryRow[] {
  const latest = new Map(run.steps.map((step) => [step.node_id, step]));
  const reachable = new Set<string>();
  if (spec) {
    const targets = new Set(spec.edges.map(({ target }) => target));
    const frontier = spec.nodes
      .filter(({ id }) => !targets.has(id))
      .map(({ id }) => id);
    while (frontier.length) {
      const id = frontier.pop()!;
      if (reachable.has(id)) continue;
      reachable.add(id);
      const outcome = latest.get(id)?.outcome;
      for (const edge of spec.edges) {
        if (edge.source !== id) continue;
        if ((outcome === "yes" || outcome === "no") && outcome !== edge.port)
          continue;
        frontier.push(edge.target);
      }
    }
  }
  const nodes =
    spec?.nodes ??
    Array.from(latest, ([id, step]) => ({
      id,
      label: step.label,
      kind: undefined,
    }));
  const terminal = ["completed", "blocked", "rejected"].includes(run.status);
  return nodes.map(({ id, label, kind }) => {
    const step = latest.get(id);
    let status = terminal ? "Not reached" : "Not reached yet";
    if (step?.status === "completed") {
      status =
        step.outcome === "rejected"
          ? "Returned"
          : step.outcome === "approved"
            ? "Approved"
            : "Completed";
    } else if (step?.status === "blocked") {
      status = "Held";
    } else if (step?.status === "started") {
      status = terminal ? "Interrupted" : "Started";
    } else if (
      kind === "review" &&
      run.status === "awaiting_review" &&
      reachable.has(id)
    ) {
      status = "Awaiting review";
    } else if (spec && !reachable.has(id)) {
      status = "Skipped by branch";
    }
    return { id, label, status, step };
  });
}
