import { useCallback, useEffect, useReducer, useRef } from "react";
import { initialState, reducer } from "../store";
import type { WsEvent } from "../types";

const WS_URL =
  (import.meta.env.VITE_WS_URL as string) || "ws://127.0.0.1:8000/ws/humanize";

export interface StartConfig {
  text: string;
  max_iterations: number;
  target_threshold: number;
  meaning_threshold: number;
  register: string;
  model_override: string | null;
}

export function useHumanizeSocket() {
  const [state, dispatch] = useReducer(reducer, undefined, () => initialState());
  const wsRef = useRef<WebSocket | null>(null);
  const connectedRef = useRef(false);

  const connect = useCallback(() => {
    if (wsRef.current && wsRef.current.readyState <= 1) return wsRef.current;
    const ws = new WebSocket(WS_URL);
    wsRef.current = ws;
    ws.onopen = () => { connectedRef.current = true; };
    ws.onclose = () => { connectedRef.current = false; };
    ws.onerror = () => dispatch({ kind: "ws_error", message: "WebSocket connection error. Is the backend running on :8000?" });
    ws.onmessage = (e) => {
      try {
        const ev: WsEvent = JSON.parse(e.data);
        if (ev.type === "stopped") dispatch({ kind: "stopped" });
        else dispatch({ kind: "event", ev });
      } catch {
        /* ignore malformed */
      }
    };
    return ws;
  }, []);

  useEffect(() => {
    connect();
    return () => wsRef.current?.close();
  }, [connect]);

  const start = useCallback((cfg: StartConfig) => {
    dispatch({ kind: "start", text: cfg.text });
    const send = () => wsRef.current?.send(JSON.stringify({ action: "start", ...cfg }));
    const ws = connect();
    if (ws.readyState === WebSocket.OPEN) send();
    else ws.addEventListener("open", send, { once: true });
  }, [connect]);

  const stop = useCallback(() => {
    wsRef.current?.send(JSON.stringify({ action: "stop" }));
  }, []);

  return { state, start, stop };
}
