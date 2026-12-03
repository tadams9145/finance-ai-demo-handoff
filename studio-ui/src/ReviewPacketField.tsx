import type { ReactNode } from "react";
import { Badge } from "@/components/ui/badge";
import type { JsonValue } from "./types";

export function ReviewPacketField({
  label,
  origin,
  value,
  children,
}: {
  label: string;
  origin: string;
  value: JsonValue;
  children?: ReactNode;
}) {
  return (
    <div className="result-field">
      <div>
        <strong>{label}</strong>
        <Badge variant="secondary">{origin}</Badge>
      </div>
      {typeof value === "object" && value !== null ? (
        <pre
          className="code-block"
          tabIndex={0}
          aria-label={`${label} proposed value`}
        >
          {JSON.stringify(value, null, 2)}
        </pre>
      ) : (
        <p>{String(value)}</p>
      )}
      {children}
    </div>
  );
}
