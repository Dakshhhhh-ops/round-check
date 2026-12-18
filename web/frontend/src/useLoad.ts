import { useCallback, useEffect, useState } from "react";
import { ApiError, type Reading } from "./api";

export const asApiError = (e: unknown) =>
  e instanceof ApiError ? e : new ApiError("internal", "Something went wrong in the page.", "Reload the page; your session is kept on the server.", 0);

/** Load once on mount; `reload` re-runs, `setData` takes a fresher copy from a mutating call. */
export function useLoad<T>(fn: () => Promise<T>) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState(true);
  const reload = useCallback(async () => {
    setLoading(true);
    setError(null);
    try { setData(await fn()); } catch (e) { setError(asApiError(e)); } finally { setLoading(false); }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  useEffect(() => { reload(); }, [reload]);
  return { data, setData, error, setError, loading, reload };
}

/** Ask again about once a second while the server says it is still reading. */
export function usePoll(reading: Reading | null | undefined, reload: () => Promise<void>) {
  useEffect(() => {
    if (!reading) return;
    const t = setTimeout(reload, 1000);
    return () => clearTimeout(t);
  }, [reading, reload]); // every answer is a new object, so each one schedules the next
}

/** useLoad for an endpoint that answers {status: "reading"} until its result is ready. */
export function useReading<T extends { status: "ready" }>(fn: () => Promise<T | Reading>) {
  const all = useLoad<T | Reading>(fn);
  const reading = all.data?.status === "reading" ? (all.data as Reading) : null;
  usePoll(all.error ? null : reading, all.reload);
  return { ...all, data: reading ? null : (all.data as T | null), reading };
}
