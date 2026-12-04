import { expect, type Page } from '@playwright/test';

export function adminCredentials(): { email: string; password: string } {
  const email = process.env.E2E_ADMIN_EMAIL;
  const password = process.env.E2E_ADMIN_PASSWORD;
  if (!email || !password) throw new Error('Global setup did not create the e2e admin.');
  return { email, password };
}

/** Sign in through the login form and wait for the signed-in shell. */
export async function signIn(page: Page, email: string, password: string, path = '/login') {
  await page.goto(path);
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password').fill(password);
  await page.getByRole('button', { name: 'Sign in' }).click();
  // Neon may need a moment to wake a suspended compute.
  await expect(page.getByRole('button', { name: /Sign out|Menu/ }).first()).toBeVisible({
    timeout: 20_000,
  });
}
