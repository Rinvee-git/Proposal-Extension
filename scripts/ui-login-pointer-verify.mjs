import { createRequire } from 'node:module';
import { resolve } from 'node:path';
const require = createRequire(new URL('../frontend/package.json', import.meta.url));
const { chromium, expect } = require('@playwright/test');
process.argv[2] = 'serve';
const { server } = await import('./ui-motion-audit.mjs');
const browser = await chromium.launch({ channel: 'chrome' });
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  const errors = []; page.on('pageerror', e => errors.push(e.message));
  await page.goto('http://127.0.0.1:8118/login');
  const scene = page.locator('.login-brand');
  await expect(scene).toHaveAttribute('data-motion-active', 'true');
  const form = page.locator('.login-card');
  const before = await form.boundingBox();
  for (const theme of ['Light', 'Dark']) {
    await page.getByRole('radio', { name: theme, exact: true }).check();
    await page.mouse.move(80, 100);
    await expect(scene).toHaveAttribute('data-cursor-active', 'true');
    await expect.poll(() => scene.evaluate(e => Number(e.style.getPropertyValue('--scene-x')))).toBeLessThan(-0.8);
    const left = await page.locator('.login-brand-center').evaluate(e => getComputedStyle(e).transform);
    await page.mouse.move(1360, 850);
    await expect.poll(() => scene.evaluate(e => Number(e.style.getPropertyValue('--scene-x')))).toBeGreaterThan(0.8);
    expect(await page.locator('.login-brand-center').evaluate(e => getComputedStyle(e).transform)).not.toBe(left);
    expect(await form.boundingBox()).toEqual(before);
    await page.screenshot({ path: resolve('.local', `login-pointer-${theme.toLowerCase()}.png`) });
  }
  // The animation settles rather than leaving an idle requestAnimationFrame loop.
  await expect.poll(() => scene.evaluate(e => e.style.getPropertyValue('--scene-x'))).toBe('0.8889');
  await page.evaluate(() => window.dispatchEvent(new Event('blur')));
  await expect.poll(() => scene.evaluate(e => e.style.getPropertyValue('--scene-x'))).toBe('0.0000');
  await expect(scene).not.toHaveAttribute('data-cursor-active', 'true');
  await page.getByRole('switch', { name: 'Reduce motion', exact: true }).check();
  await page.mouse.move(80, 100);
  await expect(scene).toHaveAttribute('data-motion-active', 'false');
  expect(await scene.evaluate(e => e.style.getPropertyValue('--scene-x'))).toBe('');
  expect(await page.evaluate(() => document.getAnimations().filter(a => a.playState === 'running').length)).toBe(0);
  await page.getByRole('switch', { name: 'Reduce motion', exact: true }).uncheck();
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.mouse.move(1300, 800);
  await expect(scene).toHaveAttribute('data-motion-active', 'false');
  await expect(scene).not.toHaveAttribute('data-cursor-active', 'true');
  const touch = await browser.newContext({ hasTouch: true, isMobile: true, viewport: { width: 390, height: 844 } });
  const mobile = await touch.newPage(); await mobile.goto('http://127.0.0.1:8118/login');
  await expect(mobile.getByRole('button', { name: 'Sign in', exact: true })).toBeVisible();
  await mobile.mouse.move(250, 100);
  await expect(mobile.locator('.login-brand')).not.toHaveAttribute('data-cursor-active', 'true');
  expect(await mobile.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await touch.close(); expect(errors).toEqual([]);
  console.log('PASS: pointer depth both themes, stationary form, settled/reset position, app/OS reduced motion and touch fallback');
} finally { await browser.close(); server.close(); }
