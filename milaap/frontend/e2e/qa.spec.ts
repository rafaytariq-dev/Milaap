import { expect, test } from '@playwright/test';
import { adminCredentials, signIn } from './session';

test('test phone load demo SMS button and public about navigation', async ({ page }) => {
  await page.goto('/login');
  await page.getByRole('link', { name: /How Milaap works/i }).click();
  await expect(page).toHaveURL(/\/about$/);
  await expect(page.getByText('How Milaap handles data')).toBeVisible();

  const creds = adminCredentials();
  await signIn(page, creds.email, creds.password);
  await page.goto('/test-phone');
  await page.getByRole('button', { name: 'Load demo SMS' }).click();
  await expect(page.getByLabel('Message')).toHaveValue(
    'mera beta Ali 9 saal Johi se, neeli shirt, kal se laapata',
  );
});
