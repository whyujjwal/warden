"use client";

import { useEffect, useState } from "react";
import { WARDEN_API_URL } from "./api";

export type RunEvent = {
  kind: string;
  run_id?: string;
  task_id?: string;
  status?: string;
  at: number;
};

export function useLiveRuns(onEvent?: (ev: RunEvent) => void) {
  const [events, setEvents] = useState<RunEvent[]>([]);
  const [connected, setConnected] = useState(false);

  useEffect(() => {
    const source = new EventSource(`${WARDEN_API_URL}/v1/runs/stream/events`);
    source.onopen = () => setConnected(true);
    source.onerror = () => setConnected(false);

    const handler = (kind: string) => (e: MessageEvent) => {
      try {
        const data = JSON.parse(e.data);
        const ev: RunEvent = {
          kind: data.type || kind,
          run_id: data.run_id,
          task_id: data.task_id,
          status: data.status,
          at: Date.now(),
        };
        setEvents((prev) => [ev, ...prev].slice(0, 50));
        onEvent?.(ev);
      } catch {}
    };

    [
      "run.created",
      "run.queued",
      "run.executing",
      "run.completed",
      "run.failed",
      "run.canceled",
      "run.retry",
      "run.waiting_approval",
      "run.resumed",
      "wait.created",
      "wait.completed",
      "ping",
    ].forEach((kind) => {
      source.addEventListener(kind, handler(kind));
    });

    return () => source.close();
  }, [onEvent]);

  return { events, connected };
}
