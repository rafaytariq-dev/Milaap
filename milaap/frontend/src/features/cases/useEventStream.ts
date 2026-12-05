import { useQueryClient } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { getToken } from '../../auth/token-store';
import { caseKeys } from './api';

export type LiveState = 'live' | 'reconnecting';

export function useEventStream(caseId?: string): LiveState {
  const client = useQueryClient();
  const [state, setState] = useState<LiveState>('reconnecting');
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
          const response = await fetch(`/api/v1/events${query}`, {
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
              const line = block.split('\n').find((part) => part.startsWith('data:'));
              if (!line) continue;
              const data = JSON.parse(line.slice(5).trim()) as {
                case_id?: string;
                run_id?: string;
              };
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
