// Deterministic production-build UI audit; never touches the user's database.
import { createServer } from 'node:http';
import { readFile, writeFile, mkdir, readdir } from 'node:fs/promises';
import { resolve, extname } from 'node:path';
import { createRequire } from 'node:module';
import { spawn } from 'node:child_process';
import { gzipSync } from 'node:zlib';
const root = resolve(import.meta.dirname, '..');
const require = createRequire(resolve(root, 'frontend/package.json'));
const { chromium } = require('@playwright/test');
const now = '2026-12-07T12:00:00Z';
const record = { uuid: 'motion-audit', created_at: now, updated_at: now };
let section = { ...record, key: 'rationale', position: 0, current_version: 1,
  source: 'user', provider: null, validation_status: 'manual', content: { type: 'doc', content:
    Array.from({ length: 400 }, (_, i) => ({ type: 'paragraph', content: [{ type: 'text', text:
      `Paragraph ${i + 1}. Reviewed research evidence guides community extension activities and their evaluation.` }] })) } };
const pageOf = items => ({ items, total: items.length, page: 1, page_size: 20 });
const settings = { default_provider: 'disabled', providers: ['disabled'], pdf_enabled: false,
  job_workers: 1, ai_timeout_s: 90, pdf_timeout_s: 90, max_upload_mb: 25,
  external_configured: false, external_ai_enabled: false };
const projects = pageOf(Array.from({ length: 20 }, (_, i) => ({ ...record, uuid: `project-${i}`,
  title: `Community research ${i + 1}`, status: 'in_review', source_name: 'research.docx',
  template_name: 'QF-EX02 Extension Proposal', proposal_uuid: 'motion-audit' })));
const server = createServer(async (req, res) => {
  const pathname = new URL(req.url, 'http://localhost').pathname;
  if (pathname.startsWith('/api/')) {
    let value;
    if (pathname.endsWith('/auth/providers')) value = { providers: [] };
    else if (pathname.endsWith('/auth/me') || pathname.endsWith('/auth/login')) value = { uuid: 'audit-user', email: 'audit@example.org', role: 'admin', permissions: ['projects.view','templates.view','jobs.view','settings.view','templates.manage','settings.manage','users.manage','audit.view'] };
    else if (pathname.endsWith('/projects/stats')) value = { running_jobs: 0, awaiting_review: 20, exported: 12 };
    else if (pathname.endsWith('/projects')) value = projects;
    else if (pathname.endsWith('/projects/motion-job')) value = { ...record, title: 'Conversion in progress', source_name: 'research.docx', proposal_uuid: null };
    else if (pathname.endsWith('/settings')) value = settings;
    else if (pathname.endsWith('/templates')) value = pageOf([{ ...record, name: 'QF-EX02 Extension Proposal', version: 'qf-ex02-v1', is_active: true,
      placeholder_schema: { sections: [{ key: 'rationale', label: 'Rationale' }] } }]);
    else if (pathname.endsWith('/jobs')) value = pageOf([]);
    else if (pathname.endsWith('/jobs/motion-job')) value = { ...record, type: 'convert', status: 'running', progress: 48, cancel_requested: false, result: {},
      events: [{ step: 'extract', status: 'succeeded' }, { step: 'split', status: 'succeeded' }, { step: 'draft:rationale', status: 'running' }] };
    else if (pathname.endsWith('/versions')) value = pageOf([{ version_no: section.current_version, content: section.content, source: 'user', created_at: now }]);
    else if (pathname.includes('/sections/rationale')) {
      if (req.method === 'PUT') {
        let body = ''; for await (const chunk of req) body += chunk;
        section = { ...section, content: JSON.parse(body).content, current_version: section.current_version + 1 };
      }
      value = section;
    } else if (pathname.includes('/proposals/')) value = { ...record, title: 'Community extension proposal', status: 'in_review',
      placeholder_schema: { sections: [{ key: 'rationale', label: 'Rationale' }] }, sections: [section] };
    else value = pageOf([]);
    res.writeHead(200, { 'content-type': 'application/json', 'cache-control': 'no-store' });
    res.end(JSON.stringify(value)); return;
  }
  try {
    const file = (pathname.startsWith('/assets/') || pathname.startsWith('/brand/') || pathname.startsWith('/identity/') || pathname === '/manifest.webmanifest') ? resolve(root, 'frontend/dist', '.' + pathname) : resolve(root, 'frontend/dist/index.html');
    if (!file.startsWith(resolve(root, 'frontend/dist'))) throw new Error('Path');
    res.writeHead(200, { 'content-type': ({ '.js': 'application/javascript', '.css': 'text/css', '.woff2': 'font/woff2', '.woff': 'font/woff', '.png': 'image/png', '.webmanifest': 'application/manifest+json' })[extname(file)] || 'text/html' });
    res.end(await readFile(file));
  } catch { res.writeHead(404); res.end(); }
});
export { server };
await new Promise(done => server.listen(8118, '127.0.0.1', done));
if (process.argv[2] === 'serve') { console.log('Fixture UI: http://127.0.0.1:8118'); }
else {
  const phase = process.argv[2] || 'before';
  const output = resolve(root, '.local/ui-motion', phase); await mkdir(output, { recursive: true });
  const result = { phase, timestamp: new Date().toISOString(), fixture: '20 projects; editor 400 paragraphs, same origin fixture API', screens: {}, bundle: {} };
  const files = await readdir(resolve(root, 'frontend/dist/assets'));
  for (const suffix of ['.js', '.css']) {
    const names = files.filter(name => name.endsWith(suffix));
    const data = await Promise.all(names.map(name => readFile(resolve(root, 'frontend/dist/assets', name))));
    result.bundle[suffix] = { files: names, bytes: data.reduce((n, b) => n + b.length, 0), gzipBytes: data.reduce((n, b) => n + gzipSync(b).length, 0) };
  }
  try {
    for (const [screen, route] of [['projects', '/projects'], ['editor', '/proposals/motion-audit']]) {
      const reportPath = resolve(output, `${screen}.lighthouse.json`);
      const cli = resolve(root, '.local/ui-motion-tools/node_modules/lighthouse/cli/index.js');
      await new Promise((done, reject) => {
        const proc = spawn(process.execPath, [cli, `http://127.0.0.1:8118${route}`, '--preset=desktop', '--only-categories=performance,accessibility',
          '--chrome-flags=--headless --no-sandbox', '--output=json', `--output-path=${reportPath}`, '--quiet'], { stdio: 'inherit' });
        proc.on('exit', code => code === 0 ? done() : reject(new Error(`Lighthouse exit ${code}`)));
      });
      const lhr = JSON.parse(await readFile(reportPath, 'utf8'));
      result.screens[screen] = { lighthouseVersion: lhr.lighthouseVersion, userAgent: lhr.userAgent,
        performance: lhr.categories.performance.score * 100, accessibility: lhr.categories.accessibility.score * 100,
        metrics: Object.fromEntries(['first-contentful-paint', 'largest-contentful-paint', 'total-blocking-time', 'cumulative-layout-shift', 'speed-index'].map(key => [key, lhr.audits[key].numericValue])),
        failedAudits: Object.values(lhr.audits).filter(a => a.score !== null && a.score < 1).map(a => ({ id: a.id, title: a.title, score: a.score })) };
    }
    const browser = await chromium.launch({ channel: 'chrome' });
    const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
    await page.goto('http://127.0.0.1:8118/proposals/motion-audit');
    const editor = page.getByRole('textbox', { name: 'Proposal section content' });
    await editor.waitFor(); await page.waitForTimeout(1000); await editor.click(); await page.keyboard.press('Control+Home');
    await page.evaluate(() => { window.__typing = []; window.__longtasks = [];
      document.addEventListener('input', () => { const start = performance.now(); requestAnimationFrame(() => window.__typing.push(performance.now() - start)); }, true);
      new PerformanceObserver(list => window.__longtasks.push(...list.getEntries().map(e => e.duration))).observe({ type: 'longtask', buffered: false }); });
    await page.keyboard.type('Reviewing a long proposal section with measured typing latency. '.repeat(3), { delay: 25 });
    await page.waitForTimeout(1200);
    result.typing = await page.evaluate(() => { const samples = window.__typing.sort((a,b) => a-b); return { characters: samples.length,
      inputToNextRafMs: { median: samples[Math.floor(samples.length*.5)], p95: samples[Math.floor(samples.length*.95)], max: Math.max(...samples) },
      longTasksMs: window.__longtasks, movingEditorAncestors: (() => { const found=[]; let e=document.querySelector('.tiptap');
        while(e){ const s=getComputedStyle(e); if(s.transform!=='none'||s.animationName!=='none') found.push(e.className); e=e.parentElement; } return found; })() }; });
    await page.screenshot({ path: resolve(output, 'editor.png') });
    await page.goto('http://127.0.0.1:8118/projects'); await page.getByText('Recent projects').waitFor(); await page.waitForTimeout(850);
    await page.screenshot({ path: resolve(output, 'projects.png'), fullPage: true });
    await browser.close();
    await writeFile(resolve(output, 'summary.json'), JSON.stringify(result, null, 2));
    console.log(JSON.stringify(result));
  } finally { server.close(); }
}
