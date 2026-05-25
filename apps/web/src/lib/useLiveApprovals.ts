"use client";

import { useEffect, useState } from "react";
import { WARDEN_API_URL } from "./api";

export type ApprovalEvent = {
  kind: "created" | "decided" | "expired" | "ping" | string;
  rest: string;
  at: number;
};

export function useLiveApprovals(onEvent?: (ev: ApprovalEvent) => void) {
  const [events, setEvents] = useState<ApprovalEvent[]>([]);
  const [connected, setConnected] = useState(false);

  useEffect(() => {
    const source = new EventSource(`${WARDEN_API_URL}/v1/approvals/stream/events`);
    source.onopen = () => setConnected(true);
    source.onerror = () => setConnected(false);

    const handler = (kind: string) => (e: MessageEvent) => {
      try {
        const data = JSON.parse(e.data);
        const ev: ApprovalEvent = {
          kind: kind as ApprovalEvent["kind"],
          rest: data.rest || "",
          at: Date.now(),
        };
        setEvents((prev) => [ev, ...prev].slice(0, 50));
        onEvent?.(ev);
      } catch {}
    };

    ["created", "decided", "expired", "ping"].forEach((kind) => {
      source.addEventListener(kind, handler(kind));
    });

    return () => source.close();
  }, [onEvent]);

  return { events, connected };
}
