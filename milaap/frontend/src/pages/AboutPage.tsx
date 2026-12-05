import { Link } from 'react-router';
import { Card } from '../components/ui';

const FLOW_STEPS = [
  '1. Family sends SMS',
  '2. Intake Agent',
  '3. Deterministic Matcher',
  '4. Verification Agent',
  '5. Coordinator Approval',
  '6. Camp Desk Handover',
];

export function AboutPage() {
  return (
    <main className="mx-auto max-w-4xl space-y-6 px-4 py-8 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-xs font-semibold tracking-[0.2em] text-accent-700">MILAAP</p>
          <h1 className="text-3xl font-semibold">Reuniting separated families safely</h1>
        </div>
        <Link to="/login" className="text-sm font-medium text-accent-700 underline">
          Staff sign in
        </Link>
      </div>

      <Card title="What Milaap does">
        <p className="text-sm leading-relaxed text-ink">
          Milaap helps flood-relief camps in Pakistan reunite separated children and family members.
          Families can report a missing loved one over plain SMS (Roman Urdu, Urdu script, or
          English), while camp staff register found children with encrypted private facts that only
          their real family would know.
        </p>
      </Card>

      <Card title="How the verification flow works">
        <ol
          aria-label="Milaap reunification flow"
          className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3"
        >
          {FLOW_STEPS.map((step) => (
            <li
              key={step}
              className="rounded-md border border-line bg-paper px-3 py-2 text-sm font-medium"
            >
              {step}
            </li>
          ))}
        </ol>
      </Card>

      <div className="grid gap-4 md:grid-cols-3">
        <Card title="What AI agents decide">
          <ul className="list-disc space-y-1 pl-4 text-sm text-ink-muted">
            <li>Understand SMS reports in Roman Urdu, Urdu, or English.</li>
            <li>Ask short follow-up questions when details are missing.</li>
            <li>Pick a private-fact topic and extract what the family claims.</li>
          </ul>
        </Card>
        <Card title="What code enforces">
          <ul className="list-disc space-y-1 pl-4 text-sm text-ink-muted">
            <li>Matches candidates deterministically—no LLM guessing.</li>
            <li>Never sends private-fact answers, camp names, or phone numbers to models.</li>
            <li>Blocks any verification SMS that leaks camp or found-person details.</li>
          </ul>
        </Card>
        <Card title="What humans decide">
          <ul className="list-disc space-y-1 pl-4 text-sm text-ink-muted">
            <li>Register found children and record private facts at camps.</li>
            <li>Review every verified match card and approve or reject reunions.</li>
            <li>Verify the one-time 6-digit pickup code in person at the camp desk.</li>
          </ul>
        </Card>
      </div>

      <Card title="How Milaap handles data">
        <ul className="list-disc space-y-1.5 pl-4 text-sm leading-relaxed text-ink">
          <li>
            <strong>What is stored:</strong> Missing-person reports, encrypted reporter phone
            numbers, found-person camp records, and encrypted private-fact answers.
          </li>
          <li>
            <strong>Retention:</strong> Personal data is automatically scrubbed after the configured
            retention period (default 90 days) by the daily privacy purge job, keeping only
            anonymous counts.
          </li>
          <li>
            <strong>Who can see it:</strong> Only signed-in relief staff. Volunteers see their own
            camp&apos;s handovers; phone numbers are masked by default and revealing one is audited.
          </li>
          <li>
            <strong>AI model privacy:</strong> Model prompts contain only the family&apos;s SMS text
            and fact topics—never stored private-fact answers or phone numbers.
          </li>
        </ul>
      </Card>
    </main>
  );
}
