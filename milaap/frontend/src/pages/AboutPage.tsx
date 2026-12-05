import {
  ArrowLeft,
  Bot,
  Code2,
  HeartHandshake,
  Lock,
  MessageSquare,
  ShieldCheck,
  UserCheck,
} from 'lucide-react';
import { Link } from 'react-router';
import { Badge, Callout, Card, UrduText } from '../components/ui';

const FLOW_NODES = [
  { step: '1', label: 'Family SMS', sub: 'Roman Urdu / Urdu / English' },
  { step: '2', label: 'Intake Agent', sub: 'Extracts report details' },
  { step: '3', label: 'Matcher', sub: 'Deterministic scoring' },
  { step: '4', label: 'Verification Agent', sub: 'Private-fact SMS check' },
  { step: '5', label: 'Coordinator', sub: 'Human review & approval' },
  { step: '6', label: 'Reunion', sub: '6-digit code handover' },
] as const;

export function AboutPage() {
  return (
    <div className="min-h-svh bg-paper">
      <header className="bg-teal-950 text-paper">
        <div className="mx-auto max-w-5xl px-4 py-10 sm:px-6 sm:py-14">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <span className="text-xs font-semibold tracking-[0.22em] text-accent-100">
                MILAAP
              </span>
              <UrduText className="text-lg text-accent-100">ملاپ</UrduText>
            </div>
            <Link
              to="/login"
              className="inline-flex min-h-10 items-center gap-2 rounded-[10px] border border-accent-100/25 bg-teal-900 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-teal-800"
            >
              <ArrowLeft aria-hidden="true" className="size-4" />
              Staff sign in
            </Link>
          </div>
          <div className="mt-8 max-w-3xl space-y-3">
            <Badge tone="accent" className="border-accent-100/20 bg-teal-900 text-accent-100">
              Flood-Response Family Reunification
            </Badge>
            <h1 className="text-3xl font-semibold tracking-tight text-white sm:text-4xl">
              Reuniting separated families safely
            </h1>
            <p className="text-base leading-relaxed text-accent-100/85">
              Milaap helps flood-relief camps in Pakistan reunite separated children and family
              members. Families report missing loved ones over plain SMS from any basic phone,
              while camp staff protect verified children behind encrypted private facts and human
              coordinator sign-off.
            </p>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-5xl space-y-6 px-4 py-8 sm:px-6 sm:py-10">
        <Card title="How the verification flow works" subtitle="From plain SMS to camp desk handover">
          <div className="overflow-x-auto pb-2">
            <svg
              role="img"
              aria-label="Milaap reunification flow: SMS to Intake Agent to Matcher to Verification Agent to Coordinator to Reunion"
              viewBox="0 0 960 120"
              className="hidden h-28 w-full min-w-[780px] md:block"
            >
              {FLOW_NODES.map((node, idx) => {
                const x = idx * 162;
                return (
                  <g key={node.step} transform={`translate(${x}, 10)`}>
                    <rect
                      x="0"
                      y="0"
                      width="142"
                      height="96"
                      rx="14"
                      fill={idx === 4 ? '#EEF7F5' : idx === 1 || idx === 3 ? '#F5F3FF' : '#FFFFFF'}
                      stroke={idx === 4 ? '#0A6359' : idx === 1 || idx === 3 ? '#DDD6FE' : '#DED7CA'}
                      strokeWidth="1.5"
                    />
                    <text x="14" y="26" fontSize="11" fontWeight="700" fill="#0A6359">
                      STEP {node.step}
                    </text>
                    <text x="14" y="50" fontSize="14" fontWeight="600" fill="#181C1B">
                      {node.label}
                    </text>
                    <text x="14" y="72" fontSize="11" fill="#525655">
                      {node.sub}
                    </text>
                    {idx < FLOW_NODES.length - 1 && (
                      <path
                        d="M144 48 L158 48 M153 43 L159 48 L153 53"
                        stroke="#0A6359"
                        strokeWidth="1.8"
                        fill="none"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                      />
                    )}
                  </g>
                );
              })}
            </svg>
          </div>
          <ol
            aria-label="Milaap reunification flow"
            className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3 md:hidden"
          >
            {FLOW_NODES.map((node) => (
              <li
                key={node.step}
                className="rounded-xl border border-line bg-paper/70 px-3.5 py-2.5 text-sm"
              >
                <span className="font-semibold text-accent-700">{node.step}. </span>
                <span className="font-semibold text-ink">{node.label}</span>
                <span className="block text-xs text-ink-muted">{node.sub}</span>
              </li>
            ))}
          </ol>
        </Card>

        <div className="grid gap-4 md:grid-cols-3">
          <Card
            title={
              <span className="inline-flex items-center gap-2">
                <Bot aria-hidden="true" className="size-4 text-agent" />
                What AI agents decide
              </span>
            }
            className="border-agent/25"
          >
            <ul className="list-disc space-y-2 pl-4 text-sm leading-relaxed text-ink-muted">
              <li>Understand SMS reports in Roman Urdu, Urdu, or English.</li>
              <li>Ask short follow-up questions when details are missing.</li>
              <li>Pick a private-fact topic and extract what the family claims.</li>
            </ul>
          </Card>

          <Card
            title={
              <span className="inline-flex items-center gap-2">
                <Code2 aria-hidden="true" className="size-4 text-info" />
                What code enforces
              </span>
            }
            className="border-info/25"
          >
            <ul className="list-disc space-y-2 pl-4 text-sm leading-relaxed text-ink-muted">
              <li>Matches possible records deterministically — no LLM guessing.</li>
              <li>Never sends private-fact answers, camp names, or phone numbers to models.</li>
              <li>Blocks any verification SMS that leaks camp or found-person details.</li>
            </ul>
          </Card>

          <Card
            title={
              <span className="inline-flex items-center gap-2">
                <UserCheck aria-hidden="true" className="size-4 text-human" />
                What humans decide
              </span>
            }
            className="border-human/25"
          >
            <ul className="list-disc space-y-2 pl-4 text-sm leading-relaxed text-ink-muted">
              <li>Register found children and record private facts at camps.</li>
              <li>Review every verified match card and approve or reject reunions.</li>
              <li>Verify the one-time 6-digit pickup code in person at the camp desk.</li>
            </ul>
          </Card>
        </div>

        <Card
          title={
            <span className="inline-flex items-center gap-2">
              <Lock aria-hidden="true" className="size-4 text-accent-700" />
              How Milaap handles data
            </span>
          }
        >
          <ul className="space-y-3 text-sm leading-relaxed text-ink">
            <li className="flex items-start gap-2.5">
              <ShieldCheck aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-accent-700" />
              <span>
                <strong>What is stored:</strong> Missing-person reports, encrypted reporter phone
                numbers, found-person camp records, and encrypted private-fact answers.
              </span>
            </li>
            <li className="flex items-start gap-2.5">
              <MessageSquare aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-accent-700" />
              <span>
                <strong>AI model privacy:</strong> Model prompts contain only the family&apos;s SMS
                text and fact topics — never stored private-fact answers or phone numbers.
              </span>
            </li>
            <li className="flex items-start gap-2.5">
              <Lock aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-accent-700" />
              <span>
                <strong>Who can see it:</strong> Only signed-in relief staff. Volunteers see their
                own camp&apos;s handovers; phone numbers are masked by default and revealing one is
                audited.
              </span>
            </li>
            <li className="flex items-start gap-2.5">
              <HeartHandshake aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-accent-700" />
              <span>
                <strong>Retention:</strong> Personal data is automatically scrubbed after the
                configured retention period (default 90 days) by the daily privacy purge job,
                keeping only anonymous counts.
              </span>
            </li>
          </ul>
          <Callout tone="privacy" className="mt-4">
            <strong>Zero-cost deployment architecture:</strong> Built on free-tier PostgreSQL,
            plain SMS, self-hosted fonts, and deterministic safety guards so provincial disaster
            authorities can operate without vendor lock-in.
          </Callout>
        </Card>
      </main>
    </div>
  );
}
