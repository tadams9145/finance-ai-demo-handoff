export type Session = {
  authenticated: boolean;
  subject: string | null;
  team: string | null;
  permissions: string[];
  csrf: string;
  synthetic: true;
  workspace_mode?: "legacy" | "business";
};

export type Inputs = { acr_id: string; revision: number; agreement_id: string };
export type ACR = Inputs & {
  customer: string;
  title: string;
  source_as_of: string | null;
  scenario: string;
};

export type FinanceFields = Inputs & {
  recommendation: "continue" | "return";
  guideline_version: string;
  findings: string[];
  source_as_of: string;
  synthetic: true;
};

export type Handoff = {
  fields: FinanceFields;
  run_id: string;
  release_id: string;
  release_digest: string;
  packet_digest: string;
  decision: "approve";
  publication_receipt_id: string;
  saved_at: string;
  springboard_status: "not_connected";
  record_type: "local_coe";
  synthetic: true;
};

export type DeskError = { code: string; message: string; outcome?: string };
export type IntentState =
  "prepared" | "accepted" | "unknown" | "not_sent" | "denied";
export type RunStatus =
  | "queued"
  | "running"
  | "recovering"
  | "awaiting_review"
  | "completed"
  | "blocked"
  | "rejected";
export type Decision = "approve" | "reject";
export type DeskRelease = {
  id: string;
  digest: string;
  version: number;
  workflow_id: string;
};
export type DeskReleases = {
  active: DeskRelease;
  retained: Array<DeskRelease & { active: boolean }>;
};
export type DecisionBody = {
  packet_digest: string;
  decision: Decision;
  reason: string;
  request_key: string;
};
export type CreateBody = Inputs & { request_key: string; supersedes?: string };

export type DecisionIntent = DecisionBody & {
  subject: string;
  intent_state: IntentState;
  error: DeskError | null;
  created_at: string;
};

type ReviewStatus = "pending" | "approved" | "rejected" | "expired";
type Run<Fields = FinanceFields> = {
  id: string;
  status: RunStatus;
  version: number;
  release_id: string;
  release_digest: string;
  result: {
    fields: Fields;
    receipt_id: string;
    review: "pending" | "approved";
  } | null;
  approval: { status: ReviewStatus } | null;
  reason: DeskError | null;
  steps: Array<{
    node_id: string;
    sequence: number;
    label: string;
    status: string;
    time: string;
  }>;
};

export type Review<Fields = FinanceFields> = {
  packet: {
    id: string;
    submitter: string;
    fields: Fields;
    origins: Record<string, string>;
    receipt_digests: Record<string, string>;
    created_at: string;
    expires_at: string;
    evidence_max_age_seconds: number;
  };
  packet_digest: string;
  status: ReviewStatus;
  decision: {
    decision: Decision;
    reviewer: string;
    reason: string;
    decided_at: string;
  } | null;
};

type RunEvent = {
  event_id: string;
  sequence: number;
  time: string;
  type: string;
  status: RunStatus;
};
export type Assessment<
  AssessmentInputs = Inputs,
  Fields = FinanceFields,
  Saved = Handoff,
> = {
  id: string;
  request_key: string;
  inputs: AssessmentInputs;
  subject: string;
  team: string;
  intent_state: IntentState;
  release_id: string;
  release_digest: string;
  release_version: number;
  run_id: string | null;
  created_at: string;
  supersedes: string | null;
  last_observed_status?: RunStatus | null;
  last_observed_review_status?: ReviewStatus | null;
  review_summary?: {
    review_id: string;
    packet_digest: string;
    status: ReviewStatus;
  } | null;
  run: Run<Fields> | null;
  review: Review<Fields> | null;
  handoff: Saved | null;
  error: DeskError | null;
  events: {
    cursor: string | null;
    count: number;
    has_more: boolean;
    reconciliation_required: boolean;
    items: RunEvent[];
    snapshot?: { status: RunStatus; reconciled_at: string } | null;
  };
  decision_intents?: DecisionIntent[];
};

export type Evidence = {
  run_id: string;
  trace: {
    receipts: Array<{
      id: string;
      node_id: string;
      operation_id: string;
      origin: string;
      captured_at: string;
      content_digest: string;
      integrity: "verified";
      payload: Record<string, unknown>;
      lineage: Record<
        string,
        {
          source: string;
          field: string;
          origin: string;
          receipt_id: string | null;
          path: string[];
        }
      >;
    }>;
    truncated: boolean;
    cycles: string[];
  } | null;
  diagnostics: unknown;
};

export class DeskRequestError extends Error {
  constructor(
    readonly status: number,
    readonly detail: DeskError,
  ) {
    super(detail.message);
  }

  get uncertain() {
    return (
      this.status === 0 ||
      this.status >= 500 ||
      ["unknown", "read_only"].includes(this.detail.outcome ?? "")
    );
  }
}

type Options = {
  csrf?: string;
  body?: unknown;
  signal?: AbortSignal;
  method?: "PUT";
  onResponseDate?: (date: string | null) => void;
};

export async function request<T>(
  path: string,
  options: Options = {},
): Promise<T> {
  const method =
    options.method ?? (options.csrf === undefined ? "GET" : "POST");
  const headers = new Headers({ accept: "application/json" });
  if (options.csrf !== undefined) headers.set("x-desk-csrf", options.csrf);
  if (options.body !== undefined)
    headers.set("content-type", "application/json");
  let response: Response;
  try {
    response = await fetch("/desk" + path, {
      method,
      headers,
      body:
        options.body === undefined ? undefined : JSON.stringify(options.body),
      credentials: "same-origin",
      cache: "no-store",
      signal: options.signal,
    });
  } catch (error) {
    if (options.signal?.aborted) throw error;
    throw new DeskRequestError(0, {
      code: "desk_unreachable",
      message:
        "The local Finance Desk could not be reached. Check that it is running and try again.",
    });
  }

  const data = await response.json().catch(() => null);
  if (!response.ok || data === null) {
    const error = data?.error;
    const detail =
      typeof error?.code === "string" && typeof error.message === "string"
        ? { code: error.code, message: error.message, outcome: error.outcome }
        : {
            code: "desk_unavailable",
            message: "The Finance Desk could not complete the request.",
          };
    throw new DeskRequestError(response.ok ? 0 : response.status, detail);
  }
  options.onResponseDate?.(response.headers.get("date"));
  return data as T;
}

export const assessmentPath = (id: string) =>
  "/assessments/" + encodeURIComponent(id);

export function requestKey() {
  return "desk-" + globalThis.crypto.randomUUID();
}

export function sameInput(left: Inputs, right: Inputs) {
  return (
    left.acr_id === right.acr_id &&
    left.revision === right.revision &&
    left.agreement_id === right.agreement_id
  );
}
