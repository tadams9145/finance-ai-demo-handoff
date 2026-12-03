import type { ChildPin, FieldSpec, FrozenRelease, LogicFrozen, WorkflowExtension } from "./types.js";
export declare const releaseIdPattern: RegExp;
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
