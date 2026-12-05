import type { StatusTone } from './StatusChip';

export interface StatusMeta {
  label: string;
  tone: StatusTone;
  description: string;
}

export const STATUS_META: Record<string, StatusMeta> = {
  // Case statuses
  received: {
    label: 'Received',
    tone: 'warn',
    description: 'Report received; waiting for intake processing.',
  },
  needs_info: {
    label: 'Needs details',
    tone: 'warn',
    description: 'Follow-up SMS sent to family for missing details.',
  },
  searching: {
    label: 'Searching',
    tone: 'info',
    description: 'Comparing report against registered camp records.',
  },
  no_match_watching: {
    label: 'Watching',
    tone: 'neutral',
    description: 'No match yet; watched automatically as new people arrive.',
  },
  candidate_found: {
    label: 'Possible match',
    tone: 'agent',
    description: 'Potential match found; preparing private-fact verification.',
  },
  verifying: {
    label: 'Verifying',
    tone: 'info',
    description: 'Waiting for family to answer a private verification question.',
  },
  awaiting_approval: {
    label: 'Awaiting approval',
    tone: 'warn',
    description: "Verified by the family's answer; a coordinator must decide.",
  },
  reunification_sent: {
    label: 'Reunion scheduled',
    tone: 'human',
    description: 'Approved by coordinator; pickup time and code sent to family.',
  },
  reunited: {
    label: 'Reunited',
    tone: 'ok',
    description: 'Family verified at camp desk and handover completed.',
  },
  escalated: {
    label: 'Needs a person',
    tone: 'danger',
    description: 'Escalated for direct human review by a coordinator.',
  },
  closed: {
    label: 'Closed',
    tone: 'neutral',
    description: 'Case closed with a recorded reason.',
  },

  // Match candidate statuses
  proposed: {
    label: 'Proposed',
    tone: 'agent',
    description: 'Ranked by deterministic matcher; not yet verified.',
  },
  verified: {
    label: 'Verified',
    tone: 'ok',
    description: 'Verification answered; awaiting coordinator decision.',
  },
  approved: {
    label: 'Approved',
    tone: 'human',
    description: 'Approved by coordinator for family reunion.',
  },
  rejected: {
    label: 'Rejected',
    tone: 'danger',
    description: 'Ruled out by coordinator or verification mismatch.',
  },
  superseded: {
    label: 'Superseded',
    tone: 'neutral',
    description: 'Replaced by another approved or closed match.',
  },

  // Verification results
  pending: {
    label: 'Pending reply',
    tone: 'info',
    description: 'Verification question sent; waiting for family SMS.',
  },
  match: {
    label: 'Matched',
    tone: 'ok',
    description: "Family's answer matched the encrypted camp fact.",
  },
  partial: {
    label: 'Partial match',
    tone: 'warn',
    description: 'Close answer; coordinator should review carefully.',
  },
  no_match: {
    label: 'No match',
    tone: 'danger',
    description: 'Answer did not match the encrypted camp fact.',
  },
  expired: {
    label: 'Expired',
    tone: 'danger',
    description: 'No reply received within 24 hours.',
  },

  // Reunification statuses
  scheduled: {
    label: 'Scheduled',
    tone: 'human',
    description: 'Family invited to camp desk with one-time pickup code.',
  },
  completed: {
    label: 'Completed',
    tone: 'ok',
    description: 'Pickup code verified and handover completed.',
  },
  cancelled: {
    label: 'Cancelled',
    tone: 'neutral',
    description: 'Scheduled reunion was cancelled.',
  },
  no_show: {
    label: 'No-show',
    tone: 'warn',
    description: '24 hours past meet time; coordinator review required.',
  },

  // Agent run & job statuses
  running: {
    label: 'Running',
    tone: 'info',
    description: 'Agent or background task is currently executing.',
  },
  succeeded: {
    label: 'Completed',
    tone: 'ok',
    description: 'Completed without errors.',
  },
  failed: {
    label: 'Failed',
    tone: 'danger',
    description: 'Failed to complete; check error details.',
  },
  fallback: {
    label: 'Fallback',
    tone: 'warn',
    description: 'Model unavailable; deterministic fallback rules used.',
  },

  // Found person statuses
  in_care: {
    label: 'In care',
    tone: 'info',
    description: 'Safely registered and cared for at relief camp.',
  },
  transferred: {
    label: 'Transferred',
    tone: 'neutral',
    description: 'Transferred to another shelter or authority.',
  },
};

export function getStatusMeta(status: string): StatusMeta {
  return (
    STATUS_META[status] ?? {
      label: status.replaceAll('_', ' '),
      tone: 'neutral',
      description: status.replaceAll('_', ' '),
    }
  );
}
