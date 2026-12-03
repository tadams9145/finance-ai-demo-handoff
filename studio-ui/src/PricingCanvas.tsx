import { memo, useEffect, useMemo, useState } from "react";
import {
  Handle,
  Position,
  ReactFlowProvider,
  type Connection,
  type Edge as FlowEdge,
  type Node as FlowNode,
  type NodeProps,
} from "@xyflow/react";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import type { Issue, OperationRecord, Step, Workflow } from "./types";
import { WorkflowCanvas } from "./WorkflowCanvas";
import { WorkflowGlyph, type WorkflowIconKind } from "./workflow-icons";
import { authoringWire } from "./workflow-authoring";
import {
  connectBlocks,
  disconnectBlocks,
  emptyPricingWorkflow,
  moveBlocks,
  nodeRole,
  outputPorts,
  placeBlock,
  portLabels,
  pricingPalette,
  removeBlock,
  splitIssues,
  requestFieldsRead,
  updateBlock,
  type PaletteEntry,
  type Port,
  type PricingBlueprint,
  type PricingRole,
} from "./pricing-authoring";
import "./pricing-canvas.css";

export type PricingApi = <T>(
  path: string,
  method?: string,
  body?: unknown,
) => Promise<T>;

export type PricingCanvasProps = {
  /** App's `api` helper: paths are relative to `/api`. */
  api: PricingApi;
  /** App's `/api/catalog` records, refreshed by App after approvals. */
  catalog: OperationRecord[];
  /** A saved draft of the pricing review to resume; omit for an empty canvas. */
  initial?: Workflow | null;
  editable: boolean;
  /** Persist the draft (App PUTs `/workflows/{id}`). Errors are shown here. */
  onSave?: (spec: Workflow) => Promise<void>;
  /** Called after every edit with the current definition. */
  onChange?: (spec: Workflow) => void;
};

type BlockData = {
  step: Step;
  icon: WorkflowIconKind;
  kindLabel: string;
  ports: Port[];
  issues: Issue[];
  [key: string]: unknown;
};

const roleIcon: Record<PricingRole, WorkflowIconKind> = {
  condition: "condition",
  in_flight: "api",
  rules: "api",
  summary: "model",
  review: "review",
  save: "publish",
};

const PricingBlock = memo(function PricingBlock({
  data,
  selected,
}: NodeProps<FlowNode<BlockData>>) {
  const { step, icon, kindLabel, ports, issues } = data;
  return (
    <div
      className={`workflow-node pricing-block ${selected ? "is-selected" : ""} ${issues.length ? "is-invalid" : ""}`}
      data-category={icon}
      data-block-id={step.id}
    >
      <Handle type="target" position={Position.Top} />
      <div className="node-title">
        <span className="node-icon" data-category={icon}>
          <WorkflowGlyph kind={icon} size={20} />
        </span>
        <div className="node-heading">
          <strong title={step.label}>{step.label}</strong>
          <span className="node-category">{kindLabel}</span>
        </div>
      </div>
      {issues.length > 0 && (
        <ul className="pricing-block-issues" aria-label="Problems">
          {issues.map((issue, index) => (
            <li key={index}>{issue.message}</li>
          ))}
        </ul>
      )}
      {ports.map((port, index) => (
        <Handle
          key={port}
          id={port}
          type="source"
          position={Position.Bottom}
          style={{ left: `${((index + 1) * 100) / (ports.length + 1)}%` }}
        />
      ))}
      {ports.length > 1 && (
        <div className="branch-labels">
          {ports.map((port) => (
            <span key={port}>{portLabels[port]}</span>
          ))}
        </div>
      )}
    </div>
  );
});
const nodeTypes = { pricing: PricingBlock };

const newId = () => `block-${crypto.randomUUID().slice(0, 8)}`;

export function PricingCanvas(props: PricingCanvasProps) {
  return (
    <ReactFlowProvider>
      <PricingBoard {...props} />
    </ReactFlowProvider>
  );
}

function PricingBoard({
  api,
  catalog,
  initial,
  editable,
  onSave,
  onChange,
}: PricingCanvasProps) {
  const [blueprint, setBlueprint] = useState<PricingBlueprint | null>(null);
  const [spec, setSpec] = useState<Workflow | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [issues, setIssues] = useState<Issue[]>([]);
  const [checked, setChecked] = useState<string | null>(null);
  const [feedback, setFeedback] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let live = true;
    api<PricingBlueprint>("/pricing-review/blueprint")
      .then((value) => {
        if (!live) return;
        setBlueprint(value);
        setSpec(
          initial ? structuredClone(initial) : emptyPricingWorkflow(value),
        );
      })
      .catch((error: unknown) => {
        if (live) setFeedback(message(error));
      });
    return () => {
      live = false;
    };
    // The blueprint and the starting draft are read once per mounted canvas.
  }, [api]);

  const palette = useMemo(
    () => (blueprint ? pricingPalette(blueprint, catalog) : []),
    [blueprint, catalog],
  );
  const kindLabels = useMemo(
    () =>
      new Map(palette.map((entry) => [entry.role ?? entry.key, entry.label])),
    [palette],
  );
  const { byNode, form } = useMemo(
    () => (spec ? splitIssues(issues, spec) : { byNode: new Map(), form: [] }),
    [issues, spec],
  );
  const stale = !!spec && checked !== null && checked !== authoringWire(spec);

  const nodes = useMemo<FlowNode<BlockData>[]>(() => {
    if (!spec || !blueprint) return [];
    return spec.nodes.map((step) => {
      const role = nodeRole(step, blueprint);
      return {
        id: step.id,
        type: "pricing",
        position: step.position,
        selected: step.id === selected,
        ariaLabel: step.label,
        data: {
          step,
          icon: role ? roleIcon[role] : "api",
          kindLabel:
            (role ? kindLabels.get(role) : `Registered: ${step.label}`) ??
            "Block",
          ports: outputPorts(step, blueprint),
          issues: byNode.get(step.id) ?? [],
        },
      };
    });
  }, [spec, blueprint, selected, kindLabels, byNode]);
  const edges = useMemo<FlowEdge[]>(
    () =>
      (spec?.edges ?? []).map((edge) => ({
        id: `${edge.source}:${edge.port}:${edge.target}`,
        source: edge.source,
        sourceHandle: edge.port,
        target: edge.target,
        label: edge.port === "next" ? undefined : portLabels[edge.port],
      })),
    [spec],
  );

  if (!blueprint || !spec) {
    return (
      <section className="pricing-canvas" aria-label="Pricing review canvas">
        {feedback ? (
          <p role="alert" className="inline-error">
            {feedback}
          </p>
        ) : (
          <p className="field-hint">Loading the pricing review blueprint.</p>
        )}
      </section>
    );
  }

  const edit = (change: (current: Workflow) => Workflow) => {
    try {
      const next = change(spec);
      setSpec(next);
      setFeedback("");
      setNotice("");
      onChange?.(next);
    } catch (error) {
      setFeedback(message(error));
    }
  };
  const place = (entry: PaletteEntry) => {
    const id = newId();
    edit((current) => placeBlock(current, blueprint, entry, id));
    setSelected(id);
  };
  const run = async (label: string, task: () => Promise<void>) => {
    if (!spec.nodes.length) {
      setFeedback(
        `Place at least one block on the canvas before you ${label}.`,
      );
      return;
    }
    setBusy(true);
    setFeedback("");
    setNotice("");
    try {
      await task();
    } catch (error) {
      setFeedback(message(error));
    } finally {
      setBusy(false);
    }
  };
  const check = () =>
    run("check the workflow", async () => {
      const wire = authoringWire(spec);
      const result = await api<{ valid: boolean; issues: Issue[] }>(
        "/validate",
        "POST",
        wire,
      );
      setIssues(result.issues);
      setChecked(wire);
      const first = result.issues.find((i) => i.node_id)?.node_id;
      if (first && spec.nodes.some((n) => n.id === first)) setSelected(first);
      setNotice(
        result.valid
          ? "The server accepted this pricing review."
          : `The server found ${result.issues.length} problem${result.issues.length === 1 ? "" : "s"}. Fix the marked blocks and check again.`,
      );
    });
  const save = () =>
    run("save the draft", async () => {
      await onSave?.(spec);
      setNotice("Draft saved.");
    });

  const current = spec.nodes.find((n) => n.id === selected) ?? null;
  const locked = !editable || busy;

  return (
    <section className="pricing-canvas" aria-label="Pricing review canvas">
      <div className="pricing-toolbar">
        <div>
          <h2>{spec.name}</h2>
          <p className="field-hint">
            Inputs and connections between blocks come from the pricing review
            blueprint. Place, connect and name the blocks; the server checks the
            result.
          </p>
        </div>
        <div className="pricing-actions">
          <Button type="button" onClick={check} disabled={busy}>
            Check with server
          </Button>
          {onSave && (
            <Button
              type="button"
              variant="outline"
              onClick={save}
              disabled={locked}
            >
              Save draft
            </Button>
          )}
        </div>
      </div>
      <div aria-live="polite" className="pricing-status">
        {notice && <p>{notice}</p>}
        {stale && (
          <p className="field-hint">
            Changed since the last check. Check again to confirm your fixes.
          </p>
        )}
      </div>
      {(feedback || form.length > 0) && (
        <div role="alert" className="pricing-form-feedback">
          {feedback && <p>{feedback}</p>}
          {form.length > 0 && (
            <ul aria-label="Workflow problems">
              {form.map((issue, index) => (
                <li key={index}>{issue.message}</li>
              ))}
            </ul>
          )}
        </div>
      )}
      <div className="pricing-layout">
        <aside className="pricing-palette" aria-label="Blocks you can add">
          <h3>Add a block</h3>
          <ul>
            {palette.map((entry) => (
              <li key={entry.key}>
                <Button
                  type="button"
                  variant="outline"
                  disabled={locked || !entry.available}
                  aria-describedby={`palette-${entry.key}`}
                  onClick={() => place(entry)}
                >
                  Add {entry.label}
                </Button>
                <p id={`palette-${entry.key}`} className="field-hint">
                  {entry.detail}
                  {entry.status && ` ${entry.status}`}
                </p>
              </li>
            ))}
          </ul>
        </aside>
        <div className="flow-canvas pricing-flow">
          {spec.nodes.length === 0 && (
            <p className="pricing-empty">
              The canvas is empty. Add blocks from the list to build the review.
            </p>
          )}
          <WorkflowCanvas
            nodes={nodes}
            edges={edges}
            nodeTypes={nodeTypes}
            editable={!locked}
            onStepSelect={setSelected}
            onNodeClick={(_, node) => setSelected(node.id)}
            onPositionsCommit={(positions) =>
              edit((s) => moveBlocks(s, positions))
            }
            onConnect={(connection: Connection) =>
              edit((s) =>
                connectBlocks(
                  s,
                  blueprint,
                  connection.source,
                  (connection.sourceHandle ?? "next") as Port,
                  connection.target,
                ),
              )
            }
          />
        </div>
        <aside className="pricing-inspector" aria-label="Block settings">
          <h3>Blocks on the canvas</h3>
          {spec.nodes.length === 0 ? (
            <p className="field-hint">No blocks yet.</p>
          ) : (
            <ul className="pricing-block-list">
              {spec.nodes.map((step) => {
                const count = byNode.get(step.id)?.length ?? 0;
                return (
                  <li key={step.id}>
                    <Button
                      type="button"
                      variant={step.id === selected ? "default" : "ghost"}
                      aria-pressed={step.id === selected}
                      onClick={() => setSelected(step.id)}
                    >
                      {step.label}
                      {count > 0 &&
                        ` · ${count} problem${count === 1 ? "" : "s"}`}
                    </Button>
                  </li>
                );
              })}
            </ul>
          )}
          {current && (
            <BlockSettings
              key={current.id}
              step={current}
              spec={spec}
              blueprint={blueprint}
              issues={byNode.get(current.id) ?? []}
              disabled={locked}
              onEdit={edit}
              onRemoved={() => setSelected(null)}
            />
          )}
        </aside>
      </div>
    </section>
  );
}

function BlockSettings({
  step,
  spec,
  blueprint,
  issues,
  disabled,
  onEdit,
  onRemoved,
}: {
  step: Step;
  spec: Workflow;
  blueprint: PricingBlueprint;
  issues: Issue[];
  disabled: boolean;
  onEdit: (change: (current: Workflow) => Workflow) => void;
  onRemoved: () => void;
}) {
  const role = nodeRole(step, blueprint);
  const ports = outputPorts(step, blueprint);
  const others = spec.nodes.filter((n) => n.id !== step.id);
  const [label, setLabel] = useState(step.label);
  const [minutes, setMinutes] = useState(
    String((step.review?.expires_after_seconds ?? 3600) / 60),
  );
  const [port, setPort] = useState<Port>(ports[0] ?? "next");
  const [target, setTarget] = useState(others[0]?.id ?? "");
  const name = (id: string) => spec.nodes.find((n) => n.id === id)?.label ?? id;
  const outgoing = spec.edges.filter((e) => e.source === step.id);
  const base = `block-${step.id}`;

  return (
    <div className="pricing-settings">
      <h3>{step.label}</h3>
      {issues.length > 0 && (
        <div role="alert" className="pricing-form-feedback">
          <p>The server refused this block:</p>
          <ul>
            {issues.map((issue, index) => (
              <li key={index}>{issue.message}</li>
            ))}
          </ul>
        </div>
      )}
      <form
        className="workflow-input-form"
        onSubmit={(event) => {
          event.preventDefault();
          onEdit((s) =>
            updateBlock(s, blueprint, step.id, {
              label,
              ...(step.kind === "review"
                ? { expiresMinutes: Number(minutes) }
                : {}),
            }),
          );
        }}
      >
        <Field label="Block name" htmlFor={`${base}-label`}>
          <Input
            id={`${base}-label`}
            value={label}
            maxLength={60}
            readOnly={disabled}
            onChange={(event) => setLabel(event.target.value)}
          />
        </Field>
        {step.kind === "condition" && (
          <p className="field-hint">
            Checks whether the request field{" "}
            {Object.values(step.bindings)
              .map((b) => (b.path ?? []).join(" → ") || b.field)
              .join(", ")}{" "}
            equals {String(step.equals)}. Yes goes to the in-flight check.
          </p>
        )}
        {step.kind === "review" && (
          <Field
            label="Decision window (minutes)"
            htmlFor={`${base}-minutes`}
            hint={`How long the reviewer has to decide, from 1 to 1440 minutes. Evidence older than ${Math.round((step.review?.evidence_max_age_seconds ?? 0) / 60)} minutes is refused; the pricing review sets that limit.`}
          >
            <Input
              id={`${base}-minutes`}
              type="number"
              min={1}
              max={1440}
              step={1}
              value={minutes}
              readOnly={disabled}
              onChange={(event) => setMinutes(event.target.value)}
            />
          </Field>
        )}
        <Button type="submit" variant="outline" disabled={disabled}>
          Apply settings
        </Button>
      </form>
      {role === "summary" && (
        <p className="field-hint pricing-reads">
          Reads the request fields {requestFieldsRead(step).join(" and ")}.
          These are set by the pricing review. The summary is a draft for the
          reviewer only; it does not set the route or the saved result.
        </p>
      )}
      {ports.length > 0 && others.length > 0 && (
        <fieldset className="pricing-fieldset" disabled={disabled}>
          <legend>Connect this block</legend>
          {ports.length > 1 && (
            <Field label="From" htmlFor={`${base}-port`}>
              <select
                id={`${base}-port`}
                className="pricing-select"
                value={port}
                onChange={(event) => setPort(event.target.value as Port)}
              >
                {ports.map((p) => (
                  <option key={p} value={p}>
                    {portLabels[p]}
                  </option>
                ))}
              </select>
            </Field>
          )}
          <Field label="To" htmlFor={`${base}-target`}>
            <select
              id={`${base}-target`}
              className="pricing-select"
              value={target}
              onChange={(event) => setTarget(event.target.value)}
            >
              {others.map((n) => (
                <option key={n.id} value={n.id}>
                  {n.label}
                </option>
              ))}
            </select>
          </Field>
          <Button
            type="button"
            variant="outline"
            onClick={() =>
              onEdit((s) =>
                connectBlocks(
                  s,
                  blueprint,
                  step.id,
                  port,
                  others.some((n) => n.id === target) ? target : others[0].id,
                ),
              )
            }
          >
            Connect
          </Button>
        </fieldset>
      )}
      {outgoing.length > 0 && (
        <ul
          className="pricing-connections"
          aria-label="Connections from this block"
        >
          {outgoing.map((edge) => (
            <li key={`${edge.port}:${edge.target}`}>
              <span>
                {edge.port === "next" ? "" : `${portLabels[edge.port]}: `}
                {name(edge.target)}
              </span>
              <Button
                type="button"
                variant="ghost"
                disabled={disabled}
                aria-label={`Remove connection to ${name(edge.target)}`}
                onClick={() => onEdit((s) => disconnectBlocks(s, edge))}
              >
                Remove
              </Button>
            </li>
          ))}
        </ul>
      )}
      <Button
        type="button"
        variant="outline"
        disabled={disabled}
        onClick={() => {
          onEdit((s) => removeBlock(s, blueprint, step.id));
          onRemoved();
        }}
      >
        Remove block
      </Button>
    </div>
  );
}

function message(error: unknown): string {
  return error instanceof Error && error.message
    ? error.message
    : "The server could not complete this request.";
}
