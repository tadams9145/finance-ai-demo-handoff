import type {
  Assessment,
  DeskError,
  IntentState,
  RunStatus,
  Session,
} from "./api";

export const businessPath = "/business";
export const casePath = (id: string) =>
  `${businessPath}/cases/${encodeURIComponent(id)}`;
export const businessAssessmentPath = (id: string) =>
  `${businessPath}/assessments/${encodeURIComponent(id)}`;

export function createDeskNavigationGuard(readHash: () => string) {
  let revision = 0;
  return {
    changed() {
      revision += 1;
    },
    capture() {
      const capturedRevision = revision;
      const capturedHash = readHash();
      return () => revision === capturedRevision && readHash() === capturedHash;
    },
  };
}

export type ChangeKind = "machine_price" | "simple_add";
export type OpaStatus = "none" | "in_flight";
export type Change = {
  id: string;
  kind: ChangeKind;
  current: string | null;
  requested: string | null;
  pc1: string | null;
  preferred: string | null;
  currency: string;
  unit: string;
  document_id: string;
};
export type Dossier = {
  acr_id: string;
  revision: number;
  agreement_id: string;
  division: string;
  source_as_of: string;
  effective_on: string;
  opa_status: OpaStatus;
  policy_id: string;
  documents: { id: string; text: string }[];
  changes: Change[];
  coverage_complete: boolean;
};

export type Proposal = {
  acr_id: string;
  revision: number;
  agreement_id: string;
  policy_id: string;
  policy_digest: string;
  recommendation: "continue" | "return";
  findings: {
    id: string;
    kind: ChangeKind;
    outcome: "passes" | "below_reference" | "opa_in_flight";
    rule_id: string;
    citation: { document_id: string; document_digest: string; line: number };
    comparison:
      | (Pick<
          Change,
          "current" | "requested" | "pc1" | "preferred" | "currency" | "unit"
        > & {
          delta: string;
          meets_pc1: boolean;
          meets_preferred: boolean;
        })
      | null;
  }[];
  route: {
    action: "route" | "return";
    change_type: ChangeKind | "mixed";
    approval_level: string | null;
    recipient_role: string;
    corrections: string[];
  };
  note: string;
  source_as_of: string;
  synthetic: true;
  context: Pick<Dossier, "division" | "effective_on" | "opa_status">;
};

export type Disposition = {
  run_id: string;
  generation: number;
  review_id: string;
  decision_id: string;
  packet_digest: string;
  result_digest: string;
  recommendation: Proposal["recommendation"];
  published_at: string;
  current: boolean;
};
type RunSummary = {
  run_id: string;
  release_id: string;
  generation: number;
  status: RunStatus;
  created_at: string;
  finished_at: string | null;
  review_id: string | null;
};
export type Assignment = {
  assignee: string;
  assigned_by: string;
  assigned_at: string;
};
export type DownstreamSnapshot = {
  generation: number;
  current: boolean;
  revision: number;
  sequence: number;
  status: string;
  source_time: string;
  received_at: string;
};
export type EventPage = {
  events: (DownstreamSnapshot & { event_id: string })[];
  next_cursor: string | null;
  snapshot: DownstreamSnapshot | null;
};
export type CaseSummary = {
  acr_id: string;
  generation: number;
  revision: number;
  division: string;
  agreement_id: string;
  source_as_of: string;
  source_fresh: boolean;
  updated_at: string;
  age_seconds: number;
  current_run: RunSummary | null;
  current_disposition: Disposition | null;
  assignment: Assignment | null;
  downstream: DownstreamSnapshot | null;
};
export type CaseSnapshot = CaseSummary & {
  dossier: Dossier;
  history: {
    generation: number;
    revision: number;
    source_as_of: string;
    changed_at: string;
    reason: string | null;
    run: RunSummary | null;
    disposition: Disposition | null;
  }[];
  history_truncated: boolean;
  policy_disclaimer: string;
  sla: "not_configured";
  risk: "not_configured";
};

export type SimulatorContext = {
  generation: number;
  revision: number;
  nextSequence: number;
};

export function simulatorContext(snapshot: CaseSummary): SimulatorContext {
  return {
    generation: snapshot.generation,
    revision: snapshot.revision,
    nextSequence: (snapshot.downstream?.sequence ?? 0) + 1,
  };
}

export function sameSimulatorContext(
  left: SimulatorContext,
  right: SimulatorContext,
) {
  return (
    left.generation === right.generation &&
    left.revision === right.revision &&
    left.nextSequence === right.nextSequence
  );
}
export type BusinessHandoff = Omit<Disposition, "published_at"> & {
  claim_id: string;
  acr_id: string;
  release_id: string;
  fields: Proposal;
  claimed_at: string;
  synthetic: true;
};
export type BusinessAssessment = Assessment<
  { generation: number; dossier: Dossier },
  Proposal,
  BusinessHandoff
> & { current?: boolean };
export type BusinessPolicy = {
  policy: {
    id: string;
    approval_level: string;
    freshness_max_age_seconds: number;
  };
  digest: string;
  disclaimer: string;
  unresolved_decisions: string[];
  roles: {
    subject: string;
    role: string;
    divisions: string[];
    approval_levels: string[];
  }[];
};

export function reviewGrant(
  policy: BusinessPolicy | null,
  session: Session,
  dossier: Dossier,
) {
  if (!session.permissions.includes("review"))
    return "An independent COE reviewer with current eligibility can record a decision.";
  if (policy?.policy.id !== dossier.policy_id || !policy.policy.approval_level)
    return "Refresh the workspace to verify the current review grant.";
  const grant = policy.roles.find(({ subject }) => subject === session.subject);
  return grant?.role === "independent_coe" &&
    grant.divisions.includes(dossier.division) &&
    grant.approval_levels.includes(policy.policy.approval_level)
    ? ""
    : "This fixture identity lacks review eligibility for this division or approval level.";
}
export type BusinessIntent = {
  operation: string;
  target: string;
  request_key: string;
  state: IntentState;
  error: DeskError | null;
  created_at: string;
};

export const unresolved = (state: IntentState) =>
  state === "prepared" || state === "unknown" || state === "not_sent";

export type SourceFreshness = "fresh" | "stale" | "refresh_required";
type SourceEvidence = Pick<CaseSummary, "source_as_of" | "source_fresh">;
export type ServerObservation = {
  date: string | null;
  sentAt: number;
  receivedAt: number;
};

export function sourceDeadline(
  source: SourceEvidence | null,
  maxAge: unknown,
  observation: ServerObservation | null,
): number | null {
  if (
    !source ||
    !observation?.date ||
    typeof maxAge !== "number" ||
    !Number.isSafeInteger(maxAge) ||
    maxAge <= 0
  )
    return null;
  const reported = Date.parse(observation.date);
  const sourceAsOf = Date.parse(source.source_as_of);
  if (
    !Number.isFinite(reported) ||
    new Date(reported).toUTCString() !== observation.date ||
    !Number.isFinite(sourceAsOf)
  )
    return null;
  // HTTP Date is rounded to seconds. Anchor its next second at request send
  // time to account conservatively for both rounding and response transit.
  const upperBoundAtSend = reported + 1000;
  if (sourceAsOf > upperBoundAtSend) return null;
  return observation.sentAt + (sourceAsOf + maxAge * 1000 - upperBoundAtSend);
}

export function sourceFreshness(
  source: SourceEvidence | null,
  deadline: number | null,
  monotonicNow: number,
  snapshotReady: boolean,
): SourceFreshness {
  if (!snapshotReady || !source) return "refresh_required";
  if (!source.source_fresh) return "stale";
  if (deadline === null) return "refresh_required";
  return monotonicNow < deadline ? "fresh" : "stale";
}
