import type { FrozenLogicComparison } from "./frozen-logic-comparison";
import { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { LogicSelect, LogicText, LogicValues } from "./LogicFields";
import {
  focusAfterRemoval,
  logicValues,
  newLogicId,
  sameLogicValue,
  type LogicBatch,
  type LogicExplanation,
  type LogicIssue,
  type Evaluation,
} from "./custom-logic";
import type {
  JsonValue,
  LogicCase,
  LogicDefinition,
  LogicFrozen,
} from "./types";

export function LogicValueDisplay({ value }: { value: JsonValue }) {
  if (Array.isArray(value))
    return value.length ? (
      <ol className="logic-value-list">
        {value.map((item, index) => (
          <li key={index}>
            <LogicValueDisplay value={item} />
          </li>
        ))}
      </ol>
    ) : (
      <span>Empty list</span>
    );
  if (value && typeof value === "object")
    return Object.keys(value).length ? (
      <dl className="logic-value-list">
        {Object.entries(value).map(([name, item]) => (
          <div key={name}>
            <dt>{name}</dt>
            <dd>
              <LogicValueDisplay value={item} />
            </dd>
          </div>
        ))}
      </dl>
    ) : (
      <span>Empty record</span>
    );
  return (
    <code>
      {value === null ? "null" : value === "" ? "Empty string" : String(value)}
    </code>
  );
}

export function LogicExplanationView({
  explanation,
}: {
  explanation: LogicExplanation;
}) {
  return (
    <div className="logic-subgroup">
      {explanation.selected_row && (
        <p>
          Selected row{" "}
          <code>
            {explanation.selected_row === "otherwise"
              ? "Otherwise"
              : explanation.selected_row}
          </code>
        </p>
      )}
      {explanation.entries.length > 0 && (
        <ol className="logic-clause-list">
          {explanation.entries.map((entry, index) => (
            <li key={index}>
              <LogicValueDisplay value={entry} />
            </li>
          ))}
        </ol>
      )}
      {explanation.truncated && <p>Explanation detail was truncated.</p>}
    </div>
  );
}

function Outcome({ result }: { result: LogicCase["expect"] | Evaluation }) {
  return result.kind === "output" ? (
    <LogicValueDisplay value={result.outputs} />
  ) : (
    <p>
      {result.code} {result.field && <code>{result.field}</code>}{" "}
      {result.clause_id && <code>{result.clause_id}</code>}
    </p>
  );
}

export function LogicIssues({ issues }: { issues: LogicIssue[] }) {
  return (
    !!issues.length && (
      <ul className="logic-value-list">
        {issues.map((issue, index) => (
          <li key={index}>
            {issue.message}{" "}
            <code>
              {[issue.code, issue.field, issue.clause_id]
                .filter(Boolean)
                .join(" · ")}
            </code>
          </li>
        ))}
      </ul>
    )
  );
}

export function LogicBatchResults({
  batch,
  title,
  qualification = false,
}: {
  batch: Omit<LogicBatch, "revision" | "digest" | "evaluator"> &
    Partial<Pick<LogicBatch, "revision" | "evaluator">>;
  title: string;
  qualification?: boolean;
}) {
  return (
    <section className="logic-subgroup">
      <h3>{title}</h3>
      <p role="status">
        {qualification
          ? batch.passed
            ? "All expected examples passed."
            : "Some expected examples failed."
          : "Evaluation complete."}{" "}
        {batch.revision !== undefined && (
          <>
            {" "}
            Revision {batch.revision} · {batch.evaluator}
          </>
        )}
      </p>
      {qualification && (
        <>
          <dl className="logic-value-list">
            <div>
              <dt>Covered rows</dt>
              <dd>{batch.coverage.rows.join(", ") || "None"}</dd>
            </div>
            <div>
              <dt>Otherwise</dt>
              <dd>
                {batch.analysis.otherwise_reachable === false
                  ? "Unreachable"
                  : batch.coverage.otherwise
                    ? "Covered"
                    : "Uncovered"}
              </dd>
            </div>
            <div>
              <dt>Decision analysis</dt>
              <dd>
                {batch.analysis.status} · {batch.analysis.analyzer}
              </dd>
            </div>
          </dl>
          <LogicIssues issues={batch.analysis.issues} />
        </>
      )}
      {batch.cases.map(({ id, passed, expect, actual }) => (
        <details
          className="logic-card"
          key={id}
          open={batch.cases.length === 1 || undefined}
        >
          <summary>
            {id}
            {qualification ? (passed ? " · Passed" : " · Failed") : ""}
          </summary>
          <div className={qualification ? "logic-columns" : undefined}>
            {qualification && (
              <div>
                <h4>Expected</h4>
                <Outcome result={expect} />
              </div>
            )}
            <div>
              <h4>Actual</h4>
              <Outcome result={actual} />
            </div>
          </div>
          {actual.explanation && (
            <LogicExplanationView explanation={actual.explanation} />
          )}
        </details>
      ))}
    </section>
  );
}

export function LogicExamplesEditor({
  definition,
  onChange,
  baseline,
  savedCases,
  reasons,
  onReasons,
}: {
  definition: LogicDefinition;
  onChange: (definition: LogicDefinition) => void;
  baseline?: LogicFrozen;
  savedCases: LogicCase[];
  reasons: Record<string, string>;
  onReasons: (reasons: Record<string, string>) => void;
}) {
  const inherited = baseline?.definition.cases ?? [];
  const addExample = useRef<HTMLButtonElement>(null);
  const edit = (id: string, next: Partial<LogicCase>) =>
    onChange({
      ...definition,
      cases: definition.cases.map((item) =>
        item.id === id ? { ...item, ...next } : item,
      ),
    });
  const reason = (id: string) => (
    <LogicText
      label={`Reason for changing ${id}`}
      value={reasons[id] ?? ""}
      onChange={(value) => onReasons({ ...reasons, [id]: value })}
    />
  );
  return (
    <section className="logic-subgroup">
      <h3>Independent examples</h3>
      <p className="field-hint">
        Enter expected outcomes before evaluation. Cover every reachable
        decision row and Otherwise.
      </p>
      {definition.cases.map((item) => {
        const original = inherited.find((sample) => sample.id === item.id);
        const previous =
          savedCases.find((sample) => sample.id === item.id) ?? original;
        return (
          <details className="logic-card" data-logic-example key={item.id}>
            <summary>
              {item.id} <small>{item.expect.kind.replaceAll("_", " ")}</small>
            </summary>
            <div className="logic-columns">
              <fieldset className="logic-subgroup">
                <legend>Inputs</legend>
                <LogicValues
                  fields={definition.inputs}
                  values={item.inputs}
                  allowAbsent
                  onChange={(inputs) => edit(item.id, { inputs })}
                />
              </fieldset>
              <fieldset className="logic-subgroup">
                <legend>Expected outcome</legend>
                <LogicSelect
                  label="Expected outcome kind"
                  value={item.expect.kind}
                  options={[
                    ["output", "Output"],
                    ["input_error", "Input error"],
                    ["evaluation_error", "Evaluation error"],
                  ]}
                  onChange={(kind) =>
                    edit(item.id, {
                      expect:
                        kind === "output"
                          ? {
                              kind,
                              outputs: logicValues(definition.output_fields),
                            }
                          : {
                              kind: kind as "input_error" | "evaluation_error",
                              code:
                                kind === "input_error"
                                  ? "invalid_input"
                                  : "divide_by_zero",
                            },
                    })
                  }
                />
                {item.expect.kind === "output" ? (
                  <LogicValues
                    fields={definition.output_fields}
                    values={item.expect.outputs}
                    onChange={(outputs) =>
                      edit(item.id, { expect: { kind: "output", outputs } })
                    }
                  />
                ) : (
                  <>
                    <LogicText
                      label="Error code"
                      value={item.expect.code}
                      onChange={(code) => {
                        if (item.expect.kind !== "output")
                          edit(item.id, { expect: { ...item.expect, code } });
                      }}
                    />
                    <LogicText
                      label="Field (optional)"
                      value={item.expect.field ?? ""}
                      onChange={(field) => {
                        if (item.expect.kind !== "output") {
                          const { field: _field, ...rest } = item.expect;
                          edit(item.id, {
                            expect: field ? { ...rest, field } : rest,
                          });
                        }
                      }}
                    />
                    <LogicText
                      label="Clause ID (optional)"
                      value={item.expect.clause_id ?? ""}
                      onChange={(clause_id) => {
                        if (item.expect.kind !== "output") {
                          const { clause_id: _clause, ...rest } = item.expect;
                          edit(item.id, {
                            expect: clause_id ? { ...rest, clause_id } : rest,
                          });
                        }
                      }}
                    />
                  </>
                )}
              </fieldset>
            </div>

            {original && !sameLogicValue(original, item) && (
              <details className="logic-card">
                <summary>Version {baseline?.version} expectation</summary>
                <Outcome result={original.expect} />
              </details>
            )}
            {previous && !sameLogicValue(previous, item) && reason(item.id)}
            <Button
              size="sm"
              variant="ghost"
              onClick={(event) => {
                focusAfterRemoval(
                  event.currentTarget,
                  "[data-logic-example]",
                  addExample.current,
                );
                onChange({
                  ...definition,
                  cases: definition.cases.filter(
                    (sample) => sample.id !== item.id,
                  ),
                });
              }}
            >
              Remove example {item.id}
            </Button>
          </details>
        );
      })}
      {savedCases
        .filter(
          (item) => !definition.cases.some((sample) => sample.id === item.id),
        )
        .map((item) => (
          <div key={item.id} className="logic-card">
            <strong>Removed example {item.id}</strong>
            <Outcome result={item.expect} />
            {reason(item.id)}
            <Button
              size="sm"
              variant="outline"
              onClick={() =>
                onChange({ ...definition, cases: [...definition.cases, item] })
              }
            >
              Restore example
            </Button>
          </div>
        ))}
      <Button
        ref={addExample}
        size="sm"
        variant="outline"
        disabled={definition.cases.length >= 100}
        onClick={() =>
          onChange({
            ...definition,
            cases: [
              ...definition.cases,
              {
                id: newLogicId("case"),
                inputs: logicValues(definition.inputs),
                expect: {
                  kind: "output",
                  outputs: logicValues(definition.output_fields),
                },
              },
            ],
          })
        }
      >
        Add example
      </Button>
    </section>
  );
}

export function LogicTryInput({
  definition,
  disabled,
  onRun,
  onEdit,
  result,
}: {
  definition: LogicDefinition;
  disabled: boolean;
  onRun: (sample: LogicCase) => void;
  onEdit: () => void;
  result: LogicBatch | null;
}) {
  const [values, setValues] = useState(() => logicValues(definition.inputs));
  return (
    <section className="logic-subgroup">
      <h3>Try a new input</h3>
      <LogicValues
        fields={definition.inputs}
        values={values}
        allowAbsent
        onChange={(next) => {
          setValues(next);
          onEdit();
        }}
      />
      <Button
        size="sm"
        variant="outline"
        disabled={disabled}
        onClick={() =>
          onRun({
            id: "trial",
            inputs: values,
            expect: {
              kind: "output",
              outputs: logicValues(definition.output_fields),
            },
          })
        }
      >
        Evaluate input
      </Button>
      {result && <LogicBatchResults batch={result} title="Trial result" />}
    </section>
  );
}

export function LogicVersionComparison({
  baseline,
  candidate,
}: {
  baseline: LogicFrozen;
  candidate: LogicDefinition;
}) {
  const ids = [
    ...new Set([
      ...baseline.definition.cases.map((item) => item.id),
      ...candidate.cases.map((item) => item.id),
    ]),
  ];
  return (
    <div className="logic-subgroup">
      <h3>Compare with version {baseline.version}</h3>
      <p>
        {sameLogicValue(
          [baseline.definition.inputs, baseline.definition.output_fields],
          [candidate.inputs, candidate.output_fields],
        )
          ? "The field declarations match. Review the behavior before adopting a different version."
          : "The field declarations have changed. Review the caller mappings before adoption."}
      </p>
      <div
        className="logic-table-scroll"
        tabIndex={0}
        role="region"
        aria-label="Example comparison"
      >
        <table className="logic-comparison">
          <thead>
            <tr>
              <th scope="col">Example</th>
              <th scope="col">Version {baseline.version} expectation</th>
              <th scope="col">Candidate expectation</th>
            </tr>
          </thead>
          <tbody>
            {ids.map((id) => {
              const previous = baseline.definition.cases.find(
                (item) => item.id === id,
              );
              const current = candidate.cases.find((item) => item.id === id);
              return (
                <tr key={id}>
                  <th scope="row">{id}</th>
                  <td>
                    {previous ? (
                      <Outcome result={previous.expect} />
                    ) : (
                      "New example"
                    )}
                  </td>
                  <td>
                    {current ? (
                      <Outcome result={current.expect} />
                    ) : (
                      "Removed example"
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function FrozenLogicComparisonResults({
  comparison,
}: {
  comparison: FrozenLogicComparison;
}) {
  const { baseline, candidate, casesDigest, results } = comparison;
  return (
    <section className="logic-subgroup" aria-label="Retained example results">
      <h3>Actual results on retained examples</h3>
      <p role="status">
        Compared {results.length}{" "}
        {results.length === 1 ? "example" : "examples"} from version{" "}
        {baseline.version}.
      </p>
      <dl className="logic-value-list">
        <div>
          <dt>Version {baseline.version} program digest</dt>
          <dd>
            <code>{baseline.digest}</code>
          </dd>
        </div>
        <div>
          <dt>Version {candidate.version} program digest</dt>
          <dd>
            <code>{candidate.digest}</code>
          </dd>
        </div>
        <div>
          <dt>Retained cases digest</dt>
          <dd>
            <code>{casesDigest}</code>
          </dd>
        </div>
      </dl>
      <div
        className="logic-table-scroll"
        tabIndex={0}
        role="region"
        aria-label="Actual results comparison"
      >
        <table className="logic-comparison">
          <thead>
            <tr>
              <th scope="col">Retained example</th>
              <th scope="col">Version {baseline.version} expectation</th>
              <th scope="col">Version {baseline.version} actual</th>
              <th scope="col">Version {candidate.version} actual</th>
            </tr>
          </thead>
          <tbody>
            {results.map(({ sample, before, after }) => (
              <tr key={sample.id}>
                <th scope="row">
                  {sample.id}
                  <details>
                    <summary>Inputs</summary>
                    <LogicValueDisplay value={sample.inputs} />
                  </details>
                </th>
                <td>
                  <Outcome result={sample.expect} />
                </td>
                <td>
                  <Outcome result={before} />
                </td>
                <td>
                  <Outcome result={after} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
