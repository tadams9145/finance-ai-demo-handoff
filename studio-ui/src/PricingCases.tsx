import { useCallback, useEffect, useRef, useState } from "react";
import { CircleCheck, CircleX, Play, Plus, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Choice, Field } from "@/components/ui/field";
import "./pricing-cases.css";

export type Api = <T>(
  path: string,
  method?: string,
  body?: unknown,
) => Promise<T>;
export type Action = "approve" | "reject";
export type Route = "route" | "return";
export type Outcome = "approved" | "returned";
type Json = Record<string, unknown>;

export interface PricingCase {
  name: string;
  inputs: Json;
  action: Action;
  expected_route: Route;
  expected_outcome: Outcome;
}
export interface CaseResult {
  name: string;
  passed: boolean;
  action: Action;
  expected_route: Route;
  expected_outcome: Outcome;
  actual_route: Route | null;
  actual_outcome: Outcome | null;
  status: string;
  failures: string[];
}
export interface CaseRun {
  mode: string;
  revision: number;
  results: CaseResult[];
  results_digest: string;
  ran_by: string;
  ran_at: string;
}
export interface Confirmation {
  revision: number;
  results_digest: string;
  summary_digest: string;
  confirmed_by: string;
  confirmed_at: string;
}
export interface PricingSummary {
  name: string;
  description: string;
  reads: string[];
  ai_drafts: string[];
  rules: string[];
  decides: string[];
  saves: string[];
  access: string[];
  blocks: { label: string; kind: string; settings: string[] }[];
  connections: string[];
  digest: string;
}
export interface CaseState {
  workflow_id: string;
  revision: number;
  cases: PricingCase[];
  edited_by: string | null;
  edited_at: string | null;
  run: CaseRun | null;
  confirmation: Confirmation | null;
  summary: PricingSummary;
  /** Server readiness for the S3 threshold: at least three passing, both outcomes passing. */
  can_confirm: boolean;
  ready: boolean;
  blockers: string[];
}

/** One editable row. `inputs` is null once the request fields change and must be regenerated. */
export interface CaseForm {
  name: string;
  requested: string;
  opa_status: "none" | "in_flight";
  action: Action;
  expected_route: Route;
  expected_outcome: Outcome;
  inputs: Json | null;
}

export const MIN_CASES = 3;
export const MAX_CASES = 12;
const NAME = /^[a-z][a-z0-9_.-]{0,63}$/;
const PRICE = /^(0|[1-9][0-9]{0,17})\.[0-9]{1,6}$/;

export function caseForm(item: PricingCase): CaseForm {
  const dossier = (item.inputs.dossier ?? {}) as Json;
  const change = ((dossier.changes as Json[] | undefined) ?? [])[0] ?? {};
  return {
    name: item.name,
    requested: String(change.requested ?? "120.00"),
    opa_status: dossier.opa_status === "in_flight" ? "in_flight" : "none",
    action: item.action,
    expected_route: item.expected_route,
    expected_outcome: item.expected_outcome,
    inputs: item.inputs,
  };
}

export function formProblems(forms: CaseForm[]): string[] {
  const problems: string[] = [];
  if (forms.length < MIN_CASES || forms.length > MAX_CASES)
    problems.push(`Write between ${MIN_CASES} and ${MAX_CASES} cases.`);
  const names = new Set<string>();
  forms.forEach((form, index) => {
    const label = form.name || `Case ${index + 1}`;
    if (!NAME.test(form.name))
      problems.push(
        `${label}: use lower-case letters, digits, dots or dashes for the name.`,
      );
    if (names.has(form.name))
      problems.push(`${label}: give every case its own name.`);
    names.add(form.name);
    if (!PRICE.test(form.requested))
      problems.push(`${label}: enter the requested price like 120.00.`);
  });
  return problems;
}

/** The Submit button follows the server's rule and never runs ahead of unsaved edits. */
export function submitAllowed(
  state: CaseState | null,
  dirty: boolean,
): boolean {
  return !!state && state.ready && state.blockers.length === 0 && !dirty;
}

export function confirmAllowed(
  state: CaseState | null,
  dirty: boolean,
): boolean {
  const run = state?.run;
  return (
    !!run &&
    !dirty &&
    state?.can_confirm === true &&
    state.confirmation?.results_digest !== run.results_digest
  );
}

const outcomeLabel: Record<Outcome, string> = {
  approved: "Approved",
  returned: "Returned",
};
const routeLabel: Record<Route, string> = {
  route: "Send to review",
  return: "Return",
};
const actionLabel: Record<Action, string> = {
  approve: "Approve",
  reject: "Return",
};

export function CaseResults({ run }: { run: CaseRun }) {
  return (
    <div className="pricing-results" role="region" aria-label="Case results">
      <p className="pricing-meta">
        Run by {run.ran_by} at {run.ran_at} in a disposable synthetic rehearsal.
      </p>
      <table>
        <thead>
          <tr>
            <th scope="col">Case</th>
            <th scope="col">Reviewer</th>
            <th scope="col">Rules chose</th>
            <th scope="col">Outcome</th>
            <th scope="col">Result</th>
          </tr>
        </thead>
        <tbody>
          {run.results.map((r) => (
            <tr key={r.name} data-passed={r.passed}>
              <th scope="row">{r.name}</th>
              <td>{actionLabel[r.action]}</td>
              <td>
                {r.actual_route ? routeLabel[r.actual_route] : "None"} (expected{" "}
                {routeLabel[r.expected_route]})
              </td>
              <td>
                {r.actual_outcome ? outcomeLabel[r.actual_outcome] : r.status}{" "}
                (expected {outcomeLabel[r.expected_outcome]})
              </td>
              <td>
                {r.passed ? (
                  <span className="pricing-pass">
                    <CircleCheck aria-hidden /> Passed
                  </span>
                ) : (
                  <span className="pricing-fail">
                    <CircleX aria-hidden /> Failed
                    <ul>
                      {r.failures.map((why) => (
                        <li key={why}>{why}</li>
                      ))}
                    </ul>
                  </span>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const sections: [keyof PricingSummary, string][] = [
  ["reads", "What it reads"],
  ["ai_drafts", "What AI drafts"],
  ["rules", "Which rules apply"],
  ["decides", "Who decides"],
  ["saves", "What is saved"],
  ["access", "Access it needs"],
  ["connections", "How the blocks connect"],
];

export function SummaryView({ summary }: { summary: PricingSummary }) {
  return (
    <div
      className="pricing-summary"
      role="region"
      aria-label="Plain-language summary"
    >
      <h4>{summary.name}</h4>
      {summary.description && <p>{summary.description}</p>}
      {sections.map(([key, title]) => (
        <section key={key}>
          <h5>{title}</h5>
          <ul>
            {(summary[key] as string[]).map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        </section>
      ))}
      <section>
        <h5>Every block and setting</h5>
        {summary.blocks.map((block, index) => (
          <details key={`${index}:${block.label}`} open>
            <summary>{block.label}</summary>
            <ul>
              {block.settings.map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
          </details>
        ))}
      </section>
      <p className="pricing-meta">
        Written by code from the workflow definition. No model wrote it.
      </p>
    </div>
  );
}

export function Blockers({ items }: { items: string[] }) {
  if (!items.length)
    return <p className="pricing-ready">Ready to submit for activation.</p>;
  return (
    <ul className="pricing-blockers" aria-label="Before you can submit">
      {items.map((item) => (
        <li key={item}>{item}</li>
      ))}
    </ul>
  );
}

function CaseFormRow({
  form,
  index,
  disabled,
  canRemove,
  onChange,
  onRemove,
}: {
  form: CaseForm;
  index: number;
  disabled: boolean;
  canRemove: boolean;
  onChange: (next: CaseForm) => void;
  onRemove: () => void;
}) {
  const id = `pricing-case-${index}`;
  const request = (patch: Partial<CaseForm>) =>
    onChange({ ...form, ...patch, inputs: null });
  return (
    <fieldset className="pricing-case" disabled={disabled}>
      <legend>Case {index + 1}</legend>
      <Field label="Name" htmlFor={`${id}-name`}>
        <Input
          id={`${id}-name`}
          value={form.name}
          onChange={(e) => onChange({ ...form, name: e.target.value })}
        />
      </Field>
      <Field
        label="Requested price"
        htmlFor={`${id}-price`}
        hint="Made-up value, like 120.00"
      >
        <Input
          id={`${id}-price`}
          inputMode="decimal"
          value={form.requested}
          onChange={(e) => request({ requested: e.target.value })}
        />
      </Field>
      <Field label="Price agreement change in flight">
        <Choice
          label="Price agreement change in flight"
          value={form.opa_status}
          disabled={disabled}
          onChange={(v) =>
            request({ opa_status: v === "in_flight" ? "in_flight" : "none" })
          }
          items={[
            { value: "none", label: "No" },
            { value: "in_flight", label: "Yes" },
          ]}
        />
      </Field>
      <Field label="Reviewer's action">
        <Choice
          label="Reviewer's action"
          value={form.action}
          disabled={disabled}
          onChange={(v) =>
            onChange({ ...form, action: v === "reject" ? "reject" : "approve" })
          }
          items={[
            { value: "approve", label: actionLabel.approve },
            { value: "reject", label: actionLabel.reject },
          ]}
        />
      </Field>
      <Field label="Expected route">
        <Choice
          label="Expected route"
          value={form.expected_route}
          disabled={disabled}
          onChange={(v) =>
            onChange({
              ...form,
              expected_route: v === "return" ? "return" : "route",
            })
          }
          items={[
            { value: "route", label: routeLabel.route },
            { value: "return", label: routeLabel.return },
          ]}
        />
      </Field>
      <Field label="Expected outcome">
        <Choice
          label="Expected outcome"
          value={form.expected_outcome}
          disabled={disabled}
          onChange={(v) =>
            onChange({
              ...form,
              expected_outcome: v === "returned" ? "returned" : "approved",
            })
          }
          items={[
            { value: "approved", label: outcomeLabel.approved },
            { value: "returned", label: outcomeLabel.returned },
          ]}
        />
      </Field>
      {canRemove && (
        <Button type="button" variant="ghost" size="sm" onClick={onRemove}>
          <Trash2 aria-hidden /> Remove case
        </Button>
      )}
    </fieldset>
  );
}

/**
 * Example cases, the plain-language summary and Submit for activation for one draft revision.
 * The server decides pass, readiness and confirmation; this panel only shows its answer.
 */
export function PricingCases({
  api,
  workflowId,
  revision,
  canAuthor,
  canPublish,
  onSubmit,
}: {
  api: Api;
  workflowId: string;
  revision: number;
  canAuthor: boolean;
  canPublish: boolean;
  onSubmit: () => Promise<void>;
}) {
  const [state, setState] = useState<CaseState | null>(null);
  const [forms, setForms] = useState<CaseForm[]>([]);
  const [dirty, setDirty] = useState(false);
  const [busy, setBusy] = useState<"" | "run" | "confirm" | "submit">("");
  const [error, setError] = useState("");
  const sequence = useRef(0);
  const base = `/workflows/${encodeURIComponent(workflowId)}/pricing-cases`;

  const accept = useCallback((next: CaseState) => {
    setState(next);
    setForms(next.cases.map(caseForm));
    setDirty(false);
  }, []);

  useEffect(() => {
    const current = ++sequence.current;
    setState(null);
    setError("");
    api<CaseState>(`${base}?revision=${revision}`)
      .then((next) => current === sequence.current && accept(next))
      .catch((e: Error) => current === sequence.current && setError(e.message));
  }, [api, base, revision, accept]);

  const act = async (
    kind: "run" | "confirm" | "submit",
    work: () => Promise<void>,
  ) => {
    setBusy(kind);
    setError("");
    try {
      await work();
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "The request could not be completed.",
      );
    } finally {
      setBusy("");
    }
  };

  const run = () =>
    act("run", async () => {
      const problems = formProblems(forms);
      if (problems.length) throw new Error(problems.join(" "));
      const cases: PricingCase[] = [];
      for (const form of forms) {
        const inputs =
          form.inputs ??
          (await api<Json>("/pricing-review/example-input", "POST", {
            requested: form.requested,
            opa_status: form.opa_status,
          }));
        cases.push({
          name: form.name,
          inputs,
          action: form.action,
          expected_route: form.expected_route,
          expected_outcome: form.expected_outcome,
        });
      }
      accept(await api<CaseState>(`${base}/test`, "POST", { revision, cases }));
    });

  const confirm = () =>
    act("confirm", async () => {
      if (!state?.run) return;
      accept(
        await api<CaseState>(`${base}/confirm`, "POST", {
          revision,
          results_digest: state.run.results_digest,
          summary_digest: state.summary.digest,
        }),
      );
    });

  const submit = () =>
    act("submit", async () => {
      await onSubmit();
      accept(await api<CaseState>(`${base}?revision=${revision}`));
    });

  const edit = (index: number, next: CaseForm) => {
    setForms((all) => all.map((form, i) => (i === index ? next : form)));
    setDirty(true);
  };
  const editable = canAuthor && !busy;

  return (
    <section className="pricing-cases" aria-labelledby="pricing-cases-title">
      <h3 id="pricing-cases-title">Example cases</h3>
      <p className="pricing-notice" role="note">
        Cases must use made-up data. Never enter real customers, prices or
        people.
      </p>
      {error && (
        <p className="pricing-error" role="alert">
          {error}
        </p>
      )}
      {!state && !error && <p className="pricing-meta">Loading cases…</p>}
      {state && (
        <>
          <div className="pricing-case-list">
            {forms.map((form, index) => (
              <CaseFormRow
                key={index}
                form={form}
                index={index}
                disabled={!editable}
                canRemove={editable && forms.length > MIN_CASES}
                onChange={(next) => edit(index, next)}
                onRemove={() => {
                  setForms((all) => all.filter((_, i) => i !== index));
                  setDirty(true);
                }}
              />
            ))}
          </div>
          {canAuthor && (
            <div className="pricing-actions">
              <Button
                type="button"
                variant="outline"
                disabled={!editable || forms.length >= MAX_CASES}
                onClick={() => {
                  setForms((all) => [
                    ...all,
                    {
                      name: `case-${all.length + 1}`,
                      requested: "120.00",
                      opa_status: "none",
                      action: "approve",
                      expected_route: "route",
                      expected_outcome: "approved",
                      inputs: null,
                    },
                  ]);
                  setDirty(true);
                }}
              >
                <Plus aria-hidden /> Add case
              </Button>
              <Button type="button" disabled={!editable} onClick={run}>
                <Play aria-hidden />{" "}
                {busy === "run" ? "Running cases…" : "Run cases"}
              </Button>
            </div>
          )}
          {dirty && (
            <p className="pricing-meta">
              Cases changed. Run them again to update results.
            </p>
          )}
          {state.run && !dirty && <CaseResults run={state.run} />}
          <SummaryView summary={state.summary} />
          {state.confirmation && !dirty ? (
            <p className="pricing-meta">
              Summary confirmed by {state.confirmation.confirmed_by} at{" "}
              {state.confirmation.confirmed_at}.
            </p>
          ) : (
            canAuthor && (
              <Button
                type="button"
                variant="outline"
                disabled={!!busy || !confirmAllowed(state, dirty)}
                onClick={confirm}
              >
                I have read the summary and it does what I meant
              </Button>
            )
          )}
          <Blockers
            items={dirty ? ["Run the changed cases."] : state.blockers}
          />
          {canPublish && (
            <Button
              type="button"
              disabled={!!busy || !submitAllowed(state, dirty)}
              onClick={submit}
            >
              {busy === "submit" ? "Submitting…" : "Submit for activation"}
            </Button>
          )}
        </>
      )}
    </section>
  );
}
