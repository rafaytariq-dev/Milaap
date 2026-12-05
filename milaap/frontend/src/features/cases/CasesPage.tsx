import { ArrowUpDown, Plus, Search } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router';
import {
  Badge,
  Card,
  EmptyState,
  ErrorState,
  PageHeader,
  Pagination,
  SelectField,
  Skeleton,
  TextField,
  UrduText,
  hasUrdu,
} from '../../components/ui';
import { formatKarachiTime, formatRelativeTime } from '../../lib/datetime';
import { useCases } from './api';
import { CaseStatusChip } from './status';
import { useEventStream } from './useEventStream';

export function CasesPage() {
  const [params, setParams] = useSearchParams();
  const [search, setSearch] = useState(params.get('q') ?? '');
  const [sortAsc, setSortAsc] = useState(false);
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

  const sortedRows = useMemo(() => {
    const rows = [...(query.data?.data ?? [])];
    rows.sort((a, b) => {
      const diff = new Date(a.updated_at).getTime() - new Date(b.updated_at).getTime();
      return sortAsc ? diff : -diff;
    });
    return rows;
  }, [query.data?.data, sortAsc]);

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Missing-Person Registry"
        title="Cases"
        description="SMS and walk-in missing-person reports."
        actions={
          <Link
            className="inline-flex min-h-10 items-center gap-1.5 rounded-[10px] bg-accent-600 px-4 py-2 text-sm font-medium text-white shadow-xs transition-colors hover:bg-accent-700"
            to="/cases/new"
          >
            <Plus aria-hidden="true" className="size-4" />
            New report
          </Link>
        }
      />

      <Card>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <TextField
            label="Search"
            value={search}
            leading={<Search className="size-4" />}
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
          <div className="flex items-end justify-between sm:col-span-2 lg:col-span-1 lg:justify-end">
            {query.data && (
              <p className="text-xs font-medium text-ink-muted tabular-nums">
                {query.data.meta.total} total report{query.data.meta.total === 1 ? '' : 's'}
              </p>
            )}
          </div>
        </div>
      </Card>

      {query.isLoading ? (
        <Skeleton label="Loading cases" lines={7} />
      ) : query.isError ? (
        <ErrorState message="Could not load cases." onRetry={() => void query.refetch()} />
      ) : !sortedRows.length ? (
        <EmptyState
          title="No cases found"
          description={search ? 'Try a different search.' : 'New reports will appear here.'}
        />
      ) : (
        <>
          <Card className="hidden overflow-hidden p-0 sm:block sm:p-0">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <caption className="sr-only">Missing-person cases</caption>
                <thead className="sticky top-0 border-b border-line bg-stone/60 text-xs font-semibold tracking-wide text-ink-muted uppercase">
                  <tr>
                    <th className="px-4 py-3">Case</th>
                    <th className="px-4 py-3">Person</th>
                    <th className="px-4 py-3">Origin</th>
                    <th className="px-4 py-3">Source</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3">
                      <button
                        type="button"
                        onClick={() => {
                          setSortAsc((s) => !s);
                        }}
                        className="inline-flex cursor-pointer items-center gap-1 font-semibold uppercase hover:text-ink"
                      >
                        Activity
                        <ArrowUpDown aria-hidden="true" className="size-3.5" />
                      </button>
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {sortedRows.map((item) => (
                    <tr key={item.id} className="transition-colors hover:bg-paper/70">
                      <td className="px-4 py-3.5 font-semibold tabular-nums">
                        <Link
                          className="text-accent-700 underline underline-offset-2"
                          to={`/cases/${item.id}`}
                        >
                          {item.case_no}
                        </Link>
                      </td>
                      <td className="px-4 py-3.5">
                        {item.name ? (
                          hasUrdu(item.name) ? (
                            <UrduText>{item.name}</UrduText>
                          ) : (
                            <span className="font-medium text-ink">{item.name}</span>
                          )
                        ) : (
                          <span className="text-ink-muted">Unknown</span>
                        )}
                        {item.age_years != null ? (
                          <span className="text-ink-muted tabular-nums">, {item.age_years}</span>
                        ) : (
                          ''
                        )}
                      </td>
                      <td className="px-4 py-3.5 text-ink-muted">{item.origin || '—'}</td>
                      <td className="px-4 py-3.5">
                        <Badge tone="neutral">{item.source.toUpperCase()}</Badge>
                      </td>
                      <td className="px-4 py-3.5">
                        <CaseStatusChip status={item.status} />
                      </td>
                      <td
                        className="px-4 py-3.5 text-xs text-ink-muted tabular-nums"
                        title={formatKarachiTime(item.updated_at)}
                      >
                        {formatRelativeTime(item.updated_at)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          <ul className="space-y-3 sm:hidden">
            {sortedRows.map((item) => (
              <li key={item.id} className="rounded-2xl border border-line bg-surface p-4 shadow-xs">
                <div className="flex items-start justify-between gap-2">
                  <Link
                    className="font-semibold text-accent-700 underline tabular-nums"
                    to={`/cases/${item.id}`}
                  >
                    {item.case_no} · {item.name || 'Unknown'}
                  </Link>
                  <CaseStatusChip status={item.status} />
                </div>
                <p className="mt-1.5 text-xs text-ink-muted">
                  {item.origin || 'Origin unknown'} · {item.source.toUpperCase()} ·{' '}
                  {formatRelativeTime(item.updated_at)}
                </p>
              </li>
            ))}
          </ul>

          <Pagination
            page={query.data!.meta.page}
            pageSize={query.data!.meta.page_size}
            total={query.data!.meta.total}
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
