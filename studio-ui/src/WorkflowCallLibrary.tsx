import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { sha256 } from "../../packages/eva-workflow-client/src/canonical";
import {
  getVerifiedShape,
  parseReleaseContract,
} from "../../packages/eva-workflow-client/src/release-contract";
import { LogicSelect } from "./LogicFields";
import type {
  FrozenRelease,
  LogicPin,
  Release,
  WorkflowExtension,
} from "./types";

export type CallCandidate =
  | { kind: "subworkflow"; release: FrozenRelease }
  | { kind: "extension"; extension: WorkflowExtension; digest: string };

type CallApi = <T>(
  path: string,
  method?: string,
  body?: unknown,
  decode?: (text: string) => Promise<T>,
) => Promise<T>;

export function WorkflowCallLibrary({
  kind,
  workflowId,
  api,
  trigger,
  onClose,
  onUse,
  childDigest,
  extensionPin,
}: {
  kind: CallCandidate["kind"];
  workflowId: string;
  api: CallApi;
  trigger: HTMLElement;
  onClose: () => void;
  onUse: (candidate: CallCandidate) => void;
  childDigest?: string;
  extensionPin?: LogicPin;
}) {
  const [releases, setReleases] = useState<Release[]>([]);
  const [extensions, setExtensions] = useState<
    { extension: WorkflowExtension; digest: string }[]
  >([]);
  const [selection, setSelection] = useState("");
  const [candidate, setCandidate] = useState<CallCandidate | null>(null);
  const [childOutputs, setChildOutputs] = useState<string[]>([]);
  const [header, setHeader] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const heading = useRef<HTMLHeadingElement>(null);
  const isChild = kind === "subworkflow";

  useEffect(() => {
    let alive = true;
    const load = async () => {
      try {
        if (isChild) {
          const rows = await api<Release[]>("/releases");
          if (!alive) return;
          setReleases(rows.filter((item) => item.workflow_id !== workflowId));
        } else {
          const rows = await api<WorkflowExtension[]>("/logic/extensions");
          const catalog = await Promise.all(
            rows.map(async (extension) => ({
              extension,
              digest: await sha256(extension),
            })),
          );
          if (!alive) return;
          setExtensions(catalog);
        }
      } catch {
        if (alive)
          setError(
            isChild
              ? "Published workflows could not be loaded."
              : "Local extensions could not be loaded.",
          );
      } finally {
        if (alive) setLoading(false);
      }
    };
    void load();
    return () => {
      alive = false;
    };
  }, [api, isChild, workflowId]);

  useEffect(() => {
    if (!isChild || !selection) return;
    let alive = true;
    const load = async () => {
      setLoading(true);
      try {
        const summary = releases.find((release) => release.id === selection);
        if (!summary) return;
        const contract = await api(
          `/releases/${summary.id}/contract`,
          "GET",
          undefined,
          parseReleaseContract,
        );
        if (!alive) return;
        const { release } = contract;
        if (
          release.id !== summary.id ||
          release.digest !== summary.digest ||
          release.workflow_id !== summary.workflow_id
        )
          throw new Error("Release identity changed.");
        const [outputs] = getVerifiedShape(contract).publishes.values();
        setChildOutputs((outputs ?? []).map((field) => field.name));
        setHeader(release.material.spec.name);
        setCandidate({ kind: "subworkflow", release });
      } catch {
        if (alive)
          setError(
            "That release is unavailable or its contract could not be verified.",
          );
      } finally {
        if (alive) setLoading(false);
      }
    };
    void load();
    return () => {
      alive = false;
    };
  }, [api, selection, releases, isChild]);

  const pick = (key: string) => {
    setSelection(key);
    setError("");
    setCandidate(null);
    if (!isChild) {
      const match = extensions.find((item) => item.digest === key);
      if (match) {
        setHeader(match.extension.label);
        setCandidate({ kind: "extension", ...match });
      }
    } else if (!key) setLoading(false);
  };
  const alreadyPinned =
    candidate?.kind === "subworkflow"
      ? candidate.release.digest === childDigest
      : candidate?.digest === extensionPin?.digest;
  const inputs =
    candidate?.kind === "subworkflow"
      ? candidate.release.material.spec.inputs
      : candidate?.extension.inputs;
  const outputs =
    candidate?.kind === "subworkflow"
      ? childOutputs
      : candidate?.extension.outputs.map((field) => field.name);
  return (
    <Dialog
      open
      onOpenChange={(open) => {
        if (!open) onClose();
      }}
    >
      <DialogContent
        className="logic-dialog"
        onOpenAutoFocus={(event) => {
          event.preventDefault();
          heading.current?.focus();
        }}
        onCloseAutoFocus={(event) => {
          event.preventDefault();
          trigger.focus();
        }}
      >
        <DialogHeader>
          <DialogTitle ref={heading} tabIndex={-1}>
            {isChild
              ? "Choose a subworkflow release"
              : "Choose a local extension"}
          </DialogTitle>
          <DialogDescription>
            {isChild
              ? "The calling workflow pins this release. The child has its own run and may pause for independent review."
              : "Local extensions declare their permissions, effect and execution limits up front."}
          </DialogDescription>
        </DialogHeader>
        <LogicSelect
          label={isChild ? "Published workflow release" : "Local extension"}
          value={selection}
          onChange={pick}
          options={[
            ["", isChild ? "Choose a release" : "Choose an extension"],
            ...(isChild
              ? releases.map((item): [string, string] => [
                  item.id,
                  `${item.workflow_id} · Version ${item.version}`,
                ])
              : extensions.map(({ digest, extension }): [string, string] => [
                  digest,
                  `${extension.label} · Version ${extension.version}`,
                ])),
          ]}
        />
        {loading && (
          <p role="status">
            Loading {isChild ? "release information" : "local extensions"}…
          </p>
        )}
        {error && (
          <p role="alert" className="inline-error">
            {error}
          </p>
        )}
        {candidate && (
          <section className="logic-subgroup">
            <h3>{header}</h3>
            <dl className="logic-value-list">
              <div>
                <dt>Version</dt>
                <dd>
                  {candidate.kind === "subworkflow"
                    ? candidate.release.version
                    : candidate.extension.version}
                </dd>
              </div>
              <div>
                <dt>Digest</dt>
                <dd>
                  <code>
                    {candidate.kind === "subworkflow"
                      ? candidate.release.digest
                      : candidate.digest}
                  </code>
                </dd>
              </div>
              <div>
                <dt>Inputs</dt>
                <dd>
                  {inputs?.map((field) => field.name).join(", ") || "None"}
                </dd>
              </div>
              <div>
                <dt>Outputs</dt>
                <dd>{outputs?.join(", ") || "None"}</dd>
              </div>
              {candidate.kind === "extension" && (
                <>
                  <div>
                    <dt>Effect</dt>
                    <dd>
                      {candidate.extension.effect === "write"
                        ? "Writes to the synthetic local ledger"
                        : "Pure calculation"}
                    </dd>
                  </div>
                  <div>
                    <dt>Permissions</dt>
                    <dd>
                      {candidate.extension.permissions.join(", ") || "None"}
                    </dd>
                  </div>
                  <div>
                    <dt>Limits</dt>
                    <dd>
                      {candidate.extension.limits.max_steps} steps ·{" "}
                      {candidate.extension.limits.max_bytes} bytes ·{" "}
                      {candidate.extension.limits.timeout_ms} ms
                    </dd>
                  </div>
                </>
              )}
            </dl>
          </section>
        )}
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            Cancel
          </Button>
          <Button
            disabled={!candidate || loading || alreadyPinned}
            onClick={() => {
              if (candidate) onUse(candidate);
            }}
          >
            {isChild ? "Use selected release" : "Use selected extension"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
