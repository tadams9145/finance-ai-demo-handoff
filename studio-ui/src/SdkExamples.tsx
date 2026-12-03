import { useEffect, useState } from "react";
import { version as sdkVersion } from "../../packages/eva-workflow-client/package.json";
import { Code2, Copy } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Select as SelectRoot,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  authoringExample,
  executionExample,
  sdkLanguages,
  starterCommands,
} from "./sdk-examples";
import type { Draft, Release } from "./types";

function CopyableExample({ label, code }: { label: string; code: string }) {
  const [status, setStatus] = useState<{ code: string; message: string }>();
  async function copy() {
    try {
      await navigator.clipboard.writeText(code);
      setStatus({ code, message: "Copied." });
    } catch {
      setStatus({ code, message: "Select the example text to copy it." });
    }
  }
  return (
    <>
      <pre className="code-block" tabIndex={0} aria-label={label}>
        <code>{code}</code>
      </pre>
      <div className="contract-actions items-center">
        <Button
          type="button"
          variant="outline"
          aria-label={`Copy example: ${label}`}
          onClick={() => void copy()}
        >
          <Copy size={15} aria-hidden="true" /> Copy example
        </Button>
        <span className="field-hint" role="status">
          {status?.code === code ? status.message : ""}
        </span>
      </div>
    </>
  );
}

export function SdkExamples({
  api,
  draft,
  dirty,
  currentRelease,
}: {
  api: <T>(path: string) => Promise<T>;
  draft: Draft;
  dirty: boolean;
  currentRelease: Release | null;
}) {
  const workflowId = draft.spec.id;
  const [releases, setReleases] = useState<Release[] | null>(null);
  const [releaseError, setReleaseError] = useState(false);
  const [selection, setSelection] = useState<{
    workflow: string;
    release: string;
    revision: number;
  }>();
  useEffect(() => {
    let active = true;
    api<Release[]>("/releases").then(
      (items) => {
        if (active) setReleases(items);
      },
      () => {
        if (active) setReleaseError(true);
      },
    );
    return () => {
      active = false;
    };
  }, [api]);

  const candidates =
    releases?.filter((item) => item.workflow_id === workflowId) ?? [];
  if (
    currentRelease?.workflow_id === workflowId &&
    !candidates.some((item) => item.id === currentRelease.id)
  ) {
    candidates.unshift(currentRelease);
  }
  candidates.sort((left, right) => right.version - left.version);
  const release = dirty
    ? undefined
    : (candidates.find(
        (item) =>
          selection?.workflow === workflowId &&
          selection.revision === draft.revision &&
          selection.release === item.id,
      ) ?? candidates.find((item) => item.id === currentRelease?.id));

  return (
    <section className="contract-card" aria-labelledby="sdk-examples-heading">
      <h3 id="sdk-examples-heading" className="contract-card-heading">
        <Code2 size={18} aria-hidden="true" /> SDK examples
      </h3>
      <p className="section-description">
        Install the SDK {sdkVersion} package for your language in the consumer
        project. Set <code>EVA_STUDIO_URL</code> to your loopback Studio URL.
        For fixture identities, set <code>EVA_FIXTURE_ACCESS_CODE</code> locally
        using the code issued by your foreground server.
      </p>
      {!dirty && candidates.length > 0 && (
        <div className="field">
          <span className="field-label" id="sdk-release-label">
            Published release
          </span>
          <SelectRoot
            value={release?.id ?? ""}
            onValueChange={(id) =>
              setSelection({
                workflow: workflowId,
                release: id,
                revision: draft.revision,
              })
            }
          >
            <SelectTrigger aria-labelledby="sdk-release-label">
              <SelectValue placeholder="Select a version…" />
            </SelectTrigger>
            <SelectContent>
              {candidates.map((item) => (
                <SelectItem key={item.id} value={item.id}>
                  Version {item.version}
                </SelectItem>
              ))}
            </SelectContent>
          </SelectRoot>
        </div>
      )}
      <Tabs defaultValue="Python" className="min-w-0">
        <TabsList aria-label="SDK language">
          {sdkLanguages.map((language) => (
            <TabsTrigger key={language} value={language}>
              {language}
            </TabsTrigger>
          ))}
        </TabsList>
        {sdkLanguages.map((language) => (
          <TabsContent key={language} value={language} className="min-w-0">
            <p className="section-description">
              Save either example as{" "}
              <code>
                {language === "Python" ? "example.py" : "example.mts"}
              </code>{" "}
              and run{" "}
              <code>
                {language === "Python"
                  ? "python example.py"
                  : "node example.mts"}
              </code>
              .
            </p>
            <h4 className="font-semibold">Run a published release</h4>
            {release ? (
              <>
                <p className="section-description">
                  Version {release.version} · <code>{release.id}</code>
                </p>
                <p className="section-description">
                  Save input JSON that matches this release as{" "}
                  <code>inputs.json</code>. Save the release, inputs and a
                  unique <code>EVA_REQUEST_KEY</code> (for example, a UUID)
                  together before submitting. Check Run history after an
                  uncertain submission. Replay explicitly with the same key,
                  release and inputs. An accepted run can pause in Review inbox
                  until an independent reviewer makes a decision. Only an active
                  version runs; a release owner must activate it first.
                </p>
                <CopyableExample
                  label={`${language} SDK example`}
                  code={executionExample(language, release)}
                />
              </>
            ) : (
              <p className="section-description" role="status">
                {dirty
                  ? "Your changes are unsaved. Save and publish them in Builder to generate an execution example."
                  : candidates.length
                    ? "Select a published version to generate an execution example."
                    : releaseError
                      ? "Published versions could not be loaded. Reopen API & SDK to retry."
                      : releases
                        ? "This workflow has no published version. Publish the saved draft in Builder first."
                        : "Loading published versions…"}
              </p>
            )}
            <h4 className="font-semibold">Save and publish a definition</h4>
            <p className="section-description">
              Export workflow JSON to <code>{workflowId}.json</code>. This
              example writes a new saved revision using revision{" "}
              {draft.revision} and then publishes it. Use an author identity and
              have the required synthetic operations approved before publishing.
              Reload Studio after running the example to see the new revision.
              The published version cannot run until a different person holding
              the release owner role activates it.
              {dirty && " The JSON export includes your unsaved changes."}
            </p>
            <CopyableExample
              label={
                release
                  ? `${language} SDK authoring example`
                  : `${language} SDK example`
              }
              code={authoringExample(language, draft)}
            />
          </TabsContent>
        ))}
      </Tabs>
      <h4 className="font-semibold">Start and test a local workflow</h4>
      <p className="section-description">
        Install the matching offline developer runtime for the test command. The
        human-review starter tests run in a disposable workspace.
      </p>
      <CopyableExample
        label="Starter and test commands"
        code={starterCommands}
      />
    </section>
  );
}
