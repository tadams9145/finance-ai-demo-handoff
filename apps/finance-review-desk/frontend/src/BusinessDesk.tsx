import { useCallback, useEffect, useRef, useState } from "react";
import {
  Archive,
  ClipboardList,
  FileText,
  Plus,
  RefreshCw,
  Search,
  ShieldCheck,
  X,
} from "lucide-react";
import { DeskRequestError, request, requestKey } from "./api";
import type { Decision, DecisionBody, DeskReleases, Session } from "./api";
import {
  businessAssessmentPath,
  businessPath,
  casePath,
  sourceDeadline,
  sourceFreshness,
  unresolved,
} from "./business-api";
import type {
  BusinessAssessment,
  BusinessIntent,
  BusinessPolicy,
  CaseSnapshot,
  CaseSummary,
  Dossier,
  ServerObservation,
} from "./business-api";
import { BusinessAssessmentPanel, Facts } from "./BusinessAssessment";
import { BusinessDossier, emptyDossier } from "./BusinessDossier";
import { BusinessOperations } from "./BusinessOperations";
import { activeRun, recommendation, utc, words } from "./presentation";
import { ReleaseOverview } from "./ReleaseOverview";
import {
  Badge,
  Button,
  Disclosure,
  Loading,
  Modal,
  Notice,
  SectionTitle,
} from "./ui";

const errorMessage = (error: unknown) =>
  error instanceof DeskRequestError
    ? error.message
    : "The Desk could not complete the request.";
const denied = (error: unknown) =>
  error instanceof DeskRequestError && [401, 403, 404].includes(error.status);

type Selection = { caseId?: string; assessmentId?: string };
const selectionUrl = ({ caseId, assessmentId }: Selection) =>
  `#/business${caseId ? `/${encodeURIComponent(caseId)}` : ""}${assessmentId ? `/${encodeURIComponent(assessmentId)}` : ""}`;
function readSelection(): Selection {
  try {
    const [view, caseId, assessmentId] = location.hash
      .slice(2)
      .split("/")
      .map(decodeURIComponent);
    if (view !== "business" || !caseId || !/^ACR-[0-9]{1,24}$/.test(caseId))
      return {};
    return {
      caseId,
      assessmentId: /^asm_[a-f0-9]{32}$/.test(assessmentId ?? "")
        ? assessmentId
        : undefined,
    };
  } catch {
    return {};
  }
}

function useDeskRead<T>(url: string | null, onError: (error: unknown) => void) {
  const [data, setData] = useState<{
    url: string;
    value: T;
    observation: ServerObservation;
  } | null>(null);
  const [state, setState] = useState<{
    url: string;
    loading: boolean;
    error: string;
  } | null>(null);
  const pending = useRef<AbortController | null>(null);
  const reload = useCallback(
    async (quiet = false) => {
      if (!url) return;
      pending.current?.abort();
      const controller = new AbortController();
      pending.current = controller;
      if (!quiet) setState({ url, loading: true, error: "" });
      try {
        const sentAt = performance.now();
        let date: string | null = null;
        const value = await request<T>(url, {
          signal: controller.signal,
          onResponseDate: (value) => {
            date = value;
          },
        });
        if (!controller.signal.aborted) {
          setData({
            url,
            value,
            observation: { date, sentAt, receivedAt: performance.now() },
          });
          setState({ url, loading: false, error: "" });
        }
      } catch (error) {
        if (!controller.signal.aborted) {
          if (denied(error))
            setData((current) => (current?.url === url ? null : current));
          setState({ url, loading: false, error: errorMessage(error) });
          onError(error);
        }
      }
    },
    [url, onError],
  );
  useEffect(() => {
    void reload();
    return () => pending.current?.abort();
  }, [reload]);
  const current = state?.url === url ? state : null;
  return {
    value: data?.url === url ? data.value : null,
    observation: data?.url === url ? data.observation : null,
    loading: Boolean(url && (!current || current.loading)),
    error: current?.error ?? "",
    reload,
  };
}

type Mutation = {
  caseId: string;
  operation: string;
  path: string;
  body?: object;
  method?: "PUT";
  success?: string;
  recovering?: boolean;
  requiresFreshSource?: boolean;
  result: "case" | "assessment" | "downstream" | "replay";
};
type Confirmation = {
  title: string;
  description: string;
  request?: Mutation;
  danger?: boolean;
};
export type RunMutation = (
  mutation: Mutation,
  confirm?: Omit<Confirmation, "request">,
) => void;

type SavedDraft = { dossier: Dossier; generation: number };
type QueueFilter = "all" | "review" | "assigned" | "disposition";
const workflowName = "finance-acr-business-v1";
const roleNames: Record<string, string> = {
  specialist: "Specialist",
  independent_coe: "Independent COE reviewer",
  controls_observer: "Controls observer",
  supervisor: "Supervisor",
};

export function queueMetrics(cases: CaseSummary[]) {
  return {
    total: cases.length,
    pending: cases.filter(
      (item) => item.current_run?.status === "awaiting_review",
    ).length,
    continue: cases.filter(
      (item) =>
        item.current_disposition?.current &&
        item.current_disposition.recommendation === "continue",
    ).length,
    returned: cases.filter(
      (item) =>
        item.current_disposition?.current &&
        item.current_disposition.recommendation === "return",
    ).length,
  };
}

export function BusinessDesk({
  session,
  onSessionError,
  onDirty,
  onBusy,
}: {
  session: Session;
  onSessionError: (error: unknown) => void;
  onDirty: (dirty: boolean) => void;
  onBusy: (busy: boolean) => void;
}) {
  const [selection, setSelection] = useState<Selection>(readSelection);
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<QueueFilter>("all");
  const searchRef = useRef<HTMLInputElement>(null);
  const [draft, setDraft] = useState<SavedDraft | null>(null);
  const [dossierDirty, setDossierDirty] = useState(false);
  const [reasons, setReasons] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState("");
  const acting = useRef(false);
  const [confirmation, setConfirmation] = useState<Confirmation | null>(null);
  const trigger = useRef<HTMLElement | null>(null);
  const [failure, setFailure] = useState("");
  const [announcement, setAnnouncement] = useState("");
  const [locallyUnknown, setLocallyUnknown] = useState<
    Record<string, Mutation>
  >({});
  const [now, setNow] = useState(Date.now);
  const [monotonicNow, setMonotonicNow] = useState(() => performance.now());
  const caseList = useDeskRead<{ cases: CaseSummary[] }>(
    businessPath + "/cases",
    onSessionError,
  );
  const assessmentList = useDeskRead<{ assessments: BusinessAssessment[] }>(
    businessPath + "/assessments",
    onSessionError,
  );
  const intentList = useDeskRead<{ intents: BusinessIntent[] }>(
    businessPath + "/intents",
    onSessionError,
  );
  const policy = useDeskRead<BusinessPolicy>(
    businessPath + "/policy",
    onSessionError,
  );
  const releases = useDeskRead<DeskReleases>("/releases", onSessionError);
  const cases = caseList.value?.cases ?? [];
  const caseId = selection.caseId ?? cases[0]?.acr_id;
  const caseDetail = useDeskRead<CaseSnapshot>(
    caseId ? casePath(caseId) : null,
    onSessionError,
  );
  const snapshot = caseDetail.value;
  const sourceReadReady = !caseDetail.loading && !caseDetail.error;
  const maxSourceAge =
    snapshot?.dossier.policy_id === policy.value?.policy.id
      ? policy.value?.policy.freshness_max_age_seconds
      : null;
  const deadline = sourceDeadline(
    snapshot,
    maxSourceAge,
    caseDetail.observation,
  );
  const sourceStatus = sourceFreshness(
    snapshot,
    deadline,
    Math.max(monotonicNow, caseDetail.observation?.receivedAt ?? 0),
    sourceReadReady,
  );
  const currentDisposition =
    sourceStatus === "fresh" && snapshot?.current_disposition?.current
      ? snapshot.current_disposition
      : null;
  const assessments = assessmentList.value?.assessments ?? [];
  const caseAssessments = assessments.filter(
    (item) => item.inputs.dossier.acr_id === caseId,
  );
  const activeAssessment = caseAssessments.find(
    (item) => item.run_id === snapshot?.current_run?.run_id && item.run_id,
  );
  const unacknowledgedAssessment = caseAssessments.find(
    (item) =>
      item.inputs.generation === snapshot?.generation &&
      unresolved(item.intent_state),
  );
  const assessmentId =
    selection.assessmentId ??
    activeAssessment?.id ??
    unacknowledgedAssessment?.id;
  const assessmentDetail = useDeskRead<BusinessAssessment>(
    assessmentId ? businessAssessmentPath(assessmentId) : null,
    onSessionError,
  );
  const assessment =
    assessmentDetail.value?.inputs.dossier.acr_id === caseId
      ? assessmentDetail.value
      : null;
  const packetKey = assessment?.review?.packet_digest
    ? `${assessment.id}:${assessment.review.packet_digest}`
    : "";
  const visibleCases = cases.filter((item) => {
    const matches =
      `${item.acr_id} ${item.agreement_id} ${item.assignment?.assignee ?? ""}`
        .toLowerCase()
        .includes(query.trim().toLowerCase());
    return (
      matches &&
      (filter === "all" ||
        (filter === "review" &&
          item.current_run?.status === "awaiting_review" &&
          item.source_fresh) ||
        (filter === "assigned" &&
          item.assignment?.assignee === session.subject) ||
        (filter === "disposition" && item.current_disposition?.current))
    );
  });
  const metrics = queueMetrics(cases);
  const canSubmit = session.permissions.includes("submit");
  const filters: [QueueFilter, string][] = [
    ["all", "All"],
    ["review", "Review"],
    ["disposition", "Dispositions"],
  ];
  if (canSubmit) filters.splice(1, 0, ["assigned", "Assigned to me"]);
  const currentPolicyRole = policy.value?.roles.find(
    ({ subject }) => subject === session.subject,
  )?.role;
  const indexLoading = caseList.loading || assessmentList.loading;
  const pendingIntents = (intentList.value?.intents ?? []).filter(({ state }) =>
    unresolved(state),
  );
  const knownIntents = new Set([
    ...(intentList.value?.intents ?? []).map(({ request_key }) => request_key),
    ...assessments
      .filter(({ subject }) => subject === session.subject)
      .map(({ request_key }) => request_key),
    ...(assessment?.decision_intents ?? [])
      .filter(({ subject }) => subject === session.subject)
      .map(({ request_key }) => request_key),
  ]);
  const localPending = Object.entries(locallyUnknown).filter(
    ([key]) => !knownIntents.has(key),
  );
  const pendingCurrent =
    pendingIntents.some(
      ({ target }) =>
        target === caseId ||
        target === assessmentId ||
        target === assessment?.run_id,
    ) || localPending.some(([, intent]) => intent.caseId === caseId);
  const fresh =
    !caseDetail.loading &&
    !caseDetail.error &&
    !assessmentDetail.loading &&
    !assessmentDetail.error;
  const requestPending = Boolean(busy);

  function go(next: Selection, focus = false) {
    setSelection(next);
    if (location.hash !== selectionUrl(next))
      history.pushState(null, "", selectionUrl(next));
    setFailure("");
    if (focus)
      requestAnimationFrame(() =>
        document.getElementById("business-detail-heading")?.focus(),
      );
  }

  const hasLocalPending = localPending.length > 0;
  useEffect(() => {
    const sync = () => setSelection(readSelection());
    window.addEventListener("hashchange", sync);
    window.addEventListener("popstate", sync);
    return () => {
      window.removeEventListener("hashchange", sync);
      window.removeEventListener("popstate", sync);
    };
  }, []);
  useEffect(() => {
    const update = () => {
      setNow(Date.now());
      setMonotonicNow(performance.now());
    };
    const timer = window.setInterval(update, 10000);
    window.addEventListener("focus", update);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener("focus", update);
    };
  }, []);
  useEffect(() => {
    if (deadline === null || sourceStatus !== "fresh") return;
    const remaining = Math.max(0, Math.ceil(deadline - performance.now()));
    const timer = window.setTimeout(
      () => setMonotonicNow(performance.now()),
      remaining,
    );
    return () => window.clearTimeout(timer);
  }, [deadline, sourceStatus]);
  useEffect(() => {
    onDirty(
      dossierDirty ||
        Object.values(reasons).some((reason) => Boolean(reason.trim())) ||
        hasLocalPending,
    );
    return () => onDirty(false);
  }, [dossierDirty, reasons, hasLocalPending, onDirty]);
  useEffect(() => {
    onBusy(requestPending || Boolean(confirmation));
    return () => onBusy(false);
  }, [requestPending, confirmation, onBusy]);

  const runStatus = assessment?.run?.status;
  const reloadCase = caseDetail.reload;
  const reloadAssessment = assessmentDetail.reload;
  useEffect(() => {
    if (
      !activeRun(runStatus) ||
      caseDetail.error ||
      assessmentDetail.error ||
      requestPending
    )
      return;
    let count = 0;
    let stopped = false;
    let timer: number;
    const check = async () => {
      await Promise.all([reloadCase(true), reloadAssessment(true)]);
      if (!stopped && ++count < 20) timer = window.setTimeout(check, 2500);
    };
    timer = window.setTimeout(check, 2500);
    return () => {
      stopped = true;
      window.clearTimeout(timer);
    };
  }, [
    runStatus,
    caseDetail.error,
    assessmentDetail.error,
    reloadCase,
    reloadAssessment,
    requestPending,
  ]);

  function refresh() {
    void caseList.reload();
    void assessmentList.reload();
    void intentList.reload();
    void policy.reload();
    void releases.reload();
    void reloadCase();
    void reloadAssessment();
  }

  function openConfirmation(value: Confirmation) {
    trigger.current =
      document.activeElement instanceof HTMLElement
        ? document.activeElement
        : null;
    setConfirmation(value);
  }

  const runMutation: RunMutation = (mutation, confirm) => {
    if (acting.current) return;
    if (confirm) openConfirmation({ ...confirm, request: mutation });
    else void mutate(mutation);
  };

  async function mutate(mutation: Mutation) {
    if (acting.current) return;
    if (
      mutation.requiresFreshSource &&
      !mutation.recovering &&
      (snapshot?.acr_id !== mutation.caseId ||
        sourceFreshness(
          snapshot,
          deadline,
          performance.now(),
          sourceReadReady,
        ) !== "fresh")
    ) {
      setMonotonicNow(performance.now());
      setConfirmation(null);
      setFailure("Source freshness changed. Check the case before continuing.");
      return;
    }
    acting.current = true;
    setBusy(mutation.operation);
    setFailure("");
    setAnnouncement("");
    const key =
      mutation.body && "request_key" in mutation.body
        ? String(mutation.body.request_key)
        : "";
    try {
      const next = await request<BusinessAssessment | CaseSnapshot | object>(
        mutation.path,
        { csrf: session.csrf, body: mutation.body, method: mutation.method },
      );
      if (key)
        setLocallyUnknown((previous) =>
          Object.fromEntries(
            Object.entries(previous).filter(([id]) => id !== key),
          ),
        );
      if (mutation.result === "assessment" && "inputs" in next) {
        if (
          mutation.operation === "assessment" ||
          mutation.operation === "assessment replay"
        )
          go({ caseId: next.inputs.dossier.acr_id, assessmentId: next.id });
        if (next.review?.decision && packetKey)
          setReasons((previous) => ({ ...previous, [packetKey]: "" }));
      }
      if (
        mutation.result === "case" &&
        "dossier" in next &&
        mutation.operation === "dossier"
      ) {
        if (!mutation.recovering || !draft) {
          setDraft(null);
          go({ caseId: next.acr_id }, true);
        }
      }
      setAnnouncement(mutation.success ?? "Saved state updated.");
    } catch (error) {
      onSessionError(error);
      if (key && error instanceof DeskRequestError && error.uncertain) {
        setLocallyUnknown((previous) => ({ ...previous, [key]: mutation }));
        setFailure(
          "The Desk could not confirm the acknowledgement. Refresh the saved state or explicitly replay the original request.",
        );
      } else {
        if (key)
          setLocallyUnknown((previous) =>
            Object.fromEntries(
              Object.entries(previous).filter(([id]) => id !== key),
            ),
          );
        setFailure(errorMessage(error));
      }
    } finally {
      refresh();
      acting.current = false;
      setBusy("");
      setConfirmation(null);
    }
  }

  function openDraft(next: SavedDraft) {
    setFailure("");
    setDraft(next);
    requestAnimationFrame(() =>
      document.getElementById("business-detail-heading")?.focus(),
    );
  }

  function saveDossier(dossier: Dossier, reason: string) {
    if (!draft) return;
    const mutation: Mutation = {
      caseId: dossier.acr_id,
      operation: "dossier",
      path: casePath(dossier.acr_id),
      method: "PUT",
      body: {
        dossier,
        reason: reason || undefined,
        expected_generation: draft.generation,
        request_key: requestKey(),
      },
      result: "case",
      success: "Source dossier saved.",
    };
    runMutation(
      mutation,
      draft.generation
        ? {
            title: "Save source update",
            description: `A material update to ${dossier.acr_id} will supersede the current generation and its review eligibility. The prior assessment remains in case history. Request the replacement assessment separately.`,
          }
        : undefined,
    );
  }

  function submitAssessment() {
    if (!snapshot) return;
    const title = snapshot.current_run
      ? "Request another assessment"
      : "Request assessment";
    runMutation(
      {
        caseId: snapshot.acr_id,
        operation: "assessment",
        path: businessPath + "/assessments",
        body: {
          generation: snapshot.generation,
          dossier: snapshot.dossier,
          request_key: requestKey(),
        },
        result: "assessment",
        requiresFreshSource: true,
        success: "Assessment request recorded.",
      },
      {
        title,
        description: `${snapshot.acr_id} · Generation ${snapshot.generation} · Source revision ${snapshot.revision}. ${snapshot.current_run ? "This creates a new assessment for the same generation." : "The new assessment uses the active Desk release."}`,
      },
    );
  }

  function recordDecision(decision: Decision, replay?: DecisionBody) {
    if (!assessment?.review || !caseId) return;
    const body = replay ?? {
      packet_digest: assessment.review.packet_digest,
      decision,
      reason: reasons[packetKey]?.trim(),
      request_key: requestKey(),
    };
    runMutation(
      {
        caseId,
        operation: replay ? "decision replay" : "decision",
        path: businessAssessmentPath(assessment.id) + "/decisions",
        body,
        result: "assessment",
        requiresFreshSource: !replay,
        success: "Review decision recorded.",
      },
      replay
        ? undefined
        : {
            title:
              decision === "reject"
                ? "Reject assessment"
                : `Approve ${recommendation(assessment.review.packet.fields.recommendation).toLowerCase()}`,
            description:
              decision === "reject"
                ? "Record the reason and end this assessment without publishing its proposal."
                : "Endorse the exact packet for a local disposition. The approved recommendation will remain attached to this decision.",
            danger: decision === "reject",
          },
    );
  }

  function saveDisposition() {
    if (!assessment || !caseId) return;
    runMutation({
      caseId,
      operation: "handoff",
      path: businessAssessmentPath(assessment.id) + "/consume",
      body: { request_key: requestKey() },
      result: "assessment",
      requiresFreshSource: true,
      success: "Local disposition saved.",
    });
  }

  const readErrors = [
    caseList.error,
    assessmentList.error,
    intentList.error,
    policy.error,
  ].filter(Boolean);
  const draftPending =
    draft &&
    (pendingIntents.some((intent) => intent.target === draft.dossier.acr_id) ||
      localPending.some(([, intent]) => intent.operation === "dossier"));
  return (
    <>
      <div className="desk-intro">
        <div>
          <h1 id="desk-heading" tabIndex={-1}>
            ACR Finance Review Desk
          </h1>
          <p>Source dossiers, independent review and local dispositions.</p>
        </div>
        <div className="actions">
          {canSubmit && (
            <Button
              tone="primary"
              disabled={requestPending || Boolean(draft)}
              onClick={() =>
                openDraft({ dossier: emptyDossier(), generation: 0 })
              }
            >
              <Plus aria-hidden="true" /> New dossier
            </Button>
          )}
          <Button
            disabled={requestPending || indexLoading}
            pending={indexLoading}
            onClick={refresh}
          >
            <RefreshCw aria-hidden="true" /> Refresh workspace
          </Button>
        </div>
      </div>
      <p className="business-mode">
        <Badge tone="info">Business workflow</Badge>
        <code>{workflowName}</code>
        {currentPolicyRole && (
          <span>
            {roleNames[currentPolicyRole] ?? words(currentPolicyRole)}
          </span>
        )}
      </p>
      <Facts
        className="status-strip business-metrics"
        items={[
          ["Cases loaded", metrics.total],
          ["Runs awaiting review", metrics.pending],
          ["Current continues", metrics.continue],
          ["Current returns", metrics.returned],
        ]}
      />
      <ReleaseOverview
        catalog={releases.value}
        status={
          releases.loading
            ? "loading"
            : releases.error
              ? "unavailable"
              : "ready"
        }
      />
      {readErrors.length > 0 && (
        <Notice tone="danger">
          Workspace data could not be fully refreshed.{" "}
          {Array.from(new Set(readErrors)).join(" ")}
        </Notice>
      )}
      {failure && <Notice tone="danger">{failure}</Notice>}
      <div role="status" className="business-feedback">
        {announcement}
      </div>
      {(pendingIntents.length > 0 || localPending.length > 0) && (
        <section
          className="panel detail-card business-recovery"
          aria-label="Unconfirmed requests"
        >
          <SectionTitle
            icon={<RefreshCw aria-hidden="true" />}
            title="Unconfirmed requests"
          />
          <p>
            Refresh to check saved state. Replay sends the original request with
            its original key.
          </p>
          <ul className="history-list">
            {pendingIntents.map((intent) => (
              <li key={intent.request_key}>
                <div className="business-row">
                  <p>
                    <strong>{words(intent.operation)}</strong> ·{" "}
                    <code>{intent.target}</code> · {utc(intent.created_at)}
                  </p>
                  <Button
                    disabled={requestPending}
                    onClick={() =>
                      runMutation({
                        caseId: intent.target,
                        operation:
                          intent.operation === "source_update"
                            ? "dossier"
                            : "intent replay",
                        path: `${businessPath}/intents/${encodeURIComponent(intent.request_key)}/replay`,
                        body: {},
                        result:
                          intent.operation === "source_update"
                            ? "case"
                            : "replay",
                        recovering: true,
                        success: "Original request acknowledged.",
                      })
                    }
                  >
                    Replay original {words(intent.operation).toLowerCase()}
                  </Button>
                </div>
              </li>
            ))}
            {localPending.map(([key, intent]) => (
              <li key={key}>
                <div className="business-row">
                  <p>
                    <strong>{words(intent.operation)}</strong> ·{" "}
                    <code>{intent.caseId}</code>
                  </p>
                  <Button
                    disabled={requestPending}
                    onClick={() => runMutation({ ...intent, recovering: true })}
                  >
                    Replay original {intent.operation}
                  </Button>
                </div>
              </li>
            ))}
          </ul>
        </section>
      )}
      <div className="workspace business-workspace">
        <aside className="queue panel" aria-labelledby="business-queue-heading">
          <div className="queue-head">
            <div className="queue-title">
              <span className="section-icon">
                <ClipboardList aria-hidden="true" />
              </span>
              <h2 id="business-queue-heading">Cases</h2>
            </div>
            <div className="search-field">
              <Search aria-hidden="true" />
              <input
                type="search"
                aria-label="Search cases"
                ref={searchRef}
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder="Search ID, agreement or assignee"
              />
              {query && (
                <Button
                  tone="ghost"
                  className="icon-button"
                  aria-label="Clear search"
                  onClick={() => {
                    setQuery("");
                    searchRef.current?.focus();
                  }}
                >
                  <X aria-hidden="true" />
                </Button>
              )}
            </div>
            <div
              className="actions business-queue-filters"
              role="group"
              aria-label="Case filters"
            >
              {filters.map(([value, label]) => (
                <Button
                  key={value}
                  tone={filter === value ? "outline" : "ghost"}
                  aria-pressed={filter === value}
                  onClick={() => setFilter(value)}
                >
                  {label}
                </Button>
              ))}
            </div>
          </div>
          <p className="queue-meta">
            {visibleCases.length} of {cases.length} loaded
          </p>
          {caseList.loading && !cases.length ? (
            <div className="queue-message">
              <Loading>Loading cases</Loading>
            </div>
          ) : visibleCases.length ? (
            <ul className="queue-list">
              {visibleCases.map((item) => (
                <li key={item.acr_id}>
                  <button
                    type="button"
                    className="queue-row"
                    aria-current={
                      !draft && item.acr_id === caseId ? "true" : undefined
                    }
                    disabled={requestPending || Boolean(draft)}
                    onClick={() => go({ caseId: item.acr_id }, true)}
                  >
                    <span className="row-line">
                      <strong className="queue-id">{item.acr_id}</strong>
                      <span className="row-release">
                        Generation {item.generation}
                      </span>
                    </span>
                    <span className="row-customer">
                      {item.agreement_id} ·{" "}
                      {item.assignment?.assignee ?? "Unassigned"}
                    </span>
                    <span className="row-line">
                      <span>
                        {item.current_run
                          ? words(item.current_run.status)
                          : "No assessment"}
                      </span>
                      {item.current_disposition?.current && (
                        <Badge
                          tone={
                            item.current_disposition.recommendation === "return"
                              ? "warning"
                              : "success"
                          }
                        >
                          {recommendation(
                            item.current_disposition.recommendation,
                          )}
                        </Badge>
                      )}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          ) : (
            <p className="queue-message empty-queue">
              {caseList.error
                ? "Case list unavailable. Refresh to try again."
                : query || filter !== "all"
                  ? "No cases match the current filters."
                  : "No dossiers have been saved."}
            </p>
          )}
        </aside>
        {draft ? (
          <BusinessDossier
            initial={draft.dossier}
            generation={draft.generation}
            locked={requestPending || Boolean(draftPending)}
            saving={busy === "dossier"}
            onSave={saveDossier}
            onDirty={setDossierDirty}
            onClose={(dirty) => {
              if (dirty)
                openConfirmation({
                  title: "Discard unsaved dossier edits?",
                  description:
                    "Close the editor and discard the text entered since opening it.",
                  danger: true,
                });
              else setDraft(null);
            }}
          />
        ) : (
          <article className="detail panel">
            <header className="detail-header">
              <div>
                <h2 tabIndex={-1} id="business-detail-heading">
                  {snapshot?.acr_id ?? caseId ?? "Select a case"}
                </h2>
                <p>
                  {snapshot
                    ? `${snapshot.agreement_id} · ${snapshot.division} · Source revision ${snapshot.revision}`
                    : "Open a dossier to inspect changes and disposition history."}
                </p>
              </div>
              {snapshot && canSubmit && (
                <Button
                  disabled={
                    requestPending ||
                    caseDetail.loading ||
                    Boolean(caseDetail.error || pendingCurrent)
                  }
                  onClick={() =>
                    openDraft({
                      dossier: snapshot.dossier,
                      generation: snapshot.generation,
                    })
                  }
                >
                  <FileText aria-hidden="true" /> Update source dossier
                </Button>
              )}
            </header>
            <div className="detail-body">
              {caseDetail.error && (
                <Notice tone="danger">{caseDetail.error}</Notice>
              )}
              {caseDetail.loading && !snapshot && (
                <Loading>Opening case</Loading>
              )}
              {snapshot && (
                <>
                  <section
                    className="detail-card"
                    aria-label="Current case state"
                  >
                    <SectionTitle
                      icon={<ClipboardList aria-hidden="true" />}
                      title="Current case state"
                    />
                    <Facts
                      items={[
                        ["Generation", snapshot.generation],
                        ["Source as of", utc(snapshot.source_as_of)],
                        [
                          "Freshness",
                          sourceStatus === "fresh"
                            ? "Fresh"
                            : sourceStatus === "stale"
                              ? "Stale or incomplete"
                              : "Refresh required",
                        ],
                        [
                          "Execution",
                          snapshot.current_run
                            ? words(snapshot.current_run.status)
                            : "No assessment",
                        ],
                        [
                          "Current disposition",
                          currentDisposition
                            ? recommendation(currentDisposition.recommendation)
                            : snapshot.current_disposition &&
                                sourceStatus === "refresh_required"
                              ? "Refresh required"
                              : "None",
                        ],
                      ]}
                    />
                    {snapshot.current_disposition && (
                      <p className="helper">
                        Published{" "}
                        {utc(snapshot.current_disposition.published_at)} · Run{" "}
                        <code>{snapshot.current_disposition.run_id}</code>
                      </p>
                    )}
                    {currentDisposition &&
                      snapshot.current_run?.run_id !==
                        currentDisposition.run_id && (
                        <Notice>
                          A prior approved disposition is still current. The
                          latest assessment is shown separately.
                        </Notice>
                      )}
                    {sourceStatus === "stale" && (
                      <Notice tone="warning">
                        Update the dossier with current, complete source
                        evidence before requesting assessment or review.
                      </Notice>
                    )}
                    {sourceStatus === "refresh_required" && (
                      <Notice tone="warning">
                        Refresh the case to verify source freshness.
                      </Notice>
                    )}
                    <Disclosure
                      title={`Dossier · ${snapshot.dossier.changes.length} change ${snapshot.dossier.changes.length === 1 ? "line" : "lines"}`}
                    >
                      <Facts
                        className="metadata"
                        items={[
                          ["Effective date", snapshot.dossier.effective_on],
                          ["OPA status", words(snapshot.dossier.opa_status)],
                          [
                            "Complete source coverage",
                            snapshot.dossier.coverage_complete ? "Yes" : "No",
                          ],
                        ]}
                      />
                      <ul className="business-findings">
                        {snapshot.dossier.changes.map((change, index) => (
                          <li
                            key={`${change.id}-${index}`}
                            className="business-finding"
                          >
                            <h4>
                              <code>{change.id}</code> · {words(change.kind)}
                            </h4>
                            <Facts
                              items={[
                                ["Current", change.current ?? "Missing"],
                                ["Requested", change.requested ?? "Missing"],
                                ["PC1", change.pc1 ?? "Missing"],
                                ["Preferred", change.preferred ?? "Missing"],
                                [
                                  "Currency / unit",
                                  `${change.currency} / ${change.unit}`,
                                ],
                                [
                                  "Source document",
                                  <code>{change.document_id}</code>,
                                ],
                              ]}
                            />
                          </li>
                        ))}
                      </ul>
                      {snapshot.dossier.documents.map((document) => (
                        <Disclosure
                          title={`Source document ${document.id}`}
                          key={document.id}
                        >
                          <pre
                            tabIndex={0}
                            aria-label={`Source document ${document.id}`}
                          >
                            {document.text}
                          </pre>
                        </Disclosure>
                      ))}
                    </Disclosure>
                    {canSubmit && (
                      <div className="actions">
                        <Button
                          tone="primary"
                          disabled={
                            requestPending ||
                            Boolean(
                              pendingCurrent ||
                              caseDetail.error ||
                              caseDetail.loading ||
                              sourceStatus !== "fresh" ||
                              unacknowledgedAssessment,
                            )
                          }
                          onClick={submitAssessment}
                        >
                          {snapshot.current_run
                            ? "Request another assessment"
                            : "Request assessment"}
                        </Button>
                      </div>
                    )}
                  </section>
                  {assessmentDetail.error && (
                    <Notice tone="danger">{assessmentDetail.error}</Notice>
                  )}
                  {!assessment && assessmentDetail.loading && (
                    <Loading>Opening assessment</Loading>
                  )}
                  {assessment && (
                    <BusinessAssessmentPanel
                      key={`${assessment.id}:${assessment.review?.packet_digest ?? ""}`}
                      assessment={assessment}
                      snapshot={snapshot}
                      session={session}
                      reason={reasons[packetKey] ?? ""}
                      onReason={(reason) =>
                        setReasons((previous) => ({
                          ...previous,
                          [packetKey]: reason,
                        }))
                      }
                      onDecide={recordDecision}
                      onConsume={saveDisposition}
                      onReplayAssessment={() =>
                        runMutation({
                          caseId: snapshot.acr_id,
                          operation: "assessment replay",
                          path:
                            businessAssessmentPath(assessment.id) + "/replay",
                          result: "assessment",
                          success: "Original assessment request acknowledged.",
                        })
                      }
                      onReplayDecision={(intent) =>
                        recordDecision(intent.decision, {
                          packet_digest: intent.packet_digest,
                          decision: intent.decision,
                          reason: intent.reason,
                          request_key: intent.request_key,
                        })
                      }
                      onRefresh={() => {
                        void reloadCase();
                        void reloadAssessment();
                      }}
                      onError={onSessionError}
                      fresh={fresh}
                      sourceStatus={sourceStatus}
                      pending={pendingCurrent}
                      busy={requestPending}
                      loading={assessmentDetail.loading || caseDetail.loading}
                      now={now}
                    />
                  )}
                  <section className="detail-card" aria-label="Case history">
                    <SectionTitle
                      icon={<Archive aria-hidden="true" />}
                      title="Case history"
                    />
                    {caseAssessments.length === 0 &&
                      snapshot.history.length === 0 && (
                        <p>No recorded history yet.</p>
                      )}
                    {caseAssessments.length > 0 && (
                      <ul className="history-list">
                        {caseAssessments.map((item) => (
                          <li key={item.id}>
                            <Button
                              tone={
                                item.id === assessmentId ? "outline" : "ghost"
                              }
                              aria-current={
                                item.id === assessmentId ? "true" : undefined
                              }
                              disabled={requestPending}
                              onClick={() =>
                                go(
                                  {
                                    caseId: snapshot.acr_id,
                                    assessmentId: item.id,
                                  },
                                  true,
                                )
                              }
                            >
                              <ShieldCheck aria-hidden="true" /> Generation{" "}
                              {item.inputs.generation} · Release v
                              {item.release_version} ·{" "}
                              {words(
                                item.last_observed_status ?? item.intent_state,
                              )}{" "}
                              · {utc(item.created_at)}
                            </Button>
                          </li>
                        ))}
                      </ul>
                    )}
                    {snapshot.history.length > 0 && (
                      <Disclosure title="Superseded generations">
                        <ol className="timeline">
                          {snapshot.history.map((entry) => (
                            <li key={entry.generation}>
                              <strong>
                                Generation {entry.generation} · Source revision{" "}
                                {entry.revision}
                              </strong>
                              <span>
                                {utc(entry.changed_at)}
                                {entry.reason ? ` · ${entry.reason}` : ""}
                              </span>
                              {entry.disposition && (
                                <p>
                                  Historical disposition ·{" "}
                                  {recommendation(
                                    entry.disposition.recommendation,
                                  )}{" "}
                                  · {utc(entry.disposition.published_at)}
                                </p>
                              )}
                            </li>
                          ))}
                        </ol>
                        {snapshot.history_truncated && (
                          <p className="helper">
                            The server returned its retained history window.
                          </p>
                        )}
                      </Disclosure>
                    )}
                  </section>
                  <BusinessOperations
                    key={snapshot.acr_id}
                    snapshot={snapshot}
                    policy={policy.value}
                    session={session}
                    fresh={!caseDetail.error && !caseDetail.loading}
                    busy={requestPending || pendingCurrent}
                    mutate={runMutation}
                    onRefreshCase={reloadCase}
                    onError={onSessionError}
                  />
                </>
              )}
            </div>
          </article>
        )}
      </div>
      {policy.value && (
        <section className="panel detail-card business-policy">
          <SectionTitle
            icon={<ShieldCheck aria-hidden="true" />}
            title="Demonstration policy"
          />
          <p>{policy.value.disclaimer}</p>
          <Disclosure title="Policy version and pending decisions">
            <Facts
              className="metadata"
              items={[
                ["Policy digest", <code>{policy.value.digest}</code>],
                [
                  "Unresolved decisions",
                  policy.value.unresolved_decisions.join(", "),
                ],
              ]}
            />
          </Disclosure>
        </section>
      )}
      <Modal
        title={confirmation?.title ?? "Confirm action"}
        description={confirmation?.description ?? ""}
        open={Boolean(confirmation)}
        pending={requestPending}
        onOpenChange={(open) => {
          if (!open) setConfirmation(null);
        }}
        onRestoreFocus={() => {
          const element = trigger.current;
          if (
            element?.isConnected &&
            !(element instanceof HTMLButtonElement && element.disabled)
          )
            element.focus();
          else document.getElementById("business-detail-heading")?.focus();
        }}
      >
        <div className="actions modal-actions">
          <Button
            disabled={requestPending}
            onClick={() => setConfirmation(null)}
          >
            Cancel
          </Button>
          <Button
            tone={confirmation?.danger ? "danger" : "primary"}
            disabled={requestPending}
            pending={requestPending}
            onClick={() => {
              if (confirmation?.request) void mutate(confirmation.request);
              else {
                setDraft(null);
                setConfirmation(null);
              }
            }}
          >
            {confirmation?.request ? confirmation.title : "Discard edits"}
          </Button>
        </div>
      </Modal>
    </>
  );
}
