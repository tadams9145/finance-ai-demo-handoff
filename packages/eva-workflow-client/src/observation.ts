import { StudioObservationAborted } from "./errors.js";

export class StudioWaitTimeout extends Error {
  constructor(public runId: string) {
    super(
      "Waiting timed out. Inspect the existing run; do not submit a replacement.",
    );
    this.name = "StudioWaitTimeout";
  }
}

export async function observe<T>(
  runId: string,
  signal: AbortSignal | undefined,
  action: () => Promise<T>,
  interruption: () => Error = () => new StudioObservationAborted(runId),
): Promise<T> {
  if (!signal) return action();
  if (signal.aborted) throw interruption();
  let abort: () => void = () => {};
  const stopped = new Promise<never>((_resolve, reject) => {
    abort = () => reject(interruption());
    signal.addEventListener("abort", abort, { once: true });
  });
  try {
    const value = await Promise.race([stopped, action()]);
    if (signal.aborted) throw interruption();
    return value;
  } finally {
    signal.removeEventListener("abort", abort);
  }
}

export async function pause(
  runId: string,
  milliseconds: number,
  signal: AbortSignal | undefined,
  interruption: () => Error,
): Promise<void> {
  let timer: ReturnType<typeof setTimeout> | undefined;
  try {
    await observe(
      runId,
      signal,
      () =>
        new Promise<void>((resolve) => {
          timer = setTimeout(resolve, milliseconds);
        }),
      interruption,
    );
  } finally {
    clearTimeout(timer);
  }
}
