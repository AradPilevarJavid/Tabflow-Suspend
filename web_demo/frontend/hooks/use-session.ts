"use client";

import { useRef, useState } from "react";
import { ApiError, api } from "@/lib/api";
import type { SessionSnapshot } from "@/types/session";

export type HistoryEntry = { key: number; command: string; output: string[]; transportError?: boolean };
type Current = { id: string; state: SessionSnapshot };

export function useSession() {
  const [current, setCurrent] = useState<Current | null>(null);
  const [history, setHistory] = useState<HistoryEntry[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [requiresSync, setRequiresSync] = useState(false);
  const [expired, setExpired] = useState(false);
  const locked = useRef(false);
  const nextKey = useRef(0);

  async function work(run: () => Promise<void>) {
    if (locked.current) return;
    locked.current = true;
    setBusy(true);
    setError(null);
    try { await run(); }
    catch (cause) {
      if (cause instanceof ApiError && cause.status === 404) setExpired(true);
      setError(cause instanceof ApiError ? cause.message : "Cannot reach the Python API. Check the backend and try again.");
    } finally { locked.current = false; setBusy(false); }
  }

  function start() {
    return work(async () => {
      const { session_id, state } = await api.create();
      setCurrent({ id: session_id, state });
      setHistory([]);
      setExpired(false);
      setRequiresSync(false);
    });
  }

  function refresh() {
    if (!current || expired) return;
    return work(async () => {
      setCurrent({ id: current.id, state: await api.state(current.id) });
      setRequiresSync(false);
    });
  }

  function send(command: string) {
    if (!current || expired || requiresSync || current.state.ended || !command.trim()) return;
    return work(async () => {
      const key = nextKey.current++;
      try {
        const { state, output } = await api.command(current.id, { command });
        setCurrent({ id: current.id, state });
        setHistory((previous) => [...previous, { key, command, output }]);
      } catch (cause) {
        const uncertain = !(cause instanceof ApiError) || cause.status >= 500;
        const reason = uncertain ? "No confirmation received. Refresh state before sending another command."
          : cause.message;
        setRequiresSync(uncertain || (cause instanceof ApiError && cause.status === 409));
        setHistory((previous) => [...previous, { key, command, output: [reason], transportError: true }]);
        throw cause;
      }
    });
  }

  return { current, history, busy, error, requiresSync, expired, start, refresh, send };
}
