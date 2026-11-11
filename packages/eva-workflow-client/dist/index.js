export class StudioRequestError extends Error {
    statusCode;
    requestKey;
    constructor(message, statusCode, requestKey) {
        super(message);
        this.statusCode = statusCode;
        this.requestKey = requestKey;
        this.name = "StudioRequestError";
    }
}
export class StudioWaitTimeout extends Error {
    runId;
    constructor(runId) {
        super("Waiting timed out. Inspect the existing run; do not submit a replacement.");
        this.runId = runId;
        this.name = "StudioWaitTimeout";
    }
}
function id(value, pattern = /^[a-z][a-z0-9_.-]{0,63}$/) {
    if (typeof value !== "string" || !pattern.test(value))
        throw new StudioRequestError("Invalid Studio identifier.");
    return value;
}
function record(value, fields) {
    if (!value || typeof value !== "object" || Array.isArray(value))
        throw new StudioRequestError("Invalid Studio response shape.");
    if (fields && Object.keys(value).some((key) => !fields.includes(key)))
        throw new StudioRequestError("Unexpected Studio response field.");
    return value;
}
function text(value) {
    if (typeof value !== "string")
        throw new StudioRequestError("Invalid Studio response shape.");
}
function identity(value, key, expected) {
    if (value[key] !== expected)
        throw new StudioRequestError("The Studio response did not match the requested item.");
}
function revision(value) {
    if (typeof value !== "number" || !Number.isSafeInteger(value) || value < 1)
        throw new StudioRequestError("Invalid Studio revision.");
}
function jsonData(value, depth = 0) {
    if (depth > 24)
        throw new StudioRequestError("Studio JSON is too deeply nested.");
    if (value === null || typeof value === "boolean")
        return;
    if (typeof value === "number") {
        if (!Number.isFinite(value) || Math.abs(value) > Number.MAX_SAFE_INTEGER)
            throw new StudioRequestError("Invalid Studio JSON number.");
        return;
    }
    if (typeof value === "string") {
        for (const char of value) {
            const code = char.codePointAt(0);
            if (code >= 0xd800 && code <= 0xdfff)
                throw new StudioRequestError("Invalid Studio JSON string.");
        }
        return;
    }
    if (Array.isArray(value)) {
        if (Object.getPrototypeOf(value) !== Array.prototype ||
            Object.hasOwn(value, "toJSON"))
            throw new StudioRequestError("Studio accepts plain JSON arrays only.");
        for (let index = 0; index < value.length; index++) {
            const item = Object.getOwnPropertyDescriptor(value, index);
            if (!item || !("value" in item))
                throw new StudioRequestError("Studio accepts plain JSON values only.");
            jsonData(item.value, depth + 1);
        }
        return;
    }
    if (value &&
        typeof value === "object" &&
        [Object.prototype, null].includes(Object.getPrototypeOf(value))) {
        for (const [key, item] of Object.entries(Object.getOwnPropertyDescriptors(value))) {
            if (!item.enumerable && key !== "toJSON")
                continue;
            if (["__proto__", "constructor", "prototype"].includes(key))
                throw new StudioRequestError("Reserved Studio JSON field.");
            if (!("value" in item))
                throw new StudioRequestError("Studio accepts plain JSON values only.");
            jsonData(item.value, depth + 1);
        }
        return;
    }
    throw new StudioRequestError("Studio accepts plain JSON data only.");
}
function comparable(value) {
    return JSON.stringify(value, (_key, item) => {
        if (item && typeof item === "object" && !Array.isArray(item)) {
            const fields = item;
            return Object.fromEntries(Object.keys(fields)
                .sort()
                .map((key) => [key, fields[key]]));
        }
        return item;
    });
}
function digest(value) {
    text(value);
    if (!/^[a-f0-9]{64}$/.test(value))
        throw new StudioRequestError("Invalid Studio digest.");
}
function runRecord(value) {
    record(value, [
        "id",
        "workflow_name",
        "release_id",
        "release_digest",
        "version",
        "status",
        "inputs",
        "steps",
        "receipts",
        "result",
        "reason",
        "created_at",
        "finished_at",
        "execution",
        "approval",
    ]);
    text(value.id);
    id(value.id, /^run_[a-f0-9]{24}$/);
    text(value.release_id);
    id(value.release_id, /^rel_[a-f0-9]{24}$/);
    text(value.workflow_name);
    text(value.created_at);
    digest(value.release_digest);
    record(value.inputs);
    revision(value.version);
    const { status } = value;
    if ((status !== "queued" &&
        status !== "recovering" &&
        status !== "running" &&
        status !== "completed" &&
        status !== "blocked" &&
        status !== "awaiting_review" &&
        status !== "rejected") ||
        !Array.isArray(value.steps))
        throw new StudioRequestError("Invalid Studio run response.");
    if (status === "running" ||
        status === "queued" ||
        status === "recovering" ||
        status === "awaiting_review"
        ? value.finished_at !== null
        : typeof value.finished_at !== "string")
        throw new StudioRequestError("Invalid Studio run completion time.");
    for (const item of value.steps) {
        const step = record(item, [
            "sequence",
            "node_id",
            "label",
            "status",
            "time",
            "invocation_id",
            "receipt_id",
            "outcome",
            "code",
        ]);
        revision(step.sequence);
        text(step.node_id);
        text(step.label);
        text(step.time);
        if (step.status !== "started" &&
            step.status !== "completed" &&
            step.status !== "blocked")
            throw new StudioRequestError("Invalid Studio step state.");
        for (const key of ["invocation_id", "receipt_id", "outcome", "code"])
            if (step[key] !== undefined)
                text(step[key]);
    }
    const receipts = record(value.receipts);
    for (const ref of Object.values(receipts)) {
        text(ref);
        id(ref, /^rcp_[a-f0-9]{24}$/);
    }
    if (status === "completed") {
        const result = record(value.result, [
            "fields",
            "origins",
            "receipt_id",
            "review",
        ]), fields = record(result.fields), origins = record(result.origins);
        text(result.receipt_id);
        if ((result.review !== "pending" && result.review !== "approved") ||
            !Object.values(receipts).includes(result.receipt_id) ||
            Object.values(origins).some((origin) => typeof origin !== "string") ||
            JSON.stringify(Object.keys(fields).sort()) !==
                JSON.stringify(Object.keys(origins).sort()))
            throw new StudioRequestError("Invalid Studio result response.");
    }
    else if (value.result !== null)
        throw new StudioRequestError("Invalid Studio result response.");
    if (status === "blocked") {
        const reason = record(value.reason, ["code", "message"]);
        text(reason.code);
        text(reason.message);
    }
    else if (value.reason !== null)
        throw new StudioRequestError("Invalid Studio failure state.");
    if ((status === "queued" || status === "recovering") && !value.execution)
        throw new StudioRequestError("Missing durable execution details.");
    if (value.execution !== undefined) {
        const execution = record(value.execution, [
            "mode",
            "attempt",
            "max_attempts",
            "next_node",
            "step_attempts",
            "events",
        ]);
        if (execution.mode !== "durable" ||
            (execution.max_attempts !== 3 && execution.max_attempts !== 6) ||
            !Number.isInteger(execution.attempt) ||
            Number(execution.attempt) < 0 ||
            Number(execution.attempt) > Number(execution.max_attempts) ||
            (status === "queued" &&
                execution.attempt !== 0 &&
                !(value.approval &&
                    ["approved", "rejected"].includes(String(record(value.approval).status)))))
            throw new StudioRequestError("Invalid durable execution details.");
        if (execution.next_node !== null)
            text(execution.next_node);
        const attempts = record(execution.step_attempts);
        for (const count of Object.values(attempts)) {
            revision(count);
            if (Number(count) > 3)
                throw new StudioRequestError("Invalid retry count.");
        }
        if (!Array.isArray(execution.events) || execution.events.length > 100)
            throw new StudioRequestError("Invalid execution events.");
        execution.events.forEach((item, index) => {
            const event = record(item, ["sequence", "code", "time"]);
            if (event.sequence !== index + 1 ||
                typeof event.code !== "string" ||
                ![
                    "submitted",
                    "worker_started",
                    "recovery_queued",
                    "retry_scheduled",
                    "completed",
                    "blocked",
                    "review_waiting",
                    "review_decided",
                    "review_rejected",
                ].includes(event.code))
                throw new StudioRequestError("Invalid execution event.");
            text(event.time);
        });
    }
    if (value.approval !== undefined) {
        const approval = record(value.approval, [
            "review_id",
            "packet_digest",
            "status",
        ]);
        text(approval.review_id);
        id(approval.review_id, /^rev_[a-f0-9]{24}$/);
        digest(approval.packet_digest);
        if (typeof approval.status !== "string" ||
            !["pending", "approved", "rejected", "expired"].includes(approval.status))
            throw new StudioRequestError("Invalid approval state.");
    }
    if ((status === "awaiting_review" &&
        (!value.execution ||
            !value.approval ||
            record(value.approval).status !== "pending")) ||
        (status === "rejected" &&
            (!value.approval ||
                record(value.approval).status !== "rejected" ||
                !value.execution)) ||
        (value.result &&
            record(value.result).review === "approved" &&
            (!value.approval || record(value.approval).status !== "approved")) ||
        (value.result &&
            value.approval &&
            (record(value.result).review !== "approved" ||
                record(value.approval).status !== "approved")))
        throw new StudioRequestError("Invalid approval binding.");
    return value;
}
function reviewRecord(value) {
    const r = record(value, ["packet", "packet_digest", "status", "decision"]);
    const p = record(r.packet, [
        "schema_version",
        "id",
        "run_id",
        "workflow_id",
        "release_id",
        "release_digest",
        "node_id",
        "submitter",
        "fields",
        "origins",
        "receipt_digests",
        "created_at",
        "expires_at",
        "evidence_max_age_seconds",
    ]);
    for (const key of [
        "id",
        "run_id",
        "workflow_id",
        "release_id",
        "node_id",
        "submitter",
        "created_at",
        "expires_at",
    ])
        text(p[key]);
    id(p.id, /^rev_[a-f0-9]{24}$/);
    id(p.run_id, /^run_[a-f0-9]{24}$/);
    id(p.release_id, /^rel_[a-f0-9]{24}$/);
    for (const key of ["workflow_id", "node_id", "submitter"])
        id(p[key]);
    const created = Date.parse(p.created_at), expires = Date.parse(p.expires_at);
    if (!Number.isFinite(created) ||
        !Number.isFinite(expires) ||
        expires - created < 60000 ||
        expires - created > 86400000 ||
        !/(Z|[+-]\d\d:\d\d)$/.test(p.created_at) ||
        !/(Z|[+-]\d\d:\d\d)$/.test(p.expires_at))
        throw new StudioRequestError("Invalid review lifetime.");
    digest(p.release_digest);
    digest(r.packet_digest);
    const fields = record(p.fields), origins = record(p.origins);
    if (p.schema_version !== 1 ||
        new TextEncoder().encode(JSON.stringify(fields)).length > 16000 ||
        comparable(Object.keys(fields).sort()) !==
            comparable(Object.keys(origins).sort()) ||
        Object.values(origins).some((v) => typeof v !== "string") ||
        !Number.isInteger(p.evidence_max_age_seconds) ||
        Number(p.evidence_max_age_seconds) < 60 ||
        Number(p.evidence_max_age_seconds) > 86400)
        throw new StudioRequestError("Invalid review packet.");
    for (const [key, value] of Object.entries(record(p.receipt_digests))) {
        id(key, /^rcp_[a-f0-9]{24}$/);
        digest(value);
    }
    if (typeof r.status !== "string" ||
        !["pending", "approved", "rejected", "expired"].includes(r.status))
        throw new StudioRequestError("Invalid review state.");
    if (r.decision !== null) {
        const d = record(r.decision, [
            "id",
            "reviewer",
            "role",
            "decided_at",
            "packet_digest",
            "decision",
            "reason",
            "idempotency_key",
        ]);
        for (const key of [
            "id",
            "reviewer",
            "decided_at",
            "reason",
            "idempotency_key",
        ])
            text(d[key]);
        id(d.id, /^dec_[a-f0-9]{24}$/);
        id(d.reviewer);
        id(d.idempotency_key, /^[A-Za-z0-9_-]{8,80}$/);
        const decided = Date.parse(d.decided_at);
        if (!d.reason.trim() ||
            d.reason.length > 500 ||
            !Number.isFinite(decided) ||
            !/(Z|[+-]\d\d:\d\d)$/.test(d.decided_at) ||
            decided < created ||
            decided >= expires ||
            d.packet_digest !== r.packet_digest ||
            d.role !== "reviewer" ||
            d.reviewer === p.submitter ||
            (d.decision !== "approve" && d.decision !== "reject") ||
            r.status !== (d.decision === "approve" ? "approved" : "rejected"))
            throw new StudioRequestError("Invalid decision binding.");
    }
    else if (["approved", "rejected"].includes(String(r.status)))
        throw new StudioRequestError("Missing decision record.");
    return r;
}
export class Client {
    transport;
    csrf = "";
    constructor(transport) {
        this.transport = transport;
    }
    async call(path, method = "GET", body) {
        let statusCode;
        try {
            let encoded;
            if (body !== undefined) {
                jsonData(body);
                encoded = JSON.stringify(body);
                if (new TextEncoder().encode(encoded).length > 65536)
                    throw new StudioRequestError("Studio request is too large.");
            }
            const response = await this.transport(`/api${path}`, {
                method,
                redirect: "error",
                headers: {
                    "Content-Type": "application/json",
                    "x-studio-csrf": this.csrf,
                },
                ...(encoded === undefined ? {} : { body: encoded }),
            });
            statusCode =
                Number.isInteger(response.status) &&
                    response.status >= 100 &&
                    response.status <= 599
                    ? response.status
                    : undefined;
            if (statusCode === undefined || statusCode < 200 || statusCode >= 300)
                throw new Error();
            const value = await response.json();
            jsonData(value);
            return value;
        }
        catch {
            throw new StudioRequestError("Studio request failed. Inspect history before retrying.", statusCode);
        }
    }
    async signInFixture(accessCode) {
        const session = record(await this.call("/session/identity", "POST", { access_code: accessCode }));
        text(session.csrf);
        this.csrf = id(session.csrf, /^[A-Za-z0-9_-]{1,256}$/);
    }
    async reviews() {
        const value = await this.call("/reviews");
        if (!Array.isArray(value))
            throw new StudioRequestError("Invalid review list.");
        return value.map(reviewRecord);
    }
    async getReview(reviewId) {
        id(reviewId, /^rev_[a-f0-9]{24}$/);
        const value = reviewRecord(await this.call(`/reviews/${reviewId}`));
        identity(value.packet, "id", reviewId);
        return value;
    }
    async decideReview(reviewId, request) {
        id(reviewId, /^rev_[a-f0-9]{24}$/);
        jsonData(request);
        // Keep the exact dispatched action and key across the asynchronous transport.
        request = { ...request };
        record(request, ["packet_digest", "decision", "reason", "idempotency_key"]);
        digest(request.packet_digest);
        text(request.reason);
        if (!request.reason.trim() ||
            request.reason.length > 500 ||
            !["approve", "reject"].includes(request.decision))
            throw new StudioRequestError("Invalid review decision request.");
        id(request.idempotency_key, /^[A-Za-z0-9_-]{8,80}$/);
        try {
            const value = reviewRecord(await this.call(`/reviews/${reviewId}/decisions`, "POST", request));
            identity(value.packet, "id", reviewId);
            if (!value.decision ||
                Object.entries(request).some(([key, item]) => value.decision[key] !==
                    item))
                throw new StudioRequestError("Mismatched review decision.");
            return value;
        }
        catch (error) {
            if (error instanceof StudioRequestError)
                error.requestKey = request.idempotency_key;
            throw error;
        }
    }
    async connect() {
        const session = record(await this.call("/session"));
        text(session.csrf);
        if (!/^[A-Za-z0-9_-]{1,256}$/.test(session.csrf))
            throw new StudioRequestError("Invalid Studio session response.");
        this.csrf = session.csrf;
    }
    async save(spec, expectedRevision) {
        id(spec.id);
        if (!Number.isSafeInteger(expectedRevision) || expectedRevision < 0)
            throw new StudioRequestError("Invalid Studio revision.");
        const result = record(await this.call(`/workflows/${spec.id}`, "PUT", {
            spec,
            revision: expectedRevision,
        }));
        identity(record(result.spec), "id", spec.id);
        if (result.revision !== expectedRevision + 1)
            throw new StudioRequestError("Invalid Studio draft revision.");
        text(result.saved_at);
        return result;
    }
    async previewImport(document) {
        const result = record(await this.call("/imports/preview", "POST", { document }));
        if (typeof result.valid !== "boolean" ||
            !Array.isArray(result.issues) ||
            !Array.isArray(result.operations) ||
            !Array.isArray(result.tests))
            throw new StudioRequestError("Invalid Studio preview response.");
        record(result.workflow);
        return result;
    }
    async workflows() {
        const value = await this.call("/workflows");
        if (!Array.isArray(value))
            throw new StudioRequestError("Invalid Studio workflow response.");
        for (const draft of value) {
            const item = record(draft);
            const spec = record(item.spec);
            text(spec.id);
            id(spec.id);
            revision(item.revision);
            text(item.saved_at);
        }
        return value;
    }
    async approveFixture(operationId) {
        id(operationId);
        const result = record(await this.call(`/operations/${operationId}/approve`, "POST", {}));
        identity(record(result.operation), "id", operationId);
        if (result.status !== "approved")
            throw new StudioRequestError("Invalid Studio approval response.");
    }
    async importBundle(bundle) {
        jsonData(bundle);
        const workflowId = id(bundle.content.workflow.id);
        const result = record(await this.call("/imports", "POST", { document: JSON.stringify(bundle) }));
        identity(record(result.spec), "id", workflowId);
        if (result.revision !== 1)
            throw new StudioRequestError("Invalid Studio draft revision.");
        text(result.saved_at);
        return result;
    }
    async publish(workflowId, expectedRevision) {
        id(workflowId);
        revision(expectedRevision);
        const result = record(await this.call(`/workflows/${workflowId}/publish`, "POST", {
            revision: expectedRevision,
        }));
        identity(result, "workflow_id", workflowId);
        text(result.id);
        id(result.id, /^rel_[a-f0-9]{24}$/);
        revision(result.version);
        digest(result.digest);
        text(result.created_at);
        return result;
    }
    async run(releaseId, inputs, requestKey) {
        return this.startRun(releaseId, inputs, requestKey, false);
    }
    async submitRun(releaseId, inputs, requestKey) {
        return this.startRun(releaseId, inputs, requestKey, true);
    }
    async waitForRun(runId, timeoutMs = 30000, intervalMs = 200) {
        id(runId, /^run_[a-f0-9]{24}$/);
        if (!Number.isFinite(timeoutMs) ||
            timeoutMs < 0 ||
            timeoutMs > 300000 ||
            !Number.isFinite(intervalMs) ||
            intervalMs < 10 ||
            intervalMs > 5000)
            throw new StudioRequestError("Use a bounded wait timeout and polling interval.");
        const deadline = performance.now() + timeoutMs;
        while (true) {
            const run = await this.inspect(runId);
            if (["completed", "blocked", "rejected", "awaiting_review"].includes(run.status))
                return run;
            const remaining = deadline - performance.now();
            if (remaining <= 0)
                throw new StudioWaitTimeout(runId);
            await new Promise((resolve) => setTimeout(resolve, Math.min(intervalMs, remaining)));
        }
    }
    async startRun(releaseId, inputs, requestKey, durable) {
        id(releaseId, /^rel_[a-f0-9]{24}$/);
        id(requestKey, /^[A-Za-z0-9_-]{8,80}$/);
        try {
            jsonData(inputs);
            const expectedInputs = comparable(inputs);
            const result = record(await this.call(durable ? "/submissions" : "/runs", "POST", {
                release_id: releaseId,
                inputs,
                idempotency_key: requestKey,
            }));
            identity(result, "release_id", releaseId);
            const run = runRecord(result);
            if (comparable(run.inputs) !== expectedInputs)
                throw new StudioRequestError("The Studio run response did not match the request inputs.");
            return run;
        }
        catch (error) {
            const safe = error instanceof StudioRequestError
                ? error
                : new StudioRequestError("Invalid Studio run response.");
            safe.requestKey = requestKey;
            throw safe;
        }
    }
    async inspect(runId) {
        id(runId, /^run_[a-f0-9]{24}$/);
        const result = record(await this.call(`/runs/${runId}`));
        identity(result, "id", runId);
        return runRecord(result);
    }
    async evidence(runId, receiptId) {
        id(runId, /^run_[a-f0-9]{24}$/);
        id(receiptId, /^rcp_[a-f0-9]{24}$/);
        const result = record(await this.call(`/runs/${runId}/evidence/${receiptId}`), [
            "id",
            "run_id",
            "node_id",
            "invocation_id",
            "operation_id",
            "release_digest",
            "request_digest",
            "content_digest",
            "origin",
            "payload",
            "lineage",
            "captured_at",
            "integrity",
        ]);
        identity(result, "run_id", runId);
        identity(result, "id", receiptId);
        record(result.payload);
        for (const item of Object.values(record(result.lineage))) {
            const lineage = record(item, [
                "receipt_id",
                "source",
                "field",
                "path",
                "value_digest",
                "origin",
            ]);
            if (lineage.receipt_id !== null) {
                text(lineage.receipt_id);
                id(lineage.receipt_id, /^rcp_[a-f0-9]{24}$/);
            }
            text(lineage.source);
            text(lineage.field);
            text(lineage.origin);
            digest(lineage.value_digest);
            if (lineage.path !== undefined &&
                (!Array.isArray(lineage.path) ||
                    lineage.path.some((part) => typeof part !== "string")))
                throw new StudioRequestError("Invalid Studio lineage path.");
        }
        digest(result.content_digest);
        digest(result.request_digest);
        digest(result.release_digest);
        text(result.operation_id);
        text(result.node_id);
        text(result.invocation_id);
        text(result.origin);
        text(result.captured_at);
        if (result.integrity !== "verified")
            throw new StudioRequestError("Invalid Studio evidence state.");
        return result;
    }
}
