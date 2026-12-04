import { expect, test } from '@playwright/test';

test('start page shows live health from the backend and database', async ({ page }) => {
  await page.goto('/');

  await expect(
    page.getByRole('heading', { name: 'Reuniting families, verified before anyone is told.' }),
  ).toBeVisible();
  // Neon may need a moment to wake a suspended compute on the first query.
  await expect(page.getByRole('heading', { name: 'API healthy' })).toBeVisible({
    timeout: 20_000,
  });
  await expect(page.getByText(/^Connected \(\d+(\.\d+)? ms\)$/)).toBeVisible();
});

test('unknown route shows not-found page with a working link home', async ({ page }) => {
  await page.goto('/does/not/exist');

  await expect(page.getByRole('heading', { name: 'Page not found' })).toBeVisible();
  await page.getByRole('link', { name: 'Back to the start page' }).click();

  await expect(page).toHaveURL(/\/$/);
  await expect(
    page.getByRole('heading', { name: 'Reuniting families, verified before anyone is told.' }),
  ).toBeVisible();
});
