import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { Clock3, ListChecks, RefreshCw, UserRound } from "lucide-react";
import { DeskRequestError, request, requestKey } from "./api";
import type { Session } from "./api";
import {
  casePath,
  sameSimulatorContext,
  simulatorContext,
} from "./business-api";
import type {
  BusinessPolicy,
  CaseSnapshot,
  DownstreamSnapshot,
  EventPage,
  SimulatorContext,
} from "./business-api";
import { Facts } from "./BusinessAssessment";
import { utcInput } from "./BusinessDossier";
import type { RunMutation } from "./BusinessDesk";
import { utc } from "./presentation";
import {
  Badge,
  Button,
  Disclosure,
  Notice,
  SectionTitle,
  Timeline,
} from "./ui";

const statusLabels = {
  submitted: "Submitted",
  rejected: "External rejection reported",
  correction_requested: "Correction requested",
  corrected: "Correction recorded",
  approved: "External approval reported",
  posting_pending: "Posting pending",
  posting_succeeded: "Posting success reported",
  posting_failed: "Posting failure reported",
  posting_unknown: "Posting outcome unknown",
} as const;
type Status = keyof typeof statusLabels;
type SimulatorDraft = {
  id: string;
  sequence: string | null;
  revision: string | null;
  status: Status;
  sourceTime: string;
  context: SimulatorContext | null;
};

export function updateSimulatorDraft(
  draft: SimulatorDraft,
  change: Partial<Omit<SimulatorDraft, "context">>,
  context: SimulatorContext,
): SimulatorDraft {
  return { ...draft, ...change, context: draft.context ?? context };
}

export function simulatorDraftValues(
  draft: SimulatorDraft,
  current: SimulatorContext,
) {
  const pinned = draft.context ?? current;
  return {
    sequence: draft.sequence ?? String(pinned.nextSequence),
    revision: draft.revision ?? String(pinned.revision),
    contextChanged: !sameSimulatorContext(pinned, current),
  };
}
const statusLabel = (status: string) =>
  status in statusLabels
    ? statusLabels[status as Status]
    : "Unrecognized simulator status";

function elapsed(seconds: number) {
  return seconds >= 86400
    ? `${Math.floor(seconds / 86400)} d ${Math.floor((seconds % 86400) / 3600)} h`
    : seconds >= 3600
      ? `${Math.floor(seconds / 3600)} h ${Math.floor((seconds % 3600) / 60)} min`
      : seconds >= 60
        ? `${Math.floor(seconds / 60)} min`
        : `${seconds} s`;
}

export function eventReconciliationRequired(
  latest: DownstreamSnapshot | null,
  page: EventPage | null,
  expired: boolean,
) {
  return (
    expired ||
    Boolean(
      page &&
      (page.snapshot?.sequence !== latest?.sequence ||
        page.snapshot?.generation !== latest?.generation ||
        page.snapshot?.current !== latest?.current),
    )
  );
}

export function BusinessOperations({
  snapshot,
  policy,
  session,
  fresh,
  busy,
  mutate,
  onRefreshCase,
  onError,
}: {
  snapshot: CaseSnapshot;
  policy: BusinessPolicy | null;
  session: Session;
  fresh: boolean;
  busy: boolean;
  mutate: RunMutation;
  onRefreshCase: () => Promise<void>;
  onError: (error: unknown) => void;
}) {
  const [assignee, setAssignee] = useState("");
  const [event, setEvent] = useState<SimulatorDraft>({
    id: "",
    sequence: null,
    revision: null,
    status: "submitted",
    sourceTime: "",
    context: null,
  });
  const [invalid, setInvalid] = useState<string | null>(null);
  const [page, setPage] = useState<EventPage | null>(null);
  const [loading, setLoading] = useState(false);
  const [expired, setExpired] = useState(false);
  const [failure, setFailure] = useState("");
  const pending = useRef<AbortController | null>(null);
  const form = useRef<HTMLFormElement>(null);
  const eventPath = casePath(snapshot.acr_id) + "/events";
  const assignmentOptions = (policy?.roles ?? []).filter(
    ({ role, divisions }) =>
      (role === "specialist" || role === "supervisor") &&
      divisions.includes(snapshot.division),
  );
  const assignmentsAllowed = session.permissions.includes("finance_assign");
  const canSimulate = session.permissions.includes("submit");
  const downstream = snapshot.downstream;
  const reconciliationRequired = eventReconciliationRequired(
    downstream,
    page,
    expired,
  );
  const locked = busy || !fresh;
  const eventLocked = locked || loading || reconciliationRequired;
  const context = simulatorContext(snapshot);
  const { sequence, revision, contextChanged } = simulatorDraftValues(
    event,
    context,
  );
  const downstreamCurrent =
    downstream?.current === true &&
    downstream.generation === snapshot.generation;
  const reportLabel = downstreamCurrent
    ? fresh && !reconciliationRequired
      ? "Current simulation status"
      : "Last checked simulation status"
    : "Historical simulation report";
  const currentAssignee = assignee || snapshot.assignment?.assignee || "";

  useEffect(() => () => pending.current?.abort(), []);

  function editEvent(change: Partial<Omit<SimulatorDraft, "context">>) {
    setEvent((draft) => updateSimulatorDraft(draft, change, context));
  }

  async function readEvents(cursor?: string) {
    if (pending.current) return;
    const controller = new AbortController();
    pending.current = controller;
    setLoading(true);
    setFailure("");
    try {
      const next = await request<EventPage>(
        eventPath +
          (cursor
            ? `?cursor=${encodeURIComponent(cursor)}&limit=20`
            : "?limit=20"),
        { signal: controller.signal },
      );
      if (controller.signal.aborted) return;
      setPage(next);
      if (!cursor) {
        await onRefreshCase();
        if (!controller.signal.aborted) setExpired(false);
      }
    } catch (error) {
      if (controller.signal.aborted) return;
      onError(error);
      const cursorExpired =
        error instanceof DeskRequestError &&
        error.detail.code === "finance_cursor_expired";
      if (cursorExpired) setExpired(true);
      if (
        error instanceof DeskRequestError &&
        [401, 403, 404].includes(error.status)
      )
        setPage(null);
      setFailure(
        cursorExpired
          ? "This event cursor expired. Reconcile with the current snapshot before continuing."
          : error instanceof DeskRequestError
            ? error.message
            : "The Desk could not load simulator events.",
      );
    } finally {
      pending.current = null;
      if (!controller.signal.aborted) setLoading(false);
    }
  }

  function assign(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (
      !assignmentsAllowed ||
      locked ||
      !assignmentOptions.some(({ subject }) => subject === currentAssignee)
    )
      return;
    mutate({
      caseId: snapshot.acr_id,
      operation: "assignment",
      path: casePath(snapshot.acr_id) + "/assignment",
      body: {
        assignee: currentAssignee,
        expected_generation: snapshot.generation,
        request_key: requestKey(),
      },
      result: "case",
      success: `Assigned ${snapshot.acr_id} to ${currentAssignee}.`,
    });
  }

  function append(eventSubmit: FormEvent<HTMLFormElement>) {
    eventSubmit.preventDefault();
    if (!canSimulate || eventLocked || contextChanged || pending.current)
      return;
    const eventId = event.id.trim();
    const numeric = (value: string) =>
      /^\d+$/.test(value) &&
      Number.isSafeInteger(Number(value)) &&
      Number(value) > 0;
    const problem = !/^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$/.test(eventId)
      ? "id"
      : !numeric(sequence)
        ? "sequence"
        : !numeric(revision)
          ? "revision"
          : !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z$/.test(
                event.sourceTime,
              ) || !Number.isFinite(Date.parse(event.sourceTime))
            ? "source-time"
            : null;
    setInvalid(problem);
    if (problem) {
      form.current?.querySelector<HTMLInputElement>(`#sim-${problem}`)?.focus();
      return;
    }
    mutate(
      {
        caseId: snapshot.acr_id,
        operation: "simulator event",
        path: eventPath,
        body: {
          event_id: eventId,
          sequence: Number(sequence),
          revision: Number(revision),
          status: event.status,
          source_time: event.sourceTime,
          request_key: requestKey(),
        },
        result: "downstream",
        simulatorContext: context,
        success: "Simulator event recorded.",
      },
      {
        title: "Record simulator event",
        description: `${statusLabel(event.status)} · ${snapshot.acr_id} · Revision ${revision} · Sequence ${sequence}. This records a local event for the simulator.`,
      },
    );
  }

  const labels = {
    id: "Enter an event ID of up to 80 letters, digits, underscores or hyphens.",
    sequence: "Enter a positive whole sequence number.",
    revision: "Enter a positive whole revision number.",
    "source-time": "Enter an ISO UTC timestamp ending in Z.",
  };
  const field = (
    name: keyof typeof labels,
    label: string,
    value: string,
    change: (value: string) => void,
    options: React.InputHTMLAttributes<HTMLInputElement> = {},
  ) => (
    <div className="business-field">
      <label htmlFor={`sim-${name}`}>{label}</label>
      <input
        id={`sim-${name}`}
        required
        {...options}
        value={value}
        onChange={(input) => change(input.target.value)}
        aria-invalid={invalid === name || undefined}
        aria-describedby={invalid === name ? `sim-${name}-error` : undefined}
      />
      {invalid === name && (
        <p className="field-error" id={`sim-${name}-error`}>
          {labels[name]}
        </p>
      )}
    </div>
  );

  return (
    <>
      <section className="detail-card" aria-label="Work management">
        <SectionTitle
          icon={<UserRound aria-hidden="true" />}
          title="Work management"
        />
        <Facts
          items={[
            ["Assignment", snapshot.assignment?.assignee ?? "Unassigned"],
            ["Case age at last check", elapsed(snapshot.age_seconds)],
            ["SLA", "Not configured"],
            ["Risk", "Not configured"],
          ]}
        />
        {snapshot.assignment && (
          <p className="helper">
            Assigned by {snapshot.assignment.assigned_by} ·{" "}
            {utc(snapshot.assignment.assigned_at)}
          </p>
        )}
        {assignmentsAllowed && (
          <form noValidate onSubmit={assign} className="review-form">
            <fieldset className="business-fieldset" disabled={busy}>
              <legend>Eligible demo assignees</legend>
              {assignmentOptions.length ? (
                <div className="actions">
                  {assignmentOptions.map(({ subject }) => (
                    <label key={subject} className="business-choice">
                      <input
                        type="radio"
                        name="assignee"
                        checked={currentAssignee === subject}
                        onChange={() => setAssignee(subject)}
                      />
                      {subject}
                    </label>
                  ))}
                </div>
              ) : (
                <p className="helper">
                  No eligible assignee is available in the loaded division.
                </p>
              )}
            </fieldset>
            <div className="actions">
              <Button
                type="submit"
                disabled={
                  locked ||
                  !currentAssignee ||
                  currentAssignee === snapshot.assignment?.assignee ||
                  !assignmentOptions.some(
                    ({ subject }) => subject === currentAssignee,
                  )
                }
              >
                Save assignment
              </Button>
            </div>
          </form>
        )}
      </section>
      <section className="detail-card" aria-label="Downstream simulator">
        <SectionTitle
          icon={<ListChecks aria-hidden="true" />}
          title="Downstream simulator"
        >
          <Badge tone="info">Synthetic events</Badge>
        </SectionTitle>
        {downstream ? (
          <Facts
            items={[
              [reportLabel, statusLabel(downstream.status)],
              ["Reported generation", downstream.generation],
              ["Source revision", downstream.revision],
              ["Sequence", downstream.sequence],
              ["Source time", utc(downstream.source_time)],
              ["Received", utc(downstream.received_at)],
            ]}
          />
        ) : (
          <p>No simulated downstream status has been recorded.</p>
        )}
        {downstream && !downstreamCurrent && (
          <Notice tone="warning">
            The report belongs to generation {downstream.generation}. The
            current case is generation {snapshot.generation}.
          </Notice>
        )}
        <Disclosure title="Simulated event history">
          <div className="actions">
            <Button
              disabled={loading || busy}
              pending={loading}
              onClick={() => void readEvents()}
            >
              <RefreshCw aria-hidden="true" />{" "}
              {reconciliationRequired
                ? "Reconcile event snapshot"
                : page
                  ? "Refresh event snapshot"
                  : "Load event snapshot"}
            </Button>
            {page?.next_cursor && !reconciliationRequired && (
              <Button
                disabled={loading || busy}
                onClick={() => void readEvents(page.next_cursor ?? undefined)}
              >
                Next event page
              </Button>
            )}
          </div>
          {failure && (
            <Notice tone={expired ? "warning" : "danger"}>{failure}</Notice>
          )}
          {reconciliationRequired && !expired && (
            <p className="helper">
              The case and event history show different reports. Reconcile the
              event snapshot before recording another report.
            </p>
          )}
          {page &&
            (page.events.length ? (
              <Timeline label="Simulated event history">
                {page.events.map((item) => (
                  <li key={item.event_id}>
                    <strong>
                      {statusLabel(item.status)} · Sequence {item.sequence}
                    </strong>
                    <span>
                      Generation {item.generation} · Revision {item.revision} ·{" "}
                      <code>{item.event_id}</code>
                      {item.generation !== snapshot.generation &&
                        " · Historical generation"}
                      {item.current &&
                        downstreamCurrent &&
                        item.sequence === downstream?.sequence &&
                        fresh &&
                        " · Current report"}
                    </span>
                    <span>
                      Source {utc(item.source_time)} · Received{" "}
                      {utc(item.received_at)}
                    </span>
                  </li>
                ))}
              </Timeline>
            ) : (
              <p className="helper">This event page is empty.</p>
            ))}
        </Disclosure>
        {canSimulate && (
          <Disclosure title="Record a simulated source event">
            <p className="helper">
              Enter the source event exactly as received in the fixture. The
              simulator validates revision, sequence and status transitions.
            </p>
            <form
              className="review-form"
              noValidate
              ref={form}
              onSubmit={append}
            >
              <fieldset className="business-fieldset" disabled={busy}>
                <div className="business-fields">
                  {field(
                    "id",
                    "Event ID",
                    event.id,
                    (id) => editEvent({ id }),
                    { maxLength: 80 },
                  )}
                  {field(
                    "sequence",
                    "Sequence",
                    sequence,
                    (next) => editEvent({ sequence: next }),
                    { inputMode: "numeric" },
                  )}
                  {field(
                    "revision",
                    "Source revision",
                    revision,
                    (next) => editEvent({ revision: next }),
                    { inputMode: "numeric" },
                  )}
                  {field(
                    "source-time",
                    "Source timestamp (UTC)",
                    event.sourceTime,
                    (sourceTime) => editEvent({ sourceTime }),
                    { placeholder: "YYYY-MM-DDTHH:MM:SSZ", maxLength: 32 },
                  )}
                </div>
                <div className="actions">
                  <Button
                    onClick={() =>
                      editEvent({ sourceTime: utcInput(new Date()) })
                    }
                  >
                    <Clock3 aria-hidden="true" /> Use current UTC time
                  </Button>
                </div>
                <fieldset className="business-fieldset">
                  <legend>Reported status</legend>
                  <div className="business-fields">
                    {Object.entries(statusLabels).map(([value, label]) => (
                      <label key={value} className="business-choice">
                        <input
                          type="radio"
                          name="sim-status"
                          checked={event.status === value}
                          onChange={() =>
                            editEvent({ status: value as Status })
                          }
                        />
                        {label}
                      </label>
                    ))}
                  </div>
                </fieldset>
              </fieldset>
              <div className="actions">
                <Button
                  type="submit"
                  disabled={eventLocked || contextChanged}
                  aria-describedby={
                    reconciliationRequired
                      ? "sim-reconciliation-required"
                      : contextChanged
                        ? "sim-context-changed"
                        : undefined
                  }
                >
                  Record simulator event
                </Button>
              </div>
              {reconciliationRequired && (
                <p id="sim-reconciliation-required" className="helper">
                  Reconcile the event snapshot in Simulated event history to
                  continue.
                </p>
              )}
              {contextChanged && (
                <Notice tone="warning">
                  <p id="sim-context-changed">
                    The case changed while this event was being drafted. Current
                    generation {context.generation} · Revision{" "}
                    {context.revision} · Next sequence {context.nextSequence}.
                  </p>
                  <Button
                    disabled={eventLocked}
                    onClick={() => setEvent((draft) => ({ ...draft, context }))}
                  >
                    Use current case context
                  </Button>
                </Notice>
              )}
            </form>
          </Disclosure>
        )}
      </section>
    </>
  );
}
