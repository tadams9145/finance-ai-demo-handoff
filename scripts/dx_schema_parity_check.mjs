import { readFileSync } from "node:fs";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const sdk = process.argv[2];
const load = (name) => import(pathToFileURL(join(sdk, name)).href);
const [
  {
    bindWorkflow,
    Client,
    compareReleases,
    parseReleaseContract,
    StudioRequestError,
    simulationResponse,
    validateReleaseLock,
  },
  { canonicalJson, parseWireJson },
  { checkPayload, PayloadError },
] = await Promise.all([
  load("index.js"),
  load("canonical.js"),
  load("release-contract.js"),
]);

const document = parseWireJson(readFileSync(0, "utf8"));
if (document.event_cases) {
  const results = Object.create(null);
  const contract = await parseReleaseContract(document.contract);
  for (const {
    name,
    mode,
    cursor,
    limit,
    maxPages,
    replies,
  } of document.event_cases) {
    const paths = [];
    const client = new Client(async (path, options) => {
      if (options.method !== "GET")
        throw new Error("The event reader attempted a write.");
      paths.push(path);
      const reply = replies[paths.length - 1];
      return simulationResponse(canonicalJson(reply.body), reply.status);
    });
    const options = { cursor: cursor ?? undefined, limit };
    let pages = [];
    let accepted = true;
    let code = null;
    try {
      if (mode === "bound") {
        pages = [
          await bindWorkflow(client, contract)
            .reopen(document.run_id)
            .getEvents(options),
        ];
      } else if (mode === "iterate") {
        const observed = [];
        for await (const page of client.eventPages(document.run_id, {
          ...options,
          maxPages,
        }))
          observed.push(page);
        pages = observed;
      } else {
        pages = [await client.getRunEvents(document.run_id, options)];
      }
    } catch (error) {
      if (!(error instanceof StudioRequestError)) throw error;
      accepted = false;
      if (replies.some(({ status }) => status !== 200)) code = error.code;
    } finally {
      client.close();
    }
    results[name] = { accepted, paths, pages, code };
  }
  console.log(JSON.stringify(results));
} else if (document.comparisons) {
  const comparisons = Object.fromEntries(
    await Promise.all(
      document.comparisons.map(async ({ name, before, after }) => [
        name,
        await compareReleases(before, after),
      ]),
    ),
  );
  const locks = Object.fromEntries(
    await Promise.all(
      document.locks.map(async ({ name, wire, contract, version }) => {
        try {
          await validateReleaseLock(wire, contract, {
            generatorVersion: version ?? undefined,
          });
          return [name, true];
        } catch (error) {
          if (
            !(error instanceof StudioRequestError) ||
            error.outcome !== "read_only"
          )
            throw error;
          return [name, false];
        }
      }),
    ),
  );
  console.log(JSON.stringify({ comparisons, locks }));
} else {
  const contract = await parseReleaseContract(document.contract);
  const release = contract.release;
  const runId = "run_" + "2".repeat(24);
  const receiptId = "rcp_" + "3".repeat(24);
  const results = Object.create(null);

  for (const { branch, name, schema, value } of document.cases) {
    try {
      if (!branch) {
        checkPayload(document.schemas[schema], value);
      } else {
        const time = release.created_at;
        const snapshot = {
          id: runId,
          workflow_name: release.material.spec.name,
          release_id: release.id,
          release_digest: release.digest,
          version: release.version,
          status: "completed",
          inputs: { ...release.material.spec.example_input, route: branch },
          steps: [
            {
              sequence: 1,
              node_id: branch,
              label: branch,
              status: "completed",
              time,
              receipt_id: receiptId,
            },
          ],
          receipts: { [branch]: receiptId },
          result: {
            fields: value,
            origins: Object.fromEntries(
              Object.keys(value).map((field) => [field, "caller"]),
            ),
            receipt_id: receiptId,
            review: "pending",
          },
          reason: null,
          created_at: time,
          finished_at: time,
        };
        const wire = canonicalJson(snapshot);
        const client = new Client(async () => ({
          status: 200,
          text: async () => wire,
          json: async () => JSON.parse(wire),
        }));
        try {
          await bindWorkflow(client, contract).reopen(runId).inspect();
        } finally {
          client.close();
        }
      }
      results[name] = true;
    } catch (error) {
      if (
        !(error instanceof PayloadError) &&
        !(
          error instanceof StudioRequestError &&
          error.outcome === "read_only" &&
          error.code === "invalid_response"
        )
      )
        throw error;
      results[name] = false;
    }
  }
  console.log(JSON.stringify(results));
}
