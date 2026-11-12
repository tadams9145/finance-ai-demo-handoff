import {
  applyNodeChanges,
  type Node,
  type NodeChange,
  type XYPosition,
} from "@xyflow/react";

export type PositionUpdates = Record<string, XYPosition>;

// A moving node keeps its live position if a run/status/selection update arrives.
// All other properties still come from the authoritative editor model.
export function reconcileCanvasNodes<T extends Node>(
  model: T[],
  current: T[],
): T[] {
  const byId = new Map(current.map((node) => [node.id, node]));
  return model.map((node) => {
    const live = byId.get(node.id);
    if (!live) return node;
    return {
      ...live,
      ...node,
      position: live.dragging ? live.position : node.position,
    };
  });
}

export function updateCanvasNodes<T extends Node>(
  changes: NodeChange<T>[],
  nodes: T[],
  editable: boolean,
): T[] {
  return applyNodeChanges(
    editable ? changes : changes.filter((change) => change.type !== "position"),
    nodes,
  );
}

// React Flow emits dragging:false on release and undefined for keyboard moves.
// Preserve the entire batch so a multi-node gesture creates one undo entry.
export function completedPositions<T extends Node>(
  changes: NodeChange<T>[],
): PositionUpdates {
  return Object.fromEntries(
    changes.flatMap((change) =>
      change.type === "position" && change.position && change.dragging !== true
        ? [[change.id, change.position]]
        : [],
    ),
  );
}
