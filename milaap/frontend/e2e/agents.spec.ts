import { expect, test } from '@playwright/test';
import { runBackendModule } from './backend';
import { adminCredentials, signIn } from './session';

test('intake agent, follow-up reply, matcher candidates and desk lanes (scripted)', async ({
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

  // Load scripted 2-run Intake Agent conversation into the running backend
  const token = await phone.evaluate(
    () => sessionStorage.getItem('milaap_token') || localStorage.getItem('milaap_token') || '',
  );
  const apiRes = await phone.request.post('http://localhost:8000/api/v1/test-phone/scripted-llm', {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    data: {
      replies: [
        // Run 1: extract partial fields, ask age
        {
          tool_calls: [
            {
              id: 'c1',
              name: 'record_plan',
              arguments_json: JSON.stringify({
                steps: ['Extract available details', 'Ask missing age'],
              }),
            },
          ],
        },
        {
          tool_calls: [
            {
              id: 'c2',
              name: 'update_report',
              arguments_json: JSON.stringify({
                name: 'Ali',
                sex: 'male',
                origin_village: 'Johi',
                clothing: 'neeli shirt',
                confidence: 0.9,
              }),
            },
            {
              id: 'c3',
              name: 'ask_followup',
              arguments_json: JSON.stringify({
                question_key: 'age',
                text: 'Milaap: Ali ki taqreeban umar kitni hai?',
              }),
            },
            {
              id: 'c4',
              name: 'finish',
              arguments_json: JSON.stringify({ outcome: 'waiting_for_reply', note: 'Asked age' }),
            },
          ],
        },
        // Run 2: save age, mark ready for search
        {
          tool_calls: [
            {
              id: 'c5',
              name: 'record_plan',
              arguments_json: JSON.stringify({ steps: ['Save age', 'Mark ready for search'] }),
            },
          ],
        },
        {
          tool_calls: [
            {
              id: 'c6',
              name: 'update_report',
              arguments_json: JSON.stringify({ age_years: 9, confidence: 0.95 }),
            },
            {
              id: 'c7',
              name: 'mark_ready_for_search',
              arguments_json: JSON.stringify({ summary: '9yo boy Ali from Johi in blue shirt' }),
            },
            {
              id: 'c8',
              name: 'finish',
              arguments_json: JSON.stringify({ outcome: 'ready_for_search', note: 'Ready' }),
            },
          ],
        },
      ],
    },
  });
  expect(apiRes.status()).toBe(200);

  await phone.goto('/test-phone');
  await phone.getByLabel('From phone').fill('03001234999');
  await phone.getByLabel('Message').fill('mera beta Ali Johi se laapata hai, neeli shirt');
  await phone.getByRole('button', { name: 'Send' }).click();

  await desk.goto('/');
  await expect(desk.getByRole('link', { name: /MLP-.*Ali|MLP-/ }).first()).toBeVisible({
    timeout: 15_000,
  });
  await desk.getByRole('link', { name: /MLP-/ }).first().click();

  // Wait for Run 1 plan and follow-up step to appear live
  await expect(desk.getByText('Extract available details')).toBeVisible({ timeout: 20_000 });
  await expect(desk.getByText(/Sent follow-up SMS/)).toBeVisible({ timeout: 15_000 });

  // Test phone outbox receives the follow-up question
  await phone
    .getByRole('button', { name: 'Refresh outbox' })
    .click()
    .catch(() => {});
  await expect(phone.getByText(/Ali ki taqreeban umar/)).toBeVisible({ timeout: 15_000 });

  // Reply "9 saal"
  await phone.getByLabel('Message').fill('9 saal');
  await phone.getByRole('button', { name: 'Send' }).click();

  // Second run completes and matcher ranks demo child Ali at top
  await expect(desk.getByText(/FP-0001 · Ali/)).toBeVisible({ timeout: 25_000 });
  await expect(desk.getByText(/Same village/)).toBeVisible({ timeout: 15_000 });

  // Desk shows the case under Possible matches
  await desk.goto('/');
  await expect(desk.getByText(/Possible matches/)).toBeVisible();
  await context.close();
});
