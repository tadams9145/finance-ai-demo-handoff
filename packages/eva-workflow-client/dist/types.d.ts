export type Scalar = string | number | boolean;
export type JsonValue = Scalar | null | JsonValue[] | {
    [key: string]: JsonValue;
};
export type ValueSchema = {
    type: "string" | "number" | "integer" | "boolean" | "object" | "array";
    nullable?: boolean;
    enum?: Scalar[];
    format?: "date" | "decimal" | null;
    properties?: FieldSpec[];
    items?: ValueSchema | null;
    max_items?: number;
};
export type FieldSpec = ValueSchema & {
    name: string;
    required?: boolean;
};
export type Binding = {
    source: string;
    field: string;
    path?: string[];
};
export type Step = {
    id: string;
    kind: "operation" | "condition" | "publish" | "review";
    review?: {
        expires_after_seconds: number;
        evidence_max_age_seconds: number;
    };
    label: string;
    operation: string | null;
    bindings: Record<string, Binding>;
    equals: Scalar | null;
    position: {
        x: number;
        y: number;
    };
};
export type EdgeSpec = {
    source: string;
    target: string;
    port: "next" | "yes" | "no" | "approved";
};
export type Workflow = {
    schema_version: 1 | 2 | 3;
    id: string;
    name: string;
    description: string;
    inputs: FieldSpec[];
    example_input: Record<string, JsonValue>;
    nodes: Step[];
    edges: EdgeSpec[];
};
export type Draft = {
    spec: Workflow;
    revision: number;
    saved_at: string;
};
export type Operation = {
    schema_version?: 1 | 2;
    id: string;
    label: string;
    description: string;
    connection: string;
    inputs: FieldSpec[];
    outputs: FieldSpec[];
    example_input: Record<string, JsonValue>;
    fixture_response: Record<string, JsonValue>;
    fixture_cases?: {
        inputs: Record<string, JsonValue>;
        response?: Record<string, JsonValue> | null;
        error?: "fixture_unavailable" | "stale_source" | null;
    }[];
};
export type CatalogItem = {
    operation: Operation;
    status: "draft" | "approved";
    request_schema: object;
    response_schema: object;
    endpoint: string;
};
export type Issue = {
    code: string;
    message: string;
    node_id: string | null;
    field: string | null;
};
export type Release = {
    id: string;
    workflow_id: string;
    version: number;
    digest: string;
    created_at: string;
};
export type RunStep = {
    sequence: number;
    node_id: string;
    label: string;
    status: "started" | "completed" | "blocked";
    time: string;
    invocation_id?: string;
    receipt_id?: string;
    outcome?: string;
    code?: string;
};
export type Run = {
    id: string;
    workflow_name: string;
    release_id: string;
    release_digest: string;
    version: number;
    status: "queued" | "running" | "recovering" | "awaiting_review" | "completed" | "blocked" | "rejected";
    approval?: {
        review_id: string;
        packet_digest: string;
        status: "pending" | "approved" | "rejected" | "expired";
    };
    inputs: Record<string, JsonValue>;
    steps: RunStep[];
    receipts: Record<string, string>;
    result: {
        fields: Record<string, JsonValue>;
        origins: Record<string, string>;
        receipt_id: string;
        review: "pending" | "approved";
    } | null;
    reason: {
        code: string;
        message: string;
    } | null;
    created_at: string;
    finished_at: string | null;
    execution?: {
        mode: "durable";
        attempt: number;
        max_attempts: 3 | 6;
        next_node: string | null;
        step_attempts: Record<string, number>;
        events: {
            sequence: number;
            code: "submitted" | "worker_started" | "recovery_queued" | "retry_scheduled" | "completed" | "blocked" | "review_waiting" | "review_decided" | "review_rejected";
            time: string;
        }[];
    };
};
export type Receipt = {
    id: string;
    node_id: string;
    run_id: string;
    invocation_id: string;
    operation_id: string;
    origin: string;
    content_digest: string;
    request_digest: string;
    release_digest: string;
    captured_at: string;
    integrity: "verified";
    payload: Record<string, JsonValue>;
    lineage: Record<string, {
        receipt_id: string | null;
        source: string;
        field: string;
        path?: string[];
        origin: string;
        value_digest: string;
    }>;
};
export type Scenario = {
    name: string;
    inputs: Record<string, JsonValue>;
    status: "completed" | "blocked" | "awaiting_review";
    expected_fields: Record<string, JsonValue>;
    reason: string | null;
};
export type WorkflowBundle = {
    format: "eva.workflow.bundle";
    version: 1;
    content: {
        workflow: Workflow;
        operations: Operation[];
        tests: Scenario[];
    };
    digest: string;
};
export type ImportPreview = {
    workflow: Workflow;
    operations: Operation[];
    tests: Scenario[];
    valid: boolean;
    issues: Issue[];
};
export type DecisionRequest = {
    packet_digest: string;
    decision: "approve" | "reject";
    reason: string;
    idempotency_key: string;
};
export type ReviewRecord = {
    packet: {
        schema_version: 1;
        id: string;
        run_id: string;
        workflow_id: string;
        release_id: string;
        release_digest: string;
        node_id: string;
        submitter: string;
        fields: Record<string, JsonValue>;
        origins: Record<string, string>;
        receipt_digests: Record<string, string>;
        created_at: string;
        expires_at: string;
        evidence_max_age_seconds: number;
    };
    packet_digest: string;
    status: "pending" | "approved" | "rejected" | "expired";
    decision: (DecisionRequest & {
        id: string;
        reviewer: string;
        role: "reviewer";
        decided_at: string;
    }) | null;
};
export type OperationRecord = {
    operation: Operation;
    status: "draft" | "approved";
};
export type ConnectorPack = {
    id: string;
    version: string;
    operations: Operation[];
};
export type ConnectorRegistration = {
    id: string;
    version: string;
    operations: string[];
    status: "draft";
};
export type ValidationReport = {
    valid: boolean;
    issues: Issue[];
};
export type RunSummary = Pick<Run, "id" | "workflow_name" | "version" | "status" | "created_at" | "reason">;
export type WatchRunOptions = {
    timeoutMs?: number;
    intervalMs?: number;
    maxPolls?: number;
    signal?: AbortSignal;
};
export type TraceEvidenceOptions = {
    maxDepth?: number;
    maxReceipts?: number;
    signal?: AbortSignal;
};
export type EvidenceTrace = {
    receipts: Receipt[];
    truncated: boolean;
    cycles: string[];
};
