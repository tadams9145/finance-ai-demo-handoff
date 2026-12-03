import { useCallback, useEffect, useRef, useState } from "react";
import { ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  CaseResults,
  SummaryView,
  type Api,
  type CaseRun,
  type Confirmation,
  type PricingCase,
  type PricingSummary,
} from "./PricingCases";
import "./pricing-cases.css";

export interface ReleaseGovernance {
  release_digest: string;
  authors: string[];
  publisher: string;
  published_at: string;
  status: "published" | "active" | "quarantined";
  changed_by?: string | null;
  changed_at?: string | null;
}
export interface ReleaseEvidence {
  release_id: string;
  workflow_id: string;
  version: number;
  release_digest: string;
  revision: number;
  cases: PricingCase[];
  run: CaseRun;
  confirmation: Confirmation;
  summary: PricingSummary;
  access: string[];
  recorded_at: string;
}

const statusLabel: Record<ReleaseGovernance["status"], string> = {
  published: "Submitted, waiting for activation",
  active: "Active",
  quarantined: "Quarantined",
};

/** Activate shows only with the permission, on a submitted release, for matching evidence. */
export function activateVisible(
  canActivate: boolean,
  governance: ReleaseGovernance | null,
  evidence: ReleaseEvidence | null,
): boolean {
  return (
    canActivate &&
    governance?.status === "published" &&
    !!evidence &&
    evidence.release_digest === governance.release_digest
  );
}

export function GovernanceView({
  governance,
  version,
}: {
  governance: ReleaseGovernance;
  version: number;
}) {
  const activated = governance.status !== "published" && governance.changed_by;
  return (
    <dl
      className="pricing-governance"
      aria-label="Who submitted and who activated"
    >
      <dt>Version</dt>
      <dd>{version}</dd>
      <dt>Status</dt>
      <dd>{statusLabel[governance.status]}</dd>
      <dt>Authored by</dt>
      <dd>{governance.authors.join(", ")}</dd>
      <dt>Submitted by</dt>
      <dd>
        {governance.publisher} at {governance.published_at}
      </dd>
      <dt>
        {governance.status === "quarantined"
          ? "Quarantined by"
          : "Activated by"}
      </dt>
      <dd>
        {activated
          ? `${governance.changed_by} at ${governance.changed_at}`
          : "Not yet"}
      </dd>
    </dl>
  );
}

export function ReleaseEvidenceView({
  evidence,
  governance,
}: {
  evidence: ReleaseEvidence;
  governance: ReleaseGovernance;
}) {
  const matches = evidence.release_digest === governance.release_digest;
  return (
    <div className="pricing-release-evidence">
      <GovernanceView governance={governance} version={evidence.version} />
      {!matches && (
        <p className="pricing-error" role="alert">
          This evidence does not belong to this exact release. Do not activate
          it.
        </p>
      )}
      <p className="pricing-meta">
        Evidence recorded at {evidence.recorded_at} for draft revision{" "}
        {evidence.revision}. Summary confirmed by{" "}
        {evidence.confirmation.confirmed_by} at{" "}
        {evidence.confirmation.confirmed_at}.
      </p>
      <section>
        <h4>Access it needs</h4>
        <ul>
          {evidence.access.map((line) => (
            <li key={line}>{line}</li>
          ))}
        </ul>
      </section>
      <section>
        <h4>Case results</h4>
        <CaseResults run={evidence.run} />
      </section>
      <SummaryView summary={evidence.summary} />
    </div>
  );
}

/**
 * What the release owner sees before activating one exact release. Governance is read fresh on
 * open and after every action; evidence is the immutable snapshot taken when it was submitted.
 */
export function PricingRelease({
  api,
  releaseId,
  canActivate,
  onActivated,
}: {
  api: Api;
  releaseId: string;
  canActivate: boolean;
  onActivated?: (governance: ReleaseGovernance) => void;
}) {
  const [governance, setGovernance] = useState<ReleaseGovernance | null>(null);
  const [evidence, setEvidence] = useState<ReleaseEvidence | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const sequence = useRef(0);
  const base = `/releases/${encodeURIComponent(releaseId)}`;

  const load = useCallback(async () => {
    const current = ++sequence.current;
    const [g, e] = await Promise.all([
      api<ReleaseGovernance>(`${base}/governance`),
      api<ReleaseEvidence>(`${base}/pricing-cases`),
    ]);
    if (current !== sequence.current) return;
    setGovernance(g);
    setEvidence(e);
  }, [api, base]);

  useEffect(() => {
    setGovernance(null);
    setEvidence(null);
    setError("");
    load().catch((e: Error) => setError(e.message));
  }, [load]);

  const activate = async () => {
    setBusy(true);
    setError("");
    try {
      const next = await api<ReleaseGovernance>(`${base}/activate`, "POST");
      await load();
      onActivated?.(next);
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "The release could not be activated.",
      );
    } finally {
      setBusy(false);
    }
  };

  return (
    <section
      className="pricing-release"
      aria-labelledby="pricing-release-title"
    >
      <h3 id="pricing-release-title">Release for activation</h3>
      {error && (
        <p className="pricing-error" role="alert">
          {error}
        </p>
      )}
      {!governance && !error && (
        <p className="pricing-meta">Loading release…</p>
      )}
      {governance && evidence && (
        <>
          <ReleaseEvidenceView evidence={evidence} governance={governance} />
          {activateVisible(canActivate, governance, evidence) && (
            <Button type="button" disabled={busy} onClick={activate}>
              <ShieldCheck aria-hidden /> {busy ? "Activating…" : "Activate"}
            </Button>
          )}
        </>
      )}
    </section>
  );
}
