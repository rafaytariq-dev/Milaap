import { StatusChip } from '../../components/ui';
import type { CaseStatus } from './types';

export function CaseStatusChip({ status }: { status: CaseStatus }) {
  return <StatusChip status={status} />;
}
