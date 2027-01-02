/* Real WebKit engine with an iPhone viewport/UA. This is not iOS hardware.
 * Test old worker CSP rejection, then exact corrected path-specific policy,
 * native Zsh boot and actual touch/keyboard input. Never invoke remote Kagi. */
const assert=require('node:assert/strict');
const {webkit,devices}=require('playwright-core');
const {assertKagiLaunchLayout}=require('./kagi_launch_layout.cjs');
const current=process.env.TEST_WEBKIT_URL||'http://127.0.0.1:8912/index.html';
const legacy=process.env.TEST_WEBKIT_LEGACY_URL||'http://127.0.0.1:8913/index.html';
(async()=>{
 const browser=await webkit.launch({headless:true});
 try{
  const opts={...devices['iPhone 13'],reducedMotion:'reduce',timezoneId:'Asia/Kathmandu'};
  const old=await browser.newPage(opts),oldErrors=[];
  old.on('console',m=>{if(m.type()==='error')oldErrors.push(m.text());});
  old.on('pageerror',e=>oldErrors.push(e.message));
  await old.goto(legacy,{waitUntil:'domcontentloaded'});
  await old.getByRole('button',{name:'Start Zsh'}).waitFor({timeout:30000});
  // WebKit enforces worker-src for transitive static module imports.
  for(let i=0;i<100&&!oldErrors.some(s=>/worker-src/.test(s)&&/assets\/zsh\/(v86|client)\.js/.test(s));i++)await old.waitForTimeout(100);
  assert.ok(oldErrors.some(s=>/worker-src/.test(s)&&/assets\/zsh\/(v86|client)\.js/.test(s)),
            'old blob-only worker policy must reproduce WebKit import rejection: '+oldErrors.join(' | '));
  assert.equal(await old.getByText('REAL ZSH / OFFLINE VM',{exact:true}).count(),0);
  await old.getByText(/Guest emulator failed to load|Zsh boot timed out|Zsh could not start|Zsh unavailable/).last().waitFor({timeout:185000});
  await old.locator('.pt-guest-loading').waitFor({state:'hidden'});
  await old.getByRole('button',{name:'Start Zsh'}).waitFor({state:'visible'});
  // A failed VM must not turn top-level navigation into a dead control.
  await old.locator('.cube-select[data-face-target=career]').tap();
  await old.waitForURL('**/career.html?view=page');
  await old.waitForFunction(()=>document.querySelector('#portfolio-cube').dataset.activeFace==='career');
  assert.equal(await old.locator('.terminal-primary').count(),0);
  await old.close();
  console.log('Verified legacy worker-src blob: fails WebKit module imports');

  const page=await browser.newPage(opts),errors=[],external=[],origin=new URL(current).origin;
  page.on('console',m=>{if(m.type()==='error'&&/worker-src|WebAssembly|module script|Content Security Policy/.test(m.text()))errors.push(m.text());});
  page.on('pageerror',e=>errors.push(e.message));
  page.on('request',r=>{if(!r.url().startsWith(origin+'/')&&!r.url().startsWith('blob:'+origin+'/'))external.push(r.url());});
  await page.goto(current,{waitUntil:'domcontentloaded'});
  const loading=page.locator('.pt-guest-loading');await loading.waitFor({state:'visible'});
  assert.match(await loading.innerText(),/Loading Zsh guest/);
  assert.equal(await loading.locator('.pt-guest-spinner').evaluate(el=>getComputedStyle(el).animationName),'none','reduced motion retains loading text without spin');
  const log=page.locator('#portfolio-terminal-log'),input=page.locator('#portfolio-command');
  const tapVisibleLog=async()=>{
   await log.evaluate(el=>el.scrollIntoView({block:'start',inline:'nearest'}));
   const point=await log.evaluate(el=>{
    const r=el.getBoundingClientRect(),left=Math.max(1,r.left),right=Math.min(innerWidth-1,r.right),top=Math.max(1,r.top),bottom=Math.min(innerHeight-1,r.bottom);
    const points=[.5,.2,.8].flatMap(fx=>[.5,.2,.8].map(fy=>{const x=left+(right-left)*fx,y=top+(bottom-top)*fy,target=document.elementFromPoint(x,y);return {x,y,hit:el.contains(target),interactive:!!target?.closest('a,button,input,textarea,select')};}));
    return points.find(p=>p.hit&&!p.interactive)||null;
   });
   assert.ok(point,'visible touch terminal hit target');await page.touchscreen.tap(point.x,point.y);
  };

  try{
   await page.getByText('REAL ZSH / OFFLINE VM',{exact:true}).waitFor({timeout:485000});
   assert.equal(await input.evaluate(e=>e.disabled),false);
   await loading.waitFor({state:'hidden'});
   await page.waitForSelector('#portfolio-terminal[data-terminal-font=meslo]',{timeout:60000});
   const fonts=await log.evaluate(el=>({family:getComputedStyle(el).fontFamily,faces:[...document.fonts].filter(f=>f.family.includes('MesloLGS NF')).map(f=>f.status)}));assert.match(fonts.family,/MesloLGS NF/);assert.deepEqual(fonts.faces,['loaded','loaded']);
   assert.equal(await input.evaluate(e=>document.activeElement===e),false,'touch guest does not asynchronously summon keyboard');
   await tapVisibleLog();
   assert.equal(await input.evaluate(e=>document.activeElement===e),true,'trusted touch focuses actual native capture');
   await page.waitForFunction(()=>{const c=document.querySelector('.pt-native-row .pt-native-caret');if(!c)return false;let prefix='';for(let n=c.previousSibling;n;n=n.previousSibling)prefix=n.textContent+prefix;return prefix.trimEnd().endsWith('❯')},{},{timeout:60000});
   await page.keyboard.type('echo WEBKIT_NATIVE_OK',{delay:30});
   await page.waitForFunction(()=>{const c=document.querySelector('.pt-native-row .pt-native-caret');if(!c)return false;let prefix='';for(let n=c.previousSibling;n;n=n.previousSibling)prefix=n.textContent+prefix;return prefix.trimEnd().endsWith('echo WEBKIT_NATIVE_OK')},{},{timeout:60000});
   await page.keyboard.press('Enter');
   await page.waitForFunction(()=>Array.from(document.querySelectorAll('.pt-native-row')).some(el=>el.textContent.trim()==='WEBKIT_NATIVE_OK'),{},{timeout:60000});
   assert.ok((await log.innerText()).includes('(he/him/his)'));
   await page.waitForFunction(()=>{const images=document.querySelectorAll('#portfolio-terminal-log .pt-native-portrait img');return images.length===1&&images[0].complete&&images[0].naturalWidth===460&&images[0].naturalHeight===460&&images[0].src.endsWith('/assets/brands/ck.jpg')&&parseFloat(getComputedStyle(images[0]).width)<=184.6&&Math.abs(parseFloat(getComputedStyle(images[0]).width)-parseFloat(getComputedStyle(images[0]).height))<0.1&&images[0].nextElementSibling?.textContent==='CK Cameron'},{},{timeout:60000});
   assert.equal(await page.locator('.terminal-identity').count(),0);
   assert.equal(await log.locator('.pt-native-portrait + .pt-native-row').innerText(),'(he/him/his)');
   const nativeReady=()=>page.waitForFunction(()=>{const c=document.querySelector('.pt-native-row .pt-native-caret');if(!c)return false;let prefix='';for(let n=c.previousSibling;n;n=n.previousSibling)prefix=n.textContent+prefix;return prefix.trimEnd().endsWith('❯')},{},{timeout:60000});
   const nativeCommand=async(line,result)=>{await nativeReady();await page.keyboard.type(line,{delay:25});await page.waitForFunction(v=>{const c=document.querySelector('.pt-native-row .pt-native-caret');if(!c)return false;let prefix='';for(let n=c.previousSibling;n;n=n.previousSibling)prefix=n.textContent+prefix;return prefix.trimEnd().endsWith(v)},line,{timeout:60000});await page.keyboard.press('Enter');await page.waitForFunction(v=>[...document.querySelectorAll('.pt-native-row')].some(e=>e.textContent.trim()===v),result,{timeout:60000});};
   await nativeReady();await page.keyboard.type('kagi-demo up',{delay:25});
   await page.waitForFunction(()=>{const c=document.querySelector('.pt-native-row .pt-native-caret');if(!c)return false;let prefix='';for(let n=c.previousSibling;n;n=n.previousSibling)prefix=n.textContent+prefix;return prefix.trimEnd().endsWith('kagi-demo up')},{},{timeout:60000});
   await page.keyboard.press('Enter');
   const launchButton=page.getByRole('button',{name:'Run browser action: kagi live start',exact:true});
   await launchButton.waitFor();
   await assertKagiLaunchLayout(launchButton,origin);
   // Inspect the real touch layout but do not admit a cloud session.
   await nativeReady();await tapVisibleLog();
   await nativeCommand('stty size','34 160');
   await nativeCommand('date +%z','+0545');
   await nativeCommand('whoami','ckguest');await nativeCommand('pwd','/home/ckguest');
   await nativeCommand('test -d ~/Career && test ! -L ~/Career && echo HOME_DIRECTORY','HOME_DIRECTORY');
   assert.doesNotMatch(await log.innerText(),/prompt_vcs:\d+:.*function.*not found/i);
   await nativeReady();await page.keyboard.type('cd ~/kagi-object-store',{delay:25});
   await page.waitForFunction(()=>{const c=document.querySelector('.pt-native-row .pt-native-caret');if(!c)return false;let prefix='';for(let n=c.previousSibling;n;n=n.previousSibling)prefix=n.textContent+prefix;return prefix.trimEnd().endsWith('cd ~/kagi-object-store')},{},{timeout:60000});await page.keyboard.press('Enter');
   await page.waitForFunction(()=>{const c=document.querySelector('.pt-native-row .pt-native-caret');const row=c?.closest('.pt-native-row')?.previousElementSibling;return row?.textContent.includes('main')&&row.textContent.includes('kagi-object-store')},{},{timeout:60000});
   await nativeCommand('cd ~; echo VCS_OK','VCS_OK');await nativeReady();
   assert.doesNotMatch(await log.innerText(),/prompt_vcs:\d+:.*function.*not found/i);
   await nativeCommand('printf "%0160d\\n" 0','0'.repeat(160));
   assert.ok(await log.evaluate(e=>e.scrollWidth>e.clientWidth),'mobile preserves native wide lines in horizontal scrollback');
   await nativeReady();
   await page.keyboard.type('clear',{delay:35});await page.keyboard.press('Enter');
   await page.waitForFunction(()=>document.querySelector('#portfolio-terminal-log').textContent.includes('(he/him/his)')&&!document.querySelector('#portfolio-terminal-log').textContent.includes('WEBKIT_NATIVE_OK'),{},{timeout:60000});
   await page.waitForFunction(()=>{const images=document.querySelectorAll('#portfolio-terminal-log .pt-native-portrait img');return images.length===1&&images[0].complete&&images[0].naturalWidth===460&&images[0].naturalHeight===460&&images[0].src.endsWith('/assets/brands/ck.jpg')&&parseFloat(getComputedStyle(images[0]).width)<=184.6&&Math.abs(parseFloat(getComputedStyle(images[0]).width)-parseFloat(getComputedStyle(images[0]).height))<0.1&&images[0].nextElementSibling?.textContent==='CK Cameron'},{},{timeout:60000});
   await page.waitForFunction(()=>{const c=document.querySelector('.pt-native-row .pt-native-caret');if(!c)return false;let prefix='';for(let n=c.previousSibling;n;n=n.previousSibling)prefix=n.textContent+prefix;return prefix.trimEnd().endsWith('❯')},{},{timeout:60000});
   // Seven approved MOTD links now include both owner-provided OpenPGP keys.
   await page.waitForFunction(()=>document.querySelectorAll('#portfolio-terminal-log a.pt-native-public-link').length===7,{},{timeout:60000});
   assert.equal(await log.locator('a.pt-native-public-link').count(),7);
   assert.equal(await log.locator('.pt-native-row').filter({hasText:/^GPG keygrip/}).locator('a.pt-native-public-link').getAttribute('href'),'https://www.ckcameron.net/assets/ck-cameron-public.asc');
   assert.equal(await log.locator('.pt-native-row').filter({hasText:/^Post-quantum OpenPGP key ID/}).locator('a.pt-native-public-link').getAttribute('href'),'https://www.ckcameron.net/assets/ck-cameron-pq-public.asc');
   assert.doesNotMatch(await log.innerText(),/Public profile \/ original portrait/);
   assert.deepEqual(await log.locator('.pt-native-row').evaluateAll(rows=>rows.filter(r=>r.querySelectorAll('a.pt-native-public-link').length>1).map(r=>({count:r.querySelectorAll('a.pt-native-public-link').length,whiteSpace:getComputedStyle(r).whiteSpace,rects:[...r.querySelectorAll('a.pt-native-public-link')].map(a=>a.getClientRects().length)}))),[{count:2,whiteSpace:'pre',rects:[1,1]},{count:3,whiteSpace:'pre',rects:[1,1,1]}]);
   // A shared 34-row guest must retain the same visible viewport even when
   // the actual native terminal moves among face-specific DOM containers.
   const dimensions=async label=>{
    await nativeCommand('stty size','34 160');
    const d=await log.evaluate(el=>({height:el.clientHeight,rowHeight:parseFloat(getComputedStyle(el.querySelector('.pt-native-row')).lineHeight)}));
    assert.ok(d.height>=34*d.rowHeight&&d.height<37*d.rowHeight,label+' must expose the compact 34-row terminal viewport: '+JSON.stringify(d));
   };
   for(const face of ['home','software','career','community','personal','profile']){
    await page.locator('.cube-select[data-face-target='+face+']').tap();
    await page.waitForFunction(f=>document.querySelector('#portfolio-cube').dataset.activeFace===f,face,{timeout:60000});
    await nativeReady();await tapVisibleLog();await dimensions(face);
   }
   const careerMenu=page.getByRole('button',{name:'Show Career pages'});
   for(const [href,label,output] of [
    ['career-graymatter.html','GrayMatter Robotics','Sr. Staff Engineer'],
    ['career-aws.html','Amazon Web Services','Cloud Infrastructure Architect'],
    ['career-scality.html','Scality','Senior Systems Reliability Engineer'],
    ['career-cloudmark.html','Cloudmark','Senior Linux Systems Engineer'],
    ['achievements.html','Leadership and Accomplishments','Selected major accomplishments']
   ]){
    if(await careerMenu.getAttribute('aria-expanded')!=='true')await careerMenu.tap();
    const dropdown=page.locator('#nav-menu-career');
    await dropdown.waitFor({state:'visible'});
    // A touch-induced blur may omit relatedTarget; the menu must survive until click.
    await dropdown.locator('a').first().evaluate(a=>a.dispatchEvent(new FocusEvent('focusout',{bubbles:true,relatedTarget:null})));
    await dropdown.getByRole('link',{name:label,exact:true}).tap();
    await page.waitForURL('**/'+href,{timeout:90000});
    await page.waitForFunction(value=>document.querySelector('#portfolio-terminal-log').textContent.includes(value),output,{timeout:90000});
    await nativeReady();
   }
   for(const [key,button,href,label,output] of [
    ['software','Show Development pages','software-kagi-demo.html','Kagi demo','FEATURED: Kagi Object Store'],
    ['community','Show Activism pages','commonwealth.html','CommonWealth Collective','Building a community-centered volunteer organization'],
    ['personal','Show Personal pages','personal-interests.html','Interests and Hobbies','Carnivorous plants'],
    ['home','Show Services Offered pages','services.html#service-engineering-consultation','Engineering consultation','Technical direction and independent judgment']
   ]){
    const toggle=page.getByRole('button',{name:button});
    if(await toggle.getAttribute('aria-expanded')!=='true')await toggle.tap();
    await page.locator('#nav-menu-'+key).getByRole('link',{name:label,exact:true}).tap();
    await page.waitForURL('**/'+href,{timeout:90000});
    await page.waitForFunction(value=>document.querySelector('#portfolio-terminal-log').textContent.includes(value),output,{timeout:90000});
    await nativeReady();
   }
   const profileMenu=page.getByRole('button',{name:'Show CK Cameron pages'});
   if(await profileMenu.getAttribute('aria-expanded')!=='true')await profileMenu.tap();
   await page.locator('#nav-menu-profile').getByRole('link',{name:'Calendar',exact:true}).tap();
   await page.waitForURL('**/profile.html#profile-calendar');await nativeReady();await tapVisibleLog();await dimensions('calendar');
   // Actual touch-native locale choice retains the same guest and Pacific
   // calendar; Japanese native output uses real Unicode, not fake DOM text.
   await page.locator('[data-portfolio-language=ja]').tap();
   await page.waitForFunction(()=>document.querySelector('#portfolio-terminal').dataset.guestLanguage==='ja'&&document.querySelector('#portfolio-terminal-log').textContent.includes('CK Cameron / カレンダー'),{},{timeout:90000});
   assert.match(await log.innerText(),/America\/Los_Angeles/);assert.equal(await log.getAttribute('lang'),'ja');
   await nativeReady();await tapVisibleLog();await nativeCommand('echo WEBKIT_LOCALE_RAW','WEBKIT_LOCALE_RAW');
   await page.locator('[data-portfolio-language=en]').tap();
   await page.waitForFunction(()=>document.querySelector('#portfolio-terminal').dataset.guestLanguage==='en'&&document.querySelector('#portfolio-terminal-log').textContent.includes('CK Cameron / Calendar'),{},{timeout:90000});await nativeReady();


   assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
   if(process.env.HUD_SCREENSHOTS)await page.screenshot({path:process.env.HUD_SCREENSHOTS+'/webkit-native-mobile.png'});
   console.log('Real WebKit iPhone-emulated native Zsh boot, trusted touch and physical command passed');
  }catch(e){console.error('WebKit errors:',errors,'Guest:',await log.innerText());throw e;}
  await page.close();
  // Real desktop WebKit previously painted mirrored rear text or omitted side
  // faces altogether. Compose each face matrix independently, keeping all six
  // true geometric transforms and hiding only inactive surface contents.
  const desktop=await browser.newPage({viewport:{width:1440,height:900},reducedMotion:'no-preference'});
  await desktop.goto(new URL('/software.html',current).href,{waitUntil:'domcontentloaded'});
  const expected={software:'Development',career:'Career',community:'Activism',personal:'Personal',home:'Services Offered',profile:'CK Cameron'};
  await desktop.getByText('REAL ZSH / OFFLINE VM',{exact:true}).waitFor({timeout:485000});
  await desktop.waitForFunction(()=>document.querySelector('#portfolio-terminal-log').textContent.includes('My engineering interests'),{},{timeout:60000});
  for(const key of ['software','career','community','personal','home','profile']){
   if(key!=='software')await desktop.locator('.cube-select[data-face-target="'+key+'"]').click();
   await desktop.waitForFunction(k=>{const cube=document.querySelector('#portfolio-cube'),face=document.querySelector('#cube-face-'+k);return cube.dataset.activeFace===k&&face.getAnimations().every(a=>a.playState!=='running'&&a.playState!=='pending')&&face.getBoundingClientRect().width>=face.offsetWidth*.85&&face.getBoundingClientRect().height>=face.offsetHeight*.85},key,{timeout:15000});
   const active=desktop.locator('#cube-face-'+key);
   // Test the settled projected face, not a transient matrix or DOM flag.
   assert.match(await active.evaluate(e=>getComputedStyle(e).transform),/matrix3d/);
   assert.equal(await desktop.locator('.cube-object').evaluate(e=>getComputedStyle(e).transform),'none');
   assert.equal(await active.locator('.cube-face-body').evaluate(e=>getComputedStyle(e).visibility),'visible');
   assert.equal(await active.locator('.cube-face-heading').evaluate(e=>{const r=e.getBoundingClientRect(),hit=document.elementFromPoint((r.left+r.right)/2,(r.top+r.bottom)/2);return !!hit&&e.contains(hit)}),true,'active projected heading is actually hit-testable');
   for(const inactive of await desktop.locator('.cube-face[aria-hidden="true"]').all()){
    assert.match(await inactive.evaluate(e=>getComputedStyle(e).transform),/matrix3d/);
    assert.equal(await inactive.locator('.cube-face-body').evaluate(e=>getComputedStyle(e).visibility),'hidden');
   }
   assert.ok((await active.innerText()).includes(expected[key]));
   if(key==='profile'){
    await desktop.getByText('REAL ZSH / OFFLINE VM',{exact:true}).waitFor({timeout:485000});
    await desktop.waitForFunction(()=>{const img=document.querySelector('#portfolio-terminal-log .pt-native-portrait img');return document.querySelector('#portfolio-terminal-log').textContent.includes('(he/him/his)')&&img?.naturalWidth===460&&img.naturalHeight===460&&Math.abs(parseFloat(getComputedStyle(img).width)-184.5)<0.1&&Math.abs(parseFloat(getComputedStyle(img).width)-parseFloat(getComputedStyle(img).height))<0.1&&document.querySelector('#portfolio-terminal-log .pt-portrait-name')?.textContent==='CK Cameron'});
    const desktopLog=desktop.locator('#portfolio-terminal-log'),desktopInput=desktop.locator('#portfolio-command');
    let inspections=0;await desktop.route(new URL('/api/inspect',current).href,route=>{inspections++;return route.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ip:'203.0.113.7'})})});
    const desktopReady=()=>desktop.waitForFunction(()=>{const c=document.querySelector('.pt-native-row .pt-native-caret');if(!c)return false;let p='';for(let n=c.previousSibling;n;n=n.previousSibling)p=n.textContent+p;return p.trimEnd().endsWith('❯')},{},{timeout:60000});
    const desktopRun=async(line)=>{await desktopReady();await desktopInput.fill(line);await desktop.waitForFunction(v=>{const c=document.querySelector('.pt-native-row .pt-native-caret');if(!c)return false;let p='';for(let n=c.previousSibling;n;n=n.previousSibling)p=n.textContent+p;return p.trimEnd().endsWith(v)},line,{timeout:60000});await desktopInput.press('Enter')};
    await desktopRun('seq 1 400');await desktopLog.locator('.pt-native-row').filter({hasText:/^400$/}).waitFor({timeout:60000});
    await desktopRun('inspect');await desktopReady();const approval=desktop.getByRole('button',{name:'Run browser action: inspect',exact:true});await approval.waitFor();assert.equal(inspections,0);await approval.scrollIntoViewIfNeeded();
    const point=await approval.evaluate(el=>{const r=el.getBoundingClientRect(),y=(r.top+r.bottom)/2;return {x:(r.left+r.right)/2,y,hits:[.25,.5,.75].map(f=>el.contains(document.elementFromPoint(r.left+r.width*f,y)))}});
    assert.deepEqual(point.hits,[true,true,true],'WebKit genuine projected consent surface center and sides');
    await desktop.mouse.click(point.x,point.y);await desktopLog.getByText(/Public-facing connection IP \(CloudFront edge\): 203\.0\.113\.7/).waitFor();assert.equal(inspections,1);
    await desktopRun('clear');await desktop.waitForFunction(()=>document.querySelector('#portfolio-terminal-log .pt-native-portrait img')?.naturalWidth===460&&!document.querySelector('#portfolio-terminal-log').textContent.includes('LOCAL BROWSER DIAGNOSTICS'),{},{timeout:60000});
    await desktopLog.evaluate(e=>e.scrollTop=0);
   }
   if(process.env.HUD_SCREENSHOTS)await desktop.screenshot({path:process.env.HUD_SCREENSHOTS+'/webkit-cube-'+key+'.png'});
  }
  await desktop.emulateMedia({reducedMotion:'reduce'});
  assert.equal(await desktop.locator('#cube-face-profile').evaluate(e=>getComputedStyle(e).transform),'none');
  assert.equal(await desktop.locator('#cube-face-career').evaluate(e=>getComputedStyle(e).display),'none');
  await desktop.close();console.log('Real WebKit desktop all six composed 3D faces and reduced-motion fallback passed');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
