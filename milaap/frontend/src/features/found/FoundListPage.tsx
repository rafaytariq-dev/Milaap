import { Plus, Search } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router';
import { useAuth } from '../../auth/auth-context';
import {
  Avatar,
  Card,
  EmptyState,
  ErrorState,
  PageHeader,
  Pagination,
  SelectField,
  Skeleton,
  StatusChip,
  TextField,
  UrduText,
  hasUrdu,
} from '../../components/ui';
import { useCamps } from '../admin/api';
import { useFoundPersons } from './api';
import { formatAge, formatDate, SEX_LABELS, STATUS_LABELS, STATUS_TONES } from './labels';

export function FoundListPage() {
  const { user } = useAuth();
  const [params, setParams] = useSearchParams();
  const [search, setSearch] = useState(params.get('q') ?? '');
  const page = Number(params.get('page') || 1);
  const canChooseCamp = user?.role !== 'volunteer';
  const camps = useCamps();

  useEffect(() => {
    const timer = window.setTimeout(() => {
      const next = new URLSearchParams(params);
      if (search) next.set('q', search);
      else next.delete('q');
      next.delete('page');
      setParams(next, { replace: true });
    }, 300);
    return () => {
      clearTimeout(timer);
    };
  }, [search]); // eslint-disable-line react-hooks/exhaustive-deps

  const query = useFoundPersons({
    q: params.get('q') || undefined,
    camp_id: params.get('camp_id') || undefined,
    status: (params.get('status') || undefined) as
      | 'in_care'
      | 'reunited'
      | 'transferred'
      | undefined,
    is_minor: params.get('minor') === 'true' ? true : undefined,
    page,
    page_size: 20,
  });

  function setFilter(key: string, value: string) {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    next.delete('page');
    setParams(next);
  }

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Camp Care Registry"
        title="Found people"
        description="People currently safe at relief camps."
        actions={
          <Link
            className="inline-flex min-h-10 items-center gap-1.5 rounded-[10px] bg-accent-600 px-4 py-2 text-sm font-medium text-white shadow-xs transition-colors hover:bg-accent-700"
            to="/found/new"
          >
            <Plus aria-hidden="true" className="size-4" />
            Register person
          </Link>
        }
      />

      <Card>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <TextField
            label="Search"
            value={search}
            leading={<Search className="size-4" />}
            onChange={(event) => {
              setSearch(event.target.value);
            }}
            placeholder="Reference or name"
          />
          {canChooseCamp && (
            <SelectField
              label="Camp"
              value={params.get('camp_id') ?? ''}
              onChange={(event) => {
                setFilter('camp_id', event.target.value);
              }}
              options={(camps.data ?? []).map((camp) => ({ value: camp.id, label: camp.name }))}
              placeholder="All camps"
            />
          )}
          <SelectField
            label="Status"
            value={params.get('status') ?? ''}
            onChange={(event) => {
              setFilter('status', event.target.value);
            }}
            options={Object.entries(STATUS_LABELS).map(([value, label]) => ({ value, label }))}
            placeholder="All statuses"
          />
          <SelectField
            label="Age"
            value={params.get('minor') ?? ''}
            onChange={(event) => {
              setFilter('minor', event.target.value);
            }}
            options={[{ value: 'true', label: 'Children only' }]}
            placeholder="All ages"
          />
        </div>
        {query.data && (
          <p className="mt-3 text-xs font-medium text-ink-muted tabular-nums">
            {query.data.meta.total} registered record{query.data.meta.total === 1 ? '' : 's'}
          </p>
        )}
      </Card>

      {query.isLoading ? (
        <Skeleton label="Loading found people" lines={6} />
      ) : query.isError ? (
        <ErrorState message="Could not load found people." onRetry={() => void query.refetch()} />
      ) : !query.data?.data.length ? (
        <EmptyState
          title={search ? 'No results for this search' : 'No one registered yet'}
          description={
            search
              ? 'Try another spelling or clear the filters.'
              : 'Register a person when they arrive safely at a camp.'
          }
        />
      ) : (
        <>
          <Card className="hidden overflow-hidden p-0 sm:block sm:p-0">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <caption className="sr-only">People found without their families</caption>
                <thead className="sticky top-0 border-b border-line bg-stone/60 text-xs font-semibold tracking-wide text-ink-muted uppercase">
                  <tr>
                    <th className="px-4 py-3">Reference</th>
                    <th className="px-4 py-3">Name</th>
                    <th className="px-4 py-3">Age</th>
                    <th className="px-4 py-3">Sex</th>
                    <th className="px-4 py-3">Camp</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3">Registered</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {query.data.data.map((person) => (
                    <tr key={person.id} className="transition-colors hover:bg-paper/70">
                      <td className="px-4 py-3.5 font-semibold tabular-nums">
                        <Link
                          className="text-accent-700 underline underline-offset-2"
                          to={`/found/${person.id}`}
                        >
                          {person.ref_no}
                        </Link>
                      </td>
                      <td className="px-4 py-3.5">
                        <div className="flex items-center gap-2.5">
                          <Avatar name={person.name} fallback="FP" size="sm" />
                          {person.name ? (
                            hasUrdu(person.name) ? (
                              <UrduText>{person.name}</UrduText>
                            ) : (
                              <span className="font-medium text-ink">{person.name}</span>
                            )
                          ) : (
                            <span className="text-ink-muted">Name unknown</span>
                          )}
                        </div>
                      </td>
                      <td className="px-4 py-3.5 tabular-nums">
                        {formatAge(person.approx_age, person.age_is_estimate)}
                      </td>
                      <td className="px-4 py-3.5 text-ink-muted">{SEX_LABELS[person.sex]}</td>
                      <td className="px-4 py-3.5 text-ink">{person.camp_name}</td>
                      <td className="px-4 py-3.5">
                        <StatusChip tone={STATUS_TONES[person.status]}>
                          {STATUS_LABELS[person.status]}
                        </StatusChip>
                      </td>
                      <td className="px-4 py-3.5 text-xs text-ink-muted tabular-nums">
                        {formatDate(person.created_at)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          <ul className="space-y-3 sm:hidden">
            {query.data.data.map((person) => (
              <li
                className="rounded-2xl border border-line bg-surface p-4 shadow-xs"
                key={person.id}
              >
                <div className="flex items-start justify-between gap-2">
                  <Link
                    className="font-semibold text-accent-700 underline tabular-nums"
                    to={`/found/${person.id}`}
                  >
                    {person.ref_no} · {person.name || 'Name unknown'}
                  </Link>
                  <StatusChip tone={STATUS_TONES[person.status]}>
                    {STATUS_LABELS[person.status]}
                  </StatusChip>
                </div>
                <p className="mt-1.5 text-xs text-ink-muted">
                  {formatAge(person.approx_age, person.age_is_estimate)} · {person.camp_name}
                </p>
              </li>
            ))}
          </ul>

          <Pagination
            page={query.data.meta.page}
            pageSize={query.data.meta.page_size}
            total={query.data.meta.total}
            onPageChange={(value) => {
              setFilter('page', String(value));
            }}
          />
        </>
      )}
    </div>
  );
}
