import { createRequire } from 'node:module';
import { resolve } from 'node:path';
import { mkdir, writeFile } from 'node:fs/promises';
const root=resolve(import.meta.dirname,'..');
const require=createRequire(resolve(root,'frontend/package.json'));
const {chromium,expect}=require('@playwright/test');
process.argv[2]='serve';
const {server}=await import('./ui-motion-audit.mjs');
const out=resolve(root,'.local/ui-theme/verification');await mkdir(out,{recursive:true});
const result={timestamp:new Date().toISOString(),contrast:[],screens:[],behavior:[]};
const browser=await chromium.launch({channel:'chrome'});
const base='http://127.0.0.1:8118';
try {
  const context=await browser.newContext({viewport:{width:1440,height:1000},colorScheme:'light'});
  const page=await context.newPage();const errors=[];page.on('pageerror',e=>errors.push(e.message));
  const routes=['login','projects','projects/new','templates','jobs','settings','proposals/motion-audit'];
  for(const theme of ['light','dark']) {
    await page.emulateMedia({colorScheme:theme});
    for(const route of routes) {
      await page.goto(base+'/'+route);await page.getByRole('heading',{level:1}).waitFor();
      const movingFields=await page.evaluate(()=>{
        const failures=[];
        for(const field of document.querySelectorAll('input,textarea,select,table,[contenteditable="true"]')) {
          for(let node=field;node;node=node.parentElement) {
            if(node.getAnimations().some(a=>a.playState==='running')) {failures.push(node.className);break;}
          }
        }
        return failures;
      });
      expect(movingFields).toEqual([]);
      await page.waitForTimeout(900);
      await expect(page.locator('html')).toHaveAttribute('data-theme',theme);
      await expect(page.getByRole('switch',{name:'Reduce motion',exact:true})).toHaveCount(['login','settings'].includes(route) ? 1 : 0);
      await expect(page.getByRole('radio')).toHaveCount(['login','settings'].includes(route) ? 3 : 0);
      if (route === 'login') {
        await expect(page.locator('.login-full-logo img')).toBeVisible();
        expect(await page.locator('.login-full-logo img').evaluate(e=>e.naturalWidth)).toBeGreaterThan(0);
      }
      await page.addScriptTag({path:resolve(root,'.local/ui-motion-tools/node_modules/axe-core/axe.min.js')});
      const contrast=await page.evaluate(async()=>{
        const r=await window.axe.run(document,{runOnly:{type:'rule',values:['color-contrast']}});
        return {violations:r.violations.map(v=>({id:v.id,nodes:v.nodes.map(n=>({target:n.target,summary:n.failureSummary}))})),incomplete:r.incomplete.map(v=>({id:v.id,nodes:v.nodes.map(n=>n.target)}))};
      });
      result.screens.push({theme,route,...contrast});
      if(['login','projects'].includes(route)) await page.screenshot({path:resolve(out,`${route}-${theme}.png`),fullPage:true});
    }
    const pairs=await page.evaluate(()=>{
      const s=getComputedStyle(document.documentElement);
      const c=n=>s.getPropertyValue('--'+n).trim().split(/\s+/).map(Number);
      const luminance=a=>a.map(v=>{v/=255;return v<=.04045?v/12.92:((v+.055)/1.055)**2.4}).reduce((n,v,i)=>n+v*[.2126,.7152,.0722][i],0);
      const ratio=(a,b)=>{const x=luminance(a),y=luminance(b);return (Math.max(x,y)+.05)/(Math.min(x,y)+.05)};
      const pairs=[];
      const pair=(fg,bg,min=4.5)=>pairs.push({foreground:fg,background:bg,minimum:min,ratio:ratio(c(fg),c(bg))});
      for(const bg of ['bg','bg-glow','surface','primary-tint']) {for(const fg of ['text','text-muted','primary-dark']) pair(fg,bg);}
      for(const bg of ['bg','bg-glow','surface']) pair('primary',bg);
      for(const bg of ['bg','surface']) {pair('border-strong',bg,3);pair('primary',bg,3);}
      pair('primary','primary-tint',3); // Decorative icons, never body text.
      for(const name of ['success','info','warning','danger','neutral']) pair(name+'-text',name+'-bg');
      pair('danger-foreground','danger-action');pair('danger-foreground','danger-hover');
      pair('primary-foreground','primary');pair('primary-foreground','primary-2');
      pair('editor-text','editor-surface');pair('editor-text','editor-selection');pair('editor-muted','editor-header');
      return pairs;
    });
    result.contrast.push({theme,pairs});
  }
  await page.emulateMedia({colorScheme:'light'});await page.goto(base+'/login');
  await expect(page.locator('.login-brand')).toHaveAttribute('data-motion-active','true');
  await expect(page.getByRole('button',{name:'Google',exact:true})).toHaveCount(0);
  await page.getByLabel('Password',{exact:true}).fill('test-password');
  await page.getByRole('button',{name:'Show password'}).click();
  await expect(page.getByLabel('Password',{exact:true})).toHaveAttribute('type','text');
  await page.goto(base+'/settings');
  await page.getByRole('switch',{name:'Reduce motion',exact:true}).check();
  await expect(page.locator('html')).toHaveAttribute('data-reduce-motion','true');
  expect(await page.evaluate(()=>document.getAnimations().filter(a=>a.playState==='running').length)).toBe(0);
  await page.reload();await expect(page.getByRole('switch',{name:'Reduce motion',exact:true})).toBeChecked();
  await page.getByRole('switch',{name:'Reduce motion',exact:true}).uncheck();
  await page.goto(base+'/login');
  // Observe the real visibility hook without relying on background-tab throttling.
  await page.evaluate(()=>{Object.defineProperty(document,'hidden',{configurable:true,get:()=>true});document.dispatchEvent(new Event('visibilitychange'));});
  await expect(page.locator('.login-brand')).toHaveAttribute('data-motion-active','false');
  await page.evaluate(()=>{delete document.hidden;document.dispatchEvent(new Event('visibilitychange'));});
  await expect(page.locator('.login-brand')).toHaveAttribute('data-motion-active','true');
  await page.locator('.login-brand').evaluate(e=>{e.style.position='absolute';e.style.top='-3000px';});
  await expect(page.locator('.login-brand')).toHaveAttribute('data-motion-active','false');
  await page.reload();
  await page.goto(base+'/settings');
  await page.getByRole('radio',{name:'Dark',exact:true}).check();await page.reload();await expect(page.locator('html')).toHaveAttribute('data-theme','dark');
  await page.goto(base+'/projects');await expect(page.locator('html')).toHaveAttribute('data-theme','dark');
  await expect(page.getByRole('radio')).toHaveCount(0);
  await page.goto(base+'/login');await expect(page.locator('html')).toHaveAttribute('data-theme','light');
  await expect(page.getByRole('switch')).toHaveCount(1);
  await page.goto(base+'/settings');await expect(page.getByRole('radio',{name:'Dark',exact:true})).toBeChecked();
  // Native radio arrows and switch Space remain usable without a pointer.
  await page.getByRole('radio',{name:'Dark',exact:true}).focus();
  await page.keyboard.press('ArrowLeft');
  await expect(page.getByRole('radio',{name:'Light',exact:true})).toBeChecked();
  await page.getByRole('switch',{name:'Reduce motion',exact:true}).focus();
  await page.keyboard.press('Space');
  await expect(page.locator('html')).toHaveAttribute('data-reduce-motion','true');
  expect(await page.evaluate(()=>document.getAnimations().filter(a=>a.playState==='running').length)).toBe(0);
  await page.keyboard.press('Space');
  await page.goto(base+'/login');
  // Accessible inline rate-limit hint from the server Retry-After header.
  await page.route('**/api/v1/auth/login',route=>route.fulfill({status:429,headers:{'Content-Type':'application/json','Retry-After':'37'},body:JSON.stringify({error:{code:'RATE_LIMIT',message:'Too many login attempts'}})}));
  await page.getByLabel('Email address').fill('test@example.org');await page.getByLabel('Password',{exact:true}).fill('unused-password');
  await page.getByRole('button',{name:'Sign in',exact:true}).click();await expect(page.getByRole('alert')).toContainText('37 seconds');
  await expect(page.getByRole('button',{name:'Sign in',exact:true})).toBeEnabled();
  await page.unroute('**/api/v1/auth/login');
  await page.setViewportSize({width:390,height:844});
  for(const theme of ['light','dark']) {
    await page.emulateMedia({colorScheme:theme});
    await page.waitForTimeout(200);
    expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
    expect(await page.locator('.login-brand').evaluate(e=>e.getBoundingClientRect().height)).toBeLessThan(240);
    await expect(page.locator('.login-full-logo')).toBeHidden();
    await expect(page.locator('.login-mobile-logo img')).toBeVisible();
    expect(await page.locator('.login-mobile-logo img').evaluate(e=>e.naturalWidth)).toBeGreaterThan(0);
    await expect(page.getByRole('button',{name:'Sign in',exact:true})).toBeVisible();
    await page.screenshot({path:resolve(out,`login-mobile-${theme}.png`),fullPage:true});
  }
  await page.getByRole('radio',{name:'Light',exact:true}).check();
  await page.reload();await expect(page.getByRole('radio',{name:'Light',exact:true})).toBeChecked();
  await page.getByRole('switch',{name:'Reduce motion',exact:true}).check();
  await page.reload();await expect(page.getByRole('switch',{name:'Reduce motion',exact:true})).toBeChecked();
  expect(await page.evaluate(()=>document.getAnimations().filter(a=>a.playState==='running').length)).toBe(0);
  await page.getByRole('switch',{name:'Reduce motion',exact:true}).uncheck();
  await page.getByRole('radio',{name:'System',exact:true}).check();
  await page.locator('.login-brand').evaluate(e=>e.remove());await expect(page.getByRole('button',{name:'Sign in',exact:true})).toBeVisible();
  const reduced=await browser.newContext({reducedMotion:'reduce'});const rp=await reduced.newPage();await rp.goto(base+'/login');await rp.getByRole('heading',{name:'Welcome back'}).waitFor();
  expect(await rp.evaluate(()=>document.getAnimations().filter(a=>a.playState==='running').length)).toBe(0);await reduced.close();
  expect(errors).toEqual([]);
  result.behavior=['Fields, tables and editor have no animated ancestors','Radio arrow keys and switch Space key','Password toggle','Unconfigured OAuth hidden','Forced and OS reduced motion: zero running animations','Motion preference reload persistence','Hidden/offscreen loop pause','Login and Settings controls, no sidebar controls, account/guest preference isolation and persistence','Retry-After hint in alert','Mobile stacking without horizontal overflow','Form works with brand panel absent','No uncaught browser errors'];
  const failures=result.screens.filter(s=>s.violations.length);
  const failedPairs=result.contrast.flatMap(t=>t.pairs.filter(p=>p.ratio<p.minimum).map(p=>({theme:t.theme,...p})));
  result.status=failures.length||failedPairs.length?'failed':'passed';result.failedPairs=failedPairs;
  await writeFile(resolve(out,'summary.json'),JSON.stringify(result,null,2));
  console.log(JSON.stringify({status:result.status,violations:failures,failedPairs,behavior:result.behavior}));
  expect(failures).toEqual([]);expect(failedPairs).toEqual([]);
} finally {await browser.close();server.close();}
