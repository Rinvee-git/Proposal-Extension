// Production-build UI checks with fixture accounts; never uses the main database.
import { createRequire } from 'node:module';
import { resolve } from 'node:path';
const require = createRequire(new URL('../frontend/package.json', import.meta.url));
const { chromium, expect } = require('@playwright/test');
process.argv[2] = 'serve';
const { server } = await import('./ui-motion-audit.mjs');
const browser = await chromium.launch({ channel: 'chrome' });
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  let currentRole = 'admin';
  const owner = { uuid: 'audit-user', email: 'rbetonio@southernleytestateu.edu.ph', role: 'admin',
    is_active: true, google_linked: true, protected: true, created_at: '2026-12-09T00:00:00Z' };
  const users = [owner];
  await page.route('**/api/v1/auth/me', route => route.fulfill({ json: { ...owner, role: currentRole, permissions: ['projects.view','templates.view','jobs.view','settings.view', ...(currentRole === 'admin' ? ['templates.manage','settings.manage','users.manage','audit.view'] : [])] } }));
  await page.route('**/api/v1/users**', async route => {
    const request = route.request();
    if (request.method() === 'POST') {
      const { email, role } = request.postDataJSON();
      const user = { ...owner, uuid: 'fixture-user', email, role, protected: false, google_linked: false };
      users.push(user);
      await route.fulfill({ status: 201, json: user });
    } else if (request.method() === 'PATCH') {
      const user = users.find(user => request.url().endsWith(user.uuid));
      Object.assign(user, request.postDataJSON());
      await route.fulfill({ json: user });
    } else {
      const search = new URL(request.url()).searchParams.get('search') ?? '';
      const items = users.filter(user => user.email.includes(search));
      await route.fulfill({ json: { items, total: items.length, page: 1, page_size: 20 } });
    }
  });
  for (const theme of ['light', 'dark']) {
    await page.goto('http://127.0.0.1:8118/users');
    await page.evaluate(theme => localStorage.setItem('proposal:theme:audit-user', theme), theme);
    await page.reload();
    await expect(page.getByRole('heading', { name: 'Users', exact: true })).toBeVisible();
    await expect(page.getByRole('link', { name: 'Users', exact: true })).toHaveAttribute('aria-current', 'page');
    await page.getByRole('button', { name: `Manage ${owner.email}`, exact: true }).click();
    await expect(page.getByLabel('Role', { exact: true })).toBeDisabled();
    await expect(page.getByLabel('Account access')).toBeDisabled();
    await page.getByRole('button', { name: 'Cancel', exact: true }).click();
    await page.addScriptTag({ path: resolve('.local/ui-motion-tools/node_modules/axe-core/axe.min.js') });
    const violations = await page.evaluate(async () => (await window.axe.run(document, {
      runOnly: { type: 'rule', values: ['color-contrast', 'button-name', 'label'] },
    })).violations);
    expect(violations.map(violation => violation.id)).toEqual([]);
    await page.screenshot({ path: resolve('.local', `users-${theme}.png`), fullPage: true });
  }
  await page.getByRole('button', { name: 'Create account', exact: true }).click();
  await page.getByLabel('Email address').fill('fixture@example.org');
  await page.getByLabel('Password', { exact: true }).fill('fixture-password-123');
  await expect(page.getByLabel('Role', { exact: true })).toHaveValue('author');
  await page.getByRole('dialog').getByRole('button', { name: 'Create account', exact: true }).click();
  await expect(page.getByRole('cell', { name: 'fixture@example.org', exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Manage fixture@example.org', exact: true }).click();
  await page.getByLabel('Account access').selectOption('false');
  await page.getByRole('button', { name: 'Save changes', exact: true }).click();
  await expect(page.getByRole('row').filter({ hasText: 'fixture@example.org' })).toContainText('Disabled');
  await page.getByLabel('Search by email').fill('fixture@example.org');
  await expect(page.getByRole('row')).toHaveCount(2);
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.getByRole('button', { name: 'Toggle navigation' }).click();
  await expect(page.getByRole('link', { name: 'Users', exact: true })).toBeVisible();
  currentRole = 'author';
  await page.goto('http://127.0.0.1:8118/users');
  await expect(page).toHaveURL(/\/projects$/);
  await page.getByRole('button', { name: 'Toggle navigation' }).click();
  await expect(page.getByRole('link', { name: 'Users', exact: true })).toHaveCount(0);
  expect(errors).toEqual([]);
  console.log('PASS: Users both themes, owner protection controls, create/default role, disable, search, mobile, contrast, regular-user route guard');
} finally { await browser.close(); server.close(); }
