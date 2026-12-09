import { createRequire } from 'node:module';
import { resolve } from 'node:path';
const require=createRequire(new URL('../frontend/package.json',import.meta.url));
const {chromium,expect}=require('@playwright/test');
process.argv[2]='serve';
const {server}=await import('./ui-motion-audit.mjs');
const browser=await chromium.launch({channel:'chrome'});
try {
  const page=await browser.newPage({viewport:{width:1440,height:1000}});
  const errors=[];page.on('pageerror',e=>errors.push(e.message));
  await page.route('**/api/v1/auth/providers',r=>r.fulfill({json:{providers:[{id:'google',authorization_url:'/api/v1/auth/google/start'}]}}));
  await page.route('**/api/v1/auth/google/start',r=>r.fulfill({status:303,headers:{location:'/login?oauth_error=oauth_denied'}}));
  for(const theme of ['Light','Dark']) {
    await page.goto('http://127.0.0.1:8118/login');
    await page.getByRole('radio',{name:theme,exact:true}).check();
    const google=page.getByRole('button',{name:'Sign in with Google',exact:true});
    await expect(google).toBeVisible();
    expect((await google.boundingBox()).height).toBeGreaterThanOrEqual(44);
    await expect(google.locator('img')).toHaveJSProperty('naturalWidth',200);
    await google.focus();await expect(google).toBeFocused();
    await page.addScriptTag({path:resolve('.local/ui-motion-tools/node_modules/axe-core/axe.min.js')});
    const violations=await page.evaluate(async()=> (await window.axe.run(document,{runOnly:{type:'rule',values:['color-contrast']}})).violations);
    expect(violations.map(v=>v.id)).toEqual([]);
    await page.screenshot({path:resolve('.local',`institutional-google-${theme.toLowerCase()}.png`),fullPage:true});
    await google.click();await expect(page.getByRole('alert')).toContainText('Google sign-in was cancelled');
  }
  await page.setViewportSize({width:390,height:844});
  await page.goto('http://127.0.0.1:8118/login?oauth_error=not_eligible');
  await expect(page.getByRole('alert')).toContainText('active HRMIS employee record');
  await expect(page.getByRole('button',{name:'Sign in with Google'})).toBeVisible();
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
  await page.getByRole('switch',{name:'Reduce motion',exact:true}).check();
  expect(await page.evaluate(()=>document.getAnimations().filter(a=>a.playState==='running').length)).toBe(0);
  await page.goto('http://127.0.0.1:8118/login?oauth_error=__proto__');
  await expect(page.getByRole('alert')).toHaveCount(0);
  await expect(page.getByRole('heading',{name:'Welcome back'})).toBeVisible();
  expect(errors).toEqual([]);
  console.log('PASS: configured Google button both themes, official icon, keyboard, contrast, redirect errors, mobile and reduced motion');
} finally {await browser.close();server.close();}
