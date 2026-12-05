import { mkdirSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { test, expect } from '@playwright/test';
import { runBackendModule } from './backend';
import { adminCredentials, signIn } from './session';

const outDir = resolve(process.cwd(), process.env.SCREENSHOT_DIR ?? '../docs/screenshots/before');

test('capture key pages at desktop and mobile viewports', async ({ page }) => {
  test.setTimeout(300_000);
  mkdirSync(outDir, { recursive: true });

  process.env.SEED_PASSWORD = 'demo-seed-password-1234';
  runBackendModule('scripts.seed_registry', []);

  // Public pages (before login)
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/login');
  await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible();
  await page.screenshot({ path: resolve(outDir, 'login.png'), fullPage: true });

  await page.setViewportSize({ width: 360, height: 800 });
  await page.screenshot({ path: resolve(outDir, 'login-mobile.png'), fullPage: true });

  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/about');
  await expect(
    page.getByRole('heading', { name: /Reuniting separated families safely/i }),
  ).toBeVisible();
  await page.screenshot({ path: resolve(outDir, 'about.png'), fullPage: true });

  await page.setViewportSize({ width: 360, height: 800 });
  await page.screenshot({ path: resolve(outDir, 'about-mobile.png'), fullPage: true });

  // Sign in
  await page.setViewportSize({ width: 1440, height: 900 });
  const creds = adminCredentials();
  await signIn(page, creds.email, creds.password);

  const token = await page.evaluate(
    () =>
      sessionStorage.getItem('milaap.access_token') ||
      sessionStorage.getItem('milaap_token') ||
      localStorage.getItem('milaap_token') ||
      '',
  );
  const auth: Record<string, string> = token ? { Authorization: `Bearer ${token}` } : {};

  // Find seeded Ali's private fact ID and run scripted flow so Case, Approvals, Match Card, Handover have live data
  const fpRes = await page.request.get('http://localhost:8000/api/v1/found-persons?q=Ali', {
    headers: auth,
  });
  expect(fpRes.ok()).toBeTruthy();
  const fpList = (await fpRes.json()) as { data: Array<{ id: string }> };
  const aliId = fpList.data?.[0]?.id ?? '';
  const aliDetailRes = await page.request.get(
    `http://localhost:8000/api/v1/found-persons/${aliId}`,
    { headers: auth },
  );
  expect(aliDetailRes.ok()).toBeTruthy();
  const aliDetail = (await aliDetailRes.json()) as { data: { facts: Array<{ id: string }> } };
  const factId = aliDetail.data?.facts?.[0]?.id ?? '';

  const scriptRes = await page.request.post(
    'http://localhost:8000/api/v1/test-phone/scripted-llm',
    {
      headers: auth,
      data: {
        replies: [
          {
            tool_calls: [
              {
                id: 's-i1',
                name: 'record_plan',
                arguments_json: JSON.stringify({
                  steps: ['Extract child details', 'Search relief camps'],
                }),
              },
              {
                id: 's-i2',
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
                id: 's-i3',
                name: 'mark_ready_for_search',
                arguments_json: JSON.stringify({ summary: 'Ali 9yo Johi blue shirt' }),
              },
              {
                id: 's-i4',
                name: 'finish',
                arguments_json: JSON.stringify({ outcome: 'ready_for_search', note: 'Ready' }),
              },
            ],
          },
          {
            tool_calls: [
              {
                id: 's-v1',
                name: 'record_plan',
                arguments_json: JSON.stringify({
                  steps: ['Choose private fact topic', 'Send verification SMS'],
                }),
              },
              {
                id: 's-v2',
                name: 'choose_fact',
                arguments_json: JSON.stringify({ fact_id: factId, reason: 'Sister name' }),
              },
              {
                id: 's-v3',
                name: 'send_verification_question',
                arguments_json: JSON.stringify({ text: 'Ali ki choti behan ka naam kya hai?' }),
              },
              {
                id: 's-v4',
                name: 'finish',
                arguments_json: JSON.stringify({ outcome: 'waiting_for_reply', note: 'Asked' }),
              },
            ],
          },
          {
            tool_calls: [
              {
                id: 's-r1',
                name: 'record_plan',
                arguments_json: JSON.stringify({ steps: ['Extract claim', 'Submit for grading'] }),
              },
              {
                id: 's-r2',
                name: 'extract_claim',
                arguments_json: JSON.stringify({
                  claimed_value: 'Sana',
                  confidence: 0.99,
                  evidence: 'Sana',
                }),
              },
              { id: 's-r3', name: 'submit_for_grading', arguments_json: '{}' },
            ],
          },
          {
            tool_calls: [
              {
                id: 's-r4',
                name: 'propose_match',
                arguments_json: JSON.stringify({ summary: 'Sister name matched' }),
              },
              {
                id: 's-r5',
                name: 'finish',
                arguments_json: JSON.stringify({ outcome: 'proposed', note: 'Proposed' }),
              },
            ],
          },
        ],
      },
    },
  );
  expect(scriptRes.ok()).toBeTruthy();

  const testPhone = `0300${String(Date.now()).slice(-7)}`;

  // Trigger test-phone SMS and reply
  await page.goto('/test-phone');
  await page.getByLabel('From phone').fill(testPhone);
  await page
    .getByLabel('Message')
    .fill('mera beta Ali 9 saal Johi se, neeli shirt, kal se laapata');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(async () => {
    const res = await page.request.get(
      `http://localhost:8000/api/v1/test-phone/outbox?phone=${testPhone}`,
      { headers: auth },
    );
    expect(res.ok()).toBeTruthy();
    const body = (await res.json()) as { data: Array<{ body: string }> };
    if (!body.data.some((m) => m.body.includes('Ali ki choti behan'))) {
      const casesRes = await page.request.get('http://localhost:8000/api/v1/cases?page_size=5', {
        headers: auth,
      });
      const casesJson = await casesRes.json();
      throw new Error(
        `Waiting for verification SMS. Outbox: ${JSON.stringify(body.data)}; Recent cases: ${JSON.stringify(casesJson)}`,
      );
    }
  }).toPass({ timeout: 120_000, intervals: [3000] });
  await page.reload();
  await expect(page.getByLabel('From phone')).toBeVisible({ timeout: 15_000 });
  await page.getByLabel('From phone').fill(testPhone);
  await expect(page.getByText('Ali ki choti behan ka naam kya hai?')).toBeVisible({
    timeout: 15_000,
  });
  await page.getByLabel('Message').fill('Sana');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(async () => {
    const res = await page.request.get('http://localhost:8000/api/v1/approvals', {
      headers: auth,
    });
    expect(res.ok()).toBeTruthy();
    const body = (await res.json()) as { data: Array<unknown> };
    expect(body.data.length).toBeGreaterThan(0);
  }).toPass({ timeout: 120_000, intervals: [3000] });
  await page.reload();
  await expect(page.getByLabel('From phone')).toBeVisible({ timeout: 10_000 });
  await page.getByLabel('From phone').fill(testPhone);
  await page.waitForTimeout(500);
  await page.screenshot({ path: resolve(outDir, 'test-phone.png'), fullPage: true });
  await page.setViewportSize({ width: 360, height: 800 });
  await page.screenshot({ path: resolve(outDir, 'test-phone-mobile.png'), fullPage: true });

  // Desk
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'Desk' })).toBeVisible();
  await page.screenshot({ path: resolve(outDir, 'desk.png'), fullPage: true });
  await page.setViewportSize({ width: 360, height: 800 });
  await page.screenshot({ path: resolve(outDir, 'desk-mobile.png'), fullPage: true });

  // Approvals & Match Card
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/approvals');
  await expect(page.getByRole('link', { name: 'Open match card' }).first()).toBeVisible({
    timeout: 15_000,
  });
  await page.screenshot({ path: resolve(outDir, 'approvals.png'), fullPage: true });

  await page.getByRole('link', { name: 'Open match card' }).first().click();
  await expect(page.getByText('What the family said')).toBeVisible();
  await page.screenshot({ path: resolve(outDir, 'match-card.png'), fullPage: true });
  await page.setViewportSize({ width: 360, height: 800 });
  await page.screenshot({ path: resolve(outDir, 'match-card-mobile.png'), fullPage: true });

  // Case page (open from match card)
  await page.setViewportSize({ width: 1440, height: 900 });
  await page
    .getByRole('link', { name: /Open case/i })
    .first()
    .click();
  await expect(page.getByText('Agent activity')).toBeVisible();
  await page.waitForTimeout(800);
  await page.screenshot({ path: resolve(outDir, 'case.png'), fullPage: true });
  await page.setViewportSize({ width: 360, height: 800 });
  await page.screenshot({ path: resolve(outDir, 'case-mobile.png'), fullPage: true });

  // Cases list, Found list, Found detail, Admin system
  runBackendModule('scripts.seed_cases', []);
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/cases');
  await expect(page.getByRole('heading', { name: 'Cases' })).toBeVisible();
  await page.screenshot({ path: resolve(outDir, 'cases.png'), fullPage: true });

  await page.goto('/found');
  await expect(page.getByRole('heading', { name: 'Found people' })).toBeVisible();
  await page.screenshot({ path: resolve(outDir, 'found-list.png'), fullPage: true });

  if (aliId) {
    await page.goto(`/found/${aliId}`);
    await expect(page.getByText('Private facts')).toBeVisible();
    await page.screenshot({ path: resolve(outDir, 'found-detail.png'), fullPage: true });
  }

  await page.goto('/admin');
  await page.getByRole('tab', { name: 'System' }).click();
  await expect(page.getByText('Service health')).toBeVisible();
  await page.screenshot({ path: resolve(outDir, 'admin-system.png'), fullPage: true });

  void dirname;
});
