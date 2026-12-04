import { StatusChip, type StatusTone } from '../../components/ui';
import type { CaseStatus } from './types';
const tones: Record<CaseStatus, StatusTone> = {
  received: 'warn',
  needs_info: 'warn',
  searching: 'info',
  no_match_watching: 'neutral',
  candidate_found: 'ok',
  verifying: 'info',
  awaiting_approval: 'warn',
  reunification_sent: 'ok',
  reunited: 'ok',
  escalated: 'danger',
  closed: 'neutral',
};
export function CaseStatusChip({ status }: { status: CaseStatus }) {
  return <StatusChip tone={tones[status]}>{status.replaceAll('_', ' ')}</StatusChip>;
}
