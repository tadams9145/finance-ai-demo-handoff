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
import { releaseStanding, suspensionControl } from "./version-status";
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
  const standing = releaseStanding(governance);
  return (
    <>
      <dl
        className="pricing-governance"
        aria-label="Who submitted and who activated"
      >
        <dt>Version</dt>
        <dd>{version}</dd>
        <dt>Status</dt>
        <dd>{standing.status}</dd>
        <dt>Authored by</dt>
        <dd>{governance.authors.join(", ")}</dd>
        <dt>Submitted by</dt>
        <dd>
          {governance.publisher} at {governance.published_at}
        </dd>
        <dt>{standing.changeLabel}</dt>
        <dd>{standing.change}</dd>
      </dl>
      {standing.note && <p className="pricing-notice">{standing.note}</p>}
    </>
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
 * A person who may manage releases can also suspend the version, after confirming, or restore it.
 */
export function PricingRelease({
  api,
  releaseId,
  canActivate,
  canManage = false,
  onActivated,
}: {
  api: Api;
  releaseId: string;
  canActivate: boolean;
  canManage?: boolean;
  onActivated?: (governance: ReleaseGovernance) => void;
}) {
  const [governance, setGovernance] = useState<ReleaseGovernance | null>(null);
  const [evidence, setEvidence] = useState<ReleaseEvidence | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [outcome, setOutcome] = useState("");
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
    setConfirming(false);
    setOutcome("");
    load().catch((e: Error) => setError(e.message));
  }, [load]);

  const activate = async () => {
    setBusy(true);
    setError("");
    setOutcome("");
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

  const change = async (action: "quarantine" | "restore") => {
    setBusy(true);
    setError("");
    setOutcome("");
    try {
      await api<ReleaseGovernance>(`${base}/${action}`, "POST");
      await load();
      setOutcome(
        action === "quarantine" ? "Version suspended." : "Version restored.",
      );
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "The version's status could not be changed.",
      );
      // A refusal can mean someone else changed the version; show where it stands now.
      await load().catch(() => undefined);
    } finally {
      setBusy(false);
      setConfirming(false);
    }
  };
  const control = suspensionControl(canManage, governance?.status);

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
          {outcome && (
            <p className="pricing-ready" role="status">
              {outcome}
            </p>
          )}
          {activateVisible(canActivate, governance, evidence) && (
            <Button type="button" disabled={busy} onClick={activate}>
              <ShieldCheck aria-hidden /> {busy ? "Activating…" : "Activate"}
            </Button>
          )}
          {control === "restore" && (
            <div className="pricing-actions">
              <Button
                type="button"
                variant="outline"
                disabled={busy}
                onClick={() => void change("restore")}
              >
                {busy ? "Restoring…" : "Restore version"}
              </Button>
            </div>
          )}
          {control === "suspend" &&
            (confirming ? (
              <div className="pricing-notice pricing-confirm" role="status">
                <p>
                  <strong>Suspend version {evidence.version}?</strong>
                </p>
                <p>
                  New requests will be refused and waiting requests cannot be
                  decided until the version is restored and activated again.
                </p>
                <div className="pricing-actions">
                  <Button
                    type="button"
                    variant="outline"
                    disabled={busy}
                    onClick={() => setConfirming(false)}
                  >
                    Keep version
                  </Button>
                  <Button
                    type="button"
                    variant="destructive"
                    disabled={busy}
                    onClick={() => void change("quarantine")}
                  >
                    {busy ? "Suspending…" : "Suspend now"}
                  </Button>
                </div>
              </div>
            ) : (
              <div className="pricing-actions">
                <Button
                  type="button"
                  variant="outline"
                  disabled={busy}
                  onClick={() => {
                    setError("");
                    setOutcome("");
                    setConfirming(true);
                  }}
                >
                  Suspend version
                </Button>
              </div>
            ))}
        </>
      )}
    </section>
  );
}
