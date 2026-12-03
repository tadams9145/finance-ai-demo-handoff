import { useRef } from "react";
import {
  Archive,
  ChevronRight,
  ClipboardList,
  FileText,
  Search,
  UserRoundCheck,
  X,
} from "lucide-react";
import type { ACR, Assessment } from "./api";
import { Badge, Button, Loading, Notice } from "./ui";
import {
  execution,
  fieldsOf,
  recommendation,
  reviewStatus,
  utc,
} from "./presentation";

export type View = "queue" | "review" | "saved";

export const views = {
  queue: {
    label: "ACR queue",
    icon: ClipboardList,
    empty: "No ACRs are available.",
    description:
      "Confirm an ACR revision and its agreement before requesting an assessment.",
  },
  review: {
    label: "COE review",
    icon: UserRoundCheck,
    empty: "No review records are available.",
    description:
      "Review the exact proposed disposition and supporting source evidence.",
  },
  saved: {
    label: "Saved dispositions",
    icon: Archive,
    empty: "No local dispositions have been saved.",
    description:
      "Reopen the exact approved result and its publication receipt.",
  },
} satisfies Record<
  View,
  {
    label: string;
    icon: typeof ClipboardList;
    empty: string;
    description: string;
  }
>;

export type QueueRow = {
  key: string;
  record: ACR | undefined;
  assessment: Assessment | null;
};

export function matches(row: QueueRow, query: string) {
  return [
    row.record?.acr_id ?? row.assessment?.inputs.acr_id,
    row.record?.title,
    row.record?.customer,
    row.record?.agreement_id ?? row.assessment?.inputs.agreement_id,
  ].some((value) =>
    value
      ?.toLocaleLowerCase("en-US")
      .includes(query.trim().toLocaleLowerCase("en-US")),
  );
}

export function Queue({
  view,
  rows,
  total,
  query,
  selected,
  loading,
  error,
  now,
  locked,
  onQuery,
  onSelect,
  onRefresh,
}: {
  view: View;
  rows: QueueRow[];
  total: number;
  query: string;
  selected?: string;
  loading: boolean;
  error: string;
  now: number;
  locked: boolean;
  onQuery: (query: string) => void;
  onSelect: (row: QueueRow) => void;
  onRefresh: () => void;
}) {
  const search = useRef<HTMLInputElement>(null);
  const Icon = views[view].icon;
  return (
    <aside
      className="queue panel"
      aria-labelledby="queue-heading"
      aria-busy={loading}
    >
      <div className="queue-head">
        <div className="queue-title">
          <span className="section-icon">
            <Icon aria-hidden="true" />
          </span>
          <h2 id="queue-heading">{views[view].label}</h2>
        </div>
        <div className="search-field">
          <Search aria-hidden="true" />
          <input
            type="search"
            value={query}
            aria-label={`Search ${views[view].label.toLowerCase()}`}
            placeholder={
              view === "queue" ? "Search ACRs" : "Search by ACR or agreement"
            }
            onChange={(event) => onQuery(event.target.value)}
            ref={search}
          />
          {query && (
            <Button
              tone="ghost"
              className="icon-button"
              aria-label="Clear search"
              onClick={() => {
                onQuery("");
                search.current?.focus();
              }}
            >
              <X aria-hidden="true" />
            </Button>
          )}
        </div>
      </div>
      <div className="queue-meta">
        <span aria-live="polite">
          {rows.length} of {total} {view === "queue" ? "ACRs" : "records"}
        </span>
      </div>
      {error && (
        <div className="queue-message">
          <Notice tone="danger">{error}</Notice>
          <Button onClick={onRefresh} disabled={locked || loading}>
            Refresh queue
          </Button>
        </div>
      )}
      {loading && rows.length === 0 && (
        <div className="queue-message">
          <Loading>Loading records</Loading>
        </div>
      )}
      {!loading && !error && rows.length === 0 && (
        <div className="queue-message empty-queue">
          <FileText aria-hidden="true" />
          <p>{total ? "No records match your search." : views[view].empty}</p>
          {total > 0 && (
            <Button
              onClick={() => {
                onQuery("");
                search.current?.focus();
              }}
            >
              Clear search
            </Button>
          )}
        </div>
      )}
      <ul className="queue-list">
        {rows.map((row) => {
          const { record, assessment } = row;
          const fields = fieldsOf(assessment);
          const input = record ?? assessment?.inputs;
          if (!input) return null;
          return (
            <li key={row.key}>
              <button
                type="button"
                className="queue-row"
                aria-current={selected === row.key ? "true" : undefined}
                disabled={locked}
                onClick={() => onSelect(row)}
              >
                <span className="row-line">
                  <span className="queue-id">
                    {input.acr_id} <span>· Rev {input.revision}</span>
                  </span>
                  <ChevronRight aria-hidden="true" />
                </span>
                <strong>{record?.title ?? "Finance assessment"}</strong>
                <span className="row-customer">
                  {record?.customer ?? input.agreement_id}
                </span>
                <span className="row-line row-bottom">
                  <Badge
                    tone={
                      view === "saved"
                        ? "success"
                        : assessment
                          ? "info"
                          : "neutral"
                    }
                  >
                    {view === "saved" && fields
                      ? recommendation(fields.recommendation)
                      : view === "review" &&
                          reviewStatus(assessment, now) !== "Not requested"
                        ? reviewStatus(assessment, now)
                        : execution(assessment)}
                  </Badge>
                  {assessment && (
                    <span className="row-release">
                      Release v{assessment.release_version}
                    </span>
                  )}
                  {view !== "queue" && (
                    <time dateTime={assessment?.created_at}>
                      {utc(assessment?.created_at)}
                    </time>
                  )}
                </span>
              </button>
            </li>
          );
        })}
      </ul>
    </aside>
  );
}
