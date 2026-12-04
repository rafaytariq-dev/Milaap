import { expect, test } from '@playwright/test';
import { adminCredentials, signIn } from './session';

test('test phone creates a live case and receives an acknowledgement', async ({ browser }) => {
  const context = await browser.newContext();
  const phone = await context.newPage();
  const desk = await context.newPage();
  const credentials = adminCredentials();
  await signIn(phone, credentials.email, credentials.password);
  await signIn(desk, credentials.email, credentials.password);
  await phone.goto('/test-phone');
  await phone.getByLabel('From phone').fill('03001234567');
  await phone
    .getByLabel('Message')
    .fill('mera beta Ali 9 saal Johi se, neeli shirt, kal se laapata');
  await phone.getByRole('button', { name: 'Send' }).click();
  await desk.goto('/');
  await expect(desk.getByRole('link', { name: /MLP-/ })).toBeVisible();
  await desk.getByRole('link', { name: /MLP-/ }).first().click();
  await expect(desk.getByText(/mera beta Ali/)).toBeVisible();
  await expect(desk.getByText(/Aap ki report MLP-/)).toBeVisible();
  await context.close();
});
