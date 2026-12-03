import { useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Handle,
  Position,
  ReactFlowProvider,
  type NodeProps,
} from "@xyflow/react";
import { WorkflowCanvas } from "../../../src/WorkflowCanvas";
import "../../../src/styles.css";
import { lockedAcrCanvas, type FixtureNode } from "./canvas";

function FixtureStep({
  data,
  selected,
  isConnectable,
}: NodeProps<FixtureNode>) {
  return (
    <article className={`workflow-node${selected ? " is-selected" : ""}`}>
      {data.incoming.map((id, index) => (
        <Handle
          key={id}
          id={id}
          type="target"
          isConnectable={isConnectable}
          position={Position.Top}
          style={{
            left: `${(100 * (index + 1)) / (data.incoming.length + 1)}%`,
          }}
        />
      ))}
      <div className="node-title">
        <div className="node-heading">
          <strong>{data.label}</strong>
          <span className="node-category">{data.summary}</span>
        </div>
      </div>
      {data.terminal && <div className="node-meta">{data.terminal}</div>}
      {data.outgoing.map(({ id, label }, index) => (
        <Handle
          key={id}
          id={id}
          aria-label={`${data.label}, ${label} exit`}
          type="source"
          isConnectable={isConnectable}
          position={Position.Bottom}
          style={{
            left: `${(100 * (index + 1)) / (data.outgoing.length + 1)}%`,
          }}
        />
      ))}
    </article>
  );
}

const nodeTypes = { "fixture-step": FixtureStep };
const { slots, nodes, edges } = lockedAcrCanvas();

function LockedAcrFixture() {
  const [selection, select] = useState("");
  const [editAttempts, setEditAttempts] = useState(0);
  const recordEdit = () => setEditAttempts((count) => count + 1);

  return (
    <main
      style={{
        height: "100vh",
        display: "flex",
        flexDirection: "column",
        padding: 16,
      }}
    >
      <h1>ACR review · locked fixture</h1>
      <ul aria-label="Named source slots">
        {slots.map(([slot, product]) => (
          <li key={slot}>
            <code>{slot}</code> · {product}
          </li>
        ))}
      </ul>
      <output aria-label="Selected step">{selection}</output>
      <output hidden data-testid="edits">
        {editAttempts}
      </output>
      <div className="flow-canvas" aria-label="Ordered ACR workflow">
        <ReactFlowProvider>
          <WorkflowCanvas
            editable={false}
            nodes={nodes}
            edges={edges}
            nodeTypes={nodeTypes}
            onStepSelect={select}
            onPositionsCommit={recordEdit}
            onConnectStart={recordEdit}
            onConnect={recordEdit}
            onReconnectStart={recordEdit}
            onReconnect={recordEdit}
            onNodesDelete={recordEdit}
            onEdgesDelete={recordEdit}
          />
        </ReactFlowProvider>
      </div>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<LockedAcrFixture />);
