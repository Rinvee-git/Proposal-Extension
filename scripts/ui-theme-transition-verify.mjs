// Native snapshot crossfade verification against production assets and fixture APIs.
import {createRequire} from 'node:module';
import {resolve} from 'node:path';
const require=createRequire(new URL('../frontend/package.json',import.meta.url));
const {chromium,expect}=require('@playwright/test');
process.argv[2]='serve';
const {server}=await import('./ui-motion-audit.mjs');
const browser=await chromium.launch({channel:'chrome'});
try {
  for(const route of ['login','settings']) {
    const context=await browser.newContext({viewport:{width:1440,height:1000},colorScheme:'light',reducedMotion:'no-preference'});
    await context.addInitScript(()=>{
      for(const id of ['guest','audit-user']) {
        localStorage.setItem(`proposal:theme:${id}`,'light');
        localStorage.setItem(`proposal:reduce-motion:${id}`,'false');
      }
      window.__themeCalls=0;
      const native=document.startViewTransition.bind(document);
      document.startViewTransition=(callback)=>{window.__themeCalls++;return native(callback);};
    });
    const page=await context.newPage();
    const errors=[];page.on('pageerror',error=>errors.push(error.message));
    await page.goto(`http://127.0.0.1:8118/${route}`);
    const light=page.getByRole('radio',{name:'Light',exact:true});
    const dark=page.getByRole('radio',{name:'Dark',exact:true});
    await expect(light).toBeChecked();
    expect(await page.evaluate(()=>window.__themeCalls)).toBe(0);
    const field=route==='login'?page.getByLabel('Email address'):page.getByLabel('Default drafting provider');
    if(route==='login') await field.fill('kept@example.org');
    const before=await field.boundingBox();
    for(const [name,control,palette] of [['dark',dark,'dark'],['light',light,'light']]) {
      await control.check();
      await page.waitForFunction(()=>document.getAnimations().some(a=>a.animationName==='theme-crossfade'));
      const frame=await page.evaluate(async()=>{
        const animation=document.getAnimations().find(a=>a.animationName==='theme-crossfade');
        window.__themeAnimation=animation;
        animation.pause();animation.currentTime=140;
        await new Promise(requestAnimationFrame);
        return {duration:animation.effect.getTiming().duration,progress:animation.effect.getComputedTiming().progress,
          opacity:Number(getComputedStyle(document.documentElement,'::view-transition-new(root)').opacity),
          pointerEvents:getComputedStyle(document.documentElement,'::view-transition').pointerEvents};
      });
      expect(frame.duration).toBe(420);
      expect(frame.progress).toBeGreaterThan(0);expect(frame.progress).toBeLessThan(1);
      expect(frame.opacity).toBeGreaterThan(0);expect(frame.opacity).toBeLessThan(1);
      expect(frame.pointerEvents).toBe('none');
      expect(await field.boundingBox()).toEqual(before);
      await page.screenshot({path:resolve('.local',`theme-crossfade-${route}-${name}.png`)});
      await page.evaluate(()=>window.__themeAnimation.finish());
      await page.waitForFunction(()=>!document.documentElement.hasAttribute('data-theme-transition'));
      expect(await page.locator('html').getAttribute('data-theme')).toBe(palette);
    }
    if(route==='login') await expect(field).toHaveValue('kept@example.org');
    // Rapid changes must end on the final selection, with no rejected-promise errors.
    await page.evaluate(()=>{
      const radios=document.querySelectorAll('input[type="radio"]');
      for(const value of ['dark','light','dark']) Array.from(radios).find(r=>r.value===value).click();
    });
    await expect(dark).toBeChecked();
    await page.waitForFunction(()=>document.documentElement.dataset.theme==='dark'&&!document.documentElement.hasAttribute('data-theme-transition'));
    await page.getByRole('switch',{name:'Reduce motion',exact:true}).check();
    const calls=await page.evaluate(()=>window.__themeCalls);
    await light.check();
    expect(await page.locator('html').getAttribute('data-theme')).toBe('light');
    expect(await page.evaluate(()=>window.__themeCalls)).toBe(calls);
    expect(await page.evaluate(()=>document.getAnimations().length)).toBe(0);
    await page.getByRole('switch',{name:'Reduce motion',exact:true}).uncheck();
    await page.emulateMedia({reducedMotion:'reduce'});
    await dark.check();
    expect(await page.locator('html').getAttribute('data-theme')).toBe('dark');
    expect(await page.evaluate(()=>window.__themeCalls)).toBe(calls);
    expect(await page.evaluate(()=>document.getAnimations().length)).toBe(0);
    expect(errors).toEqual([]);
    await context.close();
  }
  const fallback=await browser.newContext();
  await fallback.addInitScript(()=>{document.startViewTransition=undefined;});
  const page=await fallback.newPage();
  await page.goto('http://127.0.0.1:8118/login');
  await page.getByRole('radio',{name:'Dark',exact:true}).check();
  await expect(page.locator('html')).toHaveAttribute('data-theme','dark');
  await page.getByRole('radio',{name:'Light',exact:true}).check();
  await expect(page.locator('html')).toHaveAttribute('data-theme','light');
  console.log('PASS: Login and Settings both crossfade directions, intermediate opacity, stationary fields, saved input, rapid toggles, first-load behavior, both reduced-motion preferences and unsupported-browser fallback');
} finally {await browser.close();server.close();}
