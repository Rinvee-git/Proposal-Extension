// Role visibility and read-only interaction checks; fixture API only.
import {createRequire} from 'node:module';
import {resolve} from 'node:path';
const require=createRequire(new URL('../frontend/package.json',import.meta.url));
const {chromium,expect}=require('@playwright/test');
process.argv[2]='serve';
const {server}=await import('./ui-motion-audit.mjs');
const browser=await chromium.launch({channel:'chrome'});
const common=['projects.view','templates.view','jobs.view','settings.view'];
try {
  for(const role of ['author','reviewer','admin']) {
    const context=await browser.newContext({viewport:{width:1440,height:1000}});
    const page=await context.newPage();
    const errors=[],mutations=[];
    page.on('pageerror',error=>errors.push(error.message));
    await page.route('**/api/v1/**',route=>{
      if(new URL(route.request().url()).pathname.endsWith('/auth/me')) return route.fulfill({json:{uuid:`${role}-user`,email:`${role}@example.org`,role,
        permissions:[...common,...(role==='admin'?['templates.manage','settings.manage','users.manage','audit.view']:[])]}});
      if(route.request().method()!=='GET') {
        mutations.push(route.request().url());
        return route.fulfill({status:403,json:{error:{code:'FORBIDDEN',message:'Forbidden'}}});
      }
      return route.continue();
    });
    for(const theme of ['Light','Dark']) {
      await page.goto('http://127.0.0.1:8118/settings');
      await expect(page.getByRole('heading',{name:'Settings',exact:true})).toBeVisible();
      await page.getByRole('radio',{name:theme,exact:true}).check();
      for(const name of ['Projects','Templates','Jobs','Settings']) await expect(page.getByRole('link',{name,exact:true})).toBeVisible();
      await expect(page.getByRole('link',{name:'Users',exact:true})).toHaveCount(role==='admin'?1:0);
      const provider=page.getByLabel('Default drafting provider');
      if(role==='admin') await expect(provider).toBeEnabled(); else await expect(provider).toBeDisabled();
      await expect(page.getByRole('button',{name:'Enable external AI',exact:true})).toHaveCount(role==='admin'?1:0);
      await expect(page.getByRole('link',{name:'View audit log',exact:true})).toHaveCount(role==='admin'?1:0);
      await page.getByRole('switch',{name:'Reduce motion',exact:true}).check();
      await expect(page.getByRole('switch',{name:'Reduce motion',exact:true})).toBeChecked();
      await page.addScriptTag({path:resolve('.local/ui-motion-tools/node_modules/axe-core/axe.min.js')});
      expect(await page.evaluate(async()=>(await window.axe.run(document,{runOnly:{type:'rule',values:['color-contrast','label','button-name']}})).violations.map(v=>v.id))).toEqual([]);
      await page.screenshot({path:resolve('.local',`permissions-${role}-${theme.toLowerCase()}.png`),fullPage:true});
      await page.getByRole('link',{name:'Templates',exact:true}).click();
      await expect(page.getByRole('heading',{name:'Templates',exact:true})).toBeVisible();
      await expect(page.getByRole('button',{name:'Upload template',exact:true})).toHaveCount(role==='admin'?1:0);
      await expect(page.getByRole('button',{name:'Deactivate',exact:true})).toHaveCount(role==='admin'?1:0);
      await page.getByRole('button',{name:'View schema',exact:true}).click();
      await expect(page.getByLabel('Placeholder schema (JSON)')).toHaveJSProperty('readOnly',role!=='admin');
      await expect(page.getByLabel('Name',{exact:true})).toHaveJSProperty('readOnly',role!=='admin');
      await expect(page.getByRole('button',{name:'Save template',exact:true})).toHaveCount(role==='admin'?1:0);
      await page.getByRole('button',{name:'Close dialog',exact:true}).click();
    }
    if(role!=='admin') {
      for(const path of ['/users','/settings/audit']) {
        await page.goto(`http://127.0.0.1:8118${path}`);
        await expect(page).toHaveURL(/\/projects$/);
      }
      await page.setViewportSize({width:390,height:844});
      await page.goto('http://127.0.0.1:8118/settings');
      await expect(page.getByLabel('Default drafting provider')).toBeDisabled();
      expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
      await page.getByRole('button',{name:'Toggle navigation'}).click();
      await expect(page.getByRole('link',{name:'Templates',exact:true})).toBeVisible();
      await expect(page.getByRole('link',{name:'Settings',exact:true})).toBeVisible();
    }
    expect(errors).toEqual([]);expect(mutations).toEqual([]);
    await context.close();
  }
  console.log('PASS: all roles, both themes, read-only template/schema and AI controls, editable personal preferences, restricted routes, mobile and contrast; no configuration mutations');
} finally {await browser.close();server.close();}
