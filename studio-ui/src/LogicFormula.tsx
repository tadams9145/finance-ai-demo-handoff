import { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Textarea } from "@/components/ui/textarea";
import { LogicSelect, LogicText } from "./LogicFields";
import {
  expressionSource,
  logicAccessDenied,
  newLogicId,
  reviseExpression,
  type LogicApi,
} from "./custom-logic";
import type { LogicExpression } from "./types";

const operators = {
  add: [2, "Add"],
  sub: [2, "Subtract"],
  mul: [2, "Multiply"],
  div: [2, "Divide"],
  round: [1, "Round"],
  eq: [2, "Equal"],
  ne: [2, "Not equal"],
  lt: [2, "Less than"],
  le: [2, "At most"],
  gt: [2, "Greater than"],
  ge: [2, "At least"],
  and: [2, "All conditions"],
  or: [2, "Any condition"],
  not: [1, "Negate"],
  if: [3, "If / then / else"],
  missing: [1, "Is missing"],
  is_null: [1, "Is null"],
  coalesce: [2, "Fallback"],
  in: [2, "Is in"],
  concat: [2, "Join strings"],
  length: [1, "String length"],
  to_decimal: [1, "To decimal"],
  to_integer: [1, "To integer"],
  field: [1, "Read object field"],
  set_field: [2, "Set object field"],
  map: [2, "Map collection"],
  filter: [2, "Filter collection"],
  sum: [1, "Sum collection"],
  group_sum: [1, "Sum by currency"],
  lookup: [1, "Pinned lookup"],
  missing_ids: [2, "Missing identifiers"],
} as const;
type Operator = keyof typeof operators;
type Literal = Extract<LogicExpression, { value: unknown }>;
type Operation = {
  args: LogicExpression[];
  scale?: number;
  rounding?: "half_even" | "half_up";
  field?: string;
  table?: string;
  value_field?: string;
};
const literalTypes: Literal["type"][] = [
  "string",
  "integer",
  "decimal",
  "date",
  "boolean",
  "null",
];
const baseLiteral = (id = newLogicId("expr")): Literal => ({
  id,
  op: "literal",
  type: "integer",
  value: 0,
});

function ExpressionTree({
  expr,
  onChange,
  refs,
  tables,
  depth = 0,
}: {
  expr: LogicExpression;
  onChange: (expr: LogicExpression) => void;
  refs: string[];
  tables: string[];
  depth?: number;
}) {
  const options: [string, string][] = [
    ["ref", "Field reference"],
    ["literal", "Constant"],
  ];
  if (depth < 15)
    options.push(
      ...Object.entries(operators).map(([op, [, title]]): [string, string] => [
        op,
        title,
      ]),
    );
  if (!options.some(([key]) => key === expr.op))
    options.push([expr.op, expr.op]);
  const operation: Operation | null = "args" in expr ? expr : null;
  const update = (newFields: Partial<Operation>) => {
    if (operation)
      onChange({ ...expr, ...operation, ...newFields } as LogicExpression);
  };
  const setOperator = (op: string) => {
    const id = expr.id;
    if (op === "literal") return onChange(baseLiteral(id));
    if (op === "ref") return onChange({ id, op, name: refs[0] ?? "" });
    if (!Object.hasOwn(operators, op)) return;
    const args = Array.from(
      { length: operators[op as Operator][0] },
      (_, index) =>
        operation?.args[index] ??
        (index === 0 && !operation
          ? { ...expr, id: newLogicId("expr") }
          : baseLiteral()),
    );
    onChange({
      id,
      op,
      args,
      ...(["round", "div"].includes(op)
        ? { scale: 2, rounding: "half_even" }
        : {}),
      ...([
        "field",
        "set_field",
        "map",
        "filter",
        "group_sum",
        "missing_ids",
      ].includes(op)
        ? {
            field: ["map", "filter"].includes(op)
              ? "row"
              : op === "group_sum"
                ? "currency"
                : "field",
          }
        : {}),
      ...(op === "lookup" ? { table: tables[0] ?? "" } : {}),
      ...(op === "group_sum" ? { value_field: "amount" } : {}),
    } as LogicExpression);
  };
  return (
    <div className="logic-tree">
      <LogicSelect
        label="Expression"
        value={expr.op}
        options={options}
        onChange={setOperator}
      />
      {"name" in expr && (
        <LogicSelect
          label="Reference"
          value={expr.name}
          options={[...new Set([expr.name, ...refs])].map((name) => [
            name,
            name || "Choose a field",
          ])}
          onChange={(name) => onChange({ ...expr, name })}
        />
      )}
      {"value" in expr && (
        <>
          <LogicSelect
            label="Constant type"
            value={expr.type}
            options={literalTypes.map((type) => [type, type])}
            onChange={(next) => {
              const type = next as Literal["type"];
              const value =
                type === "boolean"
                  ? false
                  : type === "integer"
                    ? 0
                    : type === "null"
                      ? null
                      : type === "decimal"
                        ? "0.00"
                        : type === "date"
                          ? "2026-01-01"
                          : "";
              onChange({ ...expr, type, value });
            }}
          />
          {expr.type === "boolean" ? (
            <LogicSelect
              label="Constant value"
              options={[
                ["true", "True"],
                ["false", "False"],
              ]}
              value={String(expr.value)}
              onChange={(value) =>
                onChange({ ...expr, value: value === "true" })
              }
            />
          ) : (
            expr.type !== "null" && (
              <LogicText
                label="Constant value"
                type={
                  expr.type === "date"
                    ? "date"
                    : expr.type === "integer"
                      ? "number"
                      : "text"
                }
                value={String(expr.value)}
                onChange={(value) =>
                  onChange({
                    ...expr,
                    value:
                      expr.type === "integer"
                        ? value === ""
                          ? ""
                          : Number(value)
                        : value,
                  })
                }
              />
            )
          )}
        </>
      )}
      {operation && (
        <>
          {(operation.scale !== undefined ||
            operation.rounding !== undefined) && (
            <div className="logic-controls">
              <LogicSelect
                label="Decimal places"
                value={String(operation.scale)}
                options={Array.from({ length: 7 }, (_, index) => [
                  String(index),
                  String(index),
                ])}
                onChange={(scale) => update({ scale: Number(scale) })}
              />
              <LogicSelect
                label="Rounding mode"
                value={operation.rounding ?? ""}
                options={[
                  ["half_even", "Half to even"],
                  ["half_up", "Half away from zero"],
                ]}
                onChange={(rounding) =>
                  update({ rounding: rounding as Operation["rounding"] })
                }
              />
            </div>
          )}
          {operation.field !== undefined && (
            <LogicText
              label={
                ["map", "filter"].includes(expr.op)
                  ? "Item name"
                  : expr.op === "group_sum"
                    ? "Currency field"
                    : "Field name"
              }
              value={operation.field}
              onChange={(field) => update({ field })}
            />
          )}
          {operation.value_field !== undefined && (
            <LogicText
              label="Amount field"
              value={operation.value_field}
              onChange={(value_field) => update({ value_field })}
            />
          )}
          {operation.table !== undefined && (
            <LogicSelect
              label="Reference table"
              value={operation.table}
              options={[...new Set([operation.table, ...tables])].map(
                (table) => [table, table || "Choose a table"],
              )}
              onChange={(table) => update({ table })}
            />
          )}
          {operation.args.map((arg, index) => (
            <fieldset className="logic-operand" key={arg.id}>
              <legend>
                {expr.op === "if"
                  ? ["Condition", "Then", "Else"][index]
                  : `Operand ${index + 1}`}
              </legend>
              <ExpressionTree
                expr={arg}
                refs={
                  index === 1 &&
                  operation.field &&
                  ["map", "filter"].includes(expr.op)
                    ? [...refs, operation.field]
                    : refs
                }
                tables={tables}
                depth={depth + 1}
                onChange={(next) =>
                  update({
                    args: operation.args.map((old, at) =>
                      at === index ? next : old,
                    ),
                  })
                }
              />
              {["and", "or", "in", "concat"].includes(expr.op) &&
                operation.args.length > 2 && (
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() =>
                      update({
                        args: operation.args.filter((_, at) => at !== index),
                      })
                    }
                  >
                    Remove operand {index + 1}
                  </Button>
                )}
            </fieldset>
          ))}
          {["and", "or", "in", "concat"].includes(expr.op) && (
            <Button
              size="sm"
              variant="outline"
              disabled={operation.args.length >= 50}
              onClick={() =>
                update({ args: [...operation.args, baseLiteral()] })
              }
            >
              Add operand
            </Button>
          )}
        </>
      )}
    </div>
  );
}

function FormulaDialog({
  label,
  initial,
  onClose,
  onConfirm,
  api,
  refs,
  tables,
  trigger,
  onDenied,
}: {
  label: string;
  initial?: LogicExpression;
  onClose: () => void;
  onConfirm: (expr: LogicExpression) => void;
  api: LogicApi;
  refs: string[];
  tables: string[];
  trigger: HTMLButtonElement | null;
  onDenied?: () => void;
}) {
  const [expr, setExpr] = useState(() => initial ?? baseLiteral());
  const [mode, setMode] = useState<"builder" | "text">("builder");
  const [text, setText] = useState(() => ({
    source: expressionSource(expr),
    parsed: true,
  }));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const focus = useRef<HTMLHeadingElement>(null);
  const switchToBuilder = () => {
    if (mode === "text" && !text.parsed) void apply(false);
    else setMode("builder");
  };
  async function apply(commit: boolean) {
    if (busy) return;
    if (mode === "builder" || text.parsed) {
      if (commit) onConfirm(expr);
      return;
    }
    setBusy(true);
    setError("");
    try {
      const result = await api<{ expr: LogicExpression }>(
        "/logic/parse",
        "POST",
        {
          source: text.source,
          id_prefix: newLogicId("expr"),
        },
      );
      const revised = reviseExpression(expr, result.expr);
      if (commit) onConfirm(revised);
      else {
        setExpr(revised);
        setText({ ...text, parsed: true });
        setMode("builder");
      }
    } catch (reason) {
      if (logicAccessDenied(reason) && onDenied) {
        onDenied();
        return;
      }
      setError(
        reason instanceof Error ? reason.message : "Formula parsing failed.",
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <Dialog
      open
      onOpenChange={(open) => {
        if (!open && !busy) onClose();
      }}
    >
      <DialogContent
        className="logic-formula-dialog"
        onOpenAutoFocus={(event) => {
          event.preventDefault();
          focus.current?.focus();
        }}
        onCloseAutoFocus={(event) => {
          event.preventDefault();
          trigger?.focus();
        }}
      >
        <DialogHeader>
          <DialogTitle tabIndex={-1} ref={focus}>
            {label}
          </DialogTitle>
          <DialogDescription>
            Build expressions with fields, typed constants and operators.
          </DialogDescription>
        </DialogHeader>
        <div className="logic-controls">
          <Button
            variant={mode === "builder" ? "secondary" : "outline"}
            aria-pressed={mode === "builder"}
            disabled={busy || (mode === "text" && !text.source.trim())}
            onClick={switchToBuilder}
          >
            Expression builder
          </Button>
          <Button
            variant={mode === "text" ? "secondary" : "outline"}
            aria-pressed={mode === "text"}
            disabled={busy}
            onClick={() => setMode("text")}
          >
            Formula text
          </Button>
        </div>
        {mode === "builder" ? (
          <ExpressionTree
            expr={expr}
            onChange={(next) => {
              setExpr(next);
              setText({ source: expressionSource(next), parsed: true });
            }}
            refs={refs}
            tables={tables}
          />
        ) : (
          <>
            <label className="field-label" htmlFor="logic-formula-source">
              Formula
            </label>
            <Textarea
              id="logic-formula-source"
              rows={5}
              value={text.source}
              disabled={busy}
              aria-invalid={!!error}
              onChange={(event) => {
                setText({ source: event.target.value, parsed: false });
                setError("");
              }}
            />
            <p className="field-hint">
              Use field names, typed literals and explicit rounding. For
              example, 60 - age_minutes.
            </p>
            {!!refs.length && (
              <p className="field-hint">Available fields: {refs.join(", ")}</p>
            )}
          </>
        )}
        {error && (
          <p role="alert" className="inline-error">
            {error}
          </p>
        )}
        <DialogFooter>
          <Button variant="outline" disabled={busy} onClick={onClose}>
            Cancel
          </Button>
          <Button
            disabled={busy || (mode === "text" && !text.source.trim())}
            onClick={() => void apply(true)}
          >
            {busy ? "Checking formula…" : "Apply formula"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export function FormulaCell({
  label,
  value,
  onChange,
  api,
  refs,
  tables = [],
  onDenied,
}: {
  label: string;
  value?: LogicExpression;
  onChange: (value: LogicExpression | undefined) => void;
  api: LogicApi;
  refs: string[];
  tables?: string[];
  onDenied?: () => void;
}) {
  const [open, setOpen] = useState(false);
  const trigger = useRef<HTMLButtonElement>(null);
  return (
    <div className="logic-cell">
      <span className="field-label">{label}</span>
      <code>{value ? expressionSource(value) : "No formula"}</code>
      <div className="logic-controls">
        <Button
          ref={trigger}
          size="sm"
          variant="outline"
          aria-label={`Edit ${label}`}
          onClick={() => setOpen(true)}
        >
          {value ? "Edit formula" : "Set formula"}
        </Button>
        {value && (
          <Button
            size="sm"
            variant="ghost"
            aria-label={`Clear ${label}`}
            onClick={() => {
              onChange(undefined);
              trigger.current?.focus();
            }}
          >
            Clear
          </Button>
        )}
      </div>
      {open && (
        <FormulaDialog
          label={label}
          initial={value}
          onClose={() => setOpen(false)}
          onConfirm={(expr) => {
            onChange(expr);
            setOpen(false);
          }}
          api={api}
          refs={refs}
          tables={tables}
          trigger={trigger.current}
          onDenied={onDenied}
        />
      )}
    </div>
  );
}
