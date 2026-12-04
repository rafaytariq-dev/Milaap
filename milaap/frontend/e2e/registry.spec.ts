import { expect, test } from '@playwright/test';
import { adminCredentials, signIn } from './session';

test('admin creates volunteer who registers and searches for a child privately', async ({
  page,
}) => {
  const unique = Date.now();
  const campName = `E2E Relief Camp ${unique}`;
  const volunteerEmail = `e2e-volunteer-${unique}@milaap.test`;
  const volunteerPassword = `Registry-pass-${unique}`;
  const admin = adminCredentials();
  await signIn(page, admin.email, admin.password);

  await page.goto('/admin');
  await page.getByRole('button', { name: 'Create camp' }).click();
  await page.getByLabel('Camp name').fill(campName);
  await page.getByLabel('District').fill('Dadu');
  await page.getByRole('button', { name: 'Save camp' }).click();
  await expect(page.getByText(campName)).toBeVisible();

  await page.getByRole('tab', { name: 'Users' }).click();
  await page.getByRole('button', { name: 'Create user' }).click();
  const userDialog = page.getByRole('dialog', { name: 'Create user' });
  await userDialog.getByLabel('Email').fill(volunteerEmail);
  await userDialog.getByLabel('Full name').fill('E2E Registry Volunteer');
  await userDialog.getByLabel('Role').selectOption('volunteer');
  await userDialog.getByLabel('Camp').selectOption({ label: campName });
  await userDialog.getByLabel('Temporary password').fill(volunteerPassword);
  await userDialog.getByRole('button', { name: 'Create user' }).click();
  await expect(page.getByText(volunteerEmail)).toBeVisible();

  await page.getByRole('button', { name: 'Sign out' }).click();
  await signIn(page, volunteerEmail, volunteerPassword);
  await page.goto('/found/new');
  await page.getByLabel('Name').fill('Muhammad Ali');
  await page.getByLabel('Age (years)').fill('9');
  await page.getByLabel('Sex').selectOption('male');
  await page.getByLabel('Stated village or mohalla').fill('Johi');
  await page.getByLabel('Clothing').fill('Blue shirt');
  await page.getByLabel('Identifying marks').fill('Scar on left hand');
  await page.getByRole('button', { name: 'Add private fact' }).click();
  await page.getByLabel('Fact 1 topic').fill("Younger sister's name");
  await page.getByLabel('Fact 1 answer').fill('Sana');
  await page.getByRole('button', { name: 'Register person' }).click();
  await expect(page.getByText('Person registered successfully.')).toBeVisible();
  await expect(page.getByText("Younger sister's name")).toBeVisible();
  await expect(page.getByText('Answer stored securely')).toBeVisible();
  await expect(page.getByText('Sana')).toHaveCount(0);

  await page.goto('/found');
  await page.getByLabel('Search').fill('Mohd Ali');
  await expect(page.getByRole('link', { name: /FP-/ })).toBeVisible({ timeout: 20_000 });
});
