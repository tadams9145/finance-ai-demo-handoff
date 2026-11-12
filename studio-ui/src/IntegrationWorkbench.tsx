import { useEffect, useRef, useState } from "react";
import { Download, Loader2, Play, Plug, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Choice, Field } from "@/components/ui/field";
import { Textarea } from "@/components/ui/textarea";
import { StudioRequestError } from "../../packages/eva-workflow-client/src/errors";
import {
  matches,
  parseReleaseContract,
  releaseIdPattern,
  type ReleaseContract,
  type ReleaseManifest,
} from "../../packages/eva-workflow-client/src/release-contract";
import { integrationArchive } from "./integration-archive";
import type { Release, Run } from "./types";

type Language = "python" | "typescript";
type Project = { files: Record<string, string>; manifest: ReleaseManifest };
type Api = <T>(
  path: string,
  method?: "GET" | "POST",
  body?: string,
  decode?: (text: string) => Promise<T>,
) => Promise<T>;
type Intent = { releaseId: string; text: string; key: string };
type Entry = {
  text?: string;
  error?: { message: string; invalidInput: boolean };
  response?: Run;
  unknown?: Intent;
};

const runIdPattern = /^run_[a-f0-9]{24}$/;
const languages = [
  { value: "python", label: "Python" },
  { value: "typescript", label: "TypeScript" },
];
const runStatuses = new Set<Run["status"]>([
  "queued",
  "running",
  "recovering",
  "awaiting_review",
  "completed",
  "blocked",
  "rejected",
]);
const loadFailure =
  "The published release contract could not be verified. Refresh releases and try again.";

function confirmRelease(contract: ReleaseContract, expected: Release) {
  const release = contract.release;
  if (
    release.id !== expected.id ||
    release.workflow_id !== expected.workflow_id ||
    release.digest !== expected.digest ||
    release.version !== expected.version
  )
    throw new Error(loadFailure);
  return release;
}

export function IntegrationWorkbench({
  api,
  work,
  workflowId,
  currentRelease,
  active,
  busy,
  canSubmit,
  openRun,
}: {
  api: Api;
  work: (label: string, task: () => Promise<void>) => Promise<void>;
  workflowId: string;
  currentRelease: Release | null;
  active: boolean;
  busy: string;
  canSubmit: boolean;
  openRun: (id?: string) => void;
}) {
  const [releases, setReleases] = useState<Release[] | null>(null);
  const [listError, setListError] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const [selections, setSelections] = useState<Record<string, string>>({});
  const [contract, setContract] = useState<ReleaseContract | null>(null);
  const [contractError, setContractError] = useState("");
  const [language, setLanguage] = useState<Language>("python");
  const [entries, setEntries] = useState<Record<string, Entry>>({});
  const [lastDownload, setLastDownload] = useState<{
    releaseId: string;
    language: Language;
  }>();
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const inFlight = useRef(false);
  const selectedId = selections[workflowId] ?? "";
  const candidates = (releases ?? []).filter(
    (item) =>
      item.workflow_id === workflowId && matches(item.id, releaseIdPattern),
  );
  if (
    currentRelease?.workflow_id === workflowId &&
    !candidates.some((item) => item.id === currentRelease.id)
  ) {
    candidates.push(currentRelease);
  }
  candidates.sort((left, right) => right.version - left.version);
  const selected = candidates.find((item) => item.id === selectedId);
  const release =
    selected &&
    contract?.release.id === selected.id &&
    contract.release.digest === selected.digest &&
    contract.release.version === selected.version
      ? contract.release
      : null;
  const { text = "", error, unknown, response } = entries[selectedId] ?? {};
  const invalidInput = error?.invalidInput ?? false;
  useEffect(() => {
    if (active && invalidInput && !busy) inputRef.current?.focus();
  }, [active, invalidInput, busy]);

  useEffect(() => {
    if (!active) return;
    let current = true;
    setListError(false);
    void api<Release[]>("/releases").then(
      (items) => {
        if (current) setReleases(items);
      },
      () => {
        if (current) setListError(true);
      },
    );
    return () => {
      current = false;
    };
  }, [active, api, currentRelease?.id, refresh]);

  const selectedDigest = selected?.digest;
  const selectedVersion = selected?.version;
  useEffect(() => {
    if (
      !active ||
      !selectedId ||
      !selectedDigest ||
      selectedVersion === undefined
    )
      return;
    let current = true;
    setContractError("");
    void api(
      `/releases/${selectedId}/contract`,
      "GET",
      undefined,
      parseReleaseContract,
    ).then(
      (next) => {
        if (!current) return;
        if (
          next.release.id !== selectedId ||
          next.release.digest !== selectedDigest ||
          next.release.version !== selectedVersion ||
          next.release.workflow_id !== workflowId
        ) {
          setContractError(selectedId);
          return;
        }
        setContract(next);
      },
      () => {
        if (current) setContractError(selectedId);
      },
    );
    return () => {
      current = false;
    };
  }, [
    active,
    api,
    refresh,
    selectedId,
    selectedDigest,
    selectedVersion,
    workflowId,
  ]);

  function updateEntry(id: string, changes: Entry) {
    setEntries((previous) => ({
      ...previous,
      [id]: { ...previous[id], ...changes },
    }));
  }

  function changeInput(value: string) {
    updateEntry(selectedId, { text: value, error: undefined });
  }

  async function submit() {
    if (!release || busy || !canSubmit || inFlight.current) return;
    const body = text.trim();
    if (unknown && unknown.text !== text) return;
    try {
      const parsed: unknown = JSON.parse(body);
      if (!parsed || typeof parsed !== "object" || Array.isArray(parsed))
        throw new Error();
    } catch {
      updateEntry(selectedId, {
        error: { message: "Enter a valid JSON object.", invalidInput: true },
      });
      return;
    }
    updateEntry(selectedId, { error: undefined });
    const intent = unknown ?? {
      releaseId: release.id,
      text,
      key: crypto.randomUUID(),
    };
    inFlight.current = true;
    try {
      await work("Submitting run", async () => {
        try {
          // Keep the submitted JSON text so validation and replay see the same input.
          const result = await api<Run>(
            "/submissions",
            "POST",
            `{"release_id":${JSON.stringify(intent.releaseId)},"inputs":${body},"idempotency_key":${JSON.stringify(intent.key)}}`,
          );
          if (
            !matches(result?.id, runIdPattern) ||
            result.release_id !== release.id ||
            result.release_digest !== release.digest ||
            result.version !== release.version ||
            !runStatuses.has(result.status)
          ) {
            throw new Error("Invalid acknowledgement.");
          }
          updateEntry(release.id, { response: result, unknown: undefined });
        } catch (error) {
          if (
            !unknown &&
            error instanceof StudioRequestError &&
            error.outcome === "rejected"
          ) {
            updateEntry(release.id, {
              error: {
                message: error.message,
                invalidInput: ["invalid_inputs", "invalid_request"].includes(
                  error.code,
                ),
              },
            });
          } else {
            updateEntry(release.id, { unknown: intent });
          }
        }
      });
    } finally {
      inFlight.current = false;
    }
  }

  async function download() {
    if (!release || busy) return;
    setLastDownload(undefined);
    await work("Preparing integration project", async () => {
      const project = await api<Project>(
        `/releases/${release.id}/integration?language=${language}`,
      );
      const manifest = project.manifest;
      if (
        manifest?.schema_version !== 1 ||
        manifest.workflow_id !== release.workflow_id ||
        manifest.release_id !== release.id ||
        manifest.release_digest !== release.digest ||
        manifest.release_version !== release.version
      )
        throw new Error(
          "The generated project did not match the selected release.",
        );
      confirmRelease(
        await parseReleaseContract(project.files["release-contract.json"]),
        release,
      );
      const zip = integrationArchive(project.files);
      const link = document.createElement("a");
      const url = URL.createObjectURL(
        new Blob([zip], { type: "application/zip" }),
      );
      link.href = url;
      link.download = `${release.workflow_id}-v${release.version}-${language}.zip`;
      document.body.append(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      setLastDownload({ releaseId: release.id, language });
    });
  }

  return (
    <section
      className="contract-card integration-workbench"
      aria-labelledby="integration-heading"
    >
      <h3 id="integration-heading" className="contract-card-heading">
        <Plug size={18} aria-hidden="true" /> Integrate this workflow
      </h3>
      <div className="contract-grid">
        <div className="contract-column">
          <Field label="Integration release">
            <Choice
              label="Integration release"
              placeholder="Select a published version…"
              value={selected?.id ?? ""}
              items={candidates.map((item) => ({
                value: item.id,
                label: `Version ${item.version}`,
              }))}
              disabled={!!busy || candidates.length === 0}
              onChange={(id) => {
                setSelections((previous) => ({
                  ...previous,
                  [workflowId]: id,
                }));
              }}
            />
          </Field>
          {listError ? (
            <p role="alert" className="inline-error">
              Published versions could not be refreshed.
            </p>
          ) : candidates.length === 0 ? (
            <p role="status" className="section-description">
              {releases
                ? "Publish the workflow in Builder to create an integration release."
                : "Loading published versions…"}
            </p>
          ) : null}
          {contractError === selectedId && selectedId ? (
            <p role="alert" className="inline-error">
              {loadFailure}
            </p>
          ) : selected && !release ? (
            <p role="status" className="section-description">
              Verifying the release contract…
            </p>
          ) : null}
          {(listError || (contractError === selectedId && selectedId)) && (
            <div>
              <Button
                type="button"
                variant="outline"
                onClick={() => setRefresh((previous) => previous + 1)}
              >
                <RefreshCw size={15} aria-hidden="true" /> Refresh releases
              </Button>
            </div>
          )}
          {release && (
            <>
              <dl className="integration-release">
                <div>
                  <dt>Published version</dt>
                  <dd>{release.version}</dd>
                </div>
                <div>
                  <dt>Release ID</dt>
                  <dd>
                    <code>{release.id}</code>
                  </dd>
                </div>
                <div>
                  <dt>Release digest</dt>
                  <dd>
                    <code>{release.digest}</code>
                  </dd>
                </div>
              </dl>
              <Field label="Project language">
                <Choice
                  label="Project language"
                  value={language}
                  items={languages}
                  disabled={!!busy}
                  onChange={(next) => {
                    setLanguage(next as Language);
                  }}
                />
              </Field>
              <div className="contract-actions items-center">
                <Button
                  type="button"
                  variant="outline"
                  disabled={!!busy}
                  aria-busy={busy === "Preparing integration project"}
                  onClick={() => void download()}
                >
                  {busy === "Preparing integration project" ? (
                    <Loader2 className="spin" size={15} aria-hidden="true" />
                  ) : (
                    <Download size={15} aria-hidden="true" />
                  )}
                  Download project
                </Button>
                <span role="status" className="field-hint">
                  {lastDownload?.releaseId === release.id &&
                  lastDownload.language === language
                    ? "Project download started."
                    : ""}
                </span>
              </div>
            </>
          )}
        </div>
        <div className="contract-column">
          <form
            noValidate
            onSubmit={(event) => {
              event.preventDefault();
              void submit();
            }}
          >
            <Field label="Integration inputs" htmlFor="integration-input">
              <Textarea
                id="integration-input"
                className="resize-none font-mono"
                ref={inputRef}
                value={text}
                rows={7}
                spellCheck={false}
                disabled={!release || !!busy}
                onChange={(event) => changeInput(event.target.value)}
                aria-invalid={invalidInput}
                aria-describedby={
                  invalidInput ? "integration-input-error" : undefined
                }
              />
            </Field>
            {error && (
              <p
                id="integration-input-error"
                role="alert"
                className="inline-error"
              >
                {error.message}
              </p>
            )}
            {!canSubmit && (
              <p className="section-description">
                This fixture identity can download projects. A submit grant is
                required to run them in Studio.
              </p>
            )}
            {unknown && (
              <div className="integration-outcome">
                <p role="alert" className="inline-error">
                  Run acceptance is unknown. Check Run history before
                  resubmitting with the same release, inputs and request key.
                </p>
                <div className="contract-actions">
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() => openRun()}
                  >
                    Open Run history
                  </Button>
                  {unknown.text !== text && (
                    <Button
                      type="button"
                      variant="outline"
                      disabled={!!busy}
                      onClick={() => changeInput(unknown.text)}
                    >
                      Restore submitted inputs
                    </Button>
                  )}
                </div>
              </div>
            )}
            <div className="contract-actions">
              <Button
                type="button"
                variant="outline"
                disabled={!release || !!busy}
                onClick={() =>
                  release &&
                  changeInput(
                    JSON.stringify(
                      release.material.spec.example_input,
                      null,
                      2,
                    ),
                  )
                }
              >
                Use release example inputs
              </Button>
              <Button
                type="submit"
                aria-busy={busy === "Submitting run"}
                disabled={
                  !release ||
                  !canSubmit ||
                  !!busy ||
                  (!!unknown && unknown.text !== text)
                }
              >
                {busy === "Submitting run" ? (
                  <Loader2 className="spin" size={15} aria-hidden="true" />
                ) : (
                  <Play size={15} aria-hidden="true" />
                )}
                {unknown
                  ? "Resubmit same run request"
                  : "Submit integration run"}
              </Button>
            </div>
          </form>
          <section aria-labelledby="integration-response-heading">
            <h4 id="integration-response-heading">Run response</h4>
            {response ? (
              <>
                <p role="status" className="section-description">
                  Last accepted response ·{" "}
                  {response.status.replaceAll("_", " ")}
                </p>
                <pre
                  className="code-block"
                  tabIndex={0}
                  aria-label="Integration run response JSON"
                >
                  {JSON.stringify(response, null, 2)}
                </pre>
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => openRun(response.id)}
                >
                  Inspect accepted run
                </Button>
              </>
            ) : (
              <p className="section-description">
                The response appears after you submit a run.
              </p>
            )}
          </section>
        </div>
      </div>
    </section>
  );
}
