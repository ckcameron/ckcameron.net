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
   const logo=await page.locator('.company-brand img').evaluate(img=>({loaded:img.complete&&img.naturalWidth>0,fit:getComputedStyle(img).objectFit,filter:getComputedStyle(img).filter,rect:img.getBoundingClientRect().toJSON(),parent:img.closest('.company-header').getBoundingClientRect().toJSON()}));
   assert.match(logo.filter,/ck-cameron-blue\.svg#gradient/);
   assert.ok(logo.loaded&&logo.fit==='contain'&&logo.rect.left>=logo.parent.left&&logo.rect.right<=logo.parent.right&&logo.rect.top+logo.rect.height*201/724>=logo.parent.top&&logo.rect.top+logo.rect.height*528/724<=logo.parent.bottom,'complete logo fits header');
   assert.equal(await page.locator('#portfolio-terminal').count(),1);
   assert.equal(await page.locator('.terminal-identity').count(),0,'profile is native MOTD, never a separate card');
   assert.equal(await page.locator('.pt-hint:not(.pt-sr-only)').count(),0,'no explanatory footer steals terminal space');
   assert.equal(await page.locator('.cube-controls').getByRole('link',{name:'Services Offered'}).count(),1);
   assert.equal(await page.locator('.cube-controls').getByRole('link',{name:'Terminal',exact:true}).count(),0);
   assert.equal(await page.locator('.cube-controls').getByRole('link',{name:'CommonWealth Collective'}).count(),0);
   assert.equal(await page.locator('.face-visual').count(),3);
   assert.doesNotMatch(await page.locator('#portfolio-terminal').innerText(),/inspect|diagnostics|simulated shell/i);
   assert.equal(await page.locator('#portfolio-cube').getAttribute('data-active-face'),'profile');
   await page.getByRole('button',{name:'Stop Zsh',exact:true}).waitFor();
   assert.equal(await page.locator('#cube-face-profile #portfolio-terminal').count(),1);
   assert.equal(await page.locator('#development-activity').count(),0);
   assert.equal(await page.locator('#nav-menu-software a[href="software-repositories.html"]').count(),1);
   assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),viewport.width,'horizontal overflow');
   if(viewport.width===1440)await page.waitForTimeout(750);
   const faceMatrix=()=>page.locator('#cube-face-profile').evaluate(e=>getComputedStyle(e).transform);
   const initial=await faceMatrix();
   if(viewport.width===1440){assert.match(initial,/matrix3d/);assert.equal(await page.locator('#cube-face-career .cube-face-body').evaluate(e=>getComputedStyle(e).visibility),'hidden');}
   if(out)await page.screenshot({path:path.join(out,'cube-landing-'+viewport.width+'.png')});
   const select=async key=>{await page.locator('.cube-select[data-face-target='+key+']').click();assert.equal(await page.locator('#portfolio-cube').getAttribute('data-active-face'),key);await page.locator('#cube-face-'+key).waitFor({state:'visible'});};
   // Exact top-level disclosure links work by hover on desktop and tap
   // on mobile; keyboard disclosure and Escape are independent of hovering.
   const devItem=page.locator('.cube-nav-item').filter({has:page.locator('.cube-select[data-face-target=software]')});
   if(viewport.width>=760){await devItem.hover();await devItem.locator('.cube-dropdown').waitFor();}
   else{await devItem.getByRole('button',{name:'Show Development pages'}).click();await devItem.locator('.cube-dropdown').waitFor();}
   assert.ok(await devItem.locator('.cube-dropdown a[href="software-repositories.html"]').count());assert.equal(await devItem.locator('.cube-dropdown a[href="software-kagi.html"]').count(),0);
   if(out)await page.screenshot({path:path.join(out,'dropdown-'+viewport.width+'.png')});
   await devItem.getByRole('button',{name:'Show Development pages'}).focus();await page.keyboard.press('Escape');
   await devItem.locator('.cube-dropdown').waitFor({state:'hidden'});
   await devItem.getByRole('button',{name:'Show Development pages'}).press('Enter');await devItem.locator('.cube-dropdown').waitFor();await page.keyboard.press('Escape');
   const map=page.locator('#site-map-drawer'),toggle=page.getByRole('button',{name:'Site map / guest files'});
   await toggle.click();await map.waitFor();await map.getByText('Development/',{exact:true}).waitFor();
   const development=map.locator('details.map-directory').filter({has:page.getByText('Development/',{exact:true})}).first();
   await development.locator('summary').first().click();await development.getByText('Repositories/',{exact:true}).waitFor();
   await development.getByRole('button',{name:'Copy cd command for /home/ckguest/Development',exact:true}).click();
   await page.locator('#site-map-feedback').waitFor();assert.match(await page.locator('#site-map-feedback').innerText(),/cd -- '\/home\/ckguest\/Development'/);
   const repoRoot=map.locator('details.map-directory').filter({has:page.getByText('repos/',{exact:true})}).first();await repoRoot.locator('summary').first().click();
   const kagi=repoRoot.locator('details.map-directory').filter({has:page.getByText('kagi-object-store/',{exact:true})}).first();await kagi.locator('summary').first().click();await kagi.getByText('Cargo.toml',{exact:true}).waitFor();
   assert.ok(await map.locator('details').count()<200,'lazy tree did not eagerly materialize all files');
   if(out)await page.screenshot({path:path.join(out,'sitemap-'+viewport.width+'.png')});
   await page.getByRole('button',{name:'Close site map'}).click();await map.waitFor({state:'hidden'});
   await toggle.click();await map.waitFor();await development.getByRole('link',{name:'Open page ↗'}).first().click();await page.waitForURL('**/software.html');await map.waitFor({state:'hidden'});
   await select('profile');

   await select('profile');await page.getByRole('button',{name:'Stop Zsh',exact:true}).waitFor();
   const mark=await page.locator('.terminal-brand-ascii').evaluate(el=>({hidden:el.getAttribute('aria-hidden'),visible:getComputedStyle(el).opacity,rect:el.getBoundingClientRect().toJSON(),term:document.querySelector('#portfolio-terminal').getBoundingClientRect().toJSON(),bg:getComputedStyle(document.querySelector('#portfolio-terminal')).backgroundColor}));
   assert.equal(mark.hidden,'true');assert.ok(Number(mark.visible)>.4);assert.match(mark.bg,/rgba/);assert.ok(mark.rect.right>mark.term.left&&mark.rect.left<mark.term.right&&mark.rect.bottom>mark.term.top&&mark.rect.top<mark.term.bottom);
   if(viewport.width===1440){await page.waitForTimeout(750);assert.equal(await faceMatrix(),initial);}
   if(out)await page.screenshot({path:path.join(out,'cube-terminal-'+viewport.width+'.png')});
   await select('profile');
   assert.equal(await page.locator('#cube-face-home').evaluate(e=>e.inert),true);
   assert.equal(await page.locator('#cube-face-profile').evaluate(e=>e.inert),false);
   assert.match(await page.locator('#cube-face-profile').innerText(),/CK Cameron/);
   assert.equal(await page.locator('.cube-select[data-face-target=profile]').innerText(),'CK Cameron');
   await page.getByRole('link',{name:'Accessible profile',exact:true}).click();await page.waitForURL('**/profile.html');await page.locator('#profile-activity').waitFor();
   assert.ok(await page.locator('#profile-activity .feed-row[data-source="GitHub"]').count()>0);
   assert.equal(await page.locator('#profile-activity .feed-row[data-source="Substack"]').count(),0);
   const workbench=page.locator('.calendar-workbench'),day=await page.locator('#profile-activity .feed-row[data-date]').first().getAttribute('data-date');
   const dateButton=workbench.locator('button[data-day="'+day+'"]');
   await dateButton.click();assert.equal(await dateButton.getAttribute('aria-pressed'),'true');
   assert.ok(await workbench.locator('#profile-activity .feed-row:not([hidden])').count()>0);
   assert.equal(await workbench.locator('#profile-activity .feed-row:not([hidden]):not([data-date="'+day+'"])').count(),0);
   assert.match(await workbench.locator('[data-calendar-empty]').innerText(),/not configured/);
   await workbench.getByRole('button',{name:'Next month'}).click();assert.notEqual(await workbench.locator('[data-month-title]').innerText(),'December 2026');
   assert.equal(await workbench.locator('#profile-activity .feed-row:not([hidden])').count(),0);
   await workbench.getByRole('button',{name:'Previous month'}).click();
   await workbench.locator('button[data-day]').first().focus();await page.keyboard.press('ArrowRight');
   assert.equal(await page.locator('button[data-day]').nth(1).evaluate(e=>e===document.activeElement),true);
   await workbench.locator('[data-month-all]').click();
   if(out)await page.screenshot({path:path.join(out,'calendar-'+viewport.width+'.png')});

   assert.match(await page.locator('#cube-face-profile').innerText(),/personal public calendar/i);
   assert.ok(await page.locator('img[src$="ck-cameron-media.png"]').count()>0);
   for(const mark of await page.locator('img[src$="ck-cameron-media.png"]').all())assert.match(await mark.evaluate(img=>getComputedStyle(img).filter),/ck-cameron-blue\.svg#gradient/);

   const portrait=await page.locator('#cube-face-profile .profile-json .portrait').evaluate(img=>({width:img.offsetWidth,height:img.offsetHeight,natural:img.naturalWidth}));
   assert.equal(portrait.natural,460);assert.equal(portrait.width,portrait.height);assert.ok(portrait.width<=307);if(viewport.width>=760)assert.equal(portrait.width,307);
   assert.equal(await page.locator('.brand-ascii').getAttribute('aria-hidden'),'true');
   if(out)await page.screenshot({path:path.join(out,'cube-profile-'+viewport.width+'.png')});
   await page.locator('#cube-face-profile').getByRole('link',{name:'Blog →',exact:true}).click();await page.waitForURL('**/blog.html');assert.match(await page.locator('.cube-detail[data-page="blog.html"]').innerText(),/Four role-focused resumes/);
   await select('community');await page.locator('#cube-face-community').getByRole('link',{name:'CommonWealth Collective',exact:true}).first().click();
   await page.waitForURL('**/commonwealth.html');await page.locator('.cube-detail[data-page="commonwealth.html"] h1').waitFor();
   await select('personal');const personal=await page.locator('#cube-face-personal').innerText();assert.match(personal,/Meet the household/);assert.doesNotMatch(personal,/Values and worldview|More than the job title|Connect and explore|OpenPGP|Indie hipster shit/);assert.doesNotMatch(await page.locator('#cube-face-community').textContent(),/Anti-fascist organizing/);
   await page.getByRole('navigation',{name:'Choose a cube face'}).getByRole('link',{name:'Services Offered'}).click();
   await page.waitForURL('**/services.html');await page.waitForFunction(()=>document.querySelector('.cube-select[data-face-target="home"]').getAttribute('aria-current')==='true');assert.match(await page.locator('#cube-face-home').innerText(),/Engineering leadership consulting/);assert.match(await page.locator('#cube-face-home').innerText(),/Enterprise cloud and systems architecture/);
   await select('software');assert.match(await page.locator('#cube-face-software').innerText(),/Templates/);assert.match(await page.locator('#cube-face-software').innerText(),/Diagrams/);assert.match(await page.locator('#cube-face-software').innerText(),/kagi-demo up/);assert.match(await page.locator('#cube-face-software').innerText(),/Languages I write in/);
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
   await select('profile');await page.getByRole('button',{name:'Stop Zsh',exact:true}).waitFor();
   await page.getByRole('button',{name:'Stop Zsh',exact:true}).click();await select('home');await select('profile');
   await page.getByRole('button',{name:'Start Zsh',exact:true}).waitFor();
   // A legitimate direct deep link renders its content on its correct face.
   await page.goto(base+'/about.html#interests');await page.waitForSelector('.cube-ready');assert.equal(await page.locator('#portfolio-cube').getAttribute('data-active-face'),'personal');await page.locator('#cube-face-personal #interests').waitFor();assert.equal(await page.locator('.pt-badge').textContent(),'ZSH / DISCONNECTED');
   await select('profile');await page.getByRole('button',{name:'Stop Zsh',exact:true}).waitFor();
   await page.goto(base+'/terminal.html');await page.waitForSelector('.cube-ready');assert.equal(await page.locator('#portfolio-cube').getAttribute('data-active-face'),'profile');
   await page.getByRole('button',{name:'Stop Zsh',exact:true}).waitFor();
   if(viewport.width===1440){await page.emulateMedia({reducedMotion:'reduce'});assert.equal(await faceMatrix(),'none');}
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
