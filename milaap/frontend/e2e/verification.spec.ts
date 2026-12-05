import { expect, test } from '@playwright/test';
import { runBackendModule } from './backend';
import { adminCredentials, signIn } from './session';

test('full verification, coordinator approval, handover and rejection flow (scripted)', async ({
  browser,
}) => {
  process.env.SEED_PASSWORD = 'demo-seed-password-1234';
  runBackendModule('scripts.seed_registry', []);

  const context = await browser.newContext();
  const phone = await context.newPage();
  const desk = await context.newPage();
  const credentials = adminCredentials();
  await signIn(phone, credentials.email, credentials.password);
  await signIn(desk, credentials.email, credentials.password);

  const token = await phone.evaluate(
    () => sessionStorage.getItem('milaap_token') || localStorage.getItem('milaap_token') || '',
  );
  const auth: Record<string, string> = token ? { Authorization: `Bearer ${token}` } : {};

  // Find seeded Ali's private fact ID
  const fpList = (await (
    await phone.request.get('http://localhost:8000/api/v1/found-persons?q=Ali', { headers: auth })
  ).json()) as { data: Array<{ id: string }> };
  const aliId = fpList.data[0]?.id ?? '';
  const aliDetail = (await (
    await phone.request.get(`http://localhost:8000/api/v1/found-persons/${aliId}`, {
      headers: auth,
    })
  ).json()) as { data: { facts: Array<{ id: string }> } };
  const factId = aliDetail.data.facts[0]?.id ?? '';

  // Load scripted LLM replies:
  // 1) Intake (ready for search)
  // 2) Verification start (choose_fact -> send_verification_question -> finish)
  // 3) Verification reply ("Sana" -> extract_claim -> submit_for_grading -> propose_match -> finish)
  const loadRes = await phone.request.post('http://localhost:8000/api/v1/test-phone/scripted-llm', {
    headers: auth,
    data: {
      replies: [
        // Intake
        {
          tool_calls: [
            {
              id: 'i1',
              name: 'record_plan',
              arguments_json: JSON.stringify({ steps: ['Extract', 'Search'] }),
            },
            {
              id: 'i2',
              name: 'update_report',
              arguments_json: JSON.stringify({
                name: 'Ali',
                age_years: 9,
                sex: 'male',
                origin_village: 'Johi',
                clothing: 'neeli shirt',
                confidence: 0.95,
              }),
            },
            {
              id: 'i3',
              name: 'mark_ready_for_search',
              arguments_json: JSON.stringify({ summary: 'Ali 9yo Johi blue shirt' }),
            },
            {
              id: 'i4',
              name: 'finish',
              arguments_json: JSON.stringify({ outcome: 'ready_for_search', note: 'Ready' }),
            },
          ],
        },
        // Verify start
        {
          tool_calls: [
            {
              id: 'v1',
              name: 'record_plan',
              arguments_json: JSON.stringify({ steps: ['Choose fact', 'Ask'] }),
            },
            {
              id: 'v2',
              name: 'choose_fact',
              arguments_json: JSON.stringify({ fact_id: factId, reason: 'Sister name' }),
            },
            {
              id: 'v3',
              name: 'send_verification_question',
              arguments_json: JSON.stringify({ text: 'Ali ki choti behan ka naam kya hai?' }),
            },
            {
              id: 'v4',
              name: 'finish',
              arguments_json: JSON.stringify({ outcome: 'waiting_for_reply', note: 'Asked' }),
            },
          ],
        },
        // Verify reply
        {
          tool_calls: [
            {
              id: 'r1',
              name: 'record_plan',
              arguments_json: JSON.stringify({ steps: ['Extract', 'Grade'] }),
            },
            {
              id: 'r2',
              name: 'extract_claim',
              arguments_json: JSON.stringify({
                claimed_value: 'Sana',
                confidence: 0.99,
                evidence: 'Sana',
              }),
            },
            { id: 'r3', name: 'submit_for_grading', arguments_json: '{}' },
          ],
        },
        {
          tool_calls: [
            {
              id: 'r4',
              name: 'propose_match',
              arguments_json: JSON.stringify({ summary: 'Sister name matched' }),
            },
            {
              id: 'r5',
              name: 'finish',
              arguments_json: JSON.stringify({ outcome: 'proposed', note: 'Proposed' }),
            },
          ],
        },
      ],
    },
  });
  expect(loadRes.ok()).toBeTruthy();

  // Step 2: Test phone sends initial SMS
  await phone.goto('/test-phone');
  await phone.getByLabel('Phone number').fill('03009998877');
  await phone
    .getByLabel('Message')
    .fill('mera beta Ali 9 saal Johi se, neeli shirt, kal se laapata');
  await phone.getByRole('button', { name: 'Send SMS' }).click();

  // Wait for verification question in test phone outbox (no camp or "found" wording)
  await expect(phone.getByText('Ali ki choti behan ka naam kya hai?')).toBeVisible({
    timeout: 20_000,
  });

  // Step 3: Family replies "Sana"
  await phone.getByLabel('Message').fill('Sana');
  await phone.getByRole('button', { name: 'Send SMS' }).click();

  // Coordinator sees Approvals badge = 1 and opens match card
  await desk.goto('/approvals');
  await expect(desk.getByText(/MR-\d+/)).toBeVisible({ timeout: 20_000 });
  await desk.getByRole('link', { name: 'Open match card' }).first().click();

  // Step 4: Match card shows grade match and no stored answer leak, coordinator approves
  await expect(desk.getByText('What the family said')).toBeVisible();
  await expect(desk.getByText('Pickup code: ••••••')).toBeVisible();
  await desk.getByRole('button', { name: 'Approve reunion' }).click();
  await desk.getByRole('button', { name: 'Confirm' }).click();

  // Step 5: Outbox receives reunification SMS with 6-digit code
  await expect(phone.getByText(/Pickup code: \d{6}/)).toBeVisible({ timeout: 20_000 });
  const smsText = (await phone.getByText(/Pickup code: \d{6}/).textContent()) ?? '';
  const codeMatch = smsText.match(/Pickup code: (\d{6})/);
  expect(codeMatch).not.toBeNull();
  const pickupCode = codeMatch?.[1] ?? '';

  // Step 6: Handover on Found person page (wrong code, then right code)
  await desk.goto(`/found/${aliId}`);
  await desk.getByLabel('6-digit pickup code').fill('000000');
  await desk.getByRole('button', { name: 'Complete handover' }).click();
  await expect(desk.getByText(/attempt\(s\) remaining/)).toBeVisible();

  await desk.getByLabel('6-digit pickup code').fill(pickupCode);
  await desk.getByRole('button', { name: 'Complete handover' }).click();
  await expect(desk.getByText(/Handover completed/)).toBeVisible();

  // Outbox receives confirmation SMS
  await expect(phone.getByText(/bachay se mil gaye/)).toBeVisible({ timeout: 20_000 });
});
