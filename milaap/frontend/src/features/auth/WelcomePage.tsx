import { useAuth } from '../../auth/auth-context';
import { ROLE_LABELS } from '../../auth/types';
import { SystemStatus } from '../../components/SystemStatus';
import { PageHeader } from '../../components/ui';

/** Temporary start page until the case desk registers `/` (removed at the merge). */
export function WelcomePage() {
  const { user } = useAuth();
  if (!user) return null;
  return (
    <div className="flex max-w-2xl flex-col gap-6">
      <PageHeader
        eyebrow="Reuniting families, verified before anyone is told."
        title={`Welcome, ${user.full_name}`}
        description={`Signed in as ${ROLE_LABELS[user.role]} (${user.email}).`}
      />
      <SystemStatus />
    </div>
  );
}
