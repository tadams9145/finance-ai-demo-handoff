export { StudioObservationAborted, StudioRequestError } from "./errors.js";
export { StudioWaitTimeout } from "./observation.js";
export { createLoopbackTransport } from "./transport.js";
import { canonicalJson, parseWireJson, sha256, wireFloat, } from "./canonical.js";
import { invalidRequest, responseError, StudioObservationAborted, StudioRequestError, } from "./errors.js";
import { observe, pause, StudioWaitTimeout } from "./observation.js";
import { walkEvidence } from "./trace.js";
function id(value, pattern = /^[a-z][a-z0-9_.-]{0,63}$/) {
    if (typeof value !== "string" || !pattern.test(value))
        throw new StudioRequestError("Invalid Studio identifier.");
    return value;
}
function safeField(value) {
    return (typeof value === "string" &&
        /^[a-z][a-z0-9_]{0,63}$/.test(value) &&
        value !== "constructor" &&
        value !== "prototype");
}
function diagnosticLocations(encoded) {
    const fields = new Set();
    const nodes = new Set();
    if (encoded === undefined)
        return { fields, nodes };
    const sent = JSON.parse(encoded);
    if (!sent || typeof sent !== "object")
        return { fields, nodes };
    for (const key of Object.keys(sent))
        if (safeField(key))
            fields.add(key);
    const spec = (sent.spec ?? sent);
    const inputs = sent.inputs ?? spec.inputs;
    if (Array.isArray(inputs)) {
        for (const item of inputs)
            if (safeField(item?.name))
                fields.add(item.name);
    }
    else if (inputs && typeof inputs === "object") {
        for (const key of Object.keys(inputs))
            if (safeField(key))
                fields.add(key);
    }
    if (Array.isArray(spec.nodes)) {
        for (const node of spec.nodes)
            if (typeof node?.id === "string" &&
                /^[a-z][a-z0-9_.-]{0,63}$/.test(node.id))
                nodes.add(node.id);
    }
    return { fields, nodes };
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
    return canonicalJson(value, false);
}
function requestId(value, pattern) {
    try {
        return id(value, pattern);
    }
    catch {
        throw invalidRequest("Invalid Studio identifier.");
    }
}
function digest(value) {
    text(value);
    if (!/^[a-f0-9]{64}$/.test(value))
        throw new StudioRequestError("Invalid Studio digest.");
}
function runStatus(status) {
    return (status === "queued" ||
        status === "recovering" ||
        status === "running" ||
        status === "completed" ||
        status === "blocked" ||
        status === "awaiting_review" ||
        status === "rejected");
}
function operationRecord(value) {
    const item = record(value);
    const operation = record(item.operation);
    text(operation.id);
    id(operation.id);
    text(operation.label);
    text(operation.description);
    text(operation.connection);
    if (!Array.isArray(operation.inputs) ||
        !Array.isArray(operation.outputs) ||
        (item.status !== "draft" && item.status !== "approved"))
        throw new StudioRequestError("Invalid Studio operation response.");
    record(operation.example_input);
    record(operation.fixture_response);
    return item;
}
function validationReport(value) {
    const report = record(value);
    if (typeof report.valid !== "boolean" ||
        !Array.isArray(report.issues) ||
        report.valid !== (report.issues.length === 0))
        throw new StudioRequestError("Invalid Studio validation response.");
    for (const item of report.issues) {
        const issue = record(item, ["code", "message", "node_id", "field"]);
        text(issue.code);
        text(issue.message);
        if (issue.node_id !== null)
            text(issue.node_id);
        if (issue.field !== null)
            text(issue.field);
    }
    return report;
}
function settled(run) {
    return (run.status === "completed" ||
        run.status === "blocked" ||
        run.status === "rejected" ||
        run.status === "awaiting_review");
}
async function readResponse(read) {
    try {
        return await read();
    }
    catch (error) {
        if (error instanceof StudioRequestError && error.outcome === "unknown")
            error.outcome = "read_only";
        throw error;
    }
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
    if (!runStatus(status) || !Array.isArray(value.steps))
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
                    (record(value.approval).status === "approved" ||
                        record(value.approval).status === "rejected"))))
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
function reviewTime(value) {
    const parsed = /^(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2}:\d{2})(?:[.,](\d+))?(Z|([+-])(\d{2}):(\d{2}))$/.exec(value);
    if (!parsed)
        return undefined;
    const [, day, time, fraction = "", zone, sign, hours, minutes] = parsed;
    if (day.startsWith("0000") || time.startsWith("24"))
        return undefined;
    const utcMilliseconds = Date.parse(`${day}T${time}Z`);
    if (!Number.isFinite(utcMilliseconds) ||
        new Date(utcMilliseconds).toISOString().slice(0, 10) !== day)
        return undefined;
    const hoursOffset = zone === "Z" ? 0 : Number(hours);
    const minutesOffset = zone === "Z" ? 0 : Number(minutes);
    if (hoursOffset > 23 || minutesOffset > 59)
        return undefined;
    const offset = (hoursOffset * 60 + minutesOffset) * (sign === "-" ? -1 : 1);
    return (BigInt(utcMilliseconds - offset * 60000) * 1000n +
        BigInt(fraction.slice(0, 6).padEnd(6, "0")));
}
async function reviewRecord(value) {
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
    const created = reviewTime(p.created_at);
    const expires = reviewTime(p.expires_at);
    if (created === undefined ||
        expires === undefined ||
        expires - created < 60000000n ||
        expires - created > 86400000000n)
        throw new StudioRequestError("Invalid review lifetime.");
    digest(p.release_digest);
    digest(r.packet_digest);
    const fields = record(p.fields), origins = record(p.origins);
    if (p.schema_version !== 1 ||
        wireFloat(p, "schema_version") ||
        new TextEncoder().encode(canonicalJson(fields)).length > 16000 ||
        comparable(Object.keys(fields).sort()) !==
            comparable(Object.keys(origins).sort()) ||
        Object.values(origins).some((v) => typeof v !== "string") ||
        !Number.isInteger(p.evidence_max_age_seconds) ||
        wireFloat(p, "evidence_max_age_seconds") ||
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
        const decided = reviewTime(d.decided_at);
        if (!d.reason.trim() ||
            [...d.reason].length > 500 ||
            decided === undefined ||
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
    if ((await sha256(p)) !== r.packet_digest)
        throw new StudioRequestError("Studio review packet digest mismatch.", undefined, undefined, "packet_digest_mismatch");
    return r;
}
export class Client {
    transport;
    csrf = "";
    closed = false;
    updatingSession = false;
    constructor(transport) {
        this.transport = transport;
    }
    close() {
        if (this.closed)
            return;
        this.closed = true;
        this.csrf = "";
        try {
            this.transport.close?.();
        }
        catch {
            throw new StudioRequestError("Studio transport could not close.", undefined, undefined, "transport_error", "not_sent");
        }
    }
    async call(path, method = "GET", body, signal) {
        if (this.closed)
            throw invalidRequest("The Studio client is closed.");
        if (this.updatingSession &&
            path !== "/session" &&
            path !== "/session/identity")
            throw invalidRequest("Wait for the Studio session update to finish.");
        const readOnly = method === "GET" || path === "/validate" || path === "/imports/preview";
        let encoded;
        try {
            if (body !== undefined) {
                jsonData(body);
                encoded = JSON.stringify(body);
                if (new TextEncoder().encode(encoded).length > 65536)
                    throw invalidRequest("Studio request is too large.");
            }
        }
        catch {
            throw invalidRequest("Invalid or oversized Studio request.");
        }
        const outcome = readOnly ? "read_only" : "unknown";
        let response;
        let status;
        try {
            response = await this.transport(`/api${path}`, {
                method,
                redirect: "error",
                headers: {
                    "Content-Type": "application/json",
                    "x-studio-csrf": this.csrf,
                },
                ...(encoded === undefined ? {} : { body: encoded }),
                ...(signal === undefined ? {} : { signal }),
            });
            status = response?.status;
        }
        catch (error) {
            if (error instanceof StudioRequestError && error.outcome === "not_sent")
                throw invalidRequest("Studio request could not be sent.");
            throw new StudioRequestError("Studio transport failed. Inspect history before retrying.", undefined, undefined, "transport_error", outcome);
        }
        if (!Number.isInteger(status) || status < 100 || status > 599)
            throw new StudioRequestError("Invalid Studio response status.", undefined, undefined, "invalid_response", outcome);
        let value;
        try {
            value = response.text
                ? parseWireJson(await response.text())
                : await response.json();
            jsonData(value);
        }
        catch {
            value = undefined;
            if (status >= 200 && status < 300)
                throw new StudioRequestError("Invalid Studio response shape.", status, undefined, "invalid_response", outcome);
        }
        if (status < 200 || status >= 300) {
            const { fields, nodes } = diagnosticLocations(encoded);
            throw responseError(status, value, readOnly, fields, nodes);
        }
        if (this.closed)
            throw new StudioRequestError("The Studio client is closed.", status, undefined, "transport_error", outcome);
        return value;
    }
    async updateSession(path, accessCode) {
        if (this.updatingSession)
            throw invalidRequest("A Studio session update is already in progress.");
        this.updatingSession = true;
        try {
            const session = record(await this.call(path, accessCode === undefined ? "GET" : "POST", accessCode === undefined ? undefined : { access_code: accessCode }));
            text(session.csrf);
            if (!/^[A-Za-z0-9_-]{1,256}$/.test(session.csrf))
                throw new StudioRequestError("Invalid Studio session response.");
            this.csrf = session.csrf;
        }
        finally {
            this.updatingSession = false;
        }
    }
    async signInFixture(accessCode) {
        if (typeof accessCode !== "string")
            throw invalidRequest("Invalid fixture access code.", "access_code");
        await this.updateSession("/session/identity", accessCode);
    }
    async reviews() {
        return readResponse(async () => {
            const value = await this.call("/reviews");
            if (!Array.isArray(value))
                throw new StudioRequestError("Invalid review list.");
            return Promise.all(value.map(reviewRecord));
        });
    }
    async getReview(reviewId) {
        requestId(reviewId, /^rev_[a-f0-9]{24}$/);
        return readResponse(async () => {
            const value = await reviewRecord(await this.call(`/reviews/${reviewId}`));
            identity(value.packet, "id", reviewId);
            return value;
        });
    }
    async decideReview(reviewId, request) {
        requestId(reviewId, /^rev_[a-f0-9]{24}$/);
        try {
            jsonData(request);
            // Keep the dispatched action and key while awaiting transport.
            request = { ...request };
            record(request, [
                "packet_digest",
                "decision",
                "reason",
                "idempotency_key",
            ]);
            digest(request.packet_digest);
            text(request.reason);
            if (!request.reason.trim() ||
                [...request.reason].length > 500 ||
                (request.decision !== "approve" && request.decision !== "reject"))
                throw new Error();
            requestId(request.idempotency_key, /^[A-Za-z0-9_-]{8,80}$/);
        }
        catch {
            throw invalidRequest("Invalid review decision request.");
        }
        try {
            const value = await reviewRecord(await this.call(`/reviews/${reviewId}/decisions`, "POST", request));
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
        await this.updateSession("/session");
    }
    async catalog() {
        return readResponse(async () => {
            const items = await this.call("/catalog");
            if (!Array.isArray(items))
                throw new StudioRequestError("Invalid Studio catalog response.");
            return items.map((value) => {
                operationRecord(value);
                const item = record(value);
                record(item.request_schema);
                record(item.response_schema);
                text(item.endpoint);
                if (item.endpoint !==
                    `POST /synthetic/operations/${record(item.operation).id}`)
                    throw new StudioRequestError("Invalid Studio catalog endpoint.");
                return item;
            });
        });
    }
    async register(operation) {
        const operationId = requestId(operation?.id);
        const result = operationRecord(await this.call("/operations", "POST", operation));
        identity(result.operation, "id", operationId);
        identity(result, "status", "draft");
        return result;
    }
    async registerConnector(pack) {
        const connectorId = requestId(pack?.id);
        const version = requestId(pack.version, /^[0-9]+\.[0-9]+\.[0-9]+$/);
        if (!Array.isArray(pack.operations) ||
            pack.operations.length < 1 ||
            pack.operations.length > 20)
            throw invalidRequest("Invalid Studio connector operations.", "operations");
        const operations = pack.operations.map((operation) => requestId(operation?.id));
        const result = record(await this.call("/connectors", "POST", pack));
        identity(result, "id", connectorId);
        identity(result, "version", version);
        identity(result, "status", "draft");
        if (!Array.isArray(result.operations) ||
            comparable(result.operations) !== comparable(operations))
            throw new StudioRequestError("Invalid Studio connector response.");
        return result;
    }
    async validate(spec) {
        return readResponse(async () => validationReport(await this.call("/validate", "POST", spec)));
    }
    async exportBundle(workflowId) {
        requestId(workflowId);
        return readResponse(async () => {
            const result = record(await this.call(`/workflows/${workflowId}/bundle`), ["format", "version", "content", "digest"]);
            const content = record(result.content, [
                "workflow",
                "operations",
                "tests",
            ]);
            identity(record(content.workflow), "id", workflowId);
            digest(result.digest);
            if (result.format !== "eva.workflow.bundle" ||
                result.version !== 1 ||
                wireFloat(result, "version") ||
                !Array.isArray(content.operations) ||
                content.operations.length > 20 ||
                !Array.isArray(content.tests) ||
                content.tests.length > 12 ||
                canonicalJson(result).length > 65536 ||
                (await sha256(content)) !== result.digest)
                throw new StudioRequestError("Invalid Studio bundle response.");
            return result;
        });
    }
    async history() {
        return readResponse(async () => {
            const items = await this.call("/runs");
            if (!Array.isArray(items))
                throw new StudioRequestError("Invalid Studio run history.");
            return items.map((value) => {
                const run = record(value);
                text(run.id);
                id(run.id, /^run_[a-f0-9]{24}$/);
                text(run.workflow_name);
                text(run.created_at);
                revision(run.version);
                if (!runStatus(run.status))
                    throw new StudioRequestError("Invalid Studio run status.");
                if (run.status === "blocked") {
                    const reason = record(run.reason, ["code", "message"]);
                    text(reason.code);
                    text(reason.message);
                }
                else if (run.reason !== null) {
                    throw new StudioRequestError("Invalid Studio run reason.");
                }
                return run;
            });
        });
    }
    async save(spec, expectedRevision) {
        const workflowId = requestId(spec?.id);
        if (!Number.isSafeInteger(expectedRevision) || expectedRevision < 0)
            throw invalidRequest("Invalid Studio revision.", "revision");
        const result = record(await this.call(`/workflows/${workflowId}`, "PUT", {
            spec,
            revision: expectedRevision,
        }));
        identity(record(result.spec), "id", workflowId);
        if (result.revision !== expectedRevision + 1)
            throw new StudioRequestError("Invalid Studio draft revision.");
        text(result.saved_at);
        return result;
    }
    async previewImport(document) {
        return readResponse(async () => {
            const result = record(await this.call("/imports/preview", "POST", { document }));
            if (typeof result.valid !== "boolean" ||
                !Array.isArray(result.issues) ||
                !Array.isArray(result.operations) ||
                !Array.isArray(result.tests))
                throw new StudioRequestError("Invalid Studio preview response.");
            record(result.workflow);
            return result;
        });
    }
    async workflows() {
        return readResponse(async () => {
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
        });
    }
    async approveFixture(operationId) {
        requestId(operationId);
        const result = record(await this.call(`/operations/${operationId}/approve`, "POST", {}));
        identity(record(result.operation), "id", operationId);
        if (result.status !== "approved")
            throw new StudioRequestError("Invalid Studio approval response.");
        return result;
    }
    async importBundle(bundle) {
        let workflowId;
        try {
            jsonData(bundle);
            workflowId = requestId(bundle.content.workflow.id);
        }
        catch {
            throw invalidRequest("Invalid Studio workflow bundle.");
        }
        const result = record(await this.call("/imports", "POST", { document: canonicalJson(bundle) }));
        identity(record(result.spec), "id", workflowId);
        if (result.revision !== 1)
            throw new StudioRequestError("Invalid Studio draft revision.");
        text(result.saved_at);
        return result;
    }
    async publish(workflowId, expectedRevision) {
        requestId(workflowId);
        if (!Number.isSafeInteger(expectedRevision) || expectedRevision < 1)
            throw invalidRequest("Invalid Studio revision.", "revision");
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
        for await (const run of this.watchRun(runId, {
            timeoutMs,
            intervalMs,
            maxPolls: 30001,
        }))
            if (settled(run))
                return run;
        throw new StudioWaitTimeout(runId);
    }
    async *watchRun(runId, { timeoutMs = 30000, intervalMs = 200, maxPolls = 150, signal, } = {}) {
        requestId(runId, /^run_[a-f0-9]{24}$/);
        if (!Number.isFinite(timeoutMs) ||
            timeoutMs < 0 ||
            timeoutMs > 300000 ||
            !Number.isFinite(intervalMs) ||
            intervalMs < 10 ||
            intervalMs > 5000 ||
            !Number.isInteger(maxPolls) ||
            maxPolls < 1 ||
            maxPolls > 30001)
            throw invalidRequest("Use a bounded wait timeout, polling interval, and poll count.");
        const deadline = performance.now() + timeoutMs;
        const interruption = () => signal?.aborted
            ? new StudioObservationAborted(runId)
            : new StudioWaitTimeout(runId);
        let previous;
        for (let poll = 1; poll <= maxPolls; poll++) {
            const budget = deadline - performance.now();
            if (poll > 1 && budget <= 0)
                throw interruption();
            const controller = new AbortController();
            const timer = setTimeout(() => controller.abort(), Math.max(0, budget));
            const pollingSignal = signal
                ? AbortSignal.any([signal, controller.signal])
                : controller.signal;
            let run;
            try {
                run = await observe(runId, pollingSignal, () => this.inspect(runId, pollingSignal), interruption);
            }
            finally {
                clearTimeout(timer);
            }
            const finished = settled(run);
            const current = comparable(run);
            if (current !== previous) {
                previous = current;
                yield run;
            }
            if (finished)
                return;
            if (signal?.aborted)
                throw interruption();
            const remaining = deadline - performance.now();
            if (poll === maxPolls || remaining <= 0)
                throw new StudioWaitTimeout(runId);
            await pause(runId, Math.min(intervalMs, remaining), signal, interruption);
        }
    }
    async startRun(releaseId, inputs, requestKey, durable) {
        requestId(releaseId, /^rel_[a-f0-9]{24}$/);
        requestId(requestKey, /^[A-Za-z0-9_-]{8,80}$/);
        try {
            jsonData(inputs);
            record(inputs);
        }
        catch {
            throw invalidRequest("Invalid Studio run inputs.", "inputs");
        }
        try {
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
    async inspect(runId, signal) {
        requestId(runId, /^run_[a-f0-9]{24}$/);
        return readResponse(async () => {
            const result = record(await this.call(`/runs/${runId}`, "GET", undefined, signal));
            identity(result, "id", runId);
            return runRecord(result);
        });
    }
    async getRun(runId) {
        return this.inspect(runId);
    }
    async getEvidence(runId, receiptId) {
        return this.evidence(runId, receiptId);
    }
    async traceEvidence(runId, receiptId, { maxDepth = 8, maxReceipts = 64, signal } = {}) {
        requestId(runId, /^run_[a-f0-9]{24}$/);
        requestId(receiptId, /^rcp_[a-f0-9]{24}$/);
        if (!Number.isInteger(maxDepth) ||
            maxDepth < 0 ||
            maxDepth > 32 ||
            !Number.isInteger(maxReceipts) ||
            maxReceipts < 1 ||
            maxReceipts > 256)
            throw invalidRequest("Use a bounded evidence depth and receipt count.");
        return walkEvidence(receiptId, maxDepth, maxReceipts, (nextId) => observe(runId, signal, () => this.evidence(runId, nextId, signal)));
    }
    async evidence(runId, receiptId, signal) {
        requestId(runId, /^run_[a-f0-9]{24}$/);
        requestId(receiptId, /^rcp_[a-f0-9]{24}$/);
        return readResponse(async () => {
            const result = record(await this.call(`/runs/${runId}/evidence/${receiptId}`, "GET", undefined, signal), [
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
            if ((await sha256(result.payload)) !== result.content_digest)
                throw new StudioRequestError("Studio evidence digest mismatch.", undefined, undefined, "receipt_digest_mismatch", "read_only");
            return result;
        });
    }
}
