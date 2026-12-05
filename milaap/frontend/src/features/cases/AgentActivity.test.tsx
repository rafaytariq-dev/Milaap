import { screen, waitFor } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { fail, mockFetch, ok, page, renderWithProviders, testUsers } from '../../test/render';
import { DeskPage } from '../desk/DeskPage';
import { AgentActivity } from './AgentActivity';
import { MatchCandidates } from './MatchCandidates';

const CASE_ID = '11111111-1111-1111-1111-111111111111';
const RUN_ID = '22222222-2222-2222-2222-222222222222';

describe('AgentActivity', () => {
  it('renders plan, plain-word tool calls, guard refusals and fallback badge', async () => {
    mockFetch({
      [`GET /cases/${CASE_ID}/runs`]: () =>
        ok([
          {
            id: RUN_ID,
            agent: 'intake',
            missing_report_id: CASE_ID,
            trigger: 'sms:1',
            status: 'fallback',
            provider: 'gemini',
            model: 'gemini-2.5-flash',
            tokens_in: 100,
            tokens_out: 40,
            started_at: '2026-12-05T00:00:00Z',
            finished_at: '2026-12-05T00:00:02Z',
            error: null,
            step_count: 4,
          },
        ]),
      [`GET /runs/${RUN_ID}`]: () =>
        ok({
          id: RUN_ID,
          agent: 'intake',
          missing_report_id: CASE_ID,
          trigger: 'sms:1',
          status: 'fallback',
          provider: 'gemini',
          model: 'gemini-2.5-flash',
          tokens_in: 100,
          tokens_out: 40,
          started_at: '2026-12-05T00:00:00Z',
          finished_at: '2026-12-05T00:00:02Z',
          error: null,
          step_count: 4,
          steps: [
            {
              id: 's1',
              seq: 1,
              kind: 'plan',
              name: 'plan',
              payload: { steps: ['Extract child details', 'Ask missing age'] },
              duration_ms: 5,
              created_at: '2026-12-05T00:00:00Z',
            },
            {
              id: 's2',
              seq: 2,
              kind: 'tool_call',
              name: 'update_report',
              payload: { name: 'Ali', origin_village: 'Johi' },
              duration_ms: null,
              created_at: '2026-12-05T00:00:01Z',
            },
            {
              id: 's3',
              seq: 3,
              kind: 'guard',
              name: 'ask_followup',
              payload: { reason: 'followup_limit_reached' },
              duration_ms: null,
              created_at: '2026-12-05T00:00:01Z',
            },
            {
              id: 's4',
              seq: 4,
              kind: 'fallback',
              name: 'fallback_extract',
              payload: { updated_fields: ['age_years'] },
              duration_ms: 10,
              created_at: '2026-12-05T00:00:02Z',
            },
          ],
        }),
    });

    renderWithProviders(<AgentActivity caseId={CASE_ID} />, { user: testUsers.coordinator });

    expect(await screen.findByText('Fallback mode: model unavailable')).toBeInTheDocument();
    expect(await screen.findByText('Extract child details')).toBeInTheDocument();
    expect(screen.getByText('Home village:')).toBeInTheDocument();
    expect(screen.getByText('Johi')).toBeInTheDocument();
    expect(screen.getByText(/Blocked: followup_limit_reached/)).toBeInTheDocument();
    expect(
      screen.getByText(/Deterministic extractor: extracted Age \(years\)/),
    ).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Re-run intake' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Re-run matching' })).toBeInTheDocument();
  });

  it('hides rerun buttons for volunteers and shows empty/error states', async () => {
    mockFetch({
      [`GET /cases/${CASE_ID}/runs`]: () => ok([]),
    });
    renderWithProviders(<AgentActivity caseId={CASE_ID} />, { user: testUsers.volunteer });
    expect(await screen.findByText('The agent has not run on this case yet')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Re-run intake' })).not.toBeInTheDocument();

    mockFetch({
      [`GET /cases/${CASE_ID}/runs`]: () => fail(500, 'boom', 'Server down'),
    });
    renderWithProviders(<AgentActivity caseId={CASE_ID} />, { user: testUsers.admin });
    expect(await screen.findByRole('alert')).toBeInTheDocument();
  });

  it('triggers rerun mutations when clicked by coordinator', async () => {
    const { requests } = mockFetch({
      [`GET /cases/${CASE_ID}/runs`]: () => ok([]),
      [`POST /cases/${CASE_ID}/rerun-intake`]: () => ok({ job_id: 'j1', type: 'intake.process' }),
      [`POST /cases/${CASE_ID}/rerun-match`]: () => ok({ job_id: 'j2', type: 'match.run' }),
    });
    const { events } = renderWithProviders(<AgentActivity caseId={CASE_ID} />, {
      user: testUsers.coordinator,
    });
    const intakeBtn = await screen.findByRole('button', { name: 'Re-run intake' });
    await events.click(intakeBtn);
    await events.click(screen.getByRole('button', { name: 'Re-run matching' }));
    await waitFor(() => {
      expect(requests.some((r) => r.path.endsWith('/rerun-intake'))).toBe(true);
      expect(requests.some((r) => r.path.endsWith('/rerun-match'))).toBe(true);
    });
  });
});

describe('MatchCandidates', () => {
  it('renders score bars, factor reasons and disclaimer', async () => {
    mockFetch({
      [`GET /cases/${CASE_ID}/candidates`]: () =>
        ok([
          {
            id: 'c1',
            found_person_id: 'fp1',
            score: 0.88,
            status: 'proposed',
            created_at: '2026-12-05T00:00:00Z',
            updated_at: '2026-12-05T00:00:00Z',
            factors: {
              name: { score: 1.0, weight: 0.35, reason: "Name 'Ali' matches 'Ali'" },
              age: { score: 1.0, weight: 0.2, reason: 'Age 9 vs about 9 (same)' },
            },
            found_person: {
              id: 'fp1',
              ref_no: 'FP-0001',
              name: 'Ali',
              approx_age: 9,
              age_is_estimate: true,
              sex: 'male',
              camp_id: 'camp1',
              camp_name: 'Dadu Relief Camp',
              clothing: 'blue shirt',
              marks: null,
              status: 'in_care',
            },
          },
        ]),
    });

    renderWithProviders(<MatchCandidates caseId={CASE_ID} />, { user: testUsers.coordinator });
    expect(
      await screen.findByText(/Candidates are suggestions\. Nothing is shared/),
    ).toBeInTheDocument();
    expect(screen.getByText('FP-0001 · Ali')).toBeInTheDocument();
    expect(screen.getByText('88%')).toBeInTheDocument();
    expect(screen.getByRole('progressbar', { name: 'Match score 88%' })).toBeInTheDocument();
    expect(screen.getByText('Age 9 vs about 9 (same)')).toBeInTheDocument();
  });
});

describe('DeskPage lanes', () => {
  it('shows Possible matches and Needs a person lanes', async () => {
    mockFetch({
      'GET /cases/summary': () =>
        ok({ by_status: { candidate_found: 1, escalated: 1 }, created_today: 2 }),
      'GET /cases': () =>
        page([
          {
            id: '1',
            case_no: 'MLP-0001',
            name: 'Ali',
            age_years: 9,
            origin: 'Johi',
            source: 'sms',
            status: 'candidate_found',
            phone_masked: '+92 3•• •••1234',
            updated_at: '2026-12-05T00:00:00Z',
          },
          {
            id: '2',
            case_no: 'MLP-0002',
            name: 'Sara',
            age_years: 6,
            origin: 'Dadu',
            source: 'sms',
            status: 'escalated',
            phone_masked: '+92 3•• •••5678',
            updated_at: '2026-12-05T00:00:00Z',
          },
        ]),
    });

    renderWithProviders(<DeskPage />, { user: testUsers.coordinator });
    expect(await screen.findByText('Possible matches (1)')).toBeInTheDocument();
    expect(screen.getByText('Needs a person (1)')).toBeInTheDocument();
    expect(screen.getByText('MLP-0001 · Ali')).toBeInTheDocument();
    expect(screen.getByText('MLP-0002 · Sara')).toBeInTheDocument();
  });
});
