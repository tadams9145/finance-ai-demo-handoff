export class StudioRequestError extends Error {
    statusCode;
    requestKey;
    code;
    outcome;
    field;
    nodeId;
    constructor(message, statusCode, requestKey, code = "invalid_response", outcome = "unknown", field, nodeId) {
        super(message);
        this.statusCode = statusCode;
        this.requestKey = requestKey;
        this.code = code;
        this.outcome = outcome;
        this.field = field;
        this.nodeId = nodeId;
        this.name = "StudioRequestError";
    }
}
export class StudioObservationAborted extends Error {
    runId;
    constructor(runId) {
        super("Observation stopped. The Studio run is still available.");
        this.runId = runId;
        this.name = "StudioObservationAborted";
    }
}
const statusCodes = {
    401: ["session_expired"],
    403: [
        "origin_denied",
        "permission_denied",
        "csrf_denied",
        "fixture_sign_in_denied",
        "independent_reviewer",
        "step_denied",
        "operation_revoked",
        "draft_authority",
        "review_denied",
        "checkpoint_scope",
        "worker_fenced",
    ],
    404: ["unavailable"],
    409: [
        "review_integrity",
        "review_expired",
        "review_evidence_stale",
        "step_denied",
        "review_conflict",
        "review_not_waiting",
        "review_denied",
        "checkpoint_integrity",
        "integrity_failed",
        "release_integrity",
        "worker_fenced",
        "evidence_integrity",
        "operation_exists",
        "catalog_limit",
        "workflow_exists",
        "draft_conflict",
        "release_unavailable",
        "request_integrity",
        "idempotency_conflict",
        "durable_required",
        "queue_full",
        "step_in_flight",
        "operation_conflict",
    ],
    413: ["request_too_large"],
    422: [
        "invalid_request",
        "reserved_operation",
        "invalid_import",
        "invalid_workflow",
        "invalid_inputs",
        "retry_limit",
        "invalid_binding",
        "execution_unavailable",
        "condition_type",
        "empty_result",
        "outcome_unknown",
        "checkpoint_limit",
        "workflow_mismatch",
    ],
    500: ["service_unavailable"],
};
const admissionCodes = new Set([
    "session_expired",
    "origin_denied",
    "permission_denied",
    "csrf_denied",
    "fixture_sign_in_denied",
    "independent_reviewer",
    "request_too_large",
    "invalid_request",
    "reserved_operation",
    "invalid_import",
    "invalid_workflow",
    "invalid_inputs",
    "workflow_mismatch",
    "operation_exists",
    "catalog_limit",
    "workflow_exists",
    "draft_conflict",
    "release_unavailable",
    "idempotency_conflict",
    "durable_required",
    "queue_full",
    "review_expired",
    "review_evidence_stale",
    "review_conflict",
    "review_not_waiting",
]);
export function invalidRequest(message, field) {
    return new StudioRequestError(message, undefined, undefined, "invalid_request", "not_sent", field);
}
export function responseError(status, detail, readOnly, knownFields, knownNodes) {
    const body = detail && typeof detail === "object" && !Array.isArray(detail)
        ? detail
        : {};
    const code = typeof body.code === "string" && statusCodes[status]?.includes(body.code)
        ? body.code
        : "request_failed";
    const outcome = readOnly
        ? "read_only"
        : admissionCodes.has(code)
            ? "rejected"
            : "unknown";
    const field = typeof body.field === "string" && knownFields.has(body.field)
        ? body.field
        : undefined;
    const node = typeof body.node_id === "string" && knownNodes.has(body.node_id)
        ? body.node_id
        : undefined;
    const message = outcome === "unknown"
        ? "Studio request failed. Inspect history before retrying."
        : "Studio request failed.";
    return new StudioRequestError(message, status, undefined, code, outcome, field, node);
}
