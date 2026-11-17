import { emptyLogic, newLogicId } from "./custom-logic";
import type { LogicDefinition, LogicExpression } from "./types";

function ref(name: string): LogicExpression {
  return { id: newLogicId("expr"), op: "ref", name };
}

function literal(value: string | number): LogicExpression {
  return {
    id: newLogicId("expr"),
    op: "literal",
    type: typeof value === "number" ? "integer" : "string",
    value,
  };
}

function expr(
  op: Extract<LogicExpression, { args: LogicExpression[] }>["op"],
  ...args: LogicExpression[]
): LogicExpression {
  return { id: newLogicId("expr"), op, args } as LogicExpression;
}

export function supportLogic(): LogicDefinition {
  const tier = (name: string) =>
    expr("eq", ref("contract_tier"), literal(name));
  const hasTier = () => expr("not", expr("is_null", ref("contract_tier")));
  const severity = (name: string) => expr("eq", ref("severity"), literal(name));
  const row = (
    id: string,
    when: LogicExpression,
    queue: string,
    reason: string,
  ) => ({
    id,
    when,
    outputs: { queue: literal(queue), reason: literal(reason) },
  });
  const output = (
    id: string,
    age_minutes: number,
    remaining_minutes: number,
    contract_tier: string | null,
    queue: string,
    reason: string,
    level = "normal",
  ) => ({
    id,
    inputs: { age_minutes, severity: level, contract_tier },
    expect: {
      kind: "output" as const,
      outputs: { remaining_minutes, queue, reason },
    },
  });
  return {
    ...emptyLogic(),
    id: "choose-support-queue",
    label: "Choose support queue",
    description: "Fictional ticket routing for synthetic support examples.",
    inputs: [
      { name: "age_minutes", type: "integer" },
      { name: "severity", type: "string", enum: ["normal", "critical"] },
      { name: "contract_tier", type: "string", nullable: true },
    ],
    output_fields: [
      { name: "remaining_minutes", type: "integer" },
      { name: "queue", type: "string" },
      { name: "reason", type: "string" },
    ],
    constraints: { age_minutes: { minimum: 0 } },
    derived: [
      {
        id: "remaining",
        name: "remaining_minutes",
        expr: expr("sub", literal(60), ref("age_minutes")),
      },
    ],
    table: {
      rows: [
        row(
          "missing-tier",
          expr("is_null", ref("contract_tier")),
          "needs_information",
          "missing_contract_tier",
        ),
        row(
          "critical",
          expr(
            "and",
            hasTier(),
            expr(
              "in",
              ref("contract_tier"),
              literal("standard"),
              literal("premium"),
            ),
            severity("critical"),
          ),
          "urgent",
          "critical_severity",
        ),
        row(
          "premium",
          expr("and", hasTier(), tier("premium"), severity("normal")),
          "urgent",
          "premium_tier",
        ),
        row(
          "elapsed",
          expr(
            "and",
            hasTier(),
            tier("standard"),
            severity("normal"),
            expr("le", ref("remaining_minutes"), literal(0)),
          ),
          "urgent",
          "target_elapsed",
        ),
        row(
          "within",
          expr(
            "and",
            hasTier(),
            tier("standard"),
            severity("normal"),
            expr("gt", ref("remaining_minutes"), literal(0)),
          ),
          "standard",
          "within_target",
        ),
      ],
      otherwise: {
        queue: literal("manual_review"),
        reason: literal("unknown_contract_tier"),
      },
    },
    outputs: { remaining_minutes: ref("remaining_minutes") },
    cases: [
      output("age-zero", 0, 60, "standard", "standard", "within_target"),
      output("age-fifty", 50, 10, "standard", "standard", "within_target"),
      output("age-fifty-nine", 59, 1, "standard", "standard", "within_target"),
      output("age-sixty", 60, 0, "standard", "urgent", "target_elapsed"),
      output("age-sixty-one", 61, -1, "standard", "urgent", "target_elapsed"),
      output("premium-normal", 5, 55, "premium", "urgent", "premium_tier"),
      output(
        "standard-critical",
        5,
        55,
        "standard",
        "urgent",
        "critical_severity",
        "critical",
      ),
      output(
        "unknown-tier",
        5,
        55,
        "partner",
        "manual_review",
        "unknown_contract_tier",
      ),
      output(
        "null-tier",
        5,
        55,
        null,
        "needs_information",
        "missing_contract_tier",
      ),
      {
        id: "negative-age",
        inputs: {
          age_minutes: -1,
          severity: "normal",
          contract_tier: "standard",
        },
        expect: {
          kind: "input_error",
          code: "invalid_input",
          field: "age_minutes",
        },
      },
      {
        id: "absent-tier",
        inputs: { age_minutes: 5, severity: "normal" },
        expect: {
          kind: "input_error",
          code: "missing_required",
          field: "contract_tier",
        },
      },
    ],
  };
}

export function divisionLogic(): LogicDefinition {
  return {
    ...emptyLogic(),
    id: "division-probe",
    label: "Division probe",
    description:
      "Synthetic exact decimal division with an expected zero-denominator failure.",
    inputs: ["numerator", "denominator"].map((name) => ({
      name,
      type: "string",
      format: "decimal",
    })),
    output_fields: [{ name: "quotient", type: "string", format: "decimal" }],
    outputs: {
      quotient: {
        ...expr("div", ref("numerator"), ref("denominator")),
        id: "quotient",
        scale: 2,
        rounding: "half_even",
      } as LogicExpression,
    },
    cases: [
      {
        id: "half",
        inputs: { numerator: "1.00", denominator: "2.00" },
        expect: { kind: "output", outputs: { quotient: "0.50" } },
      },
      {
        id: "zero",
        inputs: { numerator: "1.00", denominator: "0.00" },
        expect: {
          kind: "evaluation_error",
          code: "divide_by_zero",
          clause_id: "quotient",
        },
      },
    ],
  };
}
