import { useCallback, useEffect, useRef, useState } from "react";

/**
 * Small request state machine used by every page.
 * `request` must be a stable function (an imported API helper works well).
 */
export function useRequest(request, { immediate = false, initialArgs = [] } = {}) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(immediate);
  const [error, setError] = useState(null);
  const requestRef = useRef(request);
  const sequence = useRef(0);
  const started = useRef(false);

  requestRef.current = request;

  const execute = useCallback(async (...args) => {
    const id = ++sequence.current;
    setLoading(true);
    setError(null);
    try {
      const result = await requestRef.current(...args);
      if (id === sequence.current) {
        setData(result);
        setLoading(false);
      }
      return result;
    } catch (cause) {
      if (id === sequence.current) {
        setError(cause);
        setLoading(false);
      }
      throw cause;
    }
  }, []);

  useEffect(() => {
    if (!immediate || started.current) return;
    started.current = true;
    execute(...initialArgs).catch(() => {
      /* surfaced through error state */
    });
    // initialArgs is intentionally read once; later calls use execute(...)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [immediate, execute]);

  return { data, loading, error, execute, setData };
}
