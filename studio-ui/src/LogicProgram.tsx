import { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import {
  LogicSchemaList,
  LogicText,
  LogicSelect,
  LogicValues,
  LogicWireName,
} from "./LogicFields";
import { FormulaCell } from "./LogicFormula";
import {
  canUseCommonOutput,
  canUseTableOutput,
  focusAfterRemoval,
  moveOutputToCommon,
  moveOutputToTable,
  newLogicId,
  valueDefault,
  type LogicApi,
} from "./custom-logic";
import type { FieldSpec, LogicDefinition, LogicExpression } from "./types";

type EditDefinition = (definition: LogicDefinition) => void;

function defaultExpr(field?: FieldSpec): LogicExpression {
  const id = newLogicId("expr");
  if (field?.type === "boolean")
    return { id, op: "literal", type: "boolean", value: false };
  if (field?.type === "string")
    return {
      id,
      op: "literal",
      type: field.format ?? "string",
      value: valueDefault(field) as string,
    };
  return { id, op: "literal", type: "integer", value: 0 };
}

function replaceExpression(
  map: Record<string, LogicExpression>,
  field: string,
  expr?: LogicExpression,
) {
  if (!expr)
    return Object.fromEntries(
      Object.entries(map).filter(([name]) => name !== field),
    );
  return { ...map, [field]: expr };
}

function renameKey<T>(
  record: Record<string, T>,
  previous: string,
  next: string,
) {
  return Object.fromEntries(
    Object.entries(record).map(([name, value]) => [
      name === previous ? next : name,
      value,
    ]),
  );
}

function declaredKeys<T>(record: Record<string, T>, fields: FieldSpec[]) {
  const names = new Set(fields.map((field) => field.name));
  return Object.fromEntries(
    Object.entries(record).filter(([name]) => names.has(name)),
  );
}

export function LogicFieldsEditor({
  definition,
  onChange,
}: {
  definition: LogicDefinition;
  onChange: EditDefinition;
}) {
  const editOutputs = (
    output_fields: FieldSpec[],
    outputMap: (map: LogicDefinition["outputs"]) => LogicDefinition["outputs"],
  ) => {
    const table = definition.table && {
      rows: definition.table.rows.map((row) => ({
        ...row,
        outputs: outputMap(row.outputs),
      })),
      otherwise: outputMap(definition.table.otherwise),
    };
    onChange({
      ...definition,
      output_fields,
      table,
      outputs: outputMap(definition.outputs),
    });
  };
  return (
    <div className="logic-columns">
      <LogicSchemaList
        label="Inputs"
        fields={definition.inputs}
        onChange={(inputs) => {
          const constraints = declaredKeys(
            definition.constraints,
            inputs.filter((field) => field.type === "integer"),
          );
          onChange({ ...definition, inputs, constraints });
        }}
        onRename={(previous, next) =>
          onChange({
            ...definition,
            inputs: definition.inputs.map((field) =>
              field.name === previous ? { ...field, name: next } : field,
            ),
            constraints: renameKey(definition.constraints, previous, next),
            cases: definition.cases.map((sample) => ({
              ...sample,
              inputs: renameKey(sample.inputs, previous, next),
            })),
          })
        }
        constraints={definition.constraints}
        onConstraints={(constraints) =>
          onChange({ ...definition, constraints })
        }
      />
      <LogicSchemaList
        label="Outputs"
        fields={definition.output_fields}
        onChange={(fields) =>
          editOutputs(fields, (map) => declaredKeys(map, fields))
        }
        onRename={(previous, next) =>
          editOutputs(
            definition.output_fields.map((field) =>
              field.name === previous ? { ...field, name: next } : field,
            ),
            (map) => renameKey(map, previous, next),
          )
        }
      />
    </div>
  );
}

export function LogicProgramEditor({
  definition,
  onChange,
  api,
  onDenied,
}: {
  definition: LogicDefinition;
  onChange: EditDefinition;
  api: LogicApi;
  onDenied: () => void;
}) {
  const { derived, table, outputs, output_fields } = definition;
  const [confirmRemove, setConfirmRemove] = useState(false);
  const addRow = useRef<HTMLButtonElement>(null);
  const inputs = definition.inputs.map((field) => field.name);
  const refs = [...inputs, ...derived.map((entry) => entry.name)];
  const tables = Object.keys(definition.references ?? {});
  const tableFields = output_fields.filter(
    (field) => table && !Object.hasOwn(outputs, field.name),
  );
  const updateDerived = (
    id: string,
    change: Partial<(typeof derived)[number]>,
  ) =>
    onChange({
      ...definition,
      derived: derived.map((entry) =>
        entry.id === id ? { ...entry, ...change } : entry,
      ),
    });
  const updateTable = (next: NonNullable<LogicDefinition["table"]>) =>
    onChange({ ...definition, table: next });

  return (
    <div className="logic-stack">
      <section className="logic-subgroup" aria-label="Derived values">
        <h3>Derived values</h3>
        <p className="field-hint">
          Each formula can use the inputs and derived values listed above it.
        </p>
        {derived.map((entry, index) => (
          <div className="logic-card" key={entry.id}>
            <div className="logic-controls">
              <LogicWireName
                label="Derived name"
                name={entry.name}
                isAvailable={(name) => !refs.includes(name)}
                onChange={(name) => updateDerived(entry.id, { name })}
              />
              <Button
                size="sm"
                variant="ghost"
                onClick={() =>
                  onChange({
                    ...definition,
                    derived: derived.filter((item) => item.id !== entry.id),
                  })
                }
              >
                Remove {entry.name}
              </Button>
            </div>
            <FormulaCell
              label={`Derived formula for ${entry.name}`}
              value={entry.expr}
              onChange={(expr) => {
                if (expr) updateDerived(entry.id, { expr });
              }}
              api={api}
              onDenied={onDenied}
              refs={[
                ...inputs,
                ...derived.slice(0, index).map((earlier) => earlier.name),
              ]}
              tables={tables}
            />
          </div>
        ))}
        <Button
          size="sm"
          variant="outline"
          disabled={derived.length >= 12}
          onClick={() => {
            const id = newLogicId("derived");
            onChange({
              ...definition,
              derived: [
                ...derived,
                { id, name: id.replace("-", "_"), expr: defaultExpr() },
              ],
            });
          }}
        >
          Add derived value
        </Button>
      </section>
      <section
        className="logic-subgroup"
        aria-label="Outputs and decision table"
      >
        <h3>Outputs</h3>
        {output_fields.length === 0 && (
          <p>Declare output fields in Fields to add result formulas.</p>
        )}
        {output_fields.map((field, index) => (
          <div className="logic-card" key={index}>
            {table && (
              <div className="logic-subgroup">
                <LogicSelect
                  label={`Set ${field.name} in`}
                  value={tableFields.includes(field) ? "table" : "formula"}
                  options={[
                    [
                      "formula",
                      "Common output formula",
                      !canUseCommonOutput(table, field) &&
                        tableFields.includes(field),
                    ],
                    [
                      "table",
                      "Decision table",
                      !tableFields.includes(field) &&
                        !canUseTableOutput(definition, field),
                    ],
                  ]}
                  onChange={(next) => {
                    onChange(
                      next === "formula"
                        ? moveOutputToCommon(
                            definition,
                            field,
                            defaultExpr(field),
                          )
                        : moveOutputToTable(definition, field),
                    );
                  }}
                />
                {!tableFields.includes(field) &&
                  !canUseTableOutput(definition, field) && (
                    <p className="field-hint">
                      A valid constant can move into the decision table without
                      changing a calculation or its error clause.
                    </p>
                  )}
                {tableFields.includes(field) &&
                  !canUseCommonOutput(table, field) && (
                    <p className="field-hint">
                      Use the same valid constant in each row and Otherwise
                      before making this a common output.
                    </p>
                  )}
              </div>
            )}
            {!tableFields.includes(field) && (
              <FormulaCell
                label={`Output formula for ${field.name}`}
                value={
                  Object.hasOwn(outputs, field.name)
                    ? outputs[field.name]
                    : undefined
                }
                onChange={(expr) =>
                  onChange({
                    ...definition,
                    outputs: replaceExpression(
                      outputs,
                      field.name,
                      expr ?? (table ? defaultExpr(field) : undefined),
                    ),
                  })
                }
                api={api}
                onDenied={onDenied}
                refs={refs}
                tables={tables}
              />
            )}
          </div>
        ))}
        {!table && (
          <Button
            size="sm"
            variant="outline"
            onClick={() => updateTable({ rows: [], otherwise: {} })}
          >
            Add decision table
          </Button>
        )}
        {table && (
          <>
            <h3>Decision table</h3>
            <p className="field-hint">
              Exactly one row may match. When no row matches, Otherwise supplies
              the table outputs. Row order does not set priority.
            </p>
            {table.rows.map((row, index) => (
              <details className="logic-card" data-logic-row key={row.id}>
                <summary>
                  Row {index + 1} <small>{row.id}</small>
                </summary>
                <FormulaCell
                  label={`Condition for ${row.id}`}
                  value={row.when}
                  onChange={(when) => {
                    if (when)
                      updateTable({
                        ...table,
                        rows: table.rows.map((item) =>
                          item.id === row.id ? { ...item, when } : item,
                        ),
                      });
                  }}
                  api={api}
                  onDenied={onDenied}
                  refs={refs}
                  tables={tables}
                />
                {tableFields.map((field, fieldIndex) => (
                  <FormulaCell
                    key={fieldIndex}
                    label={`${row.id} output ${field.name}`}
                    value={row.outputs[field.name]}
                    onChange={(value) =>
                      updateTable({
                        ...table,
                        rows: table.rows.map((item) =>
                          item.id === row.id
                            ? {
                                ...item,
                                outputs: replaceExpression(
                                  item.outputs,
                                  field.name,
                                  value,
                                ),
                              }
                            : item,
                        ),
                      })
                    }
                    api={api}
                    onDenied={onDenied}
                    refs={refs}
                    tables={tables}
                  />
                ))}
                <div className="logic-controls">
                  <Button
                    variant="ghost"
                    size="sm"
                    disabled={index === 0}
                    onClick={() => {
                      const rows = [...table.rows];
                      [rows[index - 1], rows[index]] = [
                        rows[index],
                        rows[index - 1],
                      ];
                      updateTable({ ...table, rows });
                    }}
                  >
                    Move row up
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={(event) => {
                      focusAfterRemoval(
                        event.currentTarget,
                        "[data-logic-row]",
                        addRow.current,
                      );
                      updateTable({
                        ...table,
                        rows: table.rows.filter((item) => item.id !== row.id),
                      });
                    }}
                  >
                    Remove row {row.id}
                  </Button>
                </div>
              </details>
            ))}
            <Button
              ref={addRow}
              variant="outline"
              size="sm"
              disabled={table.rows.length >= 50}
              onClick={() =>
                updateTable({
                  ...table,
                  rows: [
                    ...table.rows,
                    {
                      id: newLogicId("row"),
                      when: defaultExpr({ name: "condition", type: "boolean" }),
                      outputs: Object.fromEntries(
                        tableFields.map((field) => [
                          field.name,
                          defaultExpr(field),
                        ]),
                      ),
                    },
                  ],
                })
              }
            >
              Add decision row
            </Button>
            <div className="logic-card">
              <h4>Otherwise</h4>
              {tableFields.map((field, index) => (
                <FormulaCell
                  key={index}
                  label={`Otherwise output ${field.name}`}
                  value={table.otherwise[field.name]}
                  onChange={(value) =>
                    updateTable({
                      ...table,
                      otherwise: replaceExpression(
                        table.otherwise,
                        field.name,
                        value,
                      ),
                    })
                  }
                  api={api}
                  onDenied={onDenied}
                  refs={refs}
                  tables={tables}
                />
              ))}
            </div>
            {confirmRemove ? (
              <div className="logic-card">
                <p role="status">
                  Remove all decision rows? The Otherwise formulas will become
                  common outputs.
                </p>
                <div className="logic-controls">
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => setConfirmRemove(false)}
                  >
                    Keep decision rows
                  </Button>
                  <Button
                    variant="destructive"
                    size="sm"
                    onClick={() => {
                      onChange({
                        ...definition,
                        outputs: { ...table.otherwise, ...outputs },
                        table: null,
                      });
                      setConfirmRemove(false);
                    }}
                  >
                    Remove all decision rows
                  </Button>
                </div>
              </div>
            ) : (
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setConfirmRemove(true)}
              >
                Remove decision table
              </Button>
            )}
          </>
        )}
      </section>
    </div>
  );
}

export function LogicReferenceEditor({
  definition,
  onChange,
}: {
  definition: LogicDefinition;
  onChange: EditDefinition;
}) {
  const tables = definition.references ?? {};
  const addTable = useRef<HTMLButtonElement>(null);
  const updateTables = (
    references: NonNullable<LogicDefinition["references"]>,
  ) => onChange({ ...definition, references });
  return (
    <section className="logic-subgroup" aria-label="Pinned reference data">
      <h3>Pinned reference data</h3>
      <p className="field-hint">
        Lookup rows are local to this rule version. Keys must be unique. A
        lookup fails when its key is missing.
      </p>
      {Object.entries(tables).map(([name, table]) => {
        const fields = table.fields;
        const update = (revision: typeof table) =>
          updateTables({ ...tables, [name]: revision });
        return (
          <details className="logic-card" data-logic-reference key={name}>
            <summary>
              {name} <small>Revision {table.version}</small>
            </summary>
            <LogicWireName
              label="Table name"
              name={name}
              isAvailable={(next) => !Object.hasOwn(tables, next)}
              onChange={(next) => updateTables(renameKey(tables, name, next))}
            />
            <LogicText
              label="Reference revision"
              type="number"
              value={table.version}
              onChange={(version) =>
                update({ ...table, version: Number(version) })
              }
            />
            <LogicSchemaList
              label="Reference columns"
              fields={fields}
              onChange={(fields) => update({ ...table, fields })}
            />
            <LogicSelect
              label="Key column"
              value={table.key}
              options={[
                ...new Set([table.key, ...fields.map((field) => field.name)]),
              ].map((field) => [field, field])}
              onChange={(key) => update({ ...table, key })}
            />
            {table.rows.map((row, index) => (
              <fieldset className="logic-card" key={index}>
                <legend>Reference row {index + 1}</legend>
                <LogicValues
                  fields={fields}
                  values={row}
                  allowAbsent
                  onChange={(value) =>
                    update({
                      ...table,
                      rows: table.rows.map((item, at) =>
                        at === index ? value : item,
                      ),
                    })
                  }
                />
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() =>
                    update({
                      ...table,
                      rows: table.rows.filter((_, at) => at !== index),
                    })
                  }
                >
                  Remove reference row
                </Button>
              </fieldset>
            ))}
            <div className="logic-controls">
              <Button
                size="sm"
                variant="outline"
                disabled={table.rows.length >= 50}
                onClick={() =>
                  update({
                    ...table,
                    rows: [
                      ...table.rows,
                      Object.fromEntries(
                        fields.map((field) => [
                          field.name,
                          valueDefault(field),
                        ]),
                      ),
                    ],
                  })
                }
              >
                Add reference row
              </Button>
              <Button
                size="sm"
                variant="ghost"
                onClick={(event) => {
                  focusAfterRemoval(
                    event.currentTarget,
                    "[data-logic-reference]",
                    addTable.current,
                  );
                  updateTables(
                    Object.fromEntries(
                      Object.entries(tables).filter(([key]) => key !== name),
                    ),
                  );
                }}
              >
                Remove {name}
              </Button>
            </div>
          </details>
        );
      })}
      <Button
        ref={addTable}
        size="sm"
        variant="outline"
        onClick={() => {
          const id = newLogicId("lookup").replace("-", "_");
          updateTables({
            ...tables,
            [id]: {
              version: 1,
              key: "id",
              fields: [{ name: "id", type: "string" }],
              rows: [],
            },
          });
        }}
      >
        Add reference table
      </Button>
    </section>
  );
}
