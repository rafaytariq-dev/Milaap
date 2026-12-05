import { expect, test } from '@playwright/test';
import { runBackendModule } from './backend';
import { adminCredentials, signIn } from './session';

test('about page, admin system tab and invariants endpoint work cleanly', async ({ page }) => {
  process.env.SEED_PASSWORD = 'demo-seed-password-1234';
  runBackendModule('scripts.seed_registry', []);

  await page.goto('/about');
  await expect(
    page.getByRole('heading', { name: /Reuniting separated families safely/i }),
  ).toBeVisible();
  await expect(page.getByText('How Milaap handles data')).toBeVisible();

  const creds = adminCredentials();
  await signIn(page, creds.email, creds.password);
  await page.goto('/admin');
  await page.getByRole('tab', { name: 'System' }).click();
  await expect(page.getByText('Service health')).toBeVisible();
  await expect(page.getByText('Agent activity today')).toBeVisible();
  await expect(page.getByText('Privacy retention purge')).toBeVisible();

  const token = await page.evaluate(
    () => sessionStorage.getItem('milaap_token') || localStorage.getItem('milaap_token') || '',
  );
  const invRes = await page.request.get('http://localhost:8000/api/v1/admin/invariants', {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  expect(invRes.ok()).toBeTruthy();
  const invJson = (await invRes.json()) as { data: { ok: boolean } };
  expect(invJson.data.ok).toBe(true);
});
