import { useQuery, useQueryClient, useMutation } from '@tanstack/react-query';
import { useState } from 'react';
import { ApiError, apiRequest, toQueryString } from '../../api/client';
import { Button, Card, EmptyState, PageHeader, TextArea, TextField } from '../../components/ui';
import type { Message } from '../cases/types';

export function TestPhonePage() {
  const [phone, setPhone] = useState('03001234567');
  const [text, setText] = useState('');
  const client = useQueryClient();
  const outbox = useQuery({
    queryKey: ['test-phone', phone],
    queryFn: () => apiRequest<Message[]>(`/test-phone/outbox${toQueryString({ phone })}`),
    enabled: Boolean(phone),
  });
  const send = useMutation({
    mutationFn: () =>
      apiRequest('/test-phone/inbound', { method: 'POST', body: { from: phone, text } }),
    onSuccess: async () => {
      setText('');
      await client.invalidateQueries({ queryKey: ['test-phone', phone] });
    },
  });
  const disabled = outbox.error instanceof ApiError && outbox.error.status === 404;
  return (
    <div className="space-y-5">
      <PageHeader title="Test phone" description="Development-only SMS simulator." />
      {disabled ? (
        <EmptyState
          title="Test channel is disabled"
          description="Set SMS_TEST_PAGE_ENABLED=true on the backend to use it."
        />
      ) : (
        <Card title="Test channel — not real SMS">
          <form
            className="mx-auto max-w-sm space-y-4 rounded-[2rem] border-8 border-ink p-5"
            onSubmit={(event) => {
              event.preventDefault();
              void send.mutateAsync();
            }}
          >
            <TextField
              label="From phone"
              value={phone}
              onChange={(event) => {
                setPhone(event.target.value);
              }}
            />
            <TextArea
              label="Message"
              value={text}
              onChange={(event) => {
                setText(event.target.value);
              }}
            />
            <div className="flex flex-wrap gap-2">
              <Button type="submit" loading={send.isPending} disabled={!text.trim()}>
                Send
              </Button>
              <Button
                type="button"
                variant="secondary"
                onClick={() => {
                  setPhone('03009998877');
                  setText('mera beta Ali 9 saal Johi se, neeli shirt, kal se laapata');
                }}
              >
                Load demo SMS
              </Button>
            </div>
            <section aria-live="polite">
              <h2 className="font-semibold">Outbox</h2>
              {outbox.data?.length ? (
                <ul>
                  {outbox.data.map((message) => (
                    <li className="my-2 rounded bg-accent-50 p-2" key={message.id}>
                      {message.body} <small>{message.status}</small>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm text-ink-muted">No outbound messages yet.</p>
              )}
            </section>
          </form>
        </Card>
      )}
    </div>
  );
}
