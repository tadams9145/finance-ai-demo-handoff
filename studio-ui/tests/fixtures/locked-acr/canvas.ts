import { MarkerType, type Edge, type Node } from "@xyflow/react";
import canvas from "./acr.canvas.json";
import context from "./acr.compile-context.json";

const presentation: Record<string, { label: string; x: number; y: number }> = {
  read_acr: { label: "Read pricing request", x: 0, y: 0 },
  read_open: { label: "Read open price change", x: 0, y: 128 },
  extract_lines: { label: "Extract line facts", x: 0, y: 256 },
  apply_rules: { label: "Apply COE rules", x: 0, y: 384 },
  draft_summary: { label: "Draft review summary", x: 0, y: 512 },
  review_request: { label: "Review pricing request", x: 0, y: 640 },
  finish_approved: { label: "Save approved route", x: -180, y: 804 },
  draft_return: { label: "Draft protected return", x: 180, y: 804 },
  finish_return: { label: "Record protected return", x: 180, y: 932 },
};

const exitLabels: Record<string, string> = {
  ok: "OK",
  needs_review: "Needs review",
  approve: "Approve",
  return: "Return",
};

const terminalLabels: Record<string, string> = {
  approved_result: "Approved result",
  returned: "Returned · protected internal draft",
};

type Port = { id: string; label: string };
type FixtureNode = Node<
  {
    label: string;
    summary: string;
    terminal?: string;
    incoming: string[];
    outgoing: Port[];
  },
  "fixture-step"
>;

export function lockedAcrCanvas() {
  const slots = Object.entries(canvas.slots);
  const bySlot = new Map(slots);
  const edges: Edge[] = [];

  const nodes: FixtureNode[] = context.ordered_steps.map((step) => {
    const { label, x, y } = presentation[step.id];
    const slot = step.binding
      .find((binding) => binding.startsWith("slot:"))
      ?.slice(5);
    const product = slot && bySlot.get(slot);
    if (slot && !product) throw new Error(`Unknown source slot ${slot}`);
    const outgoing: Port[] = [];
    let terminal: string | undefined;

    for (const [port, target] of Object.entries(step.next)) {
      if (!target) continue;
      const exit = exitLabels[port];
      if (target in terminalLabels) {
        terminal = terminalLabels[target];
        continue;
      }
      const id = `${step.id}:${port}:${target}`;
      outgoing.push({ id: port, label: exit });
      edges.push({
        id,
        source: step.id,
        sourceHandle: port,
        target,
        targetHandle: id,
        label: exit,
        ariaLabel: `${label} to ${presentation[target].label}, ${exit} exit`,
        type: "smoothstep",
        markerEnd: { type: MarkerType.ArrowClosed },
        labelBgStyle: { fill: "var(--surface)" },
        labelStyle: { fill: "var(--foreground)", fontSize: 12 },
        reconnectable: false,
      });
    }

    return {
      id: step.id,
      type: "fixture-step",
      position: { x, y },
      ariaLabel: label,
      data: {
        label,
        summary: product ? `${slot} · ${product}` : step.op,
        terminal,
        incoming: [],
        outgoing,
      },
    };
  });

  const byId = new Map(nodes.map((node) => [node.id, node]));
  for (const edge of edges) {
    const target = byId.get(edge.target);
    if (!target) throw new Error(`Unknown step ${edge.target}`);
    target.data.incoming.push(edge.id);
  }
  return { slots, nodes, edges };
}

export type { FixtureNode };
