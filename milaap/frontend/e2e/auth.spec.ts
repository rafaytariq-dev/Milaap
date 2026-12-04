import { expect, test } from '@playwright/test';
import { adminCredentials, signIn } from './session';

test('admin signs in, sees the welcome page and navigation, and signs out', async ({ page }) => {
  const { email, password } = adminCredentials();
  await signIn(page, email, password);

  await expect(page.getByRole('heading', { name: 'Welcome, E2E Admin' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'API healthy' })).toBeVisible({
    timeout: 20_000,
  });
  const nav = page.getByRole('navigation', { name: 'Main' });
  await expect(nav.getByRole('link', { name: 'Home' })).toBeVisible();

  await page.getByRole('button', { name: 'Sign out' }).click();
  await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible();

  // The session is really gone: a protected page sends us back to login.
  await page.goto('/');
  await expect(page).toHaveURL(/\/login$/);
});

test('a protected URL redirects to login and returns there after signing in', async ({ page }) => {
  await page.goto('/does/not/exist');
  await expect(page).toHaveURL(/\/login\?next=%2Fdoes%2Fnot%2Fexist$/);

  const { email, password } = adminCredentials();
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password').fill(password);
  await page.getByRole('button', { name: 'Sign in' }).click();

  await expect(page).toHaveURL(/\/does\/not\/exist$/, { timeout: 20_000 });
  await expect(page.getByRole('heading', { name: 'Page not found' })).toBeVisible();
  await page.getByRole('link', { name: 'Back to the start page' }).click();
  await expect(page.getByRole('heading', { name: 'Welcome, E2E Admin' })).toBeVisible();
});

test('wrong password shows the server message', async ({ page }) => {
  const { email } = adminCredentials();
  await page.goto('/login');
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password').fill('definitely-not-the-password');
  await page.getByRole('button', { name: 'Sign in' }).click();
  await expect(page.getByRole('alert')).toHaveText('The email or password is incorrect.', {
    timeout: 20_000,
  });
});

test('the app works at phone width with the collapsible menu', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 740 });
  const { email, password } = adminCredentials();
  await signIn(page, email, password);

  const toggle = page.getByRole('button', { name: 'Menu' });
  await expect(toggle).toHaveAttribute('aria-expanded', 'false');
  await toggle.click();
  await expect(page.getByRole('button', { name: 'Close menu' })).toBeVisible();
  await expect(
    page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Home' }),
  ).toBeVisible();
  const scrollWidth = await page.evaluate(() => document.documentElement.scrollWidth);
  expect(scrollWidth).toBeLessThanOrEqual(360);
});
