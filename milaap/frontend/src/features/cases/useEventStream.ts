import { useQueryClient } from '@tanstack/react-query';
import { useEffect, useRef, useState } from 'react';
import { getToken } from '../../auth/token-store';
import { caseKeys } from './api';

const API_BASE_URL: string =
  import.meta.env.VITE_API_BASE_URL ||
  'https://milaap-n2an.onrender.com/api/v1';;

export type LiveState = 'live' | 'reconnecting';

export interface StreamEventData {
  case_id?: string;
  run_id?: string;
  status?: string;
  message_id?: string;
}

export function useEventStream(
  caseId?: string,
  onEvent?: (eventName: string, data: StreamEventData) => void,
): LiveState {
  const client = useQueryClient();
  const [state, setState] = useState<LiveState>('reconnecting');
  const onEventRef = useRef(onEvent);
  onEventRef.current = onEvent;

  useEffect(() => {
    let stopped = false;
    let controller: AbortController | undefined;
    let delay = 1000;
    async function connect() {
      while (!stopped) {
        const token = getToken();
        if (!token) return;
        controller = new AbortController();
        try {
          const query = caseId ? `?case_id=${encodeURIComponent(caseId)}` : '';
          const response = await fetch(`${API_BASE_URL}/events${query}`, {
            headers: { Authorization: `Bearer ${token}` },
            signal: controller.signal,
          });
          if (!response.ok || !response.body) throw new Error('Event stream unavailable');
          setState('live');
          delay = 1000;
          const reader = response.body.getReader();
          const decoder = new TextDecoder();
          let buffer = '';
          for (;;) {
            const { value, done } = await reader.read();
            if (done) break;
            buffer += decoder.decode(value, { stream: true });
            const blocks = buffer.split('\n\n');
            buffer = blocks.pop() ?? '';
            for (const block of blocks) {
              if (!block.includes('data:')) continue;
              const lines = block.split('\n');
              const eventLine = lines.find((part) => part.startsWith('event:'));
              const dataLine = lines.find((part) => part.startsWith('data:'));
              if (!dataLine) continue;
              const eventName = eventLine ? eventLine.slice(6).trim() : 'message';
              const data = JSON.parse(dataLine.slice(5).trim()) as StreamEventData;
              if (eventName !== 'ready') {
                onEventRef.current?.(eventName, data);
              }
              void client.invalidateQueries({ queryKey: caseKeys.all });
              if (data.case_id) {
                void client.invalidateQueries({ queryKey: caseKeys.detail(data.case_id) });
                void client.invalidateQueries({ queryKey: caseKeys.runs(data.case_id) });
                void client.invalidateQueries({ queryKey: caseKeys.candidates(data.case_id) });
              }
              if (data.run_id) {
                void client.invalidateQueries({ queryKey: caseKeys.run(data.run_id) });
              }
            }
          }
        } catch {
          if (controller.signal.aborted) return;
        }
        setState('reconnecting');
        await new Promise((resolve) => window.setTimeout(resolve, delay));
        delay = Math.min(30_000, delay * 2);
      }
    }
    void connect();
    return () => {
      stopped = true;
      controller?.abort();
    };
  }, [caseId, client]);
  return state;
}
