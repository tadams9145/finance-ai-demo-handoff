import type { ChildPin, FieldSpec, FrozenRelease, JsonValue, LogicFrozen, Workflow, WorkflowExtension } from "./types.js";
export declare const releaseIdPattern: RegExp;
/** Both protected Finance workflows: the original and the demo's pricing review. */
export declare function isFinanceWorkflow(id: unknown): boolean;
type Reviewed = {
    fields: Record<string, JsonValue>;
    origins: Record<string, string>;
};
/**
 * What an approval lets a workflow save. A pricing review saves what the reviewer saw
 * less its one labelled AI draft; whether a draft may be present comes from the pinned
 * graph, never from the packet. Every other workflow keeps the exact-packet rule.
 * Returns undefined when the packet does not fit the pinned review.
 */
export declare function approvedResult(spec: Workflow, fields: Record<string, JsonValue>, origins: Record<string, string>): Reviewed | undefined;
/** Check the optional model evidence on a receipt: who answered, and with what status. */
export declare function modelReceipt(value: unknown, origin: unknown, payload: Record<string, unknown>): void;
export declare function childPin(value: unknown): ChildPin;
export declare function prepareExtension(value: unknown): WorkflowExtension;
export declare class Dependencies {
    private team?;
    readonly logic: Map<string, LogicFrozen>;
    readonly children: Map<string, FrozenRelease>;
    readonly extensions: Map<string, WorkflowExtension>;
    private readonly logicIds;
    private readonly extensionIds;
    private readonly checks;
    private nodes;
    constructor(team?: string | undefined);
    enter(nodes: number, depth: number): void;
    addLogic(frozen: LogicFrozen): void;
    addExtension(digest: string, extension: WorkflowExtension): void;
    addChild(child: FrozenRelease, ancestry: ReadonlySet<string>): void;
    verifyDigests(): Promise<void>;
    private record;
}
export declare function dependencyManifest(dependencies: Dependencies): {
    logic_digests: {
        [k: string]: {
            id: string;
            version: number;
            evaluator: string;
            language: "eva.logic/1";
            profile: "bounded/1";
        };
    };
    child_digests?: {
        [k: string]: string;
    } | undefined;
    extension_digests?: {
        [k: string]: {
            id: string;
            version: number;
            kind: "synthetic_service" | "wasm_i32";
            effect: "pure" | "write";
        };
    } | undefined;
};
export declare function projectedFields(fields: ReadonlyMap<string, FieldSpec[]>): FieldSpec[];
export {};
