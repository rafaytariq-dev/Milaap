import { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router';
import { useAuth } from '../../auth/auth-context';
import {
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
      'in_care' | 'reunited' | 'transferred' | undefined,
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
        title="Found people"
        description="People currently safe at relief camps."
        actions={
          <Link className="rounded bg-accent-700 px-4 py-2 text-white" to="/found/new">
            Register person
          </Link>
        }
      />
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <TextField
          label="Search"
          value={search}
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
          <div className="hidden overflow-x-auto sm:block">
            <table className="w-full text-left">
              <caption className="sr-only">People found without their families</caption>
              <thead>
                <tr>
                  <th>Reference</th>
                  <th>Name</th>
                  <th>Age</th>
                  <th>Sex</th>
                  <th>Camp</th>
                  <th>Status</th>
                  <th>Registered</th>
                </tr>
              </thead>
              <tbody>
                {query.data.data.map((person) => (
                  <tr key={person.id} className="border-t border-line">
                    <td className="py-3">
                      <Link className="text-accent-700 underline" to={`/found/${person.id}`}>
                        {person.ref_no}
                      </Link>
                    </td>
                    <td>
                      {person.name ? (
                        hasUrdu(person.name) ? (
                          <UrduText>{person.name}</UrduText>
                        ) : (
                          person.name
                        )
                      ) : (
                        'Name unknown'
                      )}
                    </td>
                    <td>{formatAge(person.approx_age, person.age_is_estimate)}</td>
                    <td>{SEX_LABELS[person.sex]}</td>
                    <td>{person.camp_name}</td>
                    <td>
                      <StatusChip tone={STATUS_TONES[person.status]}>
                        {STATUS_LABELS[person.status]}
                      </StatusChip>
                    </td>
                    <td>{formatDate(person.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <ul className="space-y-3 sm:hidden">
            {query.data.data.map((person) => (
              <li className="rounded border border-line bg-surface p-4" key={person.id}>
                <Link
                  className="font-semibold text-accent-700 underline"
                  to={`/found/${person.id}`}
                >
                  {person.ref_no} · {person.name || 'Name unknown'}
                </Link>
                <p>
                  {formatAge(person.approx_age, person.age_is_estimate)} · {person.camp_name}
                </p>
                <StatusChip tone={STATUS_TONES[person.status]}>
                  {STATUS_LABELS[person.status]}
                </StatusChip>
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
