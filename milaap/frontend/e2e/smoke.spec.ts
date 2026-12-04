import { expect, test } from '@playwright/test';

test('the API reports a healthy database through the dev proxy', async ({ request }) => {
  // Neon may need a moment to wake a suspended compute on the first query.
  await expect(async () => {
    const response = await request.get('/api/v1/health');
    expect(response.ok()).toBe(true);
    const body = (await response.json()) as { data: { status: string; database: { ok: boolean } } };
    expect(body.data.status).toBe('ok');
    expect(body.data.database.ok).toBe(true);
  }).toPass({ timeout: 20_000 });
});

test('signed-out visitors land on the sign-in page', async ({ page }) => {
  await page.goto('/');
  await expect(page).toHaveURL(/\/login$/);
  await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible();
});
