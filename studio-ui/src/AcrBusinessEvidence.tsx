import { useEffect, useState } from "react";
import { ClipboardList } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import type { JsonValue } from "./types";

export const acrBusinessWorkflow = "finance-acr-business-v1";
export type AcrCase = {
  acr_id: string;
  generation: number;
  source_fresh: boolean;
  current_run: { run_id: string; generation: number } | null;
  current_disposition: {
    run_id: string;
    current: boolean;
    recommendation: "continue" | "return";
  } | null;
  history: { generation: number; run: { run_id: string } | null }[];
};

type Api = <T>(path: string) => Promise<T>;
export function useAcrCase(
  api: Api,
  acrId: JsonValue | undefined,
  refresh: object | null,
) {
  const id =
    typeof acrId === "string" && /^ACR-[0-9]{1,24}$/.test(acrId) ? acrId : null;
  const [loaded, setLoaded] = useState<{
    snapshot: AcrCase | null;
    refresh: object;
  } | null>(null);
  useEffect(() => {
    if (!id || !refresh) return;
    let current = true;
    void api<AcrCase>(`/finance/cases/${id}`).then(
      (snapshot) => {
        if (current) setLoaded({ snapshot, refresh });
      },
      () => {
        if (current) setLoaded({ snapshot: null, refresh });
      },
    );
    return () => {
      current = false;
    };
  }, [api, id, refresh]);
  return {
    loading: Boolean(id && refresh && loaded?.refresh !== refresh),
    snapshot:
      refresh && loaded?.refresh === refresh && loaded.snapshot?.acr_id === id
        ? loaded.snapshot
        : null,
  };
}

export function AcrCaseState({
  snapshot,
  loading,
  runId,
  generation,
}: {
  snapshot: AcrCase | null;
  loading: boolean;
  runId: string;
  generation?: number;
}) {
  if (!snapshot)
    return (
      <p
        className="section-description acr-case-state"
        role={loading ? "status" : undefined}
      >
        {loading
          ? "Checking business case state…"
          : "Business case state unavailable. Refresh to check current eligibility."}
      </p>
    );
  const recordedGeneration =
    generation ??
    (snapshot.current_run?.run_id === runId
      ? snapshot.current_run.generation
      : snapshot.history.find(({ run }) => run?.run_id === runId)?.generation);
  const state =
    recordedGeneration !== undefined &&
    recordedGeneration !== snapshot.generation
      ? "Superseded generation"
      : snapshot.current_run?.run_id === runId
        ? "Current assessment"
        : "Historical assessment";
  const disposition = snapshot.current_disposition?.current
    ? snapshot.current_disposition
    : null;
  return (
    <div className="acr-case-state">
      <Badge variant="outline">{state}</Badge>
      <span>
        Current generation {snapshot.generation}
        {recordedGeneration !== undefined &&
          ` · Run generation ${recordedGeneration}`}{" "}
        · Source {snapshot.source_fresh ? "fresh" : "stale or incomplete"}
      </span>
      <span>
        {disposition
          ? `Current disposition: ${disposition.recommendation === "return" ? "Return for changes" : "Continue"}${disposition.run_id !== runId ? " (another assessment)" : ""}`
          : "No current disposition"}
      </span>
    </div>
  );
}

const object = (value: JsonValue | undefined) =>
  value && typeof value === "object" && !Array.isArray(value) ? value : null;
const content = (value: JsonValue | undefined) =>
  typeof value === "string" || typeof value === "number"
    ? String(value)
    : "Unavailable";
const labels = {
  passes: "Meets both references",
  below_reference: "Below a reference",
  opa_in_flight: "Return · OPA in flight",
} as const;
const comparisons = [
  ["Current", "current"],
  ["Requested", "requested"],
  ["Delta", "delta"],
  ["PC1", "pc1"],
  ["Preferred", "preferred"],
  ["Currency", "currency"],
  ["Unit", "unit"],
];

function EvidenceFacts({
  entries,
}: {
  entries: [string, JsonValue | undefined][];
}) {
  return (
    <dl className="acr-evidence-facts">
      {entries.map(([label, value]) => (
        <div key={label}>
          <dt>{label}</dt>
          <dd>{content(value)}</dd>
        </div>
      ))}
    </dl>
  );
}

export function AcrBusinessEvidence({
  fields,
  published = false,
}: {
  fields: Record<string, JsonValue>;
  published?: boolean;
}) {
  const route = object(fields.route);
  const context = object(fields.context);
  const findings = Array.isArray(fields.findings) ? fields.findings : [];
  const corrections = Array.isArray(route?.corrections)
    ? route.corrections
    : [];
  return (
    <div className="acr-evidence">
      <div className="acr-route">
        <h4>
          <ClipboardList size={16} aria-hidden="true" />{" "}
          {published
            ? "Reviewed local disposition"
            : "Proposed local disposition"}
        </h4>
        <EvidenceFacts
          entries={[
            [
              "Recommendation",
              fields.recommendation === "return"
                ? "Return for changes"
                : "Continue",
            ],
            [
              "Action",
              route?.action === "route"
                ? "Route for approval"
                : "Return for changes",
            ],
            ["Recipient", route?.recipient_role],
            ["Approval level", route?.approval_level ?? "Does not apply"],
            ["Source as of (UTC)", fields.source_as_of],
            ["Demo policy", fields.policy_id],
            ["Division", context?.division],
            ["Effective date", context?.effective_on],
          ]}
        />
        {corrections.length > 0 && (
          <ul>
            {corrections.map((correction, index) => (
              <li key={index}>{content(correction)}</li>
            ))}
          </ul>
        )}
        <p>
          <strong>Specialist note</strong> {content(fields.note)}
        </p>
      </div>
      <h4>Findings by change line</h4>
      <ul className="acr-evidence-findings">
        {findings.map((value, index) => {
          const finding = object(value);
          if (!finding) return null;
          const citation = object(finding.citation);
          const comparison = object(finding.comparison);
          const outcome =
            typeof finding.outcome === "string" && finding.outcome in labels
              ? labels[finding.outcome as keyof typeof labels]
              : "Unavailable";
          return (
            <li key={index}>
              <h4>
                <code>{content(finding.id)}</code> · {outcome}
              </h4>
              <p className="section-description">
                Demo rule <code>{content(finding.rule_id)}</code>
              </p>
              {comparison && (
                <EvidenceFacts
                  entries={comparisons.map(([label, key]) => [
                    label,
                    comparison[key],
                  ])}
                />
              )}
              {citation && (
                <details className="review-evidence">
                  <summary>
                    Source {content(citation.document_id)}, line{" "}
                    {content(citation.line)}
                  </summary>
                  <p className="section-description">
                    Document digest{" "}
                    <code>{content(citation.document_digest)}</code>
                  </p>
                </details>
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}
