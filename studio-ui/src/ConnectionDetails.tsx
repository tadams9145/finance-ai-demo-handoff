import { ArrowRight, Network } from "lucide-react";
import { WorkflowGlyph } from "./workflow-icons";
import { ProviderIdentity } from "./provider-identity";
import type { EdgeSpec, Step } from "./types";

export const executionExitLabels = {
  next: "Next",
  yes: "Yes",
  no: "No",
  approved: "Approved",
} satisfies Record<EdgeSpec["port"], string>;

export function executionConnectionId({ source, port, target }: EdgeSpec) {
  return `${source}|${port}|${target}`;
}

export function connectionMappings(edge: EdgeSpec, destination?: Step) {
  if (!destination || destination.id !== edge.target || edge.source === "input")
    return [];
  return Object.entries(destination.bindings)
    .filter(([, binding]) => binding.source === edge.source)
    .map(([input, binding]) => ({
      input,
      outputPath: [binding.field, ...(binding.path ?? [])],
    }));
}

export function ConnectionDetails({
  edge,
  source,
  destination,
  sourceConnection,
  destinationConnection,
}: {
  edge: EdgeSpec;
  source?: Step;
  destination?: Step;
  sourceConnection?: string;
  destinationConnection?: string;
}) {
  const mappings = connectionMappings(edge, destination);

  return (
    <div className="connection-detail inspector-body">
      <dl className="connection-endpoints">
        <div>
          <dt>Source step</dt>
          <dd>
            <span title={edge.source}>{source?.label ?? edge.source}</span>
            {source?.kind === "operation" && (
              <ProviderIdentity connection={sourceConnection} compact />
            )}
          </dd>
        </div>
        <div>
          <dt>Exit</dt>
          <dd>
            <WorkflowGlyph kind="condition" size={14} />{" "}
            {executionExitLabels[edge.port]}
          </dd>
        </div>
        <div>
          <dt>Destination step</dt>
          <dd>
            <span title={edge.target}>{destination?.label ?? edge.target}</span>
            {destination?.kind === "operation" && (
              <ProviderIdentity connection={destinationConnection} compact />
            )}
          </dd>
        </div>
      </dl>
      <section
        className="connection-mappings"
        aria-labelledby="connection-mappings-heading"
      >
        <h3
          className="inspector-section-title"
          id="connection-mappings-heading"
        >
          <Network size={16} aria-hidden="true" /> Field mappings
        </h3>
        {mappings.length ? (
          <>
            <p className="section-description">
              Source outputs mapped to destination inputs.
            </p>
            <ul>
              {mappings.map(({ input, outputPath }) => (
                <li key={input}>
                  <code>
                    {outputPath
                      .map((segment, index) =>
                        /[.-]|^\d/.test(segment)
                          ? `[${JSON.stringify(segment)}]`
                          : index === 0
                            ? segment
                            : `.${segment}`,
                      )
                      .join("")}
                  </code>
                  <span className="sr-only"> maps to </span>
                  <ArrowRight size={14} aria-hidden="true" />
                  <code>{input}</code>
                </li>
              ))}
            </ul>
          </>
        ) : (
          <p className="section-description">
            No fields are mapped from this source to this destination.
          </p>
        )}
      </section>
    </div>
  );
}
