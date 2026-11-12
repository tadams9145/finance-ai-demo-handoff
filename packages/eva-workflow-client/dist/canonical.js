// Python's JSON digest distinguishes integer tokens from floating-point tokens.
const floatFields = new WeakMap();
export function parseWireJson(source) {
    const parse = JSON.parse;
    return parse(source, function (key, value, context) {
        if (typeof value === "number" &&
            context?.source &&
            /[.eE]/.test(context.source)) {
            const fields = floatFields.get(this) ?? new Set();
            fields.add(key);
            floatFields.set(this, fields);
        }
        return value;
    });
}
function codePointOrder(a, b) {
    const left = [...a], right = [...b];
    for (let i = 0; i < Math.min(left.length, right.length); i++) {
        const difference = left[i].codePointAt(0) - right[i].codePointAt(0);
        if (difference)
            return difference;
    }
    return left.length - right.length;
}
function quote(value) {
    return JSON.stringify(value).replace(/[\x7f-\uffff]/g, (character) => "\\u" + character.charCodeAt(0).toString(16).padStart(4, "0"));
}
function numberText(value, floating) {
    if (!floating && Number.isInteger(value))
        return String(value);
    if (Object.is(value, -0))
        return "-0.0";
    if (value !== 0 && Math.abs(value) < 0.0001) {
        const [mantissa, exponent] = value.toExponential().split("e");
        const power = Number(exponent);
        return (mantissa +
            "e" +
            (power < 0 ? "-" : "+") +
            String(Math.abs(power)).padStart(2, "0"));
    }
    return String(value) + (Number.isInteger(value) ? ".0" : "");
}
export function wireFloat(value, key) {
    return floatFields.get(value)?.has(key) ?? false;
}
export function canonicalJson(value, preserveFloats = true) {
    if (value === null || typeof value === "boolean")
        return String(value);
    if (typeof value === "string")
        return quote(value);
    if (typeof value === "number")
        return numberText(value, false);
    const fields = value;
    const child = (key, item) => typeof item === "number"
        ? numberText(item, preserveFloats && (floatFields.get(fields)?.has(key) ?? false))
        : canonicalJson(item, preserveFloats);
    if (Array.isArray(value))
        return ("[" +
            value.map((item, index) => child(String(index), item)).join(",") +
            "]");
    return ("{" +
        Object.keys(fields)
            .sort(codePointOrder)
            .map((key) => quote(key) + ":" + child(key, fields[key]))
            .join(",") +
        "}");
}
export async function sha256(value) {
    const bytes = new TextEncoder().encode(canonicalJson(value));
    const digest = await globalThis.crypto.subtle.digest("SHA-256", bytes);
    return Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, "0")).join("");
}
