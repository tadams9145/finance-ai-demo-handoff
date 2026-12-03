import { invalidRequest, StudioRequestError } from "./errors.js";
import { isEventPath } from "./events.js";

export type TransportOptions = {
  method: string;
  headers: Record<string, string>;
  body?: string;
  redirect: "error";
  signal?: AbortSignal;
};

export type TransportResponse = {
  status: number;
  json(): Promise<unknown>;
  /** Optional original JSON text for lossless Python-compatible digest checks. */
  text?(): Promise<string>;
};

export type Transport = (
  path: string,
  options: TransportOptions,
) => Promise<TransportResponse>;

export type LoopbackTransport = Transport & { close(): void };
export type LoopbackTransportOptions = {
  timeoutMs?: number;
  fetch?: typeof globalThis.fetch;
};

const MAX_RESPONSE_BYTES = 16 * 1024 * 1024;

async function readBody(response: Response, limit: number): Promise<string> {
  const reader = response.body?.getReader();
  if (!reader) return "";
  const decoder = new TextDecoder("utf-8", { fatal: true });
  let size = 0;
  let body = "";
  try {
    for (;;) {
      const chunk = await reader.read();
      if (chunk.done) return body + decoder.decode();
      size += chunk.value.byteLength;
      if (size > limit) throw new Error();
      body += decoder.decode(chunk.value, { stream: true });
    }
  } catch (error) {
    void reader.cancel().catch(() => {});
    throw error;
  } finally {
    reader.releaseLock();
  }
}

export function createLoopbackTransport(
  baseUrl: string,
  {
    timeoutMs = 10000,
    fetch: fetcher = globalThis.fetch,
  }: LoopbackTransportOptions = {},
): LoopbackTransport {
  let origin: string;
  try {
    const match =
      typeof baseUrl === "string" &&
      /^http:\/\/(127\.0\.0\.1|\[::1\]):([0-9]+)\/?$/.exec(baseUrl);
    if (!match || Number(match[2]) < 1024 || Number(match[2]) > 65535)
      throw new Error();
    origin = new URL(baseUrl).origin;
  } catch {
    throw invalidRequest("Use an explicit Studio loopback origin.", "baseUrl");
  }
  if (!Number.isFinite(timeoutMs) || timeoutMs < 1 || timeoutMs > 300000)
    throw invalidRequest(
      "Use a bounded Studio transport timeout.",
      "timeoutMs",
    );

  let closed = false;
  let cookie: { value: string; expires: number } | undefined;
  const active = new Set<AbortController>();

  const transport: Transport = async (path, options) => {
    if (closed) throw invalidRequest("The Studio transport is closed.");
    const ordinaryPath =
      typeof path === "string" &&
      /^\/api\/[A-Za-z0-9_.\/-]+$/.exec(path)?.[0] === path &&
      !path.split("/").some((segment) => segment === "." || segment === "..");
    const serviceIntentPath =
      /^\/api\/logic\/runs\/run_[a-f0-9]{24}\/reconcile\?node_id=[a-z][a-z0-9_.-]{0,63}$/.exec(
        path,
      )?.[0] === path;
    if (
      !ordinaryPath &&
      !(options.method === "GET" && (isEventPath(path) || serviceIntentPath))
    )
      throw invalidRequest("Invalid Studio API path.");
    if (options.signal?.aborted)
      throw invalidRequest("Studio observation stopped.");

    const controller = new AbortController();
    const abort = () => controller.abort();
    const timer = setTimeout(abort, timeoutMs);
    active.add(controller);
    options.signal?.addEventListener("abort", abort, { once: true });
    const failure = new StudioRequestError(
      "Studio transport failed. Inspect history before retrying.",
      undefined,
      undefined,
      "transport_error",
    );
    const interrupted = new Promise<never>((_resolve, reject) => {
      controller.signal.addEventListener("abort", () => reject(failure), {
        once: true,
      });
    });
    try {
      const pending = (async () => {
        const headers = new Headers(options.headers);
        headers.delete("cookie");
        headers.delete("authorization");
        if (cookie && cookie.expires > Date.now())
          headers.set("cookie", "studio_session=" + cookie.value);

        const response = await fetcher(origin + path, {
          method: options.method,
          headers,
          ...(options.body === undefined ? {} : { body: options.body }),
          signal: controller.signal,
          redirect: "error",
          credentials: "omit",
          cache: "no-store",
        });
        if (
          response.redirected ||
          (response.status >= 300 && response.status < 400) ||
          (response.url && new URL(response.url).origin !== origin)
        ) {
          void response.body?.cancel().catch(() => {});
          throw failure;
        }
        const limit = path.startsWith("/api/logic/")
          ? (options.method === "POST" && path.endsWith("/test") ? 2 : 8) *
            1024 *
            1024
          : MAX_RESPONSE_BYTES;
        const body = await readBody(response, limit);
        if (controller.signal.aborted) throw failure;
        if (
          response.ok &&
          (path === "/api/session" || path === "/api/session/identity")
        ) {
          for (const value of response.headers.getSetCookie()) {
            const parts = value.split(";").map((part) => part.trim());
            const match = /^studio_session=([A-Za-z0-9_-]{0,256})$/.exec(
              parts.shift() ?? "",
            );
            if (
              !match ||
              parts.some((part) => /^domain=/i.test(part)) ||
              parts.some(
                (part) =>
                  /^path=/i.test(part) && part.toLowerCase() !== "path=/",
              ) ||
              (origin.startsWith("http:") &&
                parts.some((part) => /^secure$/i.test(part)))
            )
              continue;
            const age = parts.find((part) => /^max-age=-?[0-9]+$/i.test(part));
            const expiration = parts.find((part) => /^expires=/i.test(part));
            const expires = age
              ? Date.now() + Number(age.slice(8)) * 1000
              : expiration
                ? Date.parse(expiration.slice(8))
                : Infinity;
            cookie =
              match[1] && expires > Date.now()
                ? { value: match[1], expires }
                : undefined;
          }
        }
        return {
          status: response.status,
          text: async () => body,
          json: async () => JSON.parse(body) as unknown,
        };
      })();
      return await Promise.race([pending, interrupted]);
    } catch {
      throw failure;
    } finally {
      clearTimeout(timer);
      active.delete(controller);
      options.signal?.removeEventListener("abort", abort);
    }
  };

  return Object.assign(transport, {
    close() {
      closed = true;
      cookie = undefined;
      for (const controller of active) controller.abort();
    },
  });
}
