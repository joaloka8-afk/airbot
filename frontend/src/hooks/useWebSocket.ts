import { useEffect, useRef, useCallback } from "react";

type Handler = (event: { type: string; data: unknown }) => void;

export function useWebSocket(onMessage: Handler) {
  const ws = useRef<WebSocket | null>(null);
  const reconnect = useRef<ReturnType<typeof setTimeout> | null>(null);

  const connect = useCallback(() => {
    const proto = window.location.protocol === "https:" ? "wss" : "ws";
    const url = `${proto}://${window.location.host}/ws`;
    const socket = new WebSocket(url);
    ws.current = socket;

    socket.onmessage = (e) => {
      try {
        onMessage(JSON.parse(e.data));
      } catch {}
    };

    socket.onclose = () => {
      reconnect.current = setTimeout(connect, 2000);
    };
  }, [onMessage]);

  useEffect(() => {
    connect();
    return () => {
      ws.current?.close();
      if (reconnect.current) clearTimeout(reconnect.current);
    };
  }, [connect]);
}
