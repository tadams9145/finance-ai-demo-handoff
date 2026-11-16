/** Synthetic case coordination, separate from immutable generated workflow clients. */
import type { Client } from "./index.js";
import { StudioRequestError } from "./errors.js";

type JsonRecord = Record<string, unknown>;
function identifier(value: string, pattern = /^ACR-[0-9]{1,24}$/): void {
  if (typeof value !== "string" || !pattern.test(value))
    throw new StudioRequestError(
      "Invalid Finance identifier.",
      undefined,
      undefined,
      "invalid_request",
      "not_sent",
    );
}

export class FinanceClient {
  constructor(private readonly client: Client) {}
  private async request(
    method: string,
    path: string,
    fields: Record<string, string>,
    body?: JsonRecord,
  ): Promise<JsonRecord> {
    const key = body?.request_key;
    if (key !== undefined) identifier(key as string, /^[A-Za-z0-9_-]{8,80}$/);
    try {
      const raw = await this.client.financeRequest(method, path, body);
      if (raw === null || typeof raw !== "object" || Array.isArray(raw))
        throw new Error();
      const value = raw as JsonRecord;
      for (const [name, type] of Object.entries(fields)) {
        const field = value[name];
        if (
          type === "array"
            ? !Array.isArray(field)
            : type === "object"
              ? field === null ||
                typeof field !== "object" ||
                Array.isArray(field)
              : type === "integer"
                ? !Number.isSafeInteger(field)
                : typeof field !== type
        )
          throw new Error();
      }
      for (const [field, prefix] of [
        ["acr_id", "/cases/"],
        ["run_id", "/runs/"],
      ]) {
        if (
          field in fields &&
          path.startsWith(prefix) &&
          value[field] !== path.slice(prefix.length).split(/[/?]/)[0]
        )
          throw new Error();
      }
      return value;
    } catch (error) {
      const safe =
        error instanceof StudioRequestError
          ? error
          : new StudioRequestError(
              "Invalid Finance response.",
              undefined,
              undefined,
              "invalid_response",
              method === "GET" ? "read_only" : "unknown",
            );
      if (typeof key === "string") safe.requestKey = key;
      throw safe;
    }
  }
  policy(): Promise<JsonRecord> {
    return this.request("GET", "/policy", {
      policy: "object",
      digest: "string",
    });
  }
  cases(): Promise<JsonRecord> {
    return this.request("GET", "/cases", { cases: "array" });
  }
  async case(acrId: string): Promise<JsonRecord> {
    identifier(acrId);
    const value = await this.request("GET", `/cases/${acrId}`, {
      acr_id: "string",
      generation: "integer",
    });
    if (value.acr_id !== acrId)
      throw new StudioRequestError(
        "Finance case identity did not match.",
        undefined,
        undefined,
        "invalid_response",
        "read_only",
      );
    return value;
  }
  updateCase(
    acrId: string,
    dossier: JsonRecord,
    options: {
      expectedGeneration: number;
      requestKey: string;
      reason?: string;
    },
  ): Promise<JsonRecord> {
    identifier(acrId);
    if (
      !Number.isSafeInteger(options.expectedGeneration) ||
      options.expectedGeneration < 0
    )
      throw new StudioRequestError(
        "Use a nonnegative case generation.",
        undefined,
        undefined,
        "invalid_request",
        "not_sent",
      );
    return this.request(
      "PUT",
      `/cases/${acrId}`,
      { acr_id: "string", generation: "integer" },
      {
        dossier,
        expected_generation: options.expectedGeneration,
        request_key: options.requestKey,
        ...(options.reason === undefined ? {} : { reason: options.reason }),
      },
    );
  }
  consume(runId: string, options: { requestKey: string }): Promise<JsonRecord> {
    identifier(runId, /^run_[a-f0-9]{24}$/);
    return this.request(
      "POST",
      `/runs/${runId}/consume`,
      { run_id: "string", fields: "object", current: "boolean" },
      { request_key: options.requestKey },
    );
  }
  appendEvent(
    acrId: string,
    event: JsonRecord,
    options: { requestKey: string },
  ): Promise<JsonRecord> {
    identifier(acrId);
    return this.request(
      "POST",
      `/cases/${acrId}/events`,
      { revision: "integer", sequence: "integer", status: "string" },
      { ...event, request_key: options.requestKey },
    );
  }
  events(
    acrId: string,
    options: { cursor?: string; limit?: number } = {},
  ): Promise<JsonRecord> {
    identifier(acrId);
    const limit = options.limit ?? 40;
    if (!Number.isSafeInteger(limit) || limit < 1 || limit > 100)
      throw new StudioRequestError(
        "Use a page limit from 1 to 100.",
        undefined,
        undefined,
        "invalid_request",
        "not_sent",
      );
    const query = new URLSearchParams({ limit: String(limit) });
    if (options.cursor !== undefined) {
      if (typeof options.cursor !== "string" || options.cursor.length > 128)
        throw new StudioRequestError(
          "Use a bounded Finance cursor.",
          undefined,
          undefined,
          "invalid_request",
          "not_sent",
        );
      query.set("cursor", options.cursor);
    }
    return this.request("GET", `/cases/${acrId}/events?${query}`, {
      events: "array",
    });
  }
  assign(
    acrId: string,
    assignee: string,
    options: { expectedGeneration: number; requestKey: string },
  ): Promise<JsonRecord> {
    identifier(acrId);
    return this.request(
      "POST",
      `/cases/${acrId}/assignment`,
      { acr_id: "string", generation: "integer" },
      {
        assignee,
        expected_generation: options.expectedGeneration,
        request_key: options.requestKey,
      },
    );
  }
}
