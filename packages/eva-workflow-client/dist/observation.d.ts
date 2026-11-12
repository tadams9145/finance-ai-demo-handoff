export declare class StudioWaitTimeout extends Error {
    runId: string;
    constructor(runId: string);
}
export declare function observe<T>(runId: string, signal: AbortSignal | undefined, action: () => Promise<T>, interruption?: () => Error): Promise<T>;
export declare function pause(runId: string, milliseconds: number, signal: AbortSignal | undefined, interruption: () => Error): Promise<void>;
