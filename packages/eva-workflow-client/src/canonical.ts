// Python's JSON digest distinguishes integer tokens from floating-point tokens.
const floatFields = new WeakMap<object, Set<string>>();

export function parseWireJson(source: string): unknown {
  type Reviver = (
    this: object,
    key: string,
    value: unknown,
    context?: { source?: string },
  ) => unknown;
  const parse = JSON.parse as (source: string, reviver: Reviver) => unknown;
  return parse(source, function (key, value, context) {
    if (
      typeof value === "number" &&
      context?.source &&
      /[.eE]/.test(context.source)
    ) {
      const fields = floatFields.get(this) ?? new Set<string>();
      fields.add(key);
      floatFields.set(this, fields);
    }
    return value;
  });
}

function codePointOrder(a: string, b: string): number {
  const left = [...a],
    right = [...b];
  for (let i = 0; i < Math.min(left.length, right.length); i++) {
    const difference = left[i].codePointAt(0)! - right[i].codePointAt(0)!;
    if (difference) return difference;
  }
  return left.length - right.length;
}

function quote(value: string): string {
  return JSON.stringify(value).replace(
    /[\x7f-\uffff]/g,
    (character) =>
      "\\u" + character.charCodeAt(0).toString(16).padStart(4, "0"),
  );
}

function numberText(value: number, floating: boolean): string {
  if (!floating && Number.isInteger(value)) return String(value);
  if (Object.is(value, -0)) return "-0.0";
  if (value !== 0 && Math.abs(value) < 0.0001) {
    const [mantissa, exponent] = value.toExponential().split("e");
    const power = Number(exponent);
    return (
      mantissa +
      "e" +
      (power < 0 ? "-" : "+") +
      String(Math.abs(power)).padStart(2, "0")
    );
  }
  return String(value) + (Number.isInteger(value) ? ".0" : "");
}

export function wireFloat(value: object, key: string): boolean {
  return floatFields.get(value)?.has(key) ?? false;
}

export function canonicalJson(value: unknown, preserveFloats = true): string {
  if (value === null || typeof value === "boolean") return String(value);
  if (typeof value === "string") return quote(value);
  if (typeof value === "number") return numberText(value, false);
  const fields = value as Record<string, unknown>;
  const child = (key: string, item: unknown): string =>
    typeof item === "number"
      ? numberText(
          item,
          preserveFloats && (floatFields.get(fields)?.has(key) ?? false),
        )
      : canonicalJson(item, preserveFloats);
  if (Array.isArray(value))
    return (
      "[" +
      value.map((item, index) => child(String(index), item)).join(",") +
      "]"
    );
  return (
    "{" +
    Object.keys(fields)
      .sort(codePointOrder)
      .map((key) => quote(key) + ":" + child(key, fields[key]))
      .join(",") +
    "}"
  );
}

export async function sha256(value: unknown): Promise<string> {
  const bytes = new TextEncoder().encode(canonicalJson(value));
  const digest = await globalThis.crypto.subtle.digest("SHA-256", bytes);
  return Array.from(new Uint8Array(digest), (byte) =>
    byte.toString(16).padStart(2, "0"),
  ).join("");
}
