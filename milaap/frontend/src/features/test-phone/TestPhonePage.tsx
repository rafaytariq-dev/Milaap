import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertTriangle, MessageSquare, Send, Smartphone, Sparkles } from 'lucide-react';
import { useState } from 'react';
import { ApiError, apiRequest, toQueryString } from '../../api/client';
import {
  Button,
  Callout,
  Card,
  EmptyState,
  PageHeader,
  TextArea,
  TextField,
  UrduText,
  hasUrdu,
} from '../../components/ui';
import { formatKarachiTime, formatRelativeTime } from '../../lib/datetime';
import type { Message } from '../cases/types';

const DEMO_INITIAL_SMS = 'mera beta Ali 9 saal Johi se, neeli shirt, kal se laapata';

export function TestPhonePage() {
  const [phone, setPhone] = useState('03001234567');
  const [text, setText] = useState('');
  const client = useQueryClient();

  const outbox = useQuery({
    queryKey: ['test-phone', phone],
    queryFn: () => apiRequest<Message[]>(`/test-phone/outbox${toQueryString({ phone })}`),
    enabled: Boolean(phone),
    refetchInterval: 2500,
  });

  const send = useMutation({
    mutationFn: () =>
      apiRequest('/test-phone/inbound', { method: 'POST', body: { from: phone, text } }),
    onSuccess: async () => {
      setText('');
      await client.invalidateQueries({ queryKey: ['test-phone', phone] });
    },
  });

  const disabled =
  outbox.error instanceof ApiError &&
  (outbox.error.status === 404 || outbox.error.status === 403);

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Development & Demo Simulator"
        title="Test phone"
        description="Simulate family SMS conversations without a cellular gateway."
      />

      {disabled ? (
        <EmptyState
          icon={<Smartphone className="size-5" />}
          title="Test channel is disabled"
          description="Set SMS_TEST_PAGE_ENABLED=true on the backend to use it."
        />
      ) : (
        <div className="grid gap-6 lg:grid-cols-12">
          <div className="space-y-4 lg:col-span-5">
            <Callout tone="warn" title="Test channel — not real SMS">
              Messages here simulate a family&apos;s basic mobile handset inside this evaluation
              workspace. No real cellular SMS messages are sent.
            </Callout>

            <Card title="Quick demo fillers" subtitle="Fills the message box without sending">
              <div className="flex flex-wrap gap-2">
                <Button
                  type="button"
                  variant="secondary"
                  icon={<Sparkles className="size-4 text-accent-700" />}
                  onClick={() => {
                    setPhone('03009998877');
                    setText(DEMO_INITIAL_SMS);
                  }}
                >
                  Load demo SMS
                </Button>
                <Button
                  type="button"
                  variant="secondary"
                  onClick={() => {
                    setText('9 saal');
                  }}
                >
                  Fill &ldquo;9 saal&rdquo;
                </Button>
                <Button
                  type="button"
                  variant="secondary"
                  onClick={() => {
                    setText('Sana');
                  }}
                >
                  Fill &ldquo;Sana&rdquo;
                </Button>
              </div>
            </Card>
          </div>

          <div className="lg:col-span-7">
            <Card title="Test channel — not real SMS">
              <form
                className="mx-auto max-w-md overflow-hidden rounded-[2.25rem] border-[6px] border-teal-950 bg-surface shadow-xl"
                onSubmit={(event) => {
                  event.preventDefault();
                  void send.mutateAsync();
                }}
              >
                {/* Phone Status Bar */}
                <div className="flex items-center justify-between bg-teal-950 px-5 py-2.5 text-xs text-accent-100">
                  <span className="inline-flex items-center gap-1.5 font-semibold">
                    <Smartphone aria-hidden="true" className="size-3.5" />
                    Milaap SMS
                  </span>
                  <span className="inline-flex items-center gap-1 text-amber-300">
                    <AlertTriangle aria-hidden="true" className="size-3" />
                    Simulated
                  </span>
                </div>

                {/* Phone Thread */}
                <div className="space-y-4 p-4 sm:p-5">
                  <TextField
                    label="From phone"
                    value={phone}
                    onChange={(event) => {
                      setPhone(event.target.value);
                    }}
                  />

                  <section
                    aria-live="polite"
                    className="rounded-2xl border border-line bg-paper/75 p-3.5"
                  >
                    <div className="mb-2 flex items-center justify-between">
                      <h2 className="flex items-center gap-1.5 text-xs font-semibold tracking-wide text-ink-muted uppercase">
                        <MessageSquare aria-hidden="true" className="size-3.5" />
                        Outbox
                      </h2>
                      <span className="text-[11px] text-ink-muted tabular-nums">
                        {outbox.data?.length ?? 0} messages
                      </span>
                    </div>
                    {outbox.data?.length ? (
                      <ul className="max-h-72 space-y-2.5 overflow-y-auto pr-1">
                        {outbox.data.map((message) => (
                          <li
                            key={message.id}
                            className="rounded-2xl rounded-tl-xs border border-accent-100 bg-accent-50 p-3 text-sm text-ink"
                          >
                            {hasUrdu(message.body) ? (
                              <UrduText>{message.body}</UrduText>
                            ) : (
                              <p className="leading-relaxed">{message.body}</p>
                            )}
                            <small
                              className="mt-1.5 block text-[11px] text-ink-muted tabular-nums"
                              title={formatKarachiTime(message.created_at)}
                            >
                              {message.status} · {formatRelativeTime(message.created_at)}
                            </small>
                          </li>
                        ))}
                      </ul>
                    ) : (
                      <p className="py-4 text-center text-sm text-ink-muted">
                        No outbound messages yet.
                      </p>
                    )}
                  </section>

                  <TextArea
                    label="Message"
                    value={text}
                    placeholder="Type an SMS in Roman Urdu, Urdu, or English…"
                    onChange={(event) => {
                      setText(event.target.value);
                    }}
                  />

                  <Button
                    type="submit"
                    size="lg"
                    className="w-full"
                    icon={<Send className="size-4" />}
                    loading={send.isPending}
                    disabled={!text.trim()}
                  >
                    Send
                  </Button>
                </div>
              </form>
            </Card>
          </div>
        </div>
      )}
    </div>
  );
}
