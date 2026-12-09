// Slow-network UI verification using fixture APIs, with no main database access.
import { createRequire } from 'node:module';
import { resolve } from 'node:path';
import { mkdir, writeFile } from 'node:fs/promises';
const root = resolve(import.meta.dirname, '..');
const require = createRequire(resolve(root, 'frontend/package.json'));
const { chromium, expect } = require('@playwright/test');
process.argv[2] = 'serve';
const { server } = await import('./ui-motion-audit.mjs');
const out = resolve(root, '.local/skeletons'); await mkdir(out, { recursive: true });
const browser = await chromium.launch({ channel: 'chrome' });
const base = 'http://127.0.0.1:8118';
const result = { timestamp: new Date().toISOString(), browser: browser.version(), cases: [], checks: [] };
const cases = [
  { name: 'workspace', route: 'projects', paths: ['/auth/me'], label: 'Loading workspace', static: true },
  { name: 'projects', route: 'projects', paths: ['/projects', '/projects/stats'], label: 'Loading projects', stats: true },
  { name: 'jobs', route: 'jobs', paths: ['/jobs'], label: 'Loading jobs' },
  { name: 'templates', route: 'templates', paths: ['/templates'], label: 'Loading templates' },
  { name: 'settings', route: 'settings', paths: ['/settings'], label: 'Loading settings' },
  { name: 'audit', route: 'settings/audit', paths: ['/settings/audit'], label: 'Loading audit log' },
  { name: 'proposal', route: 'proposals/motion-audit', paths: ['/proposals/motion-audit'], label: 'Loading proposal' },
  { name: 'versions', route: 'proposals/motion-audit', paths: ['/proposals/motion-audit/sections/rationale/versions'], label: 'Loading version history' },
  { name: 'options', route: 'projects/new', paths: ['/templates', '/settings'], label: 'Loading conversion options' },
  { name: 'project', route: 'projects/motion-job', paths: ['/projects/motion-job'], label: 'Loading research project' },
  { name: 'extraction', route: 'projects/motion-job', paths: ['/projects/motion-job/extraction'], label: 'Loading extraction preview' },
  { name: 'job-progress', route: 'projects/motion-job', paths: ['/jobs/motion-job'], label: 'Loading job progress', job: true },
  { name: 'editor-bundle', route: 'proposals/motion-audit', bundle: true, label: 'Loading proposal editor' },
];
try {
  for (const theme of ['light', 'dark']) {
    for (const item of cases) {
      const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, colorScheme: theme });
      const page = await context.newPage();
      const errors = []; page.on('pageerror', e => errors.push(e.message));
      await page.addInitScript(({ job }) => {
        window.__sectionEntrances = [];
        document.addEventListener('animationstart', e => { if (e.target.matches('.section-heading')) window.__sectionEntrances.push(e.animationName); });
        if (job) sessionStorage.setItem('project-job:motion-job', 'motion-job');
      }, { job: item.job });
      let release;
      const gate = new Promise(resolve => { release = resolve; });
      await page.route('**/*', async route => {
        const url = new URL(route.request().url());
        const path = url.pathname.replace('/api/v1', '');
        if ((url.pathname.startsWith('/api/v1/') && item.paths?.includes(path)) || (item.bundle && /\/assets\/ProposalEditor-.*\.js$/.test(url.pathname))) await gate;
        if (path.endsWith('/extraction')) return route.fulfill({ json: { title: 'Community research', objectives: 'Objectives', methods: 'Methods', findings: 'Findings', recommendations: 'Recommendations' } });
        await route.continue();
      });
      await page.goto(`${base}/${item.route}`, { waitUntil: 'commit' });
      const loading = page.getByRole('status', { name: item.label, exact: true });
      await loading.waitFor({ state: 'attached' });
      await loading.scrollIntoViewIfNeeded();
      await expect(loading).toHaveAttribute('aria-busy', 'true');
      expect(await loading.locator('input,button,select,textarea,a,[contenteditable]').count()).toBe(0);
      if (item.stats) await expect(page.locator('[data-skeleton=stat]')).toHaveCount(3);
      await expect(loading).toHaveAttribute('data-motion-active', String(!item.static));
      if (!item.static) {
        expect(await loading.locator('.skeleton-block').first().evaluate(e => e.getAnimations().some(a => a.playState === 'running'))).toBe(true);
      }
      if (theme === 'dark' && item.name === 'projects') {
        await loading.evaluate(e => { e.style.position = 'absolute'; e.style.top = '4000px'; });
        await expect(loading).toHaveAttribute('data-motion-active', 'false');
        await loading.evaluate(e => { e.style.removeProperty('position'); e.style.removeProperty('top'); });
        await loading.scrollIntoViewIfNeeded();
        await expect(loading).toHaveAttribute('data-motion-active', 'true');
        await page.evaluate(() => { Object.defineProperty(document, 'hidden', { configurable: true, get: () => true }); document.dispatchEvent(new Event('visibilitychange')); });
        await expect(loading).toHaveAttribute('data-motion-active', 'false');
        expect(await loading.locator('.skeleton-block').first().evaluate(e => e.getAnimations().filter(a => a.playState === 'running').length)).toBe(0);
        await page.evaluate(() => { delete document.hidden; document.dispatchEvent(new Event('visibilitychange')); });
      }
      await page.screenshot({ path: resolve(out, `${item.name}-${theme}.png`) });
      await page.setViewportSize({ width: 390, height: 844 });
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
      if (theme === 'dark' && ['projects', 'settings', 'proposal'].includes(item.name)) await page.screenshot({ path: resolve(out, `${item.name}-mobile.png`) });
      release();
      await expect(loading).toHaveCount(0);
      console.log(`Passed ${item.name} ${theme}`);
      await page.getByRole('heading', { level: 1 }).waitFor();
      if (item.name !== 'versions' && item.name !== 'job-progress' && item.name !== 'extraction') await expect.poll(() => page.evaluate(() => window.__sectionEntrances.includes('section-enter'))).toBe(true);
      if (item.name === 'jobs') {
        let refreshRelease;
        const refreshGate = new Promise(resolve => { refreshRelease = resolve; });
        await page.route('**/api/v1/jobs?*', async route => { await refreshGate; await route.continue(); });
        await page.getByRole('button', { name: 'Refresh', exact: true }).click();
        await expect(page.getByText('No jobs to show', { exact: true })).toBeVisible();
        await expect(page.locator('.loading-skeleton')).toHaveCount(0);
        refreshRelease();
      }
      expect(errors).toEqual([]);
      result.cases.push({ name: item.name, theme, status: 'passed' });
      await context.close();
    }
  }
  for (const mode of ['forced', 'system']) {
    const context = await browser.newContext({ reducedMotion: mode === 'system' ? 'reduce' : 'no-preference' });
    const page = await context.newPage();
    if (mode === 'forced') await page.addInitScript(() => localStorage.setItem('proposal:reduce-motion:audit-user', 'true'));
    let release; const gate = new Promise(resolve => { release = resolve; });
    await page.route('**/api/v1/templates*', async route => { await gate; await route.continue(); });
    await page.goto(`${base}/templates`);
    await page.getByRole('status', { name: 'Loading templates' }).waitFor();
    await expect(page.locator('html')).toHaveAttribute('data-reduce-motion', 'true');
    expect(await page.evaluate(() => document.getAnimations().filter(a => a.playState === 'running').length)).toBe(0);
    release(); await expect(page.getByRole('status', { name: 'Loading templates' })).toHaveCount(0); await context.close();
  }
  // Failed fetches replace the skeleton with the existing recoverable error state.
  const failure = await browser.newPage();
  await failure.route('**/api/v1/templates*', route => route.fulfill({ status: 500, json: { error: { code: 'TEST_ERROR', message: 'Unable to load templates' } } }));
  await failure.goto(`${base}/templates`);
  await expect(failure.getByRole('alert')).toBeVisible({ timeout: 10000 });
  await expect(failure.getByRole('status', { name: 'Loading templates' })).toHaveCount(0);
  result.status = 'passed';
  result.checks = ['Real pending requests across every loading boundary', 'Tailwind pulse on visible placeholders', 'Offscreen and hidden-tab pause', 'Both themes and mobile overflow', 'Loaders removed when requests complete', 'Loaded data preserved during refresh', 'Section entrances on page open', 'Forced and OS reduced motion', 'Fetch errors replace skeletons', 'No browser exceptions'];
  await writeFile(resolve(out, 'summary.json'), JSON.stringify(result, null, 2));
  console.log(JSON.stringify(result));
} finally { await browser.close(); server.close(); }
