import assert from "node:assert/strict";
import { test } from "node:test";
import { DeskRequestError } from "./api";
import { createDeskNavigationGuard } from "./business-api";
import { createDeskReader } from "./desk-read";

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (error: unknown) => void;
  const promise = new Promise<T>((yes, no) => {
    resolve = yes;
    reject = no;
  });
  return { resolve, reject, promise };
}

function readerFixture() {
  const reads: Array<
    ReturnType<typeof deferred<string>> & {
      url: string;
      signal: AbortSignal | undefined;
    }
  > = [];
  const publications: Parameters<
    Parameters<typeof createDeskReader<string>>[0]
  >[0][] = [];
  const errors: unknown[] = [];
  const reader = createDeskReader<string>(
    (state) => publications.push(state),
    (url, options) => {
      const read = { ...deferred<string>(), url, signal: options?.signal };
      reads.push(read);
      return read.promise;
    },
  );
  return {
    reads,
    errors,
    bind: (url: string) => reader.bind(url, (error) => errors.push(error)),
    latest: () => publications.at(-1),
    reload: reader.reload,
  };
}

test("a late mutation refresh reads the current route and obsolete reads cannot change it", async () => {
  const reader = readerFixture();
  const oldPath = "/business/cases/ACR-1";
  const currentPath = "/business/cases/ACR-2";
  const releaseOld = reader.bind(oldPath);
  const oldRead = reader.reload();
  const ack = deferred<void>();
  const capturedReload = reader.reload;
  const refreshAfterMutation = ack.promise.then(() => capturedReload());

  releaseOld();
  reader.bind(currentPath);
  const firstCurrent = reader.reload();
  assert.equal(reader.reads[0].signal?.aborted, true);

  ack.resolve();
  await Promise.resolve();
  assert.deepEqual(
    reader.reads.map(({ url }) => url),
    [oldPath, currentPath, currentPath],
  );
  reader.reads[2].resolve("Current route");
  await refreshAfterMutation;

  reader.reads[1].reject(
    new DeskRequestError(403, { code: "denied", message: "Obsolete denial" }),
  );
  reader.reads[0].resolve("Obsolete route");
  await Promise.all([oldRead, firstCurrent]);
  assert.deepEqual(reader.errors, []);
  assert.equal(reader.latest()?.url, currentPath);
  assert.equal(reader.latest()?.loading, false);
  assert.equal(reader.latest()?.result?.value, "Current route");
});

test("evidence persists across a transient failure and clears on explicit denial or binding change", async () => {
  const reader = readerFixture();
  const first = "/business/assessments/first/evidence";
  const second = "/business/assessments/second/evidence";
  reader.bind(first);

  for (const status of [403, 404, 401]) {
    const initial = reader.reload();
    reader.reads.at(-1)?.resolve("Prior receipts and diagnostics");
    await initial;

    const transient = reader.reload();
    reader.reads.at(-1)?.reject(
      new DeskRequestError(503, {
        code: "unavailable",
        message: "Wait and retry.",
      }),
    );
    await transient;
    assert.equal(
      reader.latest()?.result?.value,
      "Prior receipts and diagnostics",
    );
    assert.equal(reader.latest()?.error, "Wait and retry.");

    const forbidden = reader.reload();
    reader.reads.at(-1)?.reject(
      new DeskRequestError(status, {
        code: "denied",
        message: "Unavailable.",
      }),
    );
    await forbidden;
    assert.equal(reader.latest()?.result, null);
    assert.equal(reader.latest()?.error, "Unavailable.");
  }

  const late = reader.reload();
  const lateRequest = reader.reads.at(-1)!;
  reader.bind(second);
  lateRequest.resolve("First assessment evidence");
  await late;
  assert.equal(reader.latest()?.url, second);
  assert.equal(reader.latest()?.result, null);
  assert.equal(reader.latest()?.error, "");
});

test("a deferred acknowledgement can navigate only while its original route remains current", async () => {
  let hash = "#/business/ACR-1";
  const navigation = createDeskNavigationGuard(() => hash);
  const ack = deferred<void>();
  const stillOnRoute = navigation.capture();
  const destination = ack.promise.then(() =>
    stillOnRoute() ? "assessment" : hash,
  );
  assert.equal(stillOnRoute(), true);

  // History can update the hash before its event handler runs.
  hash = "#/business/ACR-2";
  assert.equal(stillOnRoute(), false);
  navigation.changed();
  hash = "#/business/ACR-1";
  navigation.changed();
  ack.resolve();
  assert.equal(await destination, "#/business/ACR-1");
  assert.equal(navigation.capture()(), true);
});
