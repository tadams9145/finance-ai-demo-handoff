import { useCallback, useEffect, useLayoutEffect, useState } from "react";
import {
  ReactFlow,
  Background,
  BackgroundVariant,
  Controls,
  useReactFlow,
  useStore,
  type Node,
  type NodeChange,
  type ReactFlowProps,
} from "@xyflow/react";
import {
  completedPositions,
  reconcileCanvasNodes,
  updateCanvasNodes,
  type PositionUpdates,
} from "./canvas-state";

const fitOptions = { padding: 0.12 };
const controlLabels = {
  "controls.zoomIn.ariaLabel": "Zoom in",
  "controls.zoomOut.ariaLabel": "Zoom out",
  "controls.fitView.ariaLabel": "Fit workflow to canvas",
};

type Props<T extends Node> = Omit<
  ReactFlowProps<T>,
  "onNodesChange" | "nodes"
> & {
  nodes: T[];
  editable: boolean;
  onStepSelect: (id: string) => void;
  onPositionsCommit: (positions: PositionUpdates) => void;
};

/** Pointer-rate state stays here; the surrounding workbench only sees completed edits. */
export function WorkflowCanvas<T extends Node>({
  nodes: model,
  editable,
  onStepSelect,
  onPositionsCommit,
  ...props
}: Props<T>) {
  const [nodes, setNodes] = useState(model);
  const { fitView } = useReactFlow();
  const narrow = useStore((state) => state.width < 480);

  useLayoutEffect(() => {
    setNodes((current) => reconcileCanvasNodes(model, current));
  }, [model]);

  useEffect(() => {
    const frame = requestAnimationFrame(() => {
      void fitView(fitOptions);
    });
    return () => cancelAnimationFrame(frame);
  }, [fitView, model.length, narrow]);

  const onNodesChange = useCallback(
    (changes: NodeChange<T>[]) => {
      setNodes((current) => updateCanvasNodes(changes, current, editable));
      for (const change of changes) {
        if (change.type === "select" && change.selected)
          onStepSelect(change.id);
      }
      if (editable) {
        const positions = completedPositions(changes);
        if (Object.keys(positions).length) onPositionsCommit(positions);
      }
    },
    [editable, onStepSelect, onPositionsCommit],
  );

  return (
    <ReactFlow
      {...props}
      nodes={nodes}
      onNodesChange={onNodesChange}
      fitView
      fitViewOptions={fitOptions}
      defaultMarkerColor="var(--graph-line)"
      minZoom={0.35}
      maxZoom={1.5}
      nodesDraggable={editable}
      nodesConnectable={editable}
      deleteKeyCode={null}
      ariaLabelConfig={controlLabels}
    >
      <Background
        variant={BackgroundVariant.Dots}
        gap={20}
        size={1.2}
        color="var(--canvas-dot)"
      />
      <Controls showInteractive={false} />
    </ReactFlow>
  );
}
