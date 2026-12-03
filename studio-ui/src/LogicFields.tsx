import { useId, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Field } from "@/components/ui/field";
import type { FieldSpec, JsonValue, ValueSchema } from "./types";
import { valueDefault } from "./custom-logic";

export function LogicText({
  label,
  value,
  onChange,
  type = "text",
}: {
  label: string;
  value: string | number;
  onChange: (value: string) => void;
  type?: string;
}) {
  const id = useId();
  return (
    <Field label={label} htmlFor={id}>
      <Input
        id={id}
        type={type}
        value={value}
        onChange={(event) => onChange(event.target.value)}
      />
    </Field>
  );
}

export function LogicWireName({
  label,
  name,
  onChange,
  isAvailable = () => true,
}: {
  label: string;
  name: string;
  onChange: (name: string) => void;
  isAvailable?: (name: string) => boolean;
}) {
  const id = useId();
  const [text, setText] = useState(name);
  const [error, setError] = useState("");
  const commit = () => {
    if (text === name) return;
    if (
      !/^[a-z][a-z0-9_]{0,63}$/.test(text) ||
      ["constructor", "prototype"].includes(text) ||
      !isAvailable(text)
    ) {
      setError(
        "Use a unique lowercase name with letters, digits and underscores.",
      );
      return;
    }
    onChange(text);
  };
  return (
    <Field label={label} htmlFor={id}>
      <Input
        id={id}
        value={text}
        onChange={(event) => {
          setText(event.target.value);
          setError("");
        }}
        onBlur={commit}
        onKeyDown={(event) => {
          if (event.key === "Enter") {
            event.preventDefault();
            commit();
          }
          if (event.key === "Escape" && text !== name) {
            event.stopPropagation();
            setText(name);
            setError("");
          }
        }}
        aria-invalid={!!error}
        aria-describedby={error ? `${id}-error` : undefined}
      />
      {error && (
        <p className="inline-error" id={`${id}-error`} role="alert">
          {error}
        </p>
      )}
    </Field>
  );
}

export function LogicSelect({
  label,
  value,
  onChange,
  options,
}: {
  label: string;
  value: string;
  onChange: (next: string) => void;
  options: [string, string, boolean?][];
}) {
  const id = useId();
  return (
    <Field label={label} htmlFor={id}>
      <select
        id={id}
        className="logic-select"
        value={value}
        onChange={(event) => onChange(event.target.value)}
      >
        {options.map(([key, text, disabled]) => (
          <option key={key} value={key} disabled={disabled}>
            {text}
          </option>
        ))}
      </select>
    </Field>
  );
}

export function LogicToggle({
  label,
  checked,
  onChange,
}: {
  label: string;
  checked: boolean;
  onChange: (value: boolean) => void;
}) {
  return (
    <label className="logic-toggle">
      <input
        type="checkbox"
        checked={checked}
        onChange={(event) => onChange(event.target.checked)}
      />
      {label}
    </label>
  );
}

const schemas: Record<string, ValueSchema> = {
  string: { type: "string" },
  integer: { type: "integer" },
  boolean: { type: "boolean" },
  date: { type: "string", format: "date" },
  decimal: { type: "string", format: "decimal" },
  object: { type: "object", properties: [] },
  array: { type: "array", items: { type: "string" }, max_items: 50 },
};

function SchemaSettings({
  schema,
  onChange,
  depth = 0,
}: {
  schema: ValueSchema;
  onChange: (next: ValueSchema) => void;
  depth?: number;
}) {
  const options = Object.keys(schemas).filter(
    (key) => depth < 3 || !["array", "object"].includes(key),
  );
  return (
    <>
      <div className="logic-controls">
        <LogicSelect
          label="Type"
          value={schema.format ?? schema.type}
          onChange={(type) =>
            onChange({
              ...schemas[type],
              ...(schema.nullable !== undefined
                ? { nullable: schema.nullable }
                : {}),
            })
          }
          options={options.map((key) => [key, key])}
        />
        <LogicToggle
          label="Allows null"
          checked={!!schema.nullable}
          onChange={(nullable) => onChange({ ...schema, nullable })}
        />
      </div>
      {schema.type === "string" && !schema.format && (
        <div className="logic-subgroup">
          <p className="field-label">Allowed values</p>
          {schema.enum?.map((value, index) => (
            <div className="logic-controls" key={index}>
              <LogicText
                label={`Allowed value ${index + 1}`}
                value={String(value)}
                onChange={(next) =>
                  onChange({
                    ...schema,
                    enum: schema.enum?.map((item, at) =>
                      at === index ? next : item,
                    ),
                  })
                }
              />
              <Button
                type="button"
                size="sm"
                variant="ghost"
                onClick={() => {
                  const { enum: values, ...rest } = schema;
                  const remaining =
                    values?.filter((_, at) => at !== index) ?? [];
                  onChange(
                    remaining.length ? { ...rest, enum: remaining } : rest,
                  );
                }}
              >
                Remove allowed value {index + 1}
              </Button>
            </div>
          ))}
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() =>
              onChange({
                ...schema,
                enum: [
                  ...(schema.enum ?? []),
                  `value_${(schema.enum?.length ?? 0) + 1}`,
                ],
              })
            }
          >
            Add allowed value
          </Button>
        </div>
      )}
      {schema.type === "object" && (
        <LogicSchemaList
          label="Object properties"
          fields={schema.properties ?? []}
          onChange={(properties) => onChange({ ...schema, properties })}
          depth={depth + 1}
        />
      )}
      {schema.type === "array" && (
        <fieldset className="logic-subgroup">
          <legend>Array items</legend>
          <LogicText
            label="Maximum items"
            type="number"
            value={schema.max_items ?? 50}
            onChange={(value) =>
              onChange({ ...schema, max_items: Number(value) })
            }
          />
          {schema.items && (
            <SchemaSettings
              schema={schema.items}
              onChange={(items) => onChange({ ...schema, items })}
              depth={depth + 1}
            />
          )}
        </fieldset>
      )}
    </>
  );
}

export function LogicSchemaList({
  label,
  fields,
  onChange,
  depth = 0,
  constraints,
  onConstraints,
  onRename,
}: {
  label: string;
  fields: FieldSpec[];
  onChange: (fields: FieldSpec[]) => void;
  depth?: number;
  constraints?: Record<string, { minimum: number }>;
  onConstraints?: (next: Record<string, { minimum: number }>) => void;
  onRename?: (old: string, next: string) => void;
}) {
  // Rows retain their input DOM identity while a wire name is being edited.
  const [keys, setKeys] = useState<number[]>(() =>
    fields.map((_, index) => index),
  );
  return (
    <fieldset className="logic-subgroup">
      <legend>{label}</legend>
      {fields.map((field, index) => (
        <details className="logic-card" key={keys[index] ?? index}>
          <summary>
            {field.name || "Unnamed field"}{" "}
            <small>{field.format ?? field.type}</small>
          </summary>
          <LogicWireName
            label="Field name"
            name={field.name}
            isAvailable={(next) => !fields.some((item) => item.name === next)}
            onChange={(name) =>
              onRename
                ? onRename(field.name, name)
                : onChange(
                    fields.map((item, at) =>
                      at === index ? { ...item, name } : item,
                    ),
                  )
            }
          />
          <LogicToggle
            label="Required"
            checked={field.required !== false}
            onChange={(required) =>
              onChange(
                fields.map((item, at) =>
                  at === index ? { ...item, required } : item,
                ),
              )
            }
          />
          <SchemaSettings
            schema={field}
            depth={depth}
            onChange={(schema) =>
              onChange(
                fields.map((item, at) =>
                  at === index
                    ? {
                        ...schema,
                        name: field.name,
                        ...(field.required === undefined
                          ? {}
                          : { required: field.required }),
                      }
                    : item,
                ),
              )
            }
          />
          {field.type === "integer" && constraints && onConstraints && (
            <LogicText
              label="Minimum value"
              type="number"
              value={constraints[field.name]?.minimum ?? ""}
              onChange={(value) => {
                const next = { ...constraints };
                if (value === "") delete next[field.name];
                else next[field.name] = { minimum: Number(value) };
                onConstraints(next);
              }}
            />
          )}
          <Button
            type="button"
            size="sm"
            variant="ghost"
            onClick={() => {
              setKeys((current) => current.filter((_, at) => at !== index));
              onChange(fields.filter((_, at) => at !== index));
            }}
          >
            Remove {field.name || "field"}
          </Button>
        </details>
      ))}
      <Button
        type="button"
        size="sm"
        variant="outline"
        disabled={fields.length >= 12}
        onClick={() => {
          let suffix = fields.length + 1;
          while (fields.some((field) => field.name === `field_${suffix}`))
            suffix++;
          setKeys((current) => [...current, Math.max(-1, ...current) + 1]);
          onChange([...fields, { name: `field_${suffix}`, type: "string" }]);
        }}
      >
        Add field
      </Button>
    </fieldset>
  );
}

function LogicPresentValue({
  field,
  value,
  onChange,
}: {
  field: FieldSpec;
  value: JsonValue;
  onChange: (next: JsonValue) => void;
}) {
  if (field.enum?.length)
    return (
      <LogicSelect
        label={field.name}
        value={String(value ?? "")}
        onChange={(next) =>
          onChange(field.enum?.find((item) => String(item) === next) ?? next)
        }
        options={[
          ...(!field.enum.some((item) => item === value)
            ? [[String(value), String(value)] as [string, string]]
            : []),
          ...field.enum.map((item): [string, string] => [
            String(item),
            String(item),
          ]),
        ]}
      />
    );
  if (field.type === "boolean")
    return (
      <LogicSelect
        label={field.name}
        value={String(value)}
        options={[
          ["false", "False"],
          ["true", "True"],
        ]}
        onChange={(next) => onChange(next === "true")}
      />
    );
  if (field.type === "object")
    return (
      <LogicValues
        fields={field.properties ?? []}
        values={
          value && typeof value === "object" && !Array.isArray(value)
            ? value
            : {}
        }
        onChange={onChange}
      />
    );
  if (field.type === "array") {
    const items = Array.isArray(value) ? value : [];
    const item = {
      ...(field.items ?? { type: "string" as const }),
      name: "Item",
    };
    return (
      <div className="logic-subgroup">
        {items.map((entry, index) => (
          <div className="logic-controls" key={index}>
            <LogicValue
              field={{ ...item, name: `Item ${index + 1}` }}
              value={entry}
              onChange={(next) =>
                onChange(
                  items.map((old, at) => (at === index ? (next ?? null) : old)),
                )
              }
            />
            <Button
              size="sm"
              variant="ghost"
              onClick={() => onChange(items.filter((_, at) => at !== index))}
            >
              Remove item {index + 1}
            </Button>
          </div>
        ))}
        <Button
          size="sm"
          variant="outline"
          disabled={items.length >= (field.max_items ?? 50)}
          onClick={() => onChange([...items, valueDefault(item)])}
        >
          Add item
        </Button>
      </div>
    );
  }
  const number = field.type === "number" || field.type === "integer";
  return (
    <LogicText
      label={field.name}
      type={number ? "number" : field.format === "date" ? "date" : "text"}
      value={
        typeof value === "number" || typeof value === "string" ? value : ""
      }
      onChange={(next) => onChange(number && next !== "" ? Number(next) : next)}
    />
  );
}

export function LogicValue({
  field,
  value,
  onChange,
  allowAbsent = false,
}: {
  field: FieldSpec;
  value?: JsonValue;
  onChange: (value: JsonValue | undefined) => void;
  allowAbsent?: boolean;
}) {
  const options: [string, string][] = [["value", "Value"]];
  if (field.nullable || value === null || allowAbsent)
    options.push([
      "null",
      field.nullable ? "Null" : "Null (invalid for this field)",
    ]);
  if (allowAbsent || field.required === false || value === undefined)
    options.push(["absent", "Absent"]);
  const mode =
    value === undefined ? "absent" : value === null ? "null" : "value";
  return (
    <div className="logic-value">
      {options.length > 1 && (
        <LogicSelect
          label={`${field.name} presence`}
          value={mode}
          options={options}
          onChange={(next) =>
            onChange(
              next === "absent"
                ? undefined
                : next === "null"
                  ? null
                  : valueDefault(field),
            )
          }
        />
      )}
      {value !== undefined && value !== null && (
        <LogicPresentValue field={field} value={value} onChange={onChange} />
      )}
    </div>
  );
}

export function LogicValues({
  fields,
  values,
  onChange,
  allowAbsent = false,
}: {
  fields: FieldSpec[];
  values: Record<string, JsonValue>;
  onChange: (values: Record<string, JsonValue>) => void;
  allowAbsent?: boolean;
}) {
  return (
    <div className="logic-controls">
      {Object.keys(values)
        .filter((name) => !fields.some((field) => field.name === name))
        .map((name) => (
          <div className="logic-card" key={name}>
            <p>
              Undeclared field <code>{name}</code>
            </p>
            <Button
              variant="ghost"
              size="sm"
              onClick={() =>
                onChange(
                  Object.fromEntries(
                    Object.entries(values).filter(([key]) => key !== name),
                  ),
                )
              }
            >
              Remove {name}
            </Button>
          </div>
        ))}
      {fields.map((field, index) => (
        <LogicValue
          key={index}
          field={field}
          value={
            Object.hasOwn(values, field.name) ? values[field.name] : undefined
          }
          allowAbsent={allowAbsent}
          onChange={(next) => {
            const result = { ...values };
            if (next === undefined) delete result[field.name];
            else
              Object.defineProperty(result, field.name, {
                value: next,
                enumerable: true,
                writable: true,
                configurable: true,
              });
            onChange(result);
          }}
        />
      ))}
    </div>
  );
}
