import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Background,
  BackgroundVariant,
  Controls,
  Handle,
  MarkerType,
  Position,
  ReactFlow,
  ReactFlowProvider,
  useReactFlow,
  type Connection,
  type NodeProps,
  type Node as FlowNode,
} from "@xyflow/react";
import {
  ArrowDown,
  ArrowRight,
  ArrowUpRight,
  Braces,
  Check,
  CheckCheck,
  ChevronRight,
  CircleCheck,
  CircleDashed,
  CircleHelp,
  Clock3,
  Code2,
  Copy,
  Database,
  FileCheck2,
  FileText,
  Eye,
  EyeOff,
  GitBranch,
  History,
  Layers,
  Loader2,
  Play,
  Plus,
  Search,
  ShieldCheck,
  Sparkles,
  Trash2,
  Undo2,
  Unplug,
  Workflow as WorkflowIcon,
  X,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  Select as SelectRoot,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import type {
  Binding,
  CatalogItem,
  Draft,
  EdgeSpec,
  Issue,
  Operation,
  Receipt,
  Release,
  Run,
  Step,
  Workflow,
  FieldSpec,
  ImportPreview,
  WorkflowBundle,
} from "./types";

import { ReviewInbox } from "./ReviewInbox";

const RUN_ACCEPTED =
  "Run accepted. You can leave this page and follow it in Run history.";
const RUN_BLOCKED = "Run blocked. See the reason below.";
const RUN_COMPLETED = "Run completed. The saved result is ready to inspect.";

type NodeData = {
  step: Step;
  connection?: string;
  status?: string;
  invalid?: boolean;
  [key: string]: unknown;
};
function iconFor(step: Step, connection?: string) {
  return step.kind === "review"
    ? ShieldCheck
    : step.kind === "condition"
      ? GitBranch
      : ["publish", "review"].includes(step.kind)
        ? FileCheck2
        : connection === "scripted-model"
          ? Sparkles
          : connection === "snowflake-fixture"
            ? Database
            : Braces;
}
function WorkflowNode({ data, selected }: NodeProps<FlowNode<NodeData>>) {
  const { step, connection, status, invalid } = data;
  const Icon = iconFor(step, connection);
  return (
    <div
      className={`workflow-node ${selected ? "is-selected" : ""} ${invalid ? "is-invalid" : ""} ${status === "completed" ? "is-complete" : ""}`}
    >
      <Handle type="target" position={Position.Top} />
      <div className="node-type">
        <span>
          {step.kind === "review"
            ? "HUMAN REVIEW"
            : step.kind === "condition"
              ? "CONDITION"
              : ["publish", "review"].includes(step.kind)
                ? "RESULT"
                : connection === "scripted-model"
                  ? "SCRIPTED AI"
                  : connection === "snowflake-fixture"
                    ? "SNOWFLAKE FIXTURE"
                    : "API FIXTURE"}
        </span>
        {status === "completed" ? (
          <CircleCheck size={14} />
        ) : invalid ? (
          <CircleHelp size={14} />
        ) : (
          <span className="node-dot" />
        )}
      </div>
      <div className="node-title">
        <span
          className={`node-icon ${step.kind} ${connection === "scripted-model" ? "model" : ""}`}
        >
          <Icon size={19} />
        </span>
        <strong>{step.label}</strong>
      </div>
      <div className="node-meta">
        <code>
          {step.operation ||
            (step.kind === "condition"
              ? `equals ${String(step.equals ?? "…")}`
              : step.kind === "review"
                ? "Approve → save · Reject → end"
                : "Saved result")}
        </code>
        <span>{Object.keys(step.bindings).length} inputs</span>
      </div>
      {step.kind === "condition" ? (
        <>
          <Handle
            id="yes"
            type="source"
            position={Position.Bottom}
            style={{ left: "28%" }}
          />
          <Handle
            id="no"
            type="source"
            position={Position.Bottom}
            style={{ left: "75%" }}
          />
          <div className="branch-labels">
            <span>Yes</span>
            <span>No</span>
          </div>
        </>
      ) : step.kind !== "publish" ? (
        <Handle
          id={step.kind === "review" ? "approved" : "next"}
          type="source"
          position={Position.Bottom}
        />
      ) : null}
    </div>
  );
}
const nodeTypes = { workflow: WorkflowNode };
const pretty = (value: unknown) => JSON.stringify(value, null, 2);
function jsonObject(
  text: string,
  reviver?: Parameters<typeof JSON.parse>[1],
): Record<string, unknown> {
  const value: unknown = JSON.parse(text, reviver);
  if (!value || typeof value !== "object" || Array.isArray(value))
    throw new Error();
  return value as Record<string, unknown>;
}

function sdkSnippet(draft: Draft, dirty: boolean) {
  const { id, example_input } = draft.spec;
  const save = dirty
    ? `spec = json.loads(Path("${id}.json").read_text(encoding="utf-8"))
revision = client.save(spec, revision=${draft.revision})["revision"]`
    : `revision = ${draft.revision}`;
  return `import json
${dirty ? "from pathlib import Path\n" : ""}from eva_workflow_sdk import Client

# Use the local transport from START_STUDIO.md.
client = Client(transport)
${save}
release = client.publish("${id}", revision=revision)
inputs = json.loads(${JSON.stringify(JSON.stringify(example_input))})
run = client.run(release["id"], inputs)

if run["result"]:
    receipt = client.evidence(run["id"], run["result"]["receipt_id"])`;
}

const utc = (value: string) =>
  new Date(value).toLocaleTimeString("en-US", {
    timeZone: "UTC",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  }) + " UTC";

function Field({
  label,
  children,
  hint,
  htmlFor,
}: {
  label: string;
  children: React.ReactNode;
  hint?: string;
  htmlFor?: string;
}) {
  return (
    <div className="field">
      {htmlFor ? (
        <label className="field-label" htmlFor={htmlFor}>
          {label}
        </label>
      ) : (
        <div className="field-label">{label}</div>
      )}
      {children}
      {hint && <p className="field-hint">{hint}</p>}
    </div>
  );
}
function Choice({
  value,
  onChange,
  items,
  label,
  placeholder = "Select…",
}: {
  value: string;
  onChange: (value: string) => void;
  items: { value: string; label: string }[];
  label: string;
  placeholder?: string;
}) {
  return (
    <SelectRoot value={value || undefined} onValueChange={onChange}>
      <SelectTrigger aria-label={label}>
        <SelectValue placeholder={placeholder} />
      </SelectTrigger>
      <SelectContent>
        {items.map((i) => (
          <SelectItem key={i.value} value={i.value}>
            {i.label}
          </SelectItem>
        ))}
      </SelectContent>
    </SelectRoot>
  );
}

function StudioApp() {
  const flow = useReactFlow();
  const [identity, setIdentity] = useState({
    subject: "author",
    team: "lab",
    permissions: ["read", "author", "submit"],
    fixture_sign_in: false,
  });
  const [identityOpen, setIdentityOpen] = useState(false);
  const [accessCode, setAccessCode] = useState("");
  const [showAccessCode, setShowAccessCode] = useState(false);
  const accessRef = useRef<HTMLInputElement>(null);
  const canAuthor = identity.permissions.includes("author");
  const registerTrigger = useRef<HTMLButtonElement>(null);
  const [workflows, setWorkflows] = useState<Draft[]>([]),
    [dragPositions, setDragPositions] = useState<
      Record<string, { x: number; y: number }>
    >({});
  const [draft, setDraft] = useState<Draft | null>(null),
    [catalog, setCatalog] = useState<CatalogItem[]>([]),
    [selected, setSelected] = useState("case");
  const [loading, setLoading] = useState(true),
    [busy, setBusy] = useState(""),
    [error, setError] = useState(""),
    [notice, setNotice] = useState("");
  const [dirty, setDirty] = useState(false),
    [undo, setUndo] = useState<Workflow[]>([]),
    [issues, setIssues] = useState<Issue[]>([]);
  const [release, setRelease] = useState<Release | null>(null),
    [run, setRun] = useState<Run | null>(null),
    [receipt, setReceipt] = useState<Receipt | null>(null);
  const [history, setHistory] = useState<Run[]>([]),
    [view, setView] = useState("build"),
    [search, setSearch] = useState("");
  const [scenario, setScenario] = useState("CASE-1042"),
    [runInput, setRunInput] = useState('{"case_id":"CASE-1042"}');
  const [registerOpen, setRegisterOpen] = useState(false),
    [connectionFrom, setConnectionFrom] = useState(""),
    [connectionTo, setConnectionTo] = useState(""),
    [connectionPort, setConnectionPort] = useState("next");
  const [importOpen, setImportOpen] = useState(false),
    [importText, setImportText] = useState(""),
    [importPreview, setImportPreview] = useState<ImportPreview | null>(null);
  const importTrigger = useRef<HTMLButtonElement>(null);
  const importInput = useRef<HTMLTextAreaElement>(null);
  useEffect(() => {
    if (importOpen && error) importInput.current?.focus();
  }, [importOpen, error]);
  const [opName, setOpName] = useState("Read service policy"),
    [opId, setOpId] = useState("policy.lookup.v1"),
    [opConnection, setOpConnection] = useState("snowflake-fixture");
  const [opInput, setOpInput] = useState('{"region":"Midwest"}'),
    [opOutput, setOpOutput] = useState(
      '{"response_window":"Next business day"}',
    );
  const csrf = useRef(""),
    pendingRuns = useRef(new Map<string, string>()),
    receiptSequence = useRef(0),
    busyRef = useRef(false);
  const spec = draft?.spec;
  const nodeCount = spec?.nodes.length;
  useEffect(() => {
    const frame = requestAnimationFrame(() => {
      void flow.fitView({ padding: 0.12 });
    });
    return () => cancelAnimationFrame(frame);
  }, [nodeCount, flow]);
  const operations = useMemo(
    () =>
      Object.fromEntries(
        catalog
          .filter((c) => c.status === "approved")
          .map((c) => [c.operation.id, c.operation]),
      ),
    [catalog],
  );
  const step = spec?.nodes.find((n) => n.id === selected),
    op = step?.operation ? operations[step.operation] : undefined;

  const api = useCallback(
    async <T,>(path: string, method = "GET", body?: unknown): Promise<T> => {
      const controller = new AbortController(),
        timeout = setTimeout(() => controller.abort(), 15000);
      try {
        const response = await fetch(`/api${path}`, {
          method,
          headers: {
            "Content-Type": "application/json",
            "x-studio-csrf": csrf.current,
          },
          credentials: "same-origin",
          body: typeof body === "string" ? body : JSON.stringify(body),
          signal: controller.signal,
        });
        const data = await response.json().catch(() => {
          throw new Error(
            "The local server returned an unreadable response. Check run history before retrying.",
          );
        });
        if (!response.ok)
          throw new Error(
            typeof data.message === "string"
              ? data.message
              : "The request could not be completed.",
          );
        return data as T;
      } catch (e) {
        if (e instanceof Error && e.name === "AbortError")
          throw new Error(
            "The response timed out. Check run history before retrying; a run may already have finished.",
          );
        if (e instanceof TypeError)
          throw new Error(
            "The local server is unavailable. Keep your draft open and restart the server.",
          );
        throw e;
      } finally {
        clearTimeout(timeout);
      }
    },
    [],
  );
  useEffect(() => {
    if (!run || !["queued", "running", "recovering"].includes(run.status))
      return;
    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;
    let polls = 0;
    const poll = async () => {
      try {
        const current = await api<Run>(`/runs/${run.id}`);
        if (stopped) return;
        setRun((previous) =>
          previous?.id === current.id ? current : previous,
        );
        if (
          ["completed", "blocked", "rejected", "awaiting_review"].includes(
            current.status,
          )
        ) {
          setNotice((previous) =>
            previous === RUN_ACCEPTED
              ? current.status === "completed"
                ? RUN_COMPLETED
                : current.status === "awaiting_review"
                  ? "Waiting for an independent reviewer. Open Review inbox."
                  : current.status === "rejected"
                    ? "Review rejected. No result was saved."
                    : RUN_BLOCKED
              : previous,
          );
          return;
        }
        if (++polls < 40) timer = setTimeout(() => void poll(), 750);
        else
          setNotice(
            "This run is still active. Refresh its status when you are ready; no new run is needed.",
          );
      } catch {
        if (!stopped)
          setError(
            "Status updates stopped. Your accepted run remains saved. Reopen it from Run history after reconnecting.",
          );
      }
    };
    timer = setTimeout(() => void poll(), 750);
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [api, run?.id, run?.status]);
  useEffect(() => {
    if (run)
      setHistory((items) =>
        items.map((item) =>
          item.id === run.id
            ? { ...item, status: run.status, reason: run.reason }
            : item,
        ),
      );
  }, [run?.id, run?.status, run?.reason]);
  const work = async (label: string, fn: () => Promise<void>) => {
    if (busyRef.current) return;
    busyRef.current = true;
    setBusy(label);
    setError("");
    setNotice("");
    try {
      await fn();
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "The action could not be completed.",
      );
    } finally {
      busyRef.current = false;
      setBusy("");
    }
  };
  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const session = await api<{
        csrf: string;
        subject: string;
        team: string;
        permissions: string[];
        fixture_sign_in: boolean;
      }>("/session");
      csrf.current = session.csrf;
      setIdentity(session);
      const [flows, items, logs] = await Promise.all([
        api<Draft[]>("/workflows"),
        api<CatalogItem[]>("/catalog"),
        api<Run[]>("/runs"),
      ]);
      const current =
        flows.find((f) => f.spec.id === "service-brief") || flows[0];
      setWorkflows(flows);
      setDraft(current);
      setRunInput(pretty(current.spec.example_input));
      setCatalog(items);
      setHistory(logs);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unable to open the studio.");
    } finally {
      setLoading(false);
    }
  }, [api]);
  useEffect(() => {
    void load();
  }, [load]);
  useEffect(() => {
    const guard = (event: BeforeUnloadEvent) => {
      if (dirty) {
        event.preventDefault();
        event.returnValue = "";
      }
    };
    window.addEventListener("beforeunload", guard);
    return () => window.removeEventListener("beforeunload", guard);
  }, [dirty]);
  const edit = (fn: (copy: Workflow) => void) => {
    if (!draft || busyRef.current || !canAuthor) return;
    const copy = structuredClone(draft.spec);
    fn(copy);
    setUndo((old) => [...old.slice(-24), draft.spec]);
    setDraft({ ...draft, spec: copy });
    setDirty(true);
    setIssues([]);
    setError("");
    setRelease(null);
  };
  const updateNode = (change: Partial<Step>) =>
    edit((copy) => {
      const target = copy.nodes.find((n) => n.id === selected);
      if (target) Object.assign(target, change);
    });
  const save = async () => {
    if (!draft) throw new Error("Open a workflow first.");
    if (!dirty) return draft;
    const saved = await api<Draft>(`/workflows/${draft.spec.id}`, "PUT", {
      spec: draft.spec,
      revision: draft.revision,
    });
    setDraft(saved);
    setWorkflows((old) => [
      saved,
      ...old.filter((f) => f.spec.id !== saved.spec.id),
    ]);
    setDirty(false);
    return saved;
  };
  const check = async () => {
    const result = await api<{ valid: boolean; issues: Issue[] }>(
      "/validate",
      "POST",
      spec,
    );
    setIssues(result.issues);
    if (!result.valid) {
      setSelected(result.issues.find((i) => i.node_id)?.node_id || selected);
      throw new Error("Fix the highlighted workflow issues before publishing.");
    }
    setNotice(
      "Workflow checked. Every required input and connection is valid.",
    );
  };
  const publish = async () => {
    await check();
    const saved = await save();
    const published = await api<Release>(
      `/workflows/${saved.spec.id}/publish`,
      "POST",
      { revision: saved.revision },
    );
    setRelease(published);
    setNotice(`Version ${published.version} published locally.`);
    return published;
  };
  const inspect = async (runId: string, receiptId: string) => {
    const sequence = ++receiptSequence.current;
    setReceipt(null);
    const evidence = await api<Receipt>(`/runs/${runId}/evidence/${receiptId}`);
    if (sequence === receiptSequence.current) setReceipt(evidence);
  };
  const execute = async (durable = false) => {
    durable = durable || !!spec?.nodes.some((node) => node.kind === "review");
    const inputText = runInput.trim();
    try {
      jsonObject(inputText);
    } catch {
      throw new Error("Enter a valid JSON object in Run inputs.");
    }
    const published = release || (await publish());
    const attempt = `${published.id}:${inputText}`;
    const key = pendingRuns.current.get(attempt) || crypto.randomUUID();
    pendingRuns.current.set(attempt, key);
    // Preserve the input JSON so the server can detect duplicate keys.
    const result = await api<Run>(
      durable ? "/submissions" : "/runs",
      "POST",
      `{"release_id":${JSON.stringify(published.id)},"inputs":${inputText},"idempotency_key":${JSON.stringify(key)}}`,
    );
    pendingRuns.current.delete(attempt);
    receiptSequence.current++;
    setReceipt(null);
    setRun(result);
    setView("build");
    setNotice(
      result.status === "completed"
        ? RUN_COMPLETED
        : result.status === "blocked"
          ? RUN_BLOCKED
          : RUN_ACCEPTED,
    );
    setHistory(await api<Run[]>("/runs"));
    if (result.result) await inspect(result.id, result.result.receipt_id);
  };
  const add = (operation?: Operation, kind: Step["kind"] = "operation") => {
    const id = `step-${crypto.randomUUID().slice(0, 6)}`;
    edit((copy) => {
      if (operation?.schema_version === 2 && copy.schema_version === 1)
        copy.schema_version = 2;
      if (kind === "review") copy.schema_version = 3;
      copy.nodes.push({
        id,
        kind,
        label:
          operation?.label ||
          (kind === "condition"
            ? "Check condition"
            : kind === "review"
              ? "Review proposal"
              : "Save result"),
        operation: operation?.id || null,
        bindings: {},
        equals: kind === "condition" ? "high" : null,
        ...(kind === "review"
          ? {
              review: {
                expires_after_seconds: 3600,
                evidence_max_age_seconds: 86400,
              },
            }
          : {}),
        position: {
          x: 50,
          y: Math.max(...copy.nodes.map((n) => n.position.y)) + 190,
        },
      });
    });
    setSelected(id);
  };
  const connect = (connection: Connection) => {
    if (!connection.source || !connection.target) return;
    const port = (connection.sourceHandle || "next") as EdgeSpec["port"];
    edit((copy) => {
      copy.edges = copy.edges.filter(
        (e) => !(e.source === connection.source && e.port === port),
      );
      copy.edges.push({
        source: connection.source,
        target: connection.target,
        port,
      });
    });
  };
  const sourceOptions = useMemo(() => {
    if (!spec) return [];
    const fields = (
      source: string,
      label: string,
      list: FieldSpec[],
      root?: string,
      path: string[] = [],
    ): { value: string; label: string }[] =>
      list.flatMap((f) => {
        const key = root || f.name;
        const nested = root ? [...path, f.name] : [];
        return [
          {
            value: [source, key, ...nested].join("|"),
            label: `${label} → ${[key, ...nested].join(".")}`,
          },
          ...(f.type === "object" && !f.nullable
            ? fields(source, label, f.properties || [], key, nested)
            : []),
        ];
      });
    return [
      ...fields("input", "Run input", spec.inputs),
      ...spec.nodes
        .filter((n) => n.id !== selected)
        .flatMap((n) =>
          fields(
            n.id,
            n.label,
            n.operation
              ? operations[n.operation]?.outputs || []
              : n.kind === "condition"
                ? [{ name: "outcome", type: "string" as const }]
                : [],
          ),
        ),
    ];
  }, [spec, selected, operations]);
  const bind = (field: string, value: string) => {
    const [source, fromField, ...path] = value.split("|");
    edit((copy) => {
      if (path.length) copy.schema_version = 2;
      const target = copy.nodes.find((n) => n.id === selected);
      if (target) target.bindings[field] = { source, field: fromField, path };
    });
  };
  const nodes = useMemo(
    () =>
      spec?.nodes.map((n) => ({
        id: n.id,
        type: "workflow",
        position: dragPositions[n.id] || n.position,
        data: {
          step: n,
          connection: n.operation
            ? operations[n.operation]?.connection
            : undefined,
          status:
            !dirty && release?.id === run?.release_id
              ? run?.steps.filter((s) => s.node_id === n.id).at(-1)?.status
              : undefined,
          invalid: issues.some((i) => i.node_id === n.id),
        },
        selected: n.id === selected,
      })) || [],
    [spec, operations, dirty, release, run, issues, selected, dragPositions],
  );
  const edges = useMemo(
    () =>
      spec?.edges.map((e) => ({
        id: `${e.source}-${e.port}-${e.target}`,
        source: e.source,
        target: e.target,
        sourceHandle: e.port,
        label:
          e.port === "next"
            ? undefined
            : e.port === "approved"
              ? "Approved"
              : e.port === "yes"
                ? "Yes"
                : "No",
        type: "smoothstep",
        markerEnd: { type: MarkerType.ArrowClosed },
        style: {
          stroke: e.port === "no" ? "#9aab9e" : "#6b9388",
          strokeWidth: 1.6,
        },
        labelStyle: { fill: "#52685f", fontSize: 12 },
      })) || [],
    [spec],
  );
  const register = async () => {
    const schema = (text: string) => {
      const fractionalFields = new Set<string>();
      const object = jsonObject(
        text,
        (key, value, context?: { source?: string }) => {
          if (
            typeof value === "number" &&
            context?.source &&
            /[.eE]/.test(context.source)
          )
            fractionalFields.add(key);
          return value;
        },
      );
      return Object.entries(object).map(([name, value]) => ({
        name,
        type:
          typeof value === "number"
            ? Number.isInteger(value) && !fractionalFields.has(name)
              ? "integer"
              : "number"
            : typeof value,
      }));
    };
    let inputs, outputs;
    try {
      inputs = schema(opInput);
      outputs = schema(opOutput);
    } catch {
      throw new Error(
        "Input and response examples must be valid JSON objects.",
      );
    }
    const contract = JSON.stringify({
      id: opId,
      label: opName,
      description:
        "Team-defined synthetic endpoint. Returns the saved fixture response.",
      connection: opConnection,
      inputs,
      outputs,
    });
    // Keep the original examples so API validation sees exactly what was entered.
    await api(
      "/operations",
      "POST",
      `${contract.slice(0, -1)},"example_input":${opInput},"fixture_response":${opOutput}}`,
    );
    setCatalog(await api<CatalogItem[]>("/catalog"));
    setRegisterOpen(false);
    setNotice(
      "Endpoint draft saved. Approve its fixture contract in the catalog to use it.",
    );
  };

  return (
    <div className="studio-shell">
      <header className="product-bar">
        <a className="brand" href="/" aria-label="EVA Studio home">
          <span className="brand-mark">
            <WorkflowIcon size={22} />
          </span>
          <strong>
            EVA <span>Studio</span>
          </strong>
          <span className="experiment-tag">EXPERIMENT</span>
        </a>
        <div className="product-right">
          <span className="offline-indicator">
            <span />
            Local · synthetic
          </span>
          <span className="identity-label">{identity.subject}</span>
          {identity.fixture_sign_in && (
            <Button
              variant="outline"
              size="sm"
              disabled={!!busy || dirty}
              onClick={() => setIdentityOpen(true)}
            >
              Switch fixture identity
            </Button>
          )}
          <div className="workspace-avatar" aria-label="Synthetic workspace">
            SW
          </div>
        </div>
      </header>
      <Dialog
        open={identityOpen}
        onOpenChange={(open) => {
          if (!busy) {
            setIdentityOpen(open);
            if (!open) {
              setAccessCode("");
              setShowAccessCode(false);
            }
          }
        }}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Switch synthetic identity</DialogTitle>
            <DialogDescription>
              Use a temporary fixture access code printed by this local server.
              These identities simulate permissions; they are not enterprise
              sign-in.
            </DialogDescription>
          </DialogHeader>
          <form
            noValidate
            onSubmit={(event) => {
              event.preventDefault();
              if (accessCode.length < 16) {
                setError("Enter a current fixture access code.");
                accessRef.current?.focus();
                return;
              }
              void work("Switching identity", async () => {
                const session = await api<{ csrf: string }>(
                  "/session/identity",
                  "POST",
                  { access_code: accessCode },
                );
                csrf.current = session.csrf;
                setAccessCode("");
                setIdentityOpen(false);
                setRun(null);
                setReceipt(null);
                setRelease(null);
                setView("reviews");
                await load();
              });
            }}
          >
            <Field label="Fixture access code" htmlFor="fixture-access-code">
              <div className="fixture-code">
                <Input
                  id="fixture-access-code"
                  ref={accessRef}
                  type={showAccessCode ? "text" : "password"}
                  value={accessCode}
                  autoComplete="off"
                  onChange={(event) => setAccessCode(event.target.value)}
                />
                <Button
                  type="button"
                  variant="outline"
                  aria-label={
                    showAccessCode ? "Hide access code" : "Show access code"
                  }
                  onClick={() => setShowAccessCode(!showAccessCode)}
                >
                  {showAccessCode ? <EyeOff size={16} /> : <Eye size={16} />}
                </Button>
              </div>
            </Field>
            {error && (
              <p role="alert" className="review-error">
                {error}
              </p>
            )}
            <DialogFooter>
              <Button type="submit" disabled={!!busy}>
                Use fixture identity
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
      {loading ? (
        <main className="loading-page">
          <Loader2 className="spin" />
          <h1>Opening your workspace</h1>
          <p>Loading the local workflow catalog.</p>
        </main>
      ) : !spec ? (
        <main className="loading-page">
          <Unplug />
          <h1>Workspace unavailable</h1>
          <p role="alert">{error}</p>
          <Button onClick={() => void load()}>Try again</Button>
        </main>
      ) : (
        <main id="studio-main">
          <section className="workflow-heading">
            <div>
              <div className="breadcrumb">
                Workspace <ChevronRight size={13} />{" "}
                {view === "reviews" ? (
                  "Review inbox"
                ) : (
                  <>
                    Workflows <ChevronRight size={13} /> <span>{spec.id}</span>
                  </>
                )}
              </div>
              <div className="title-line">
                <h1>{view === "reviews" ? "Human reviews" : spec.name}</h1>
                {view !== "reviews" && (
                  <Badge variant="outline">
                    {dirty
                      ? "Unsaved draft"
                      : release
                        ? `Published · v${release.version}`
                        : "Draft"}
                  </Badge>
                )}
              </div>
              <p>
                {view === "reviews"
                  ? `Signed in as ${identity.subject}. Review the proposal and its evidence before deciding.`
                  : spec.description}
              </p>
            </div>
            {view !== "reviews" && (
              <fieldset className="heading-actions" disabled={!canAuthor}>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={!!busy}
                  aria-label="Duplicate workflow"
                  title="Create an independent copy of this workflow"
                  onClick={() => {
                    const copy = structuredClone(spec);
                    copy.id = `flow-${crypto.randomUUID().slice(0, 8)}`;
                    copy.name = `${copy.name.slice(0, 65)} copy`;
                    setDraft({ spec: copy, revision: 0, saved_at: "" });
                    setDirty(true);
                    setUndo([]);
                    setRelease(null);
                    setIssues([]);
                    setRun(null);
                    setReceipt(null);
                    setNotice(
                      "Independent draft created. Save it to keep it in this workspace.",
                    );
                  }}
                >
                  <Copy size={15} />
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={!!busy}
                  onClick={() =>
                    void work("Saving", async () => {
                      await save();
                      setNotice("Draft saved locally.");
                    })
                  }
                >
                  <Check size={15} /> Save draft
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={!!busy}
                  onClick={() =>
                    void work("Publishing", async () => {
                      await publish();
                    })
                  }
                >
                  <ArrowUpRight size={15} /> Publish version
                </Button>
                <Button
                  size="sm"
                  disabled={!!busy}
                  className="run-button"
                  onClick={() => void work("Running", () => execute())}
                >
                  {busy ? (
                    <Loader2 size={15} className="spin" />
                  ) : (
                    <Play size={15} />
                  )}{" "}
                  {busy || (release ? "Run workflow" : "Publish & run")}
                </Button>
              </fieldset>
            )}
          </section>
          <nav className="workspace-nav" aria-label="Workspace views">
            {[
              { id: "build", label: "Builder", icon: WorkflowIcon },
              { id: "history", label: "Run history", icon: History },
              { id: "reviews", label: "Review inbox", icon: ShieldCheck },
              { id: "contract", label: "API & SDK", icon: Code2 },
            ].map(({ id, label, icon: Icon }) => (
              <button
                key={id}
                className={view === id ? "active" : ""}
                aria-current={view === id ? "page" : undefined}
                onClick={() => setView(id)}
              >
                <Icon size={16} />
                {label}
                {id === "history" && history.length > 0 && (
                  <span className="count">{history.length}</span>
                )}
              </button>
            ))}
            <span className="nav-note">
              <ShieldCheck size={14} /> No live service connections
            </span>
          </nav>
          <div
            className={`feedback ${error ? "error" : notice && notice !== RUN_BLOCKED ? "success" : "quiet"}`}
            role={error ? "alert" : "status"}
            aria-live="polite"
          >
            {error || notice === RUN_BLOCKED ? (
              <CircleHelp size={15} />
            ) : notice ? (
              <CircleCheck size={15} />
            ) : (
              <CircleDashed size={15} />
            )}
            <span>
              {error ||
                notice ||
                "Build with approved steps. Test with synthetic inputs. Follow every result to its evidence."}
            </span>
            {(error || notice) && (
              <button
                aria-label="Dismiss message"
                onClick={() => {
                  setError("");
                  setNotice("");
                }}
              >
                <X size={14} />
              </button>
            )}
          </div>
          {view === "reviews" && (
            <ReviewInbox
              key={`${identity.team}:${identity.subject}`}
              api={api}
              subject={identity.subject}
              canReview={identity.permissions.includes("review")}
              busy={busy}
              work={work}
              openRun={async (id) => {
                setRun(await api<Run>(`/runs/${id}`));
                setReceipt(null);
                setHistory(await api<Run[]>("/runs"));
                setView("history");
              }}
            />
          )}
          {!canAuthor && (
            <p className="section-description">
              Signed in as {identity.subject}. Authoring is read-only; current
              permissions are checked by the server.
            </p>
          )}
          {view === "build" ? (
            <>
              <div className="builder-layout">
                <aside className="catalog-panel" aria-label="Step library">
                  <div className="panel-heading">
                    <div>
                      <span className="eyebrow">BUILDING BLOCKS</span>
                      <h2>Step library</h2>
                    </div>
                    <Layers size={17} />
                  </div>
                  <div className="search-field">
                    <Search size={15} />
                    <Input
                      aria-label="Search steps"
                      placeholder="Find a step…"
                      value={search}
                      onChange={(e) => setSearch(e.target.value)}
                    />
                    {search && (
                      <button
                        onClick={() => setSearch("")}
                        aria-label="Clear step search"
                      >
                        <X size={14} />
                      </button>
                    )}
                  </div>
                  <p className="section-label">
                    CONNECTED OPERATIONS{" "}
                    <span>
                      {catalog.filter((c) => c.status === "approved").length}
                    </span>
                  </p>
                  <div className="catalog-list">
                    {catalog
                      .filter((c) =>
                        (c.operation.label + " " + c.operation.connection)
                          .toLowerCase()
                          .includes(search.toLowerCase()),
                      )
                      .map((item) => {
                        const operation = item.operation;
                        const Icon =
                          operation.connection === "scripted-model"
                            ? Sparkles
                            : operation.connection === "snowflake-fixture"
                              ? Database
                              : Braces;
                        return (
                          <div key={operation.id} className="catalog-item">
                            <button
                              disabled={
                                !!busy ||
                                !canAuthor ||
                                item.status !== "approved" ||
                                spec.nodes.length >= 20
                              }
                              onClick={() => add(operation)}
                            >
                              <span
                                className={`catalog-icon ${operation.connection === "scripted-model" ? "model" : ""}`}
                              >
                                <Icon size={17} />
                              </span>
                              <span>
                                <strong>{operation.label}</strong>
                                <small>
                                  {operation.connection === "scripted-model"
                                    ? "Scripted model"
                                    : operation.connection ===
                                        "snowflake-fixture"
                                      ? "Snowflake · fixture"
                                      : "Azure Functions · fixture"}
                                </small>
                              </span>
                              <Plus size={14} />
                            </button>
                            {item.status === "draft" && (
                              <Button
                                size="sm"
                                variant="outline"
                                disabled={!!busy || !canAuthor}
                                onClick={() =>
                                  void work("Approving", async () => {
                                    await api(
                                      `/operations/${operation.id}/approve`,
                                      "POST",
                                      {},
                                    );
                                    setCatalog(
                                      await api<CatalogItem[]>("/catalog"),
                                    );
                                    setNotice(
                                      "Synthetic endpoint approved for this workspace.",
                                    );
                                  })
                                }
                              >
                                Approve fixture
                              </Button>
                            )}
                          </div>
                        );
                      })}
                    {catalog.every(
                      (c) =>
                        !(c.operation.label + " " + c.operation.connection)
                          .toLowerCase()
                          .includes(search.toLowerCase()),
                    ) && (
                      <p className="empty-copy">
                        No matching steps. Clear the search to see the catalog.
                      </p>
                    )}
                  </div>
                  <p className="section-label">FLOW CONTROL</p>
                  <button
                    className="utility-step"
                    disabled={!!busy || !canAuthor}
                    onClick={() => add(undefined, "condition")}
                  >
                    <GitBranch size={18} />
                    <span>Condition</span>
                    <Plus size={14} />
                  </button>
                  <button
                    className="utility-step"
                    disabled={!!busy || !canAuthor}
                    onClick={() => add(undefined, "publish")}
                  >
                    <FileCheck2 size={18} />
                    <span>Save result</span>
                    <Plus size={14} />
                  </button>
                  <Button
                    variant="outline"
                    className="register-button"
                    size="sm"
                    ref={registerTrigger}
                    disabled={!!busy || !canAuthor}
                    onClick={() => setRegisterOpen(true)}
                  >
                    <Plus size={15} /> Register endpoint
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={!!busy || !canAuthor}
                    onClick={() => add(undefined, "review")}
                  >
                    <ShieldCheck size={15} /> Review
                  </Button>
                  <div className="library-note">
                    <ShieldCheck size={18} />
                    <p>
                      Every operation has an input contract, a response
                      contract, and a local fixture.
                    </p>
                  </div>
                </aside>
                <section
                  className="canvas-panel"
                  aria-label="Visual workflow editor"
                >
                  <div className="canvas-toolbar">
                    <div>
                      <span className="canvas-dot" />
                      <strong>{spec.nodes.length} steps</strong>
                      <span>·</span>
                      <span>{spec.edges.length} connections</span>
                    </div>
                    <div>
                      <Button
                        variant="ghost"
                        size="sm"
                        aria-label="Undo last edit"
                        disabled={!undo.length || !!busy}
                        onClick={() => {
                          const previous = undo.at(-1)!;
                          setDraft({ ...draft!, spec: previous });
                          setUndo(undo.slice(0, -1));
                          if (!previous.nodes.some((n) => n.id === selected))
                            setSelected(previous.nodes[0].id);
                          setError("");
                          setDirty(true);
                          setRelease(null);
                          setIssues([]);
                        }}
                      >
                        <Undo2 size={15} />
                      </Button>
                      <Button
                        variant="ghost"
                        size="sm"
                        disabled={!!busy}
                        onClick={() => void work("Checking", check)}
                      >
                        <CheckCheck size={15} /> Check workflow
                      </Button>
                    </div>
                  </div>
                  <div className="flow-canvas">
                    <ReactFlow
                      nodes={nodes}
                      edges={edges}
                      nodeTypes={nodeTypes}
                      onNodeClick={(_, n) => setSelected(n.id)}
                      onNodesChange={(changes) =>
                        changes.forEach((change) => {
                          if (change.type === "select" && change.selected)
                            setSelected(change.id);
                          if (change.type === "position" && change.position) {
                            if (change.dragging) {
                              setDragPositions((old) => ({
                                ...old,
                                [change.id]: change.position!,
                              }));
                            } else {
                              edit((copy) => {
                                const n = copy.nodes.find(
                                  (s) => s.id === change.id,
                                );
                                if (n) n.position = change.position!;
                              });
                              setDragPositions({});
                            }
                          }
                        })
                      }
                      onConnect={connect}
                      onEdgesDelete={(deleted) =>
                        edit((copy) => {
                          copy.edges = copy.edges.filter(
                            (e) =>
                              !deleted.some(
                                (d) =>
                                  d.id === `${e.source}-${e.port}-${e.target}`,
                              ),
                          );
                        })
                      }
                      onNodesDelete={(deleted) =>
                        edit((copy) => {
                          const ids = new Set(deleted.map((n) => n.id));
                          copy.nodes = copy.nodes.filter((n) => !ids.has(n.id));
                          copy.edges = copy.edges.filter(
                            (e) => !ids.has(e.source) && !ids.has(e.target),
                          );
                        })
                      }
                      fitView
                      fitViewOptions={{ padding: 0.12 }}
                      minZoom={0.35}
                      maxZoom={1.5}
                      nodesDraggable={!busy}
                      nodesConnectable={!busy}
                      deleteKeyCode={null}
                      ariaLabelConfig={{
                        "controls.zoomIn.ariaLabel": "Zoom in",
                        "controls.zoomOut.ariaLabel": "Zoom out",
                        "controls.fitView.ariaLabel": "Fit workflow to canvas",
                      }}
                    >
                      <Background
                        variant={BackgroundVariant.Dots}
                        gap={22}
                        size={1}
                        color="#cad8d1"
                      />
                      <Controls showInteractive={false} />
                    </ReactFlow>
                  </div>
                  <div className="canvas-footer">
                    <span>
                      <span className="legend-dot source" /> Synthetic source
                    </span>
                    <span>
                      <span className="legend-dot ai" /> AI draft
                    </span>
                    <span>
                      <span className="legend-dot result" /> Saved result
                    </span>
                  </div>
                </section>
                <aside
                  className="inspector-panel"
                  aria-label="Step configuration"
                >
                  <div className="panel-heading">
                    <div>
                      <span className="eyebrow">STEP INSPECTOR</span>
                      <h2>{step ? step.label : "Select a step"}</h2>
                    </div>
                    <Braces size={17} />
                  </div>
                  {step ? (
                    <Tabs defaultValue="configure" key={selected}>
                      <TabsList className="inspector-tabs">
                        <TabsTrigger value="configure">Configure</TabsTrigger>
                        <TabsTrigger value="contract">Contract</TabsTrigger>
                      </TabsList>
                      <TabsContent value="configure">
                        <div className="inspector-body">
                          <Field label="Step name">
                            <Input
                              aria-label="Step name"
                              value={step.label}
                              onChange={(e) =>
                                updateNode({ label: e.target.value })
                              }
                            />
                          </Field>
                          <div className="meta-row">
                            <span>Step ID</span>
                            <code>{step.id}</code>
                          </div>
                          {op && (
                            <p className="operation-description">
                              {op.description}
                            </p>
                          )}
                          {step.kind === "review" && step.review && (
                            <>
                              <p className="section-description">
                                One independent reviewer. Approval continues to
                                the exact saved result; rejection ends the run.
                              </p>
                              <Button
                                variant="outline"
                                size="sm"
                                disabled={!!busy || !canAuthor}
                                onClick={() => {
                                  const target = spec.nodes.find(
                                    (n) => n.kind === "publish",
                                  );
                                  if (target)
                                    updateNode({
                                      bindings: structuredClone(
                                        target.bindings,
                                      ),
                                    });
                                }}
                              >
                                Copy saved result fields
                              </Button>
                              <Field
                                label="Review expiry (seconds)"
                                htmlFor="review-expiry"
                              >
                                <Input
                                  id="review-expiry"
                                  type="number"
                                  min={60}
                                  max={86400}
                                  value={step.review.expires_after_seconds}
                                  onChange={(event) =>
                                    updateNode({
                                      review: {
                                        ...step.review!,
                                        expires_after_seconds: Number(
                                          event.target.value,
                                        ),
                                      },
                                    })
                                  }
                                />
                              </Field>
                              <Field
                                label="Evidence age limit (seconds)"
                                htmlFor="review-evidence-age"
                              >
                                <Input
                                  id="review-evidence-age"
                                  type="number"
                                  min={60}
                                  max={86400}
                                  value={step.review.evidence_max_age_seconds}
                                  onChange={(event) =>
                                    updateNode({
                                      review: {
                                        ...step.review!,
                                        evidence_max_age_seconds: Number(
                                          event.target.value,
                                        ),
                                      },
                                    })
                                  }
                                />
                              </Field>
                            </>
                          )}
                          {step.kind === "condition" && (
                            <Field label="Equals">
                              <Input
                                aria-label="Condition equals"
                                value={String(step.equals ?? "")}
                                onChange={(e) =>
                                  updateNode({ equals: e.target.value })
                                }
                              />
                            </Field>
                          )}
                          <div className="inspector-section">
                            <span className="eyebrow">INPUT MAPPING</span>
                            <p className="section-description">
                              Choose where each field comes from.
                            </p>
                            {(
                              op?.inputs.map((f) => f.name) ||
                              (step.kind === "condition"
                                ? ["value"]
                                : Object.keys(step.bindings))
                            ).map((field, fieldIndex) => (
                              <Field
                                key={
                                  ["publish", "review"].includes(step.kind)
                                    ? fieldIndex
                                    : field
                                }
                                label={
                                  ["publish", "review"].includes(step.kind)
                                    ? "Result field"
                                    : field
                                }
                              >
                                {["publish", "review"].includes(step.kind) && (
                                  <div className="result-mapping-name">
                                    <Input
                                      aria-label={`Result field name ${field}`}
                                      value={field}
                                      maxLength={64}
                                      onChange={(event) => {
                                        const name = event.target.value;
                                        if (
                                          name !== field &&
                                          name in step.bindings
                                        ) {
                                          setError(
                                            "Result field names must be unique.",
                                          );
                                          return;
                                        }
                                        updateNode({
                                          bindings: Object.fromEntries(
                                            Object.entries(step.bindings).map(
                                              ([key, value]) => [
                                                key === field ? name : key,
                                                value,
                                              ],
                                            ),
                                          ),
                                        });
                                      }}
                                    />
                                    <Button
                                      variant="ghost"
                                      size="sm"
                                      aria-label={`Remove result field ${field}`}
                                      disabled={!!busy}
                                      onClick={() =>
                                        updateNode({
                                          bindings: Object.fromEntries(
                                            Object.entries(
                                              step.bindings,
                                            ).filter(([key]) => key !== field),
                                          ),
                                        })
                                      }
                                    >
                                      <X size={14} />
                                    </Button>
                                  </div>
                                )}
                                <Choice
                                  label={`Map ${field}`}
                                  value={
                                    step.bindings[field]
                                      ? [
                                          step.bindings[field].source,
                                          step.bindings[field].field,
                                          ...(step.bindings[field].path || []),
                                        ].join("|")
                                      : ""
                                  }
                                  items={sourceOptions}
                                  onChange={(value) => bind(field, value)}
                                />
                              </Field>
                            ))}
                            {["publish", "review"].includes(step.kind) && (
                              <Button
                                variant="outline"
                                size="sm"
                                disabled={
                                  !!busy ||
                                  Object.keys(step.bindings).length >= 12
                                }
                                onClick={() => {
                                  let suffix =
                                    Object.keys(step.bindings).length + 1;
                                  while (`field_${suffix}` in step.bindings)
                                    suffix++;
                                  updateNode({
                                    bindings: {
                                      ...step.bindings,
                                      [`field_${suffix}`]: {
                                        source: "input",
                                        field: spec.inputs[0]?.name || "value",
                                      },
                                    },
                                  });
                                }}
                              >
                                <Plus size={14} /> Add result field
                              </Button>
                            )}
                          </div>
                          {issues
                            .filter((i) => i.node_id === selected)
                            .map((i, index) => (
                              <div className="inline-error" key={index}>
                                <CircleHelp size={14} />
                                <p>
                                  {i.field && <strong>{i.field}: </strong>}
                                  {i.message}
                                </p>
                              </div>
                            ))}
                          <div className="guardrail-note">
                            <ShieldCheck size={16} />
                            <div>
                              <strong>Checked again at execution</strong>
                              <p>
                                {op?.connection === "scripted-model"
                                  ? "Draft output can be saved as an annotation. It cannot change source facts or make authorization decisions."
                                  : "Only approved operations and declared fields can run. Data stays within this synthetic workspace."}
                              </p>
                            </div>
                          </div>
                          <div className="inspector-section">
                            <span className="eyebrow">CONNECTIONS</span>
                            <p className="section-description">
                              Connect steps without dragging.
                            </p>
                            <Field label="From">
                              <Choice
                                label="Connection from"
                                value={connectionFrom}
                                onChange={(value) => {
                                  setConnectionFrom(value);
                                  setConnectionPort(
                                    spec.nodes.find((n) => n.id === value)
                                      ?.kind === "condition"
                                      ? "yes"
                                      : spec.nodes.find((n) => n.id === value)
                                            ?.kind === "review"
                                        ? "approved"
                                        : "next",
                                  );
                                }}
                                items={spec.nodes
                                  .filter((n) => n.kind !== "publish")
                                  .map((n) => ({
                                    value: n.id,
                                    label: n.label,
                                  }))}
                              />
                            </Field>
                            <Field label="Exit">
                              <Choice
                                label="Connection exit"
                                value={connectionPort}
                                onChange={setConnectionPort}
                                items={
                                  spec.nodes.find(
                                    (n) => n.id === connectionFrom,
                                  )?.kind === "condition"
                                    ? [
                                        { value: "yes", label: "Yes" },
                                        { value: "no", label: "No" },
                                      ]
                                    : spec.nodes.find(
                                          (n) => n.id === connectionFrom,
                                        )?.kind === "review"
                                      ? [
                                          {
                                            value: "approved",
                                            label:
                                              "Approved (rejection ends run)",
                                          },
                                        ]
                                      : [{ value: "next", label: "Next" }]
                                }
                              />
                            </Field>
                            <Field label="To">
                              <Choice
                                label="Connection to"
                                value={connectionTo}
                                onChange={setConnectionTo}
                                items={spec.nodes
                                  .filter((n) => n.id !== connectionFrom)
                                  .map((n) => ({
                                    value: n.id,
                                    label: n.label,
                                  }))}
                              />
                            </Field>
                            <Button
                              variant="outline"
                              size="sm"
                              disabled={
                                !connectionFrom || !connectionTo || !!busy
                              }
                              onClick={() =>
                                connect({
                                  source: connectionFrom,
                                  target: connectionTo,
                                  sourceHandle: connectionPort,
                                  targetHandle: null,
                                })
                              }
                            >
                              <Plus size={14} /> Connect steps
                            </Button>
                            {spec.edges
                              .filter(
                                (e) =>
                                  e.source === selected ||
                                  e.target === selected,
                              )
                              .map((e) => (
                                <div
                                  className="edge-row"
                                  key={`${e.source}${e.target}`}
                                >
                                  <code>
                                    {e.source} → {e.target}
                                  </code>
                                  <button
                                    aria-label={`Remove connection ${e.source} to ${e.target}`}
                                    onClick={() =>
                                      edit((copy) => {
                                        copy.edges = copy.edges.filter(
                                          (x) =>
                                            x !== e &&
                                            !(
                                              x.source === e.source &&
                                              x.target === e.target &&
                                              x.port === e.port
                                            ),
                                        );
                                      })
                                    }
                                  >
                                    <X size={13} />
                                  </button>
                                </div>
                              ))}
                          </div>
                          <Button
                            variant="ghost"
                            size="sm"
                            className="delete-step"
                            disabled={spec.nodes.length < 2 || !!busy}
                            onClick={() => {
                              edit((copy) => {
                                copy.nodes = copy.nodes.filter(
                                  (n) => n.id !== selected,
                                );
                                copy.edges = copy.edges.filter(
                                  (e) =>
                                    e.source !== selected &&
                                    e.target !== selected,
                                );
                              });
                              setSelected(
                                spec.nodes.find((n) => n.id !== selected)?.id ||
                                  "",
                              );
                            }}
                          >
                            <Trash2 size={14} /> Remove step
                          </Button>
                        </div>
                      </TabsContent>
                      <TabsContent value="contract">
                        <div className="inspector-body">
                          <p className="section-description">
                            {op
                              ? "Declared request and response shapes. No source endpoint is contacted."
                              : "This step uses mapped values from preceding steps."}
                          </p>
                          {op ? (
                            <>
                              <p className="section-label">REQUEST</p>
                              <pre className="code-block">
                                {pretty(
                                  catalog.find((c) => c.operation.id === op.id)
                                    ?.request_schema,
                                )}
                              </pre>
                              <p className="section-label">RESPONSE</p>
                              <pre className="code-block">
                                {pretty(
                                  catalog.find((c) => c.operation.id === op.id)
                                    ?.response_schema,
                                )}
                              </pre>
                              <p className="section-label">EXAMPLE RESPONSE</p>
                              <pre className="code-block">
                                {pretty(op.fixture_response)}
                              </pre>
                            </>
                          ) : (
                            <pre className="code-block">
                              {pretty(step.bindings)}
                            </pre>
                          )}
                        </div>
                      </TabsContent>
                    </Tabs>
                  ) : (
                    <p className="empty-copy">
                      Choose a node on the canvas to configure its inputs.
                    </p>
                  )}
                </aside>
              </div>
              <section className="run-area">
                <div className="run-setup">
                  <div>
                    <span className="eyebrow">LOCAL TEST RUN</span>
                    <h2>Follow the evidence</h2>
                    <Button
                      variant="outline"
                      disabled={
                        !!busy || !identity.permissions.includes("submit")
                      }
                      onClick={() =>
                        void work("Submitting", () => execute(true))
                      }
                    >
                      <Clock3 size={16} /> Queue durable run
                    </Button>
                    <p>
                      Use the same published workflow for a happy path, an
                      alternate branch, or a blocked run.
                    </p>
                  </div>
                  <div className="run-inputs">
                    {spec.id === "service-brief" ||
                    "case_id" in spec.example_input ? (
                      <Choice
                        label="Demo scenario"
                        value={scenario}
                        onChange={(value) => {
                          setScenario(value);
                          setRunInput(pretty({ case_id: value }));
                        }}
                        items={[
                          {
                            value: "CASE-1042",
                            label: "Urgent case · AI draft",
                          },
                          {
                            value: "CASE-1043",
                            label: "Routine case · direct result",
                          },
                          {
                            value: "CASE-STALE",
                            label: "Stale case · safely blocked",
                          },
                        ]}
                      />
                    ) : (
                      <Button
                        variant="outline"
                        disabled={!!busy}
                        onClick={() => setRunInput(pretty(spec.example_input))}
                      >
                        Use example inputs
                      </Button>
                    )}
                    <Textarea
                      aria-label="Run inputs"
                      className="resize-none run-json"
                      value={runInput}
                      onChange={(e) => {
                        setRunInput(e.target.value);
                      }}
                      rows={3}
                    />
                  </div>
                </div>
                {issues.length > 0 && (
                  <div className="validation-summary">
                    <strong>
                      {issues.length} workflow issue
                      {issues.length === 1 ? "" : "s"}
                    </strong>
                    {issues.map((i, index) => (
                      <button
                        key={index}
                        onClick={() => i.node_id && setSelected(i.node_id)}
                      >
                        {i.node_id && <code>{i.node_id}</code>} {i.message}
                      </button>
                    ))}
                  </div>
                )}
                {run ? (
                  <RunInspector
                    run={run}
                    refresh={() =>
                      void work("Refreshing run", async () => {
                        setRun(await api<Run>(`/runs/${run.id}`));
                      })
                    }
                    receipt={receipt}
                    busy={busy}
                    inspect={(id) =>
                      void work("Inspecting", () => inspect(run.id, id))
                    }
                  />
                ) : (
                  <div className="run-empty">
                    <span className="run-empty-icon">
                      <FileText size={24} />
                    </span>
                    <div>
                      <strong>Your first run starts here</strong>
                      <p>
                        Publish and run the workflow. Its saved result, path,
                        and evidence will appear here.
                      </p>
                    </div>
                    <ArrowDown size={19} />
                  </div>
                )}
              </section>
            </>
          ) : view === "history" ? (
            <section className="history-page">
              <div className="page-section-heading">
                <div>
                  <span className="eyebrow">SAVED LOCALLY</span>
                  <h2>Run history</h2>
                  <p>
                    Inspect a prior run without querying its sources again. Up
                    to 100 recent runs.
                  </p>
                </div>
                <Button
                  variant="outline"
                  disabled={!!busy}
                  onClick={() =>
                    void work("Refreshing", async () =>
                      setHistory(await api<Run[]>("/runs")),
                    )
                  }
                >
                  Refresh
                </Button>
              </div>
              {history.length ? (
                <div className="history-list">
                  {history.map((item) => (
                    <button
                      className="history-row"
                      key={item.id}
                      disabled={!!busy}
                      onClick={() =>
                        void work("Opening run", async () => {
                          receiptSequence.current++;
                          setReceipt(null);
                          setRun(await api<Run>(`/runs/${item.id}`));
                        })
                      }
                    >
                      <span className={`history-status ${item.status}`}>
                        {item.status === "completed" ? (
                          <CircleCheck size={18} />
                        ) : (
                          <CircleHelp size={18} />
                        )}
                      </span>
                      <span>
                        <strong>{item.workflow_name}</strong>
                        <code>{item.id}</code>
                      </span>
                      <Badge variant="outline">v{item.version}</Badge>
                      <span className="status-word">{item.status}</span>
                      <time>{utc(item.created_at)}</time>
                      <ChevronRight size={16} />
                    </button>
                  ))}
                </div>
              ) : (
                <div className="run-empty">
                  <History />
                  <div>
                    <strong>No runs yet</strong>
                    <p>Open the builder and publish your first workflow.</p>
                  </div>
                </div>
              )}
              {run && (
                <RunInspector
                  run={run}
                  refresh={() =>
                    void work("Refreshing run", async () => {
                      setRun(await api<Run>(`/runs/${run.id}`));
                    })
                  }
                  receipt={receipt}
                  busy={busy}
                  inspect={(id) =>
                    void work("Inspecting", () => inspect(run.id, id))
                  }
                />
              )}
            </section>
          ) : view === "contract" ? (
            <section className="contract-page">
              <div className="page-section-heading">
                <div>
                  <span className="eyebrow">
                    ONE WORKFLOW, TWO WAYS TO BUILD
                  </span>
                  <h2>API & Python SDK</h2>
                  <p>
                    The editor and SDK call the same local API and execute the
                    same published definition.
                  </p>
                </div>
              </div>
              <div className="contract-grid">
                <div>
                  <Field label="Workflow name">
                    <Input
                      aria-label="Workflow name"
                      readOnly={!canAuthor}
                      value={spec.name}
                      onChange={(e) =>
                        edit((copy) => {
                          copy.name = e.target.value;
                        })
                      }
                    />
                  </Field>
                  <Field
                    label="Saved workflows"
                    hint="Save your current draft before switching workflows."
                  >
                    <Choice
                      label="Saved workflows"
                      value={
                        workflows.some((w) => w.spec.id === spec.id)
                          ? spec.id
                          : ""
                      }
                      items={workflows.map((w) => ({
                        value: w.spec.id,
                        label: w.spec.name,
                      }))}
                      onChange={(id) => {
                        if (dirty) {
                          setError(
                            "Save your current draft before switching workflows.",
                          );
                          return;
                        }
                        const target = workflows.find((w) => w.spec.id === id)!;
                        setDraft(target);
                        setSelected(target.spec.nodes[0].id);
                        setUndo([]);
                        setRelease(null);
                        setRun(null);
                        setReceipt(null);
                        setIssues([]);
                        setRunInput(pretty(target.spec.example_input));
                      }}
                    />
                  </Field>
                  <h3>
                    <Braces size={18} /> Workflow inputs
                  </h3>
                  <pre className="code-block">{pretty(spec.example_input)}</pre>
                  <h3>
                    <Code2 size={18} /> Python SDK
                  </h3>
                  <pre className="code-block">{sdkSnippet(draft!, dirty)}</pre>
                  <p className="section-description">
                    Run the complete offline SDK rehearsal with{" "}
                    <code>
                      uv run --offline --frozen --extra trusted python
                      scripts/studio_demo.py
                    </code>{" "}
                    from the experiment directory.
                  </p>
                </div>
                <div>
                  <h3>
                    <Layers size={18} /> Workflow definition
                  </h3>
                  <p className="section-description">
                    Download this draft, edit it in code, and validate it
                    through <code>POST /api/validate</code>.
                  </p>
                  <Button
                    variant="outline"
                    onClick={() => {
                      const a = document.createElement("a");
                      a.href = URL.createObjectURL(
                        new Blob([pretty(spec)], { type: "application/json" }),
                      );
                      a.download = `${spec.id}.json`;
                      a.click();
                      URL.revokeObjectURL(a.href);
                    }}
                  >
                    <ArrowDown size={15} /> Export workflow JSON
                  </Button>
                  <Button
                    variant="outline"
                    ref={importTrigger}
                    disabled={!!busy || dirty || !canAuthor}
                    onClick={() => {
                      setImportOpen(true);
                      setImportPreview(null);
                      setError("");
                    }}
                  >
                    <ArrowUpRight size={15} /> Import workflow
                  </Button>
                  <Button
                    variant="outline"
                    disabled={!!busy || dirty}
                    onClick={() =>
                      void work("Exporting", async () => {
                        const bundle = await api<WorkflowBundle>(
                          `/workflows/${spec.id}/bundle`,
                        );
                        const a = document.createElement("a");
                        a.href = URL.createObjectURL(
                          new Blob([JSON.stringify(bundle)], {
                            type: "application/json",
                          }),
                        );
                        a.download = `${spec.id}.bundle.json`;
                        a.click();
                        URL.revokeObjectURL(a.href);
                        setNotice(
                          "Bundle exported with operation fixtures and saved tests.",
                        );
                      })
                    }
                  >
                    Export workflow bundle
                  </Button>
                  <p className="section-description">
                    Save your draft before importing or exporting a bundle.
                    Bundles include synthetic operations and tests; imported
                    operations require fixture approval.
                  </p>
                  <pre
                    className="code-block definition-preview"
                    tabIndex={0}
                    aria-label="Workflow definition JSON"
                  >
                    {pretty(spec)}
                  </pre>
                </div>
              </div>
            </section>
          ) : null}
          <footer className="studio-footer">
            <span>
              EVA Studio <span className="footer-separator">/</span>{" "}
              Experimental workspace
            </span>
            <span>
              <Unplug size={13} /> Synthetic data · scripted AI · no external
              actions
            </span>
          </footer>
          <Dialog
            open={importOpen}
            onOpenChange={(open) => {
              if (!busy) setImportOpen(open);
            }}
          >
            <DialogContent
              className="endpoint-dialog"
              onCloseAutoFocus={(event) => {
                event.preventDefault();
                importTrigger.current?.focus();
              }}
            >
              <DialogHeader>
                <DialogTitle>Import a workflow</DialogTitle>
                <DialogDescription>
                  Paste workflow JSON or a portable bundle. Existing workflows
                  and operation versions are preserved. New operations are
                  imported as drafts.
                </DialogDescription>
              </DialogHeader>
              <form
                noValidate
                onSubmit={(event) => {
                  event.preventDefault();
                  void work("Checking import", async () => {
                    const preview = await api<ImportPreview>(
                      "/imports/preview",
                      "POST",
                      { document: importText },
                    );
                    setImportPreview(preview);
                    if (!preview.valid)
                      throw new Error(
                        "Resolve the listed workflow issues before importing.",
                      );
                  });
                }}
              >
                <Field
                  label="Workflow or bundle JSON"
                  htmlFor="workflow-import"
                >
                  <Textarea
                    id="workflow-import"
                    ref={importInput}
                    aria-label="Workflow or bundle JSON"
                    className="resize-none"
                    rows={12}
                    value={importText}
                    disabled={!!busy}
                    aria-invalid={!!error}
                    aria-describedby={error ? "import-error" : undefined}
                    onChange={(event) => {
                      setImportText(event.target.value);
                      setImportPreview(null);
                      setError("");
                    }}
                  />
                </Field>
                {error && (
                  <p id="import-error" role="alert" className="inline-error">
                    {error}
                  </p>
                )}
                {importPreview && (
                  <div role="status">
                    <strong>{importPreview.workflow.name}</strong>
                    <p>
                      {importPreview.workflow.nodes.length} steps ·{" "}
                      {importPreview.operations.length} included operations ·{" "}
                      {importPreview.tests.length} tests
                    </p>
                    {importPreview.issues.map((issue, i) => (
                      <p key={i}>{issue.message}</p>
                    ))}
                  </div>
                )}
                <DialogFooter>
                  <Button
                    type="button"
                    variant="outline"
                    disabled={!!busy}
                    onClick={() => setImportOpen(false)}
                  >
                    Cancel
                  </Button>
                  <Button
                    type="submit"
                    variant="outline"
                    disabled={!!busy || !importText.trim()}
                  >
                    Check import
                  </Button>
                  <Button
                    type="button"
                    disabled={!!busy || !importPreview?.valid}
                    onClick={() =>
                      void work("Importing", async () => {
                        const imported = await api<Draft>("/imports", "POST", {
                          document: importText,
                        });
                        setDraft(imported);
                        setWorkflows((old) => [imported, ...old]);
                        setSelected(imported.spec.nodes[0].id);
                        setDirty(false);
                        setUndo([]);
                        setIssues([]);
                        setRelease(null);
                        setRun(null);
                        receiptSequence.current++;
                        setReceipt(null);
                        setRunInput(pretty(imported.spec.example_input));
                        setImportOpen(false);
                        setImportText("");
                        setImportPreview(null);
                        setCatalog(await api<CatalogItem[]>("/catalog"));
                        setNotice(
                          "Workflow imported. Approve its new synthetic fixtures in Builder before publishing.",
                        );
                      })
                    }
                  >
                    Import as new workflow
                  </Button>
                </DialogFooter>
              </form>
            </DialogContent>
          </Dialog>
          <Dialog open={registerOpen} onOpenChange={setRegisterOpen}>
            <DialogContent
              className="endpoint-dialog"
              onCloseAutoFocus={(event) => {
                event.preventDefault();
                registerTrigger.current?.focus();
              }}
            >
              <DialogHeader>
                <DialogTitle>Register a synthetic endpoint</DialogTitle>
                <DialogDescription>
                  Define a reusable contract and its local response. No URL,
                  credential, or external connection is needed.
                </DialogDescription>
              </DialogHeader>
              <form
                noValidate
                onSubmit={(event) => {
                  event.preventDefault();
                  void work("Registering", register);
                }}
              >
                <div className="dialog-form">
                  <Field label="Display name">
                    <Input
                      aria-label="Endpoint display name"
                      value={opName}
                      onChange={(e) => setOpName(e.target.value)}
                    />
                  </Field>
                  <Field
                    label="Operation ID"
                    hint="Lowercase identifier with a version, for example policy.lookup.v1."
                  >
                    <Input
                      aria-label="Operation ID"
                      value={opId}
                      onChange={(e) => setOpId(e.target.value)}
                    />
                  </Field>
                  <Field label="Connection contract">
                    <Choice
                      label="Endpoint connection contract"
                      value={opConnection}
                      onChange={setOpConnection}
                      items={[
                        {
                          value: "snowflake-fixture",
                          label: "Snowflake · synthetic",
                        },
                        {
                          value: "azure-function-fixture",
                          label: "Azure Functions · synthetic",
                        },
                      ]}
                    />
                  </Field>
                  <Field
                    label="Example request"
                    hint="Flat JSON object. Field types are derived from this example."
                  >
                    <Textarea
                      aria-label="Example request"
                      className="resize-none"
                      value={opInput}
                      onChange={(e) => setOpInput(e.target.value)}
                      rows={3}
                    />
                  </Field>
                  <Field label="Fixture response">
                    <Textarea
                      aria-label="Fixture response"
                      className="resize-none"
                      value={opOutput}
                      onChange={(e) => setOpOutput(e.target.value)}
                      rows={3}
                    />
                  </Field>
                  {error && (
                    <p className="inline-error" role="alert">
                      {error}
                    </p>
                  )}
                </div>
                <DialogFooter>
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() => setRegisterOpen(false)}
                  >
                    Cancel
                  </Button>
                  <Button type="submit" disabled={!!busy}>
                    {busy ? (
                      <Loader2 size={15} className="spin" />
                    ) : (
                      <Plus size={15} />
                    )}{" "}
                    Save endpoint draft
                  </Button>
                </DialogFooter>
              </form>
            </DialogContent>
          </Dialog>
        </main>
      )}
    </div>
  );
}

function RunInspector({
  run,
  refresh,
  receipt,
  inspect,
  busy,
}: {
  run: Run;
  refresh: () => void;
  receipt: Receipt | null;
  inspect: (id: string) => void;
  busy: string;
}) {
  const completed = run.steps.filter((s) => s.status === "completed");
  const active = ["queued", "running", "recovering"].includes(run.status);
  const reviewStatus = run.approval?.status;
  const decisionRecorded =
    reviewStatus === "approved" || reviewStatus === "rejected";
  return (
    <div className="run-inspector">
      <div className="run-header">
        <div>
          <span className={`run-status ${run.status}`}>
            {run.status === "completed" ? (
              <CircleCheck size={16} />
            ) : (
              <CircleHelp size={16} />
            )}{" "}
            {
              {
                completed: "Run completed",
                blocked: "Run blocked",
                queued: "Run queued",
                running: "Run running",
                recovering: "Run recovering",
                awaiting_review: "Awaiting review",
                rejected: "Review rejected",
              }[run.status]
            }
          </span>
          <code>{run.id}</code>
        </div>
        <span>
          <Clock3 size={14} /> {utc(run.created_at)}{" "}
          <span className="footer-separator">/</span> Version {run.version}
        </span>
      </div>
      {run.execution && (
        <div className="execution-details">
          <Clock3 size={22} />
          <div>
            <strong>
              Durable execution · attempt {run.execution.attempt} of{" "}
              {run.execution.max_attempts}
            </strong>
            <p>
              {active && run.execution.next_node
                ? `Next step: ${run.execution.next_node}. `
                : ""}
              This run stays in history when you leave the page.
              {active && " Restart recovery requires the same saved workspace."}
            </p>
            <Button variant="outline" disabled={!!busy} onClick={refresh}>
              Refresh run status
            </Button>
            <details>
              <summary>Execution events</summary>
              <ol>
                {run.execution.events.map((event) => (
                  <li key={event.sequence}>
                    {event.code.replaceAll("_", " ")} · {utc(event.time)}
                  </li>
                ))}
              </ol>
            </details>
          </div>
        </div>
      )}
      {run.approval && (
        <div className="execution-details">
          <ShieldCheck size={22} />
          <div>
            <strong>Review {run.approval.status}</strong>
            <p>
              {run.status === "awaiting_review"
                ? "Open Review inbox to inspect this proposal and record an independent decision. No worker is occupied while waiting."
                : decisionRecorded
                  ? "The decision remains in Review inbox. Approval does not override current permissions or evidence requirements."
                  : "The proposal and its evidence remain available in Review inbox."}
            </p>
            <code>{run.approval.review_id}</code>
          </div>
        </div>
      )}
      {run.reason && (
        <div className="blocked-reason">
          <ShieldCheck size={22} />
          <div>
            <strong>{run.reason.code.replaceAll("_", " ")}</strong>
            <p>{run.reason.message}</p>
            <p>
              {run.reason.code === "outcome_unknown"
                ? "Inspect the retained evidence before starting another run. The uncertain operation was not replayed."
                : "Correct the source condition and start a new run. This record remains unchanged."}
            </p>
          </div>
        </div>
      )}
      <div className="evidence-trail" aria-label="Executed steps">
        {completed.map((s, index) => (
          <div className="trail-item" key={s.sequence}>
            <button
              disabled={!!busy}
              className={receipt?.id === s.receipt_id ? "selected" : ""}
              onClick={() => s.receipt_id && inspect(s.receipt_id)}
            >
              <CircleCheck size={15} />
              <span>{s.label}</span>
              <ArrowUpRight size={13} />
            </button>
            {index < completed.length - 1 && <ArrowRight size={16} />}
          </div>
        ))}
        {!completed.length && (
          <span className="section-description">
            No step completed; no result or receipt was published.
          </span>
        )}
      </div>
      <div className="run-detail-grid">
        <div className="saved-result">
          <span className="eyebrow">SAVED RESULT</span>
          {run.result ? (
            <>
              <div className="result-state">
                <h3>{run.workflow_name}</h3>
                <Badge variant="outline">
                  {run.result.review === "approved"
                    ? "Review approved"
                    : "Review pending"}
                </Badge>
              </div>
              {Object.entries(run.result.fields).map(([key, value]) => (
                <div className="result-field" key={key}>
                  <div>
                    <span>{key}</span>
                    <Badge variant="secondary">
                      {run.result!.origins[key] === "ai_draft"
                        ? "AI draft"
                        : run.result!.origins[key] === "caller"
                          ? "Run input"
                          : run.result!.origins[key] === "derived"
                            ? "Derived"
                            : "Synthetic source"}
                    </Badge>
                  </div>
                  {value !== null && typeof value === "object" ? (
                    <pre className="code-block">{pretty(value)}</pre>
                  ) : (
                    <p>{String(value)}</p>
                  )}
                </div>
              ))}
              <p className="result-footnote">
                <ShieldCheck size={14} />{" "}
                {run.result.review === "approved"
                  ? "Saved after independent review."
                  : "Saved for review."}{" "}
                No message or source change was sent.
              </p>
            </>
          ) : (
            <p className="empty-copy">
              {run.status === "blocked"
                ? "A blocked run does not have a saved result."
                : run.status === "rejected"
                  ? "The reviewer rejected this proposal. No result was saved."
                  : run.status === "awaiting_review"
                    ? "The proposal is awaiting review. No result has been saved yet."
                    : "Execution has not finished. No result has been saved yet."}
            </p>
          )}
        </div>
        <div className="receipt-detail">
          <span className="eyebrow">RECEIPT INSPECTOR</span>
          {receipt ? (
            <>
              <div className="receipt-title">
                <h3>{receipt.operation_id}</h3>
                <span>
                  <ShieldCheck size={14} /> Verified
                </span>
              </div>
              <dl>
                <div>
                  <dt>Receipt</dt>
                  <dd>{receipt.id}</dd>
                </div>
                <div>
                  <dt>Invocation</dt>
                  <dd>{receipt.invocation_id}</dd>
                </div>
                <div>
                  <dt>Content digest</dt>
                  <dd>{receipt.content_digest}</dd>
                </div>
                <div>
                  <dt>Release digest</dt>
                  <dd>{receipt.release_digest}</dd>
                </div>
                <div>
                  <dt>Captured</dt>
                  <dd>{utc(receipt.captured_at)}</dd>
                </div>
              </dl>
              <details>
                <summary>Permitted output fields</summary>
                <pre className="code-block">{pretty(receipt.payload)}</pre>
              </details>
              <details>
                <summary>Input provenance</summary>
                {Object.entries(receipt.lineage).map(([field, source]) => (
                  <div className="lineage-row" key={field}>
                    <code>{field}</code>
                    <span>
                      {[
                        source.source,
                        source.field,
                        ...(source.path || []),
                      ].join(".")}
                    </span>
                    {source.receipt_id ? (
                      <button
                        disabled={!!busy}
                        onClick={() => inspect(source.receipt_id!)}
                      >
                        Trace receipt <ArrowUpRight size={12} />
                      </button>
                    ) : (
                      <span>Run input</span>
                    )}
                  </div>
                ))}
              </details>
            </>
          ) : (
            <p className="empty-copy">
              Select a completed step to inspect its receipt and field
              provenance.
            </p>
          )}
        </div>
      </div>
    </div>
  );
}

export default function App() {
  return (
    <ReactFlowProvider>
      <StudioApp />
    </ReactFlowProvider>
  );
}
