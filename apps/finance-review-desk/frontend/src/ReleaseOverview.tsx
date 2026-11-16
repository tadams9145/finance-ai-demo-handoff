import type { DeskReleases } from "./api";
import { Badge, Disclosure } from "./ui";

export type ReleaseStatus = "loading" | "ready" | "unavailable";

export function ReleaseOverview({
  catalog,
  status,
}: {
  catalog: DeskReleases | null;
  status: ReleaseStatus;
}) {
  const checked = status === "ready";
  const activeLabel = checked ? "Active" : "Active when checked";
  return (
    <section className="release-overview panel" aria-labelledby="desk-release">
      <div className="release-summary">
        <h2 id="desk-release">Active release for new requests</h2>
        <div className="release-status" role="status">
          {catalog && (
            <Badge tone={checked ? "info" : "neutral"}>
              Version {catalog.active.version}
            </Badge>
          )}
          {status === "loading" && "Checking release…"}
          {status === "unavailable" &&
            (catalog
              ? "Last checked. Refresh queue to try again."
              : "Unavailable. Refresh queue to try again.")}
        </div>
      </div>
      <p className="helper">
        Publishing in Studio makes a release available. The Desk operator adopts
        it separately.
      </p>
      {catalog && (
        <Disclosure title="Desk release history">
          <ul className="release-list" role="list">
            {[...catalog.retained].reverse().map((release) => (
              <li key={release.id}>
                <div className="release-summary">
                  <h3>Version {release.version}</h3>
                  <Badge tone={release.active && checked ? "info" : "neutral"}>
                    {release.active ? activeLabel : "Retained"}
                  </Badge>
                </div>
                <dl className="metadata">
                  <dt>Release ID</dt>
                  <dd>
                    <code>{release.id}</code>
                  </dd>
                  <dt>Release digest</dt>
                  <dd>
                    <code>{release.digest}</code>
                  </dd>
                </dl>
              </li>
            ))}
          </ul>
        </Disclosure>
      )}
    </section>
  );
}
