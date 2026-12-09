// Real browser verification against fixture APIs; never writes to the main database.
import { createRequire } from 'node:module';
import { resolve } from 'node:path';
import { mkdir, writeFile } from 'node:fs/promises';
const root = resolve(import.meta.dirname, '..');
const require = createRequire(resolve(root, 'frontend/package.json'));
const { chromium, expect } = require('@playwright/test');
process.argv[2] = 'serve';
const { server } = await import('./ui-motion-audit.mjs');
const out = resolve(root, '.local/sidebar-glass');
await mkdir(out, { recursive: true });
const browser = await chromium.launch({ channel: 'chrome' });
const result = { timestamp: new Date().toISOString(), browser: browser.version(), checks: [] };
const base = 'http://127.0.0.1:8118';
async function aligned(page, name) {
  const nav = page.getByRole('navigation', { name: 'Workspace navigation' });
  await expect(nav.getByRole('link', { name, exact: true })).toHaveAttribute('aria-current', 'page');
  await expect.poll(() => nav.evaluate(e => {
    const a = e.querySelector('[aria-current="page"]').getBoundingClientRect();
    const b = e.querySelector('.sidebar-glass-indicator').getBoundingClientRect();
    return Math.abs(a.top - b.top) + Math.abs(a.height - b.height);
  })).toBeLessThan(1);
}
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, colorScheme: 'dark', reducedMotion: 'no-preference' });
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.goto(`${base}/projects`);
  await aligned(page, 'Projects');
  const indicator = await page.locator('.sidebar-glass-indicator').elementHandle();
  // Inspect a controlled intermediate frame of the browser's real CSS transition.
  // Pausing one fixture frame avoids depending on host frame scheduling during route loading.
  await page.getByRole('navigation', { name: 'Workspace navigation' }).evaluate(nav => {
    const indicator = nav.querySelector('.sidebar-glass-indicator');
    window.__navMotion = new Promise((resolve, reject) => {
      const timeout = setTimeout(() => reject(new Error('No sidebar transform transition started')), 4000);
      const inspect = event => {
        if (event.target !== indicator || event.propertyName !== 'transform') return;
        indicator.removeEventListener('transitionrun', inspect);
        const animation = indicator.getAnimations().find(a => a.transitionProperty === 'transform');
        animation.pause();
        animation.currentTime = 180;
        requestAnimationFrame(() => {
          const offset = indicator.getBoundingClientRect().top - nav.getBoundingClientRect().top;
          const duration = animation.effect.getTiming().duration;
          animation.play();
          clearTimeout(timeout);
          resolve({ offset, duration, controlledTime: 180 });
        });
      };
      indicator.addEventListener('transitionrun', inspect);
    });
  });
  await page.getByRole('link', { name: 'Settings', exact: true }).click();
  const motion = await page.evaluate(() => window.__navMotion);
  expect(motion.offset).toBeGreaterThan(2);
  const destination = await page.getByRole('link', { name: 'Settings', exact: true }).evaluate(e => e.getBoundingClientRect().top - e.parentElement.getBoundingClientRect().top);
  expect(motion.offset).toBeLessThan(destination);
  await aligned(page, 'Settings');
  expect(await indicator.evaluate(e => e === document.querySelector('.sidebar-glass-indicator'))).toBe(true);
  result.motion = motion;
  const nav = page.getByRole('navigation', { name: 'Workspace navigation' });
  await nav.getByRole('link', { name: 'Projects', exact: true }).click();
  await nav.getByRole('link', { name: 'Jobs', exact: true }).click();
  await nav.getByRole('link', { name: 'Templates', exact: true }).click();
  await aligned(page, 'Templates');
  await page.goBack();
  await aligned(page, 'Jobs');
  await page.goForward();
  await aligned(page, 'Templates');
  await nav.getByRole('link', { name: 'Settings', exact: true }).focus();
  await page.keyboard.press('Enter');
  await aligned(page, 'Settings');
  await page.getByRole('link', { name: 'View audit log' }).click();
  await aligned(page, 'Settings');
  await page.goto(`${base}/proposals/motion-audit`);
  await page.getByRole('textbox', { name: 'Proposal section content' }).waitFor();
  await aligned(page, 'Projects');
  expect(await page.getByRole('textbox', { name: 'Proposal section content' }).evaluate(e => {
    for (let node = e; node; node = node.parentElement) {
      if (node.getAnimations().some(a => a.playState === 'running')) return false;
    }
    return true;
  })).toBe(true);
  await nav.getByRole('link', { name: 'Settings', exact: true }).click();
  await page.getByRole('switch', { name: 'Reduce motion', exact: true }).check();
  await nav.getByRole('link', { name: 'Jobs', exact: true }).click();
  await aligned(page, 'Jobs');
  expect(await page.locator('.sidebar-glass-indicator').evaluate(e => e.getAnimations().filter(a => a.playState === 'running').length)).toBe(0);
  await expect(page.locator('.sidebar-glass-indicator')).toHaveCSS('transition-duration', '0s');
  await nav.getByRole('link', { name: 'Settings', exact: true }).click();
  await page.getByRole('switch', { name: 'Reduce motion', exact: true }).uncheck();
  await nav.getByRole('link', { name: 'Jobs', exact: true }).click();
  await aligned(page, 'Jobs');
  await page.screenshot({ path: resolve(out, 'desktop-dark.png') });
  await page.emulateMedia({ colorScheme: 'light' });
  await page.screenshot({ path: resolve(out, 'desktop-light.png') });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole('button', { name: 'Toggle navigation' }).click();
  await expect(nav).toBeVisible();
  await aligned(page, 'Jobs');
  await page.screenshot({ path: resolve(out, 'mobile.png') });
  await nav.getByRole('link', { name: 'Projects', exact: true }).click();
  await page.getByRole('button', { name: 'Toggle navigation' }).click();
  await aligned(page, 'Projects');
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  const author = await browser.newContext({ reducedMotion: 'reduce' });
  const ap = await author.newPage();
  await ap.route('**/api/v1/auth/me', route => route.fulfill({ json: { uuid: 'author-nav', email: 'author@example.org', role: 'author', permissions: ['projects.view','templates.view','jobs.view','settings.view'] } }));
  await ap.goto(`${base}/projects`);
  const authorNav = ap.getByRole('navigation', { name: 'Workspace navigation' });
  await expect(authorNav.getByRole('link')).toHaveCount(4);
  await authorNav.getByRole('link', { name: 'Jobs' }).click();
  await aligned(ap, 'Jobs');
  expect(await ap.locator('.sidebar-glass-indicator').evaluate(e => e.getAnimations().length)).toBe(0);
  await expect(ap.locator('.sidebar-glass-indicator')).toHaveCSS('transition-duration', '0s');
  expect(errors).toEqual([]);
  result.checks = ['Persistent shared highlight with a verified intermediate animation frame', 'Rapid navigation retargets correctly', 'Back/forward history', 'Keyboard Enter navigation', 'Nested Settings and proposal routes', 'No animated writing-area ancestors', 'Forced and OS reduced motion', 'Non-admin links and row positions', 'Mobile menu alignment and no overflow', 'No browser exceptions'];
  result.status = 'passed';
  await writeFile(resolve(out, 'summary.json'), JSON.stringify(result, null, 2));
  console.log(JSON.stringify(result));
} finally { await browser.close(); server.close(); }
