/**
 * Creates (or resets) the end-to-end admin account through the real CLI, with a fresh random
 * password each run. Specs read the credentials from E2E_ADMIN_EMAIL / E2E_ADMIN_PASSWORD.
 */
import { randomBytes } from 'node:crypto';
import { runBackendModule } from './backend';

export default function globalSetup() {
  const email = 'e2e-admin@milaap.test';
  const password = `e2e-${randomBytes(18).toString('base64url')}`;
  runBackendModule(
    'scripts.create_user',
    ['--email', email, '--name', 'E2E Admin', '--role', 'admin', '--update'],
    `${password}\n`,
  );
  process.env.E2E_ADMIN_EMAIL = email;
  process.env.E2E_ADMIN_PASSWORD = password;
}
