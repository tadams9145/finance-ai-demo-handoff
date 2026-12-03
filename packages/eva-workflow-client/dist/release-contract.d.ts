import { Dependencies } from "./dependency-contract.js";
import type { FieldSpec, LogicFrozen, FrozenRelease, WorkflowExtension, WorkflowBundle, Step, Workflow } from "./types.js";
export type ReleaseContract = {
    schema_version: 1 | 2;
    release: FrozenRelease;
};
export type LogicManifestDigest = Pick<LogicFrozen, "id" | "version"> & Pick<LogicFrozen["definition"], "evaluator" | "language" | "profile">;
export type ExtensionManifestDigest = Pick<WorkflowExtension, "id" | "version" | "kind" | "effect">;
export type ReleaseManifest = {
    child_digests?: Record<string, string>;
    extension_digests?: Record<string, ExtensionManifestDigest>;
    schema_version: 1 | 2;
    logic_digests?: Record<string, LogicManifestDigest>;
    workflow_id: string;
    release_id: string;
    release_digest: string;
    release_version: number;
    operation_digests: Record<string, string>;
    generator_version: string;
};
export { matches, invalidRelease, checkPayload, PayloadError, } from "./schema-wire.js";
export { releaseIdPattern } from "./dependency-contract.js";
export declare const maxExtendedReleaseBytes: number;
export declare function parseReleaseJson(source: string, maxBytes?: number, maxDepth?: number): unknown;
export declare function parseReleaseDocument(source: string): unknown;
type GraphShape = {
    publishes: Map<string, FieldSpec[]>;
    publishesDraft: boolean;
    review?: Step;
};
export type WorkflowShape = GraphShape & {
    dependencies: Dependencies;
};
/** Resolve output fields from an already authenticated or verified child release. */
export declare function childOutputFields(value: FrozenRelease): FieldSpec[];
export declare function prepareReleaseContract(value: unknown): {
    contract: ReleaseContract;
    shape: WorkflowShape;
};
export declare function verifyReleaseContract(contract: ReleaseContract, shape: WorkflowShape): Promise<ReleaseContract>;
export declare function checkReleaseContract(value: unknown, releaseId?: string): Promise<ReleaseContract>;
export declare function getVerifiedShape(contract: ReleaseContract): WorkflowShape;
export declare function parseReleaseContract(source: string): Promise<ReleaseContract>;
export declare function validateWorkflowPins(spec: Workflow): Promise<void>;
export declare function validateExtendedBundle(value: unknown, workflowId?: string): Promise<WorkflowBundle>;
export declare function parseWorkflowBundle(source: string): Promise<WorkflowBundle>;
