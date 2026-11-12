import { StudioObservationAborted } from "./errors.js";
export class StudioWaitTimeout extends Error {
    runId;
    constructor(runId) {
        super("Waiting timed out. Inspect the existing run; do not submit a replacement.");
        this.runId = runId;
        this.name = "StudioWaitTimeout";
    }
}
export async function observe(runId, signal, action, interruption = () => new StudioObservationAborted(runId)) {
    if (!signal)
        return action();
    if (signal.aborted)
        throw interruption();
    let abort = () => { };
    const stopped = new Promise((_resolve, reject) => {
        abort = () => reject(interruption());
        signal.addEventListener("abort", abort, { once: true });
    });
    try {
        const value = await Promise.race([stopped, action()]);
        if (signal.aborted)
            throw interruption();
        return value;
    }
    finally {
        signal.removeEventListener("abort", abort);
    }
}
export async function pause(runId, milliseconds, signal, interruption) {
    let timer;
    try {
        await observe(runId, signal, () => new Promise((resolve) => {
            timer = setTimeout(resolve, milliseconds);
        }), interruption);
    }
    finally {
        clearTimeout(timer);
    }
}
