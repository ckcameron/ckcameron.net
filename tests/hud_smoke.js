/* Desktop/mobile integrated cube and same-document deep-link navigation. */
const {chromium}=require('playwright-core');
const http=require('node:http'),fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const root=path.resolve(__dirname,'../site'),out=process.env.HUD_SCREENSHOTS;
if(out)fs.mkdirSync(out,{recursive:true});
const types={'.html':'text/html','.css':'text/css','.js':'text/javascript','.svg':'image/svg+xml','.jpg':'image/jpeg','.png':'image/png','.json':'application/json','.wasm':'application/wasm','.pdf':'application/pdf'};
const server=http.createServer((req,res)=>{
 const file=path.resolve(root,'.'+new URL(req.url,'http://localhost').pathname);
 if(!file.startsWith(root+path.sep)||!fs.existsSync(file)||!fs.statSync(file).isFile()){res.statusCode=404;return res.end();}
 res.setHeader('Content-Type',types[path.extname(file)]||'application/octet-stream');fs.createReadStream(file).pipe(res);
});
(async()=>{
 await new Promise(r=>server.listen(0,'127.0.0.1',r));const base='http://127.0.0.1:'+server.address().port;
 for(const viewport of [{width:1440,height:900},{width:1280,height:800},{width:390,height:844}]){
  const browser=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_EXECUTABLE||undefined,args:JSON.parse(process.env.CHROMIUM_ARGS||'[]')});
  try{
   const context=await browser.newContext({viewport,reducedMotion:viewport.width===1440?'no-preference':'reduce',hasTouch:viewport.width<760,isMobile:viewport.width<760});
   const page=await context.newPage();if(out)await page.coverage.startJSCoverage({resetOnNavigation:false});
   const errors=[];page.on('pageerror',e=>errors.push(String(e)));
   await page.route('**/*',route=>route.request().url().startsWith(base+'/')?route.continue():route.abort());
   await page.goto(base+'/index.html');await page.waitForSelector('.cube-ready');await page.waitForSelector('#portfolio-terminal[data-terminal-mounted=true]',{state:'attached'});
   assert.equal(await page.title(),'CK Cameron Media, LLC');
   assert.equal(await page.locator('.company-brand img').getAttribute('alt'),'CK Cameron Media, LLC');
   assert.equal(await page.locator('.company-brand').innerText(),'');
   assert.equal(await page.locator('#motion-toggle').count(),0);
   const logo=await page.locator('.company-brand img').evaluate(img=>({loaded:img.complete&&img.naturalWidth>0,fit:getComputedStyle(img).objectFit,rect:img.getBoundingClientRect().toJSON(),parent:img.closest('.company-header').getBoundingClientRect().toJSON()}));
   assert.ok(logo.loaded&&logo.fit==='contain'&&logo.rect.left>=logo.parent.left&&logo.rect.right<=logo.parent.right&&logo.rect.top+logo.rect.height*201/724>=logo.parent.top&&logo.rect.top+logo.rect.height*528/724<=logo.parent.bottom,'complete logo fits header');
   assert.equal(await page.locator('#portfolio-terminal').count(),1);
   assert.doesNotMatch(await page.locator('#portfolio-terminal').innerText(),/inspect|diagnostics|simulated shell/i);
   assert.equal(await page.locator('#portfolio-cube').getAttribute('data-active-face'),'profile');
   assert.equal(await page.locator('.pt-badge').textContent(),'ZSH / DISCONNECTED');
   assert.match(await page.locator('#cube-face-profile').innerText(),/Latest public activity/);
   assert.match(await page.locator('#cube-face-profile').innerText(),/personal public calendar/i);
   assert.equal(await page.locator('#profile-activity .feed-row[data-source="GitHub"]').count(),0);
   assert.equal(await page.locator('#development-activity .feed-row:not([data-source="GitHub"])').count(),0);
   assert.ok(await page.locator('#development-activity .feed-row[data-source="GitHub"]').count()>0);
   assert.equal(await page.locator('#cube-face-profile a[href="https://github.com/ckcameron"]').count(),1);
   assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),viewport.width,'horizontal overflow');
   if(viewport.width===1440)await page.waitForTimeout(750);
   const initial=await page.locator('.cube-object').evaluate(e=>getComputedStyle(e).transform);
   if(viewport.width===1440)assert.match(initial,/matrix3d/);
   if(out)await page.screenshot({path:path.join(out,'cube-landing-'+viewport.width+'.png')});
   const select=async key=>{await page.locator('.cube-select[data-face-target='+key+']').click();assert.equal(await page.locator('#portfolio-cube').getAttribute('data-active-face'),key);await page.locator('#cube-face-'+key).waitFor({state:'visible'});};
   await select('home');await page.getByRole('button',{name:'Stop Zsh',exact:true}).waitFor();
   if(viewport.width===1440){await page.waitForTimeout(750);assert.notEqual(await page.locator('.cube-object').evaluate(e=>getComputedStyle(e).transform),initial);}
   await select('profile');
   assert.equal(await page.locator('#cube-face-home').evaluate(e=>e.inert),true);
   assert.equal(await page.locator('#cube-face-profile').evaluate(e=>e.inert),false);
   assert.match(await page.locator('#cube-face-profile').innerText(),/CK Cameron/);
   assert.equal(await page.locator('.cube-select[data-face-target=profile]').innerText(),'CK Cameron');
   const portrait=await page.locator('#cube-face-profile .profile-json .portrait').evaluate(img=>({width:img.offsetWidth,height:img.offsetHeight,natural:img.naturalWidth}));
   assert.equal(portrait.natural,460);assert.equal(portrait.width,portrait.height);assert.ok(portrait.width<=460);if(viewport.width>=760)assert.equal(portrait.width,460);
   assert.equal(await page.locator('.brand-ascii').getAttribute('aria-hidden'),'true');
   if(out)await page.screenshot({path:path.join(out,'cube-profile-'+viewport.width+'.png')});
   await select('community');await page.locator('#cube-face-community').getByRole('link',{name:'CommonWealth Collective',exact:true}).first().click();
   await page.waitForURL('**/commonwealth.html');await page.locator('.cube-detail[data-page="commonwealth.html"] h1').waitFor();
   await select('personal');assert.match(await page.locator('#cube-face-personal').innerText(),/Values and worldview/);
   await page.getByRole('navigation',{name:'Additional sections'}).getByRole('link',{name:'Services Offered'}).click();
   await page.waitForURL('**/services.html');await page.locator('.cube-detail[data-page="services.html"] h1').waitFor();assert.match(await page.locator('.cube-detail[data-page="services.html"]').innerText(),/Engineering leadership consulting/);
   await select('software');assert.match(await page.locator('#cube-face-software').innerText(),/Infrastructure templates & scripting/);assert.match(await page.locator('#cube-face-software').innerText(),/Languages I write in/);
   await select('career');
   const resumes=page.locator('#resume-downloads a[download][type="application/pdf"]');
   assert.equal(await resumes.count(),4);
   if(viewport.width===1440){
    const manifest=JSON.parse(fs.readFileSync(path.resolve(root,'../data/resumes.json'),'utf8'));
    for(const r of manifest){const response=await page.request.get(base+'/'+r.path);assert.equal(response.status(),200);assert.equal(response.headers()['content-type'],'application/pdf');assert.equal(require('node:crypto').createHash('sha256').update(await response.body()).digest('hex'),r.sha256);}
   }
   await page.locator('#cube-face-career').getByRole('link',{name:'View role & accomplishments →',exact:true}).first().click();
   await page.waitForURL('**/career-graymatter.html');await page.locator('.cube-detail[data-page="career-graymatter.html"] h1').waitFor();
   assert.equal(await page.locator('#portfolio-terminal').count(),1);
   await page.goBack();await page.waitForURL('**/index.html#face=career');await page.locator('#cube-face-career .cube-overview').waitFor();
   await select('software');await page.keyboard.press('ArrowRight');assert.equal(await page.locator('#portfolio-cube').getAttribute('data-active-face'),'career');
   await select('home');await page.getByRole('button',{name:'Stop Zsh',exact:true}).waitFor();
   await page.getByRole('button',{name:'Stop Zsh',exact:true}).click();await select('profile');await select('home');
   await page.getByRole('button',{name:'Start Zsh',exact:true}).waitFor();
   // A legitimate direct deep link renders its content on its correct face.
   await page.goto(base+'/about.html#connect');await page.waitForSelector('.cube-ready');assert.equal(await page.locator('#portfolio-cube').getAttribute('data-active-face'),'personal');await page.locator('#cube-face-personal #connect').waitFor();assert.equal(await page.locator('.pt-badge').textContent(),'ZSH / DISCONNECTED');
   await select('home');await page.getByRole('button',{name:'Stop Zsh',exact:true}).waitFor();
   await page.goto(base+'/terminal.html');await page.waitForSelector('.cube-ready');assert.equal(await page.locator('#portfolio-cube').getAttribute('data-active-face'),'home');
   await page.getByRole('button',{name:'Stop Zsh',exact:true}).waitFor();
   if(viewport.width===1440){await page.emulateMedia({reducedMotion:'reduce'});assert.equal(await page.locator('.cube-object').evaluate(e=>getComputedStyle(e).transform),'none');}
   assert.deepEqual(errors,[],'browser errors');
   if(out){
    const coverage=(await page.coverage.stopJSCoverage()).filter(entry=>entry.url.startsWith(base+'/assets/'));
    const summary=coverage.filter(e=>typeof e.source==='string').map(({url,source,functions})=>{
      const ranges=functions.flatMap(f=>f.ranges),offsets=[...new Set([0,source.length,...ranges.flatMap(r=>[r.startOffset,r.endOffset])])].sort((a,b)=>a-b);let executedCharacters=0;
      for(let i=1;i<offsets.length;i++){const a=offsets[i-1],b=offsets[i];const inner=ranges.filter(r=>r.startOffset<=a&&r.endOffset>=b).sort((x,y)=>(x.endOffset-x.startOffset)-(y.endOffset-y.startOffset))[0];if(inner&&inner.count>0)executedCharacters+=b-a;}
      return {script:new URL(url).pathname,sourceCharacters:source.length,executedCharacters};
    });assert.ok(summary.length);fs.writeFileSync(path.join(out,'js-browser-coverage-'+viewport.width+'.json'),JSON.stringify(summary,null,2));
   }
   console.log('Integrated cube, navigation and native-only entry passed',viewport);
  }finally{await browser.close();}
 }
})().catch(e=>{console.error(e);process.exitCode=1}).finally(()=>server.close());
