import { matches, releaseIdPattern } from "./release-contract.js";
import { runStatus } from "./wire.js";
const operations = [
    "submit_run",
    "get_run",
    "get_run_events",
    "get_evidence",
];
const maxDuration = 300000;
const runPattern = /^run_[a-f0-9]{24}$/;
const stepPattern = /^[a-z][a-z0-9_.-]{0,63}$/;
function safeEvent(event) {
    const { operation, status, durationMs, runId, releaseId, stepId } = event;
    if (!operations.includes(operation) ||
        (status !== "ok" && status !== "error" && !runStatus(status)) ||
        !Number.isFinite(durationMs) ||
        durationMs < 0 ||
        durationMs > maxDuration)
        return undefined;
    return {
        operation,
        status,
        durationMs,
        ...(matches(runId, runPattern) ? { runId } : {}),
        ...(matches(releaseId, releaseIdPattern) ? { releaseId } : {}),
        ...(matches(stepId, stepPattern) ? { stepId } : {}),
    };
}
export async function instrument(hook, operation, metadata, action, summarize) {
    if (!hook)
        return action();
    const start = performance.now();
    const finish = (status, summary) => {
        const durationMs = Math.min(maxDuration, Math.max(0, Math.round(performance.now() - start)));
        const event = safeEvent({
            ...metadata,
            ...summary,
            operation,
            status,
            durationMs,
        });
        if (event)
            void Promise.resolve()
                .then(() => hook(Object.freeze(event)))
                .catch(() => { });
    };
    let value;
    try {
        value = await action();
    }
    catch (error) {
        try {
            finish("error", {});
        }
        catch { }
        throw error;
    }
    try {
        const summary = summarize(value);
        finish(summary.status ?? "ok", summary);
    }
    catch { }
    return value;
}
/** Adapt a caller-owned tracer without loading OpenTelemetry or configuring export. */
export function createOpenTelemetryInstrumentation(tracer) {
    return (input) => {
        try {
            const event = safeEvent(input);
            if (!event)
                return;
            const end = Date.now();
            const attributes = {
                "eva.status": event.status,
                "eva.duration_ms": event.durationMs,
            };
            if (event.runId)
                attributes["eva.run_id"] = event.runId;
            if (event.releaseId)
                attributes["eva.release_id"] = event.releaseId;
            if (event.stepId)
                attributes["eva.step_id"] = event.stepId;
            tracer
                .startSpan(`eva.${event.operation}`, {
                attributes,
                startTime: end - event.durationMs,
            })
                .end(end);
        }
        catch {
            // Instrumentation is optional and cannot affect the operation result.
        }
    };
}
