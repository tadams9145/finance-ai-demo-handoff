import {
  Client,
  createLoopbackTransport,
  StudioRequestError,
  StudioWaitTimeout,
} from "@eva/workflow-client";

async function main(): Promise<number> {
  const [origin, action, id, requestKey, requestId = "REQ-001"] = process.argv.slice(2);
  if (!origin || !id || (action !== "inspect" && !(action === "submit" && requestKey))) {
    console.error("Pass ORIGIN submit RELEASE_ID REQUEST_KEY [REQUEST_ID] or ORIGIN inspect RUN_ID.");
    return 2;
  }

  let studio: Client | undefined;
  try {
    studio = new Client(createLoopbackTransport(origin));
    await studio.connect();
    let run;
    if (action === "submit" && requestKey) {
      const admitted = await studio.submitRun(id, { request_id: requestId }, requestKey);
      run = await studio.waitForRun(admitted.id);
    } else {
      run = await studio.getRun(id);
    }
    process.stdout.write(JSON.stringify({ id: run.id, status: run.status }) + "\n");
    return 0;
  } catch (error) {
    if (error instanceof StudioWaitTimeout) {
      console.error(`Observation timed out. Inspect run ${error.runId}.`);
    } else if (error instanceof StudioRequestError && error.outcome === "unknown") {
      console.error("Write outcome unknown. Inspect Studio history and retain the original request key.");
    } else if (error instanceof StudioRequestError) {
      console.error(`Studio request failed (${error.code}). Check the loopback address and arguments.`);
    } else {
      console.error("Unable to complete the local Studio request.");
    }
    return 1;
  } finally {
    studio?.close();
  }
}

process.exitCode = await main();
