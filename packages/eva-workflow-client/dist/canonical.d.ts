export declare function parseWireJson(source: string): unknown;
export declare function wireFloat(value: object, key: string): boolean;
export declare function canonicalJson(value: unknown, preserveFloats?: boolean): string;
export declare function compactWireJson(value: unknown): string;
export declare function sha256(value: unknown): Promise<string>;
