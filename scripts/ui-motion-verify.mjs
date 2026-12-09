import { createRequire } from 'node:module';
import { resolve } from 'node:path';
import { mkdir, writeFile } from 'node:fs/promises';
const root = resolve(import.meta.dirname, '..');
const require = createRequire(resolve(root, 'frontend/package.json'));
const { chromium, firefox, webkit, expect } = require('@playwright/test');
process.argv[2] = 'serve';
const { server } = await import('./ui-motion-audit.mjs');
const results = [];
const output = resolve(root, '.local/ui-motion/verification'); await mkdir(output, { recursive: true });
const base = 'http://127.0.0.1:8118';
try {
  for (const [name, engine, options] of [['Chrome', chromium, { channel: 'chrome' }], ['Edge', chromium, { channel: 'msedge' }], ['Firefox', firefox, {}], ['WebKit', webkit, {}]]) {
    let browser;
    try { browser = await engine.launch(options); } catch (error) { results.push({ name, status: 'unavailable', reason: error.message.split('\n')[0] }); continue; }
    try {
      const context = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
      const page = await context.newPage();
      const errors = []; page.on('pageerror', error => errors.push(error.message));
      await page.goto(base + '/projects'); await page.getByText('Recent projects').waitFor();
      await expect(page.locator('.layer-stage')).toHaveAttribute('data-motion-active', 'true');
      const card = page.locator('.depth-shell').first(); await card.hover(); await page.waitForTimeout(400);
      expect(await card.evaluate(e => getComputedStyle(e).transform)).not.toBe('none');
      const activeNav = page.getByRole('link', { name: 'Projects', exact: true }); await activeNav.hover();
      expect(await activeNav.evaluate(e => getComputedStyle(e).transform)).toBe('none');
      await page.mouse.move(1400, 950); await page.screenshot({ path: resolve(output, `${name}-projects.png`) });
      // A loop pauses when its observed container leaves the viewport.
      await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
      await expect(page.locator('.layer-stage')).toHaveAttribute('data-motion-active', 'false');
      await page.evaluate(() => window.scrollTo(0, 0));
      await expect(page.locator('.layer-stage')).toHaveAttribute('data-motion-active', 'true');
      await page.goto(base + '/settings');
      const reduce = page.getByRole('switch', { name: 'Reduce motion', exact: true }); await reduce.check();
      await page.goto(base + '/projects'); await page.getByText('Recent projects').waitFor();
      expect(await page.evaluate(() => document.getAnimations().filter(a => a.playState === 'running').length)).toBe(0);
      await page.reload(); await page.getByText('Recent projects').waitFor();
      await page.goto(base + '/settings'); await expect(reduce).toBeChecked();
      await page.goto(base + '/projects'); await page.getByText('Recent projects').waitFor();
      await card.hover(); expect(await card.evaluate(e => getComputedStyle(e).transform)).toBe('none');
      await page.goto(base + '/settings'); await reduce.uncheck();
      await page.goto(base + '/proposals/motion-audit');
      const editor = page.getByRole('textbox', { name: 'Proposal section content' }); await editor.waitFor();
      await editor.click(); await page.keyboard.press('Control+Home');
      const moving = await editor.evaluate(e => { const result=[]; while(e){ if(getComputedStyle(e).transform !== 'none'||getComputedStyle(e).animationName!=='none')result.push(e.className);e=e.parentElement;} return result; });
      expect(moving).toEqual([]);
      await page.keyboard.type('Browser compatibility verification. ', { delay: 12 });
      await expect(page.getByText(/Draft v\d+ — saved/)).toBeVisible();
      await page.getByRole('button', { name: 'Bold', exact: true }).focus();
      const focus = await page.getByRole('button', { name: 'Bold', exact: true }).evaluate(e => ({ focus: e.matches(':focus-visible'), shadow: getComputedStyle(e).boxShadow }));
      expect(focus.shadow).not.toBe('none');
      await page.screenshot({ path: resolve(output, `${name}-editor.png`) });
      await page.goto(base + '/settings'); await page.getByText('Display preferences').waitFor();
      await page.getByRole('switch').last().check(); await expect(page.getByRole('switch').first()).toBeChecked();
      expect(await page.evaluate(() => document.getAnimations().filter(a => a.playState === 'running').length)).toBe(0);
      await page.getByRole('switch').last().uncheck();
      await page.goto(base + '/jobs'); await page.getByText('No jobs to show').waitFor(); await page.waitForTimeout(800);
      expect(await page.evaluate(() => document.getAnimations().filter(a => a.playState === 'running').length)).toBe(0);
      await page.evaluate(() => sessionStorage.setItem('project-job:motion-job', 'motion-job'));
      await page.goto(base + '/projects/motion-job'); await page.getByRole('heading', { name: 'Job progress' }).waitFor();
      await expect(page.locator('.shimmer-progress')).toHaveAttribute('data-motion-active', 'true');
      await expect(page.locator('.motion-status').filter({ hasText: 'Running' })).toHaveAttribute('data-motion-active', 'true');
      await page.goto(base + '/settings'); await page.getByRole('switch', { name: 'Reduce motion', exact: true }).check();
      await page.goto(base + '/projects/motion-job'); await page.getByRole('heading', { name: 'Job progress' }).waitFor();
      expect(await page.evaluate(() => document.getAnimations().filter(a => a.playState === 'running').length)).toBe(0);
      await expect(page.locator('.shimmer-progress')).toHaveAttribute('data-motion-active', 'false');
      await page.goto(base + '/settings'); await page.getByRole('switch', { name: 'Reduce motion', exact: true }).uncheck();
      await page.goto(base + '/projects/new'); await page.getByText('Drop a .docx or .pdf here').waitFor();
      const drop = page.locator('.motion-drop'); await drop.dispatchEvent('dragover'); await expect(drop).toHaveAttribute('data-dragging', 'true');
      await drop.dispatchEvent('dragleave'); await expect(drop).toHaveAttribute('data-dragging', 'false');
      await page.setViewportSize({ width: 390, height: 844 }); await page.getByRole('button', { name: 'Toggle navigation' }).click();
      await expect(page.locator('.glass-sidebar').getByRole('switch')).toHaveCount(0);
      await expect(page.getByRole('link', { name: 'Projects', exact: true })).toBeVisible();
      const systemContext = await browser.newContext({ reducedMotion: 'reduce' }); const systemPage = await systemContext.newPage();
      await systemPage.goto(base + '/projects'); await systemPage.getByText('Recent projects').waitFor();
      expect(await systemPage.evaluate(() => document.getAnimations().filter(a => a.playState === 'running').length)).toBe(0);
      await page.setViewportSize({ width: 1440, height: 1000 }); await page.emulateMedia({ colorScheme: 'dark' });
      await page.goto(base + '/projects'); await page.getByText('Recent projects').waitFor(); await page.waitForTimeout(850);
      await page.screenshot({ path: resolve(output, `${name}-dark.png`) });
      expect(errors).toEqual([]);
      results.push({ name, version: browser.version(), status: 'passed', checks: ['hover / active navigation', 'offscreen pause', 'forced reduced motion + persistence', 'system reduced motion', 'stable editor ancestors + typing/autosave', 'focus ring', 'Settings preference persistence', 'Jobs no loops', 'drag feedback', 'mobile menu', 'dark rendering', 'no console exceptions'] });
    } catch (error) { results.push({ name, status: 'failed', reason: error.stack }); }
    finally { await browser.close(); }
  }
} finally { server.close(); }
await writeFile(resolve(output, 'results.json'), JSON.stringify(results, null, 2));
console.log(JSON.stringify(results));
if (results.some(r => r.status === 'failed')) process.exitCode = 1;
