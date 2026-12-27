/* Optional local Playwright smoke test. No external requests or cloud state. */
const {chromium}=require('playwright-core');
const http=require('node:http'),fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const root=path.resolve(__dirname,'../site'), out=process.env.HUD_SCREENSHOTS;
if(out) fs.mkdirSync(out,{recursive:true});
const types={'.html':'text/html','.css':'text/css','.js':'text/javascript','.svg':'image/svg+xml','.jpg':'image/jpeg','.png':'image/png','.json':'application/json','.wasm':'application/wasm'};
const server=http.createServer((req,res)=>{
  const file=path.resolve(root,'.'+new URL(req.url,'http://localhost').pathname);
  if(!file.startsWith(root+path.sep)||!fs.existsSync(file)||!fs.statSync(file).isFile()){res.statusCode=404;return res.end();}
  res.setHeader('Content-Type',types[path.extname(file)]||'application/octet-stream');
  fs.createReadStream(file).pipe(res);
});
(async()=>{
 await new Promise(r=>server.listen(0,'127.0.0.1',r));
 const base='http://127.0.0.1:'+server.address().port;
 const executablePath=process.env.CHROMIUM_EXECUTABLE||undefined;
 const args=process.env.CHROMIUM_ARGS?JSON.parse(process.env.CHROMIUM_ARGS):[];
 try {
 for(const viewport of [{width:1440,height:900},{width:1280,height:800},{width:390,height:844}]){
  const browser=await chromium.launch({executablePath,args,headless:true});
  try{
    const context=await browser.newContext({viewport,reducedMotion:viewport.width===1440?'no-preference':'reduce',hasTouch:viewport.width<1024,isMobile:viewport.width<1024});
    const page=await context.newPage();
    if(out)await page.coverage.startJSCoverage({resetOnNavigation:false});
    await page.route('**/*',route=>route.request().url().startsWith(base+'/')?route.continue():route.abort());
    const errors=[];page.on('pageerror',e=>errors.push(String(e)));
    await page.goto(base+'/index.html');await page.waitForSelector('.cube-ready');
    await page.waitForSelector('#portfolio-terminal[data-terminal-mounted=true]');
    if(out)await page.screenshot({path:path.join(out,'cube-home-'+viewport.width+'.png')});
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),viewport.width,'horizontal overflow');
    const pos=await page.locator('.cube-object').evaluate(e=>getComputedStyle(e).transform);
    assert.match(pos,/matrix3d/);
    await page.locator('[data-face-target=career]').click();
    if(viewport.width===1440){
      assert.equal(await page.locator('.cube-object').evaluate(e=>getComputedStyle(e).transitionDuration),'0.65s');
      await page.waitForTimeout(750);
    }
    assert.equal(await page.locator('#portfolio-cube').getAttribute('data-active-face'),'career');
    assert.notEqual(await page.locator('.cube-object').evaluate(e=>getComputedStyle(e).transform),pos);
    assert.equal(await page.locator('#cube-face-intro').getAttribute('aria-hidden'),'true');
    assert.equal(await page.locator('#cube-face-intro').evaluate(e=>e.inert),true);
    assert.equal(await page.locator('#cube-face-career').evaluate(e=>e.inert),false);
    assert.equal(await page.locator('#cube-face-career .cube-destination').getAttribute('href'),'career.html');
    if(out)await page.screenshot({path:path.join(out,'cube-career-'+viewport.width+'.png')});
    if(viewport.width===1440) {
      await page.locator('#motion-toggle').click();
      assert.equal(await page.locator('.cube-object').evaluate(e=>getComputedStyle(e).transitionDuration),'0s');
      await page.locator('[data-face-target=career]').focus();
    }
    await page.keyboard.press('ArrowRight');
    assert.equal(await page.locator('#portfolio-cube').getAttribute('data-active-face'),'software');
    await page.locator('[data-face-target=expertise]').click();
    assert.equal(await page.locator('#portfolio-cube').getAttribute('data-active-face'),'expertise');
    await page.locator('[data-face-target=about]').click();
    assert.equal(await page.locator('#portfolio-cube').getAttribute('data-active-face'),'about');
    await page.locator('[data-face-target=career]').click();
    await page.locator('#cube-face-career .cube-destination').click();
    await page.waitForURL('**/career.html');
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),viewport.width);
    await page.goto(base+'/index.html');await page.waitForSelector('#portfolio-terminal[data-terminal-mounted=true]');
    await page.locator('#portfolio-command').fill('whoami');
    await page.getByRole('button',{name:'Run',exact:true}).click();
    await page.waitForFunction(()=>Array.from(document.querySelectorAll('#portfolio-terminal-log .pt-output')).some(row=>row.textContent.includes('guest (public portfolio visitor)')));
    await page.locator('#portfolio-command').fill('ls -a');await page.getByRole('button',{name:'Run',exact:true}).click();
    await page.waitForFunction(()=>document.querySelector('#portfolio-terminal-log').textContent.includes('.cats'));
    await page.locator('#portfolio-command').fill('cat .cats/byte.svg');await page.getByRole('button',{name:'Run',exact:true}).click();
    await page.locator('.pt-cat-caption').filter({hasText:'Ayka'}).waitFor();
    if(viewport.width<1024)await page.getByRole('button',{name:'MENU +'}).click();
    const career=page.locator('button[data-cube-preview=career]');
    await career.focus();await page.keyboard.press('Enter');
    assert.equal(await career.getAttribute('aria-expanded'),'true');
    assert.equal(await page.locator('#portfolio-cube').getAttribute('data-active-face'),'career');
    await page.keyboard.press('Escape');assert.equal(await career.getAttribute('aria-expanded'),'false');
    assert.equal(await page.getByRole('link',{name:'Curriculum vitae'}).isVisible(),false);
    await career.click();await page.getByRole('link',{name:'Curriculum vitae'}).click();await page.waitForURL('**/career.html');
    assert.deepEqual(errors,[],'browser JS errors');
    if(out){
      const coverage=(await page.coverage.stopJSCoverage()).filter(entry=>entry.url.startsWith(base+'/assets/'));
      // Playwright returns raw V8 coverage: nested function/block ranges.
      // Partition boundaries; the innermost block controls each span's count.
      const summary=coverage.filter(entry=>typeof entry.source==='string').map(({url,source,functions})=>{
        const ranges=functions.flatMap(f=>f.ranges),offsets=[...new Set([0,source.length,...ranges.flatMap(r=>[r.startOffset,r.endOffset])])].sort((a,b)=>a-b);
        let executedCharacters=0;
        for(let i=1;i<offsets.length;i++){
          const a=offsets[i-1],b=offsets[i];
          const inner=ranges.filter(r=>r.startOffset<=a&&r.endOffset>=b).sort((x,y)=>(x.endOffset-x.startOffset)-(y.endOffset-y.startOffset))[0];
          if(inner&&inner.count>0)executedCharacters+=b-a;
        }
        return {script:new URL(url).pathname,sourceCharacters:source.length,executedCharacters};
      });
      assert.ok(summary.length>0,'browser JS coverage is empty');
      fs.writeFileSync(path.join(out,'js-browser-coverage-'+viewport.width+'.json'),JSON.stringify(summary,null,2));
    }
    console.log('Cube + HUD passed',viewport);
  }finally{await browser.close()}
 }
 }finally{server.close()}
})().catch(e=>{console.error(e);server.close();process.exitCode=1});
