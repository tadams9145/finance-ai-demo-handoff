export type * from "./types.js";
import type { Draft, DecisionRequest, ReviewRecord, ImportPreview, JsonValue, Release, Run, Receipt, Workflow, WorkflowBundle } from "./types.js";
export type Transport = (path: string, options: {
    method: string;
    headers: Record<string, string>;
    body?: string;
    redirect: "error";
}) => Promise<{
    status: number;
    json(): Promise<unknown>;
}>;
export declare class StudioRequestError extends Error {
    statusCode?: number | undefined;
    requestKey?: string | undefined;
    constructor(message: string, statusCode?: number | undefined, requestKey?: string | undefined);
}
export declare class StudioWaitTimeout extends Error {
    runId: string;
    constructor(runId: string);
}
export declare class Client {
    private transport;
    private csrf;
    constructor(transport: Transport);
    private call;
    signInFixture(accessCode: string): Promise<void>;
    reviews(): Promise<ReviewRecord[]>;
    getReview(reviewId: string): Promise<ReviewRecord>;
    decideReview(reviewId: string, request: DecisionRequest): Promise<ReviewRecord>;
    connect(): Promise<void>;
    save(spec: Workflow, expectedRevision: number): Promise<Draft>;
    previewImport(document: string): Promise<ImportPreview>;
    workflows(): Promise<Draft[]>;
    approveFixture(operationId: string): Promise<void>;
    importBundle(bundle: WorkflowBundle): Promise<Draft>;
    publish(workflowId: string, expectedRevision: number): Promise<Release>;
    run(releaseId: string, inputs: Record<string, JsonValue>, requestKey: string): Promise<Run>;
    submitRun(releaseId: string, inputs: Record<string, JsonValue>, requestKey: string): Promise<Run>;
    waitForRun(runId: string, timeoutMs?: number, intervalMs?: number): Promise<Run>;
    private startRun;
    inspect(runId: string): Promise<Run>;
    evidence(runId: string, receiptId: string): Promise<Receipt>;
}
