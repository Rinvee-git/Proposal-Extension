// Production-build browser checks against fixture APIs; never writes to the main database.
import { createRequire } from 'node:module';
import { resolve } from 'node:path';
import { mkdir, writeFile } from 'node:fs/promises';
const root = resolve(import.meta.dirname, '..');
const require = createRequire(resolve(root, 'frontend/package.json'));
const { chromium, expect } = require('@playwright/test');
process.argv[2] = 'serve';
const { server } = await import('./ui-motion-audit.mjs');
const out = resolve(root, '.local/ui-glass');
await mkdir(out, { recursive: true });
const browser = await chromium.launch({ channel: 'chrome' });
const results = { timestamp: new Date().toISOString(), screens: [], dialogs: [], checks: [] };
const base = 'http://127.0.0.1:8118';
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  for (const theme of ['light', 'dark']) {
    await page.emulateMedia({ colorScheme: theme });
    for (const route of ['projects', 'projects/new', 'templates', 'jobs', 'settings', 'settings/audit', 'proposals/motion-audit']) {
      await page.goto(`${base}/${route}`);
      await page.getByRole('heading', { level: 1 }).waitFor();
      await page.waitForTimeout(750);
      await expect(page.locator('.glass-panel').first()).toHaveCSS('border-radius', '20px');
      await expect(page.locator('.glass-button').first()).toHaveCSS('border-radius', '14px');
      const panel = await page.locator('.glass-panel').first().evaluate(e => {
        const style = getComputedStyle(e);
        return { background: style.backgroundImage, shadow: style.boxShadow, blur: style.backdropFilter };
      });
      expect(panel.background).toContain('gradient');
      expect(panel.shadow).toContain('inset');
      expect(panel.blur).toContain('blur');
      await page.screenshot({ path: resolve(out, `${route.replaceAll('/', '-')}-${theme}.png`) });
      results.screens.push({ route, theme });
      if (route === 'templates' || route === 'settings') {
        const trigger = page.getByRole('button', { name: route === 'templates' ? 'Upload template' : 'Enable external AI', exact: true });
        await trigger.click();
        const dialog = page.getByRole('dialog');
        await expect(dialog).toBeVisible();
        expect(await dialog.evaluate(e => e.contains(document.activeElement))).toBe(true);
        await page.keyboard.press('Shift+Tab');
        expect(await dialog.evaluate(e => e.contains(document.activeElement))).toBe(true);
        await page.addScriptTag({ path: resolve(root, '.local/ui-motion-tools/node_modules/axe-core/axe.min.js') });
        const violations = await dialog.evaluate(async e => (await window.axe.run(e, { runOnly: ['color-contrast'] })).violations.map(v => ({ id: v.id, nodes: v.nodes.map(n => n.failureSummary) })));
        expect(violations).toEqual([]);
        await page.screenshot({ path: resolve(out, `${route}-dialog-${theme}.png`) });
        await page.keyboard.press('Escape');
        await expect(dialog).toHaveCount(0);
        await expect(trigger).toBeFocused();
        results.dialogs.push({ route, theme, contrast: 'passed', focus: 'trapped and restored', dismissal: 'Escape' });
      }
    }
  }
  const editor = page.getByRole('textbox', { name: 'Proposal section content' });
  await editor.click();
  await page.keyboard.press('Control+Home');
  await page.keyboard.type('Glass interface verification. ', { delay: 15 });
  await expect(page.getByText(/Draft v\d+.*saved/)).toBeVisible();
  expect(await editor.evaluate(e => {
    const s = getComputedStyle(e);
    const expected = getComputedStyle(document.documentElement).getPropertyValue('--editor-surface').trim().split(/\s+/).join(', ');
    return s.backgroundColor === `rgb(${expected})`;
  })).toBe(true);
  expect(await editor.evaluate(e => {
    for (let node = e; node; node = node.parentElement) {
      if (getComputedStyle(node).transform !== 'none' || node.getAnimations().some(a => a.playState === 'running')) return false;
    }
    return true;
  })).toBe(true);
  await page.getByRole('button', { name: 'Bold', exact: true }).focus();
  await page.keyboard.press('Space');
  await expect(page.getByRole('button', { name: 'Bold', exact: true })).toHaveAttribute('aria-pressed', 'true');
  await page.setViewportSize({ width: 390, height: 844 });
  for (const route of ['projects', 'projects/new', 'templates', 'jobs', 'settings', 'settings/audit', 'proposals/motion-audit']) {
    await page.goto(`${base}/${route}`);
    await page.getByRole('heading', { level: 1 }).waitFor();
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    await expect(page.locator('.glass-panel').first()).toHaveCSS('border-radius', '16px');
    await page.screenshot({ path: resolve(out, `mobile-${route.replaceAll('/', '-')}.png`) });
  }
  await page.getByRole('button', { name: 'Toggle navigation' }).click();
  await expect(page.getByRole('link', { name: 'Projects', exact: true })).toBeVisible();
  await expect(page.locator('.glass-sidebar').getByRole('switch')).toHaveCount(0);
  await page.getByRole('link', { name: 'Settings', exact: true }).click();
  await page.getByRole('switch', { name: 'Reduce motion', exact: true }).check();
  expect(await page.evaluate(() => document.getAnimations().filter(a => a.playState === 'running').length)).toBe(0);
  await page.getByRole('button', { name: 'Toggle navigation' }).click();
  await page.screenshot({ path: resolve(out, 'mobile-navigation.png') });
  await page.getByRole('link', { name: 'Projects', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Projects', exact: true })).toBeVisible();
  expect(errors).toEqual([]);
  results.checks = ['Light/dark screen captures', 'Dialog contrast, focus trap, Escape and focus restoration', 'Editor typing and autosave', 'Opaque stable writing surface', 'Keyboard formatting', 'All mobile routes without horizontal overflow', 'Mobile navigation', 'Reduced motion: zero running animations', 'No browser exceptions'];
  results.status = 'passed';
  await writeFile(resolve(out, 'summary.json'), JSON.stringify(results, null, 2));
  console.log(JSON.stringify(results));
} finally {
  await browser.close();
  server.close();
}
