import { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router';
import {
  EmptyState,
  ErrorState,
  PageHeader,
  Pagination,
  SelectField,
  Skeleton,
  TextField,
} from '../../components/ui';
import { useCases } from './api';
import { CaseStatusChip } from './status';
import { useEventStream } from './useEventStream';

export function CasesPage() {
  const [params, setParams] = useSearchParams();
  const [search, setSearch] = useState(params.get('q') ?? '');
  const page = Number(params.get('page') || 1);
  const source = params.get('source') || undefined;
  useEventStream();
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
  const query = useCases({ page, page_size: 20, q: params.get('q') || undefined, source });
  return (
    <div className="space-y-5">
      <PageHeader
        title="Cases"
        description="SMS and walk-in missing-person reports."
        actions={
          <Link className="rounded bg-accent-700 px-4 py-2 text-white" to="/cases/new">
            New report
          </Link>
        }
      />
      <div className="grid gap-3 sm:grid-cols-2">
        <TextField
          label="Search"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value);
          }}
          placeholder="Case number, name or message"
        />
        <SelectField
          label="Source"
          value={source ?? ''}
          onChange={(e) => {
            const next = new URLSearchParams(params);
            if (e.target.value) next.set('source', e.target.value);
            else next.delete('source');
            setParams(next);
          }}
          options={[
            { value: 'sms', label: 'SMS' },
            { value: 'desk', label: 'Desk' },
          ]}
          placeholder="All sources"
        />
      </div>
      {query.isLoading ? (
        <Skeleton label="Loading cases" lines={7} />
      ) : query.isError ? (
        <ErrorState message="Could not load cases." onRetry={() => void query.refetch()} />
      ) : !query.data?.data.length ? (
        <EmptyState
          title="No cases found"
          description={search ? 'Try a different search.' : 'New reports will appear here.'}
        />
      ) : (
        <>
          <div className="overflow-x-auto">
            <table className="w-full text-left">
              <caption className="sr-only">Missing-person cases</caption>
              <thead>
                <tr>
                  <th>Case</th>
                  <th>Person</th>
                  <th>Origin</th>
                  <th>Source</th>
                  <th>Status</th>
                  <th>Activity</th>
                </tr>
              </thead>
              <tbody>
                {query.data.data.map((item) => (
                  <tr key={item.id} className="border-t border-line">
                    <td className="py-3">
                      <Link className="text-accent-700 underline" to={`/cases/${item.id}`}>
                        {item.case_no}
                      </Link>
                    </td>
                    <td>
                      {item.name || 'Unknown'}
                      {item.age_years != null ? `, ${item.age_years}` : ''}
                    </td>
                    <td>{item.origin || '—'}</td>
                    <td>{item.source}</td>
                    <td>
                      <CaseStatusChip status={item.status} />
                    </td>
                    <td>{new Date(item.updated_at).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination
            page={query.data.meta.page}
            pageSize={query.data.meta.page_size}
            total={query.data.meta.total}
            onPageChange={(value) => {
              const next = new URLSearchParams(params);
              next.set('page', String(value));
              setParams(next);
            }}
          />
        </>
      )}
    </div>
  );
}
