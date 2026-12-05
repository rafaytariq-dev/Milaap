import { screen, waitFor } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { fail, mockFetch, ok, page, renderApp, testUsers } from '../../test/render';

const MATCH_ID = '11111111-1111-1111-1111-111111111111';
const CASE_ID = '22222222-2222-2222-2222-222222222222';
const PERSON_ID = '33333333-3333-3333-3333-333333333333';
const CAMP_ID = '44444444-4444-4444-4444-444444444444';
const REUN_ID = '55555555-5555-5555-5555-555555555555';

const sampleQueue = [
  {
    id: MATCH_ID,
    case_id: CASE_ID,
    case_no: 'MR-0001',
    reported_name: 'Ali',
    reported_age: 4,
    found_person_id: PERSON_ID,
    found_person_ref_no: 'FP-0001',
    found_person_name: 'Ali',
    camp_id: CAMP_ID,
    camp_name: 'Dadu Camp',
    score: 0.92,
    verification_grade: 'match',
    verification_summary: "Younger sister's name: claimed 'Sana'",
    needs_second_approval: true,
    approvals_count: 0,
    waiting_since: new Date(Date.now() - 3600_000).toISOString(),
  },
];

const sampleCard = {
  id: MATCH_ID,
  status: 'verified',
  score: 0.92,
  factors: {
    name: { score: 1.0, weight: 0.35, reason: "Name 'Ali' matches 'Ali'" },
    age: { score: 1.0, weight: 0.2, reason: 'Age 4 vs about 4 (same)' },
  },
  case: {
    id: CASE_ID,
    case_no: 'MR-0001',
    status: 'awaiting_approval',
    source: 'sms',
    name: 'Ali',
    age_years: 4,
    sex: 'male',
    origin_village: 'Johi',
    origin_district: 'Dadu',
    last_seen_place: 'Bus stand',
    clothing: 'blue shirt',
    marks: null,
    phone_masked: '+92 3•• •••4567',
  },
  found_person: {
    id: PERSON_ID,
    ref_no: 'FP-0001',
    name: 'Ali',
    approx_age: 4,
    age_is_estimate: true,
    sex: 'male',
    camp_id: CAMP_ID,
    camp_name: 'Dadu Camp',
    stated_village: 'Johi',
    stated_district: 'Dadu',
    clothing: 'blue shirt',
    marks: null,
    status: 'in_care',
  },
  verifications: [
    {
      id: '66666666-6666-6666-6666-666666666666',
      match_candidate_id: MATCH_ID,
      private_fact_id: '77777777-7777-7777-7777-777777777777',
      topic: "Younger sister's name",
      question_text: 'Choti behan ka naam kya hai?',
      reply_text: 'Sana',
      claimed_value: 'Sana',
      result: 'match',
      asked_at: new Date().toISOString(),
      graded_at: new Date().toISOString(),
      expires_at: new Date(Date.now() + 86400_000).toISOString(),
    },
  ],
  remaining_facts_count: 1,
  needs_second_approval: true,
  approvals: [],
  runs: [],
  reunification: null,
};

describe('Iteration 5 Approvals, Match Card, Handover and Desk', () => {
  it('renders approvals queue and live count badge in nav', async () => {
    mockFetch({
      'GET /approvals': () => ok(sampleQueue),
    });

    renderApp({ user: testUsers.coordinator, route: '/approvals' });

    await waitFor(() => {
      expect(screen.getByText(/MR-0001/)).toBeInTheDocument();
    });
    expect(screen.getByText(/Needs a second coordinator/)).toBeInTheDocument();
    expect(screen.getAllByLabelText('1 pending approvals').length).toBeGreaterThan(0);
  });

  it('renders match card columns, SMS preview with masked code, and plain error messages', async () => {
    mockFetch({
      'GET /approvals': () => ok(sampleQueue),
      [`GET /matches/${MATCH_ID}`]: () => ok(sampleCard),
      [`POST /matches/${MATCH_ID}/decision`]: () =>
        fail(409, 'second_approval_required_by_other', 'Other coordinator needed'),
    });

    const { events } = renderApp({ user: testUsers.coordinator, route: `/matches/${MATCH_ID}` });

    await waitFor(() => {
      expect(screen.getByText('What the family said')).toBeInTheDocument();
    });
    expect(screen.getByText('Who was found')).toBeInTheDocument();
    expect(screen.getByText(/Pickup code: ••••••/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Reject' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Ask another question' })).toBeDisabled();

    await events.click(screen.getByRole('button', { name: 'Approve reunion' }));
    await events.click(screen.getByRole('button', { name: 'Confirm' }));

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(/different coordinator/i);
    });
  });

  it('validates handover pickup code, shows remaining attempts, and completes handover', async () => {
    let attempts = 0;
    mockFetch({
      [`GET /found-persons/${PERSON_ID}`]: () =>
        ok({
          id: PERSON_ID,
          ref_no: 'FP-0001',
          camp_id: CAMP_ID,
          camp_name: 'Dadu Camp',
          registered_by: 'u1',
          registered_by_name: 'Volunteer',
          name: 'Ali',
          approx_age: 9,
          age_is_estimate: true,
          sex: 'male',
          stated_village: 'Johi',
          stated_district: 'Dadu',
          clothing: 'blue shirt',
          marks: null,
          notes: null,
          is_minor: true,
          status: 'in_care',
          expires_at: null,
          created_at: new Date().toISOString(),
          updated_at: new Date().toISOString(),
          facts: [],
        }),
      'GET /reunifications': () =>
        ok([
          {
            id: REUN_ID,
            match_candidate_id: MATCH_ID,
            case_id: CASE_ID,
            case_no: 'MR-0001',
            case_name: 'Ali',
            found_person_id: PERSON_ID,
            found_person_ref_no: 'FP-0001',
            found_person_name: 'Ali',
            camp_id: CAMP_ID,
            camp_name: 'Dadu Camp',
            meet_at: new Date().toISOString(),
            failed_code_attempts: attempts,
            status: 'scheduled',
            completed_at: null,
          },
        ]),
      [`POST /reunifications/${REUN_ID}/complete`]: ({ body }) => {
        const { pickup_code } = body as { pickup_code: string };
        if (pickup_code !== '654321') {
          attempts += 1;
          return fail(
            400,
            'invalid_pickup_code',
            `Incorrect pickup code. ${5 - attempts} attempt(s) remaining.`,
          );
        }
        return ok({
          id: REUN_ID,
          status: 'completed',
          failed_code_attempts: attempts,
          completed_at: new Date().toISOString(),
        });
      },
    });

    const { events } = renderApp({ user: testUsers.volunteer, route: `/found/${PERSON_ID}` });

    await waitFor(() => {
      expect(screen.getByLabelText('6-digit pickup code')).toBeInTheDocument();
    });

    await events.type(screen.getByLabelText('6-digit pickup code'), '123');
    await events.click(screen.getByRole('button', { name: 'Complete handover' }));
    expect(screen.getByText(/Enter the 6-digit numeric pickup code/)).toBeInTheDocument();

    await events.clear(screen.getByLabelText('6-digit pickup code'));
    await events.type(screen.getByLabelText('6-digit pickup code'), '111111');
    await events.click(screen.getByRole('button', { name: 'Complete handover' }));

    await waitFor(() => {
      expect(screen.getByText(/4 attempt\(s\) remaining/)).toBeInTheDocument();
    });

    await events.clear(screen.getByLabelText('6-digit pickup code'));
    await events.type(screen.getByLabelText('6-digit pickup code'), '654321');
    await events.click(screen.getByRole('button', { name: 'Complete handover' }));

    await waitFor(() => {
      expect(screen.getByText(/Handover completed/)).toBeInTheDocument();
    });
  });

  it('renders desk lanes in the required order', async () => {
    mockFetch({
      'GET /cases/summary': () => ok({ total: 0 }),
      'GET /cases': () => page([]),
      'GET /reunifications': () => ok([]),
    });

    renderApp({ user: testUsers.coordinator, route: '/' });

    await waitFor(() => {
      expect(screen.getByText('Awaiting approval (0)')).toBeInTheDocument();
    });

    const headings = screen
      .getAllByRole('heading', { level: 2 })
      .map((h) => h.textContent)
      .filter((h) => h && !['Nothing here', 'No pickups scheduled today'].includes(h));
    expect(headings).toEqual([
      'Awaiting approval (0)',
      'Reunifications today (0)',
      'Needs a person (0)',
      'Possible matches (0)',
      'New reports (0)',
      'In progress (0)',
      'Reunited today (0)',
    ]);
  });
});
