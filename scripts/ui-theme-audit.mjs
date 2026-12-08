// Production UI measurements against isolated fixture data, never the user's DB.
import { spawn } from 'node:child_process';
import { createRequire } from 'node:module';
import { mkdir, readFile, readdir, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { gzipSync } from 'node:zlib';
const root = resolve(import.meta.dirname, '..');
const require = createRequire(resolve(root, 'frontend/package.json'));
const { chromium } = require('@playwright/test');
const phase = process.argv[2] || 'before';
const output = resolve(root, '.local/ui-theme', phase);
await mkdir(output, { recursive: true });
const fixture = spawn(process.execPath, [resolve(root, 'scripts/ui-motion-audit.mjs'), 'serve'], { stdio: ['ignore', 'pipe', 'inherit'] });
await new Promise((done, reject) => {
  fixture.stdout.on('data', data => { if (data.toString().includes('Fixture UI:')) done(); });
  fixture.on('exit', code => reject(new Error(`Fixture stopped: ${code}`)));
});
const result = { phase, timestamp: new Date().toISOString(), fixture: 'Same-origin synthetic API; 20 projects; no real database', bundle: {}, screens: {} };
try {
  const assets = resolve(root, 'frontend/dist/assets');
  for (const suffix of ['.js', '.css']) {
    const names = (await readdir(assets)).filter(n => n.endsWith(suffix));
    const data = await Promise.all(names.map(n => readFile(resolve(assets, n))));
    result.bundle[suffix] = { bytes: data.reduce((n,b) => n+b.length,0), gzipBytes: data.reduce((n,b) => n+gzipSync(b).length,0) };
  }
  for (const screen of ['login', 'projects']) {
    const report = resolve(output, `${screen}.lighthouse.json`);
    await new Promise((done, reject) => {
      const proc = spawn(process.execPath, [resolve(root, '.local/ui-motion-tools/node_modules/lighthouse/cli/index.js'), `http://127.0.0.1:8118/${screen}`, '--preset=desktop', '--only-categories=performance,accessibility', '--chrome-flags=--headless --no-sandbox', '--output=json', `--output-path=${report}`, '--quiet'], { stdio: 'inherit' });
      proc.on('exit', code => code === 0 ? done() : reject(new Error(`Lighthouse exit ${code}`)));
    });
    const lhr = JSON.parse(await readFile(report, 'utf8'));
    result.screens[screen] = { lighthouseVersion: lhr.lighthouseVersion, userAgent: lhr.userAgent, performance: lhr.categories.performance.score*100, accessibility: lhr.categories.accessibility.score*100,
      metrics: Object.fromEntries(['first-contentful-paint','largest-contentful-paint','total-blocking-time','cumulative-layout-shift','speed-index'].map(k => [k,lhr.audits[k].numericValue])),
      failedAudits: Object.values(lhr.audits).filter(a => a.score !== null && a.score < 1).map(a => ({ id:a.id, title:a.title, score:a.score })) };
  }
  const browser = await chromium.launch({ channel: 'chrome' });
  try {
    const page = await browser.newPage({ viewport: { width:1440,height:1000 }, colorScheme: 'light' });
    for (const screen of ['login','projects']) {
      await page.goto(`http://127.0.0.1:8118/${screen}`);
      await page.getByRole('heading', { name:screen === 'login' ? 'Welcome back' : 'Projects', exact:true }).waitFor();
      await page.waitForTimeout(1400);
      await page.screenshot({path:resolve(output,`${screen}.png`),fullPage:true});
    }
  } finally { await browser.close(); }
  await writeFile(resolve(output,'summary.json'),JSON.stringify(result,null,2));
  console.log(JSON.stringify(result));
} finally { fixture.kill(); }
