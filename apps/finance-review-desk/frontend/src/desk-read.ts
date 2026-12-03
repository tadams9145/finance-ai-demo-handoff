import { useEffect, useLayoutEffect, useState } from "react";
import { DeskRequestError, request } from "./api";
import type { ServerObservation } from "./business-api";

export const errorMessage = (error: unknown) =>
  error instanceof DeskRequestError
    ? error.message
    : "The Desk could not complete the request.";

const isTransient = (error: unknown) =>
  error instanceof DeskRequestError &&
  ([0, 408, 429].includes(error.status) || error.status >= 500);

type ReadState<T> = {
  url: string;
  result: { value: T; observation: ServerObservation } | null;
  loading: boolean;
  error: string;
};

export function createDeskReader<T>(
  publish: (state: ReadState<T> | null) => void,
  load = request<T>,
) {
  let current: {
    state: ReadState<T>;
    onError: (error: unknown) => void;
    pending: AbortController | null;
  } | null = null;

  return {
    bind(
      url: string | null,
      onError: (error: unknown) => void,
      loading = false,
    ) {
      current?.pending?.abort();
      const binding = url
        ? {
            state: { url, result: null, loading, error: "" },
            onError,
            pending: null,
          }
        : null;
      current = binding;
      publish(binding?.state ?? null);
      return () => {
        if (current !== binding) return;
        current?.pending?.abort();
        current = null;
      };
    },

    async reload(quiet = false) {
      const binding = current;
      if (!binding) return;
      binding.pending?.abort();
      const controller = new AbortController();
      binding.pending = controller;
      const { url } = binding.state;
      const update = (change: Partial<ReadState<T>>) => {
        binding.state = { ...binding.state, ...change };
        publish(binding.state);
      };
      if (!quiet) update({ loading: true });
      try {
        const sentAt = performance.now();
        let date: string | null = null;
        const value = await load(url, {
          signal: controller.signal,
          onResponseDate: (header) => {
            date = header;
          },
        });
        if (controller.signal.aborted) return;
        update({
          result: {
            value,
            observation: { date, sentAt, receivedAt: performance.now() },
          },
          loading: false,
          error: "",
        });
      } catch (error) {
        if (controller.signal.aborted) return;
        update({
          result: isTransient(error) ? binding.state.result : null,
          loading: false,
          error: errorMessage(error),
        });
        binding.onError(error);
      } finally {
        if (binding.pending === controller) binding.pending = null;
      }
    },
  };
}

export function useDeskRead<T>(
  url: string | null,
  onError: (error: unknown) => void,
  automatic = true,
) {
  const [state, setState] = useState<ReadState<T> | null>(null);
  const [reader] = useState(() => createDeskReader(setState));
  useLayoutEffect(
    () => reader.bind(url, onError, automatic),
    [reader, url, onError, automatic],
  );
  useEffect(() => {
    if (automatic) void reader.reload();
  }, [automatic, reader, url, onError]);
  const active = state?.url === url ? state : null;
  return {
    value: active?.result?.value ?? null,
    observation: active?.result?.observation ?? null,
    loading: Boolean(url && (active?.loading ?? automatic)),
    error: active?.error ?? "",
    reload: reader.reload,
  };
}
