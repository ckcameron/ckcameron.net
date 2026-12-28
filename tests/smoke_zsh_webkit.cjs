/* Real WebKit engine with an iPhone viewport/UA. This is not iOS hardware.
 * Test old worker CSP rejection, then exact corrected path-specific policy,
 * native Zsh boot and actual touch/keyboard input. Never invoke remote Kagi. */
const assert=require('node:assert/strict');
const {webkit,devices}=require('playwright-core');
const current=process.env.TEST_WEBKIT_URL||'http://127.0.0.1:8912/index.html';
const legacy=process.env.TEST_WEBKIT_LEGACY_URL||'http://127.0.0.1:8913/index.html';
(async()=>{
 const browser=await webkit.launch({headless:true});
 try{
  const opts={...devices['iPhone 13'],reducedMotion:'reduce'};
  const old=await browser.newPage(opts),oldErrors=[];
  old.on('console',m=>{if(m.type()==='error')oldErrors.push(m.text());});
  old.on('pageerror',e=>oldErrors.push(e.message));
  await old.goto(legacy,{waitUntil:'domcontentloaded'});
  // WebKit enforces worker-src for transitive static module imports.
  for(let i=0;i<100&&!oldErrors.some(s=>/worker-src/.test(s)&&/assets\/zsh\/(v86|client)\.js/.test(s));i++)await old.waitForTimeout(100);
  assert.ok(oldErrors.some(s=>/worker-src/.test(s)&&/assets\/zsh\/(v86|client)\.js/.test(s)),
            'old blob-only worker policy must reproduce WebKit import rejection: '+oldErrors.join(' | '));
  assert.equal(await old.getByText('REAL ZSH / OFFLINE VM',{exact:true}).count(),0);
  await old.close();
  console.log('Verified legacy worker-src blob: fails WebKit module imports');

  const page=await browser.newPage(opts),errors=[],external=[],origin=new URL(current).origin;
  page.on('console',m=>{if(m.type()==='error'&&/worker-src|WebAssembly|module script|Content Security Policy/.test(m.text()))errors.push(m.text());});
  page.on('pageerror',e=>errors.push(e.message));
  page.on('request',r=>{if(!r.url().startsWith(origin+'/')&&!r.url().startsWith('blob:'+origin+'/'))external.push(r.url());});
  await page.goto(current,{waitUntil:'domcontentloaded'});
  const log=page.locator('#portfolio-terminal-log'),input=page.locator('#portfolio-command');
  try{
   await page.getByText('REAL ZSH / OFFLINE VM',{exact:true}).waitFor({timeout:185000});
   assert.equal(await input.evaluate(e=>e.disabled),false);
   assert.equal(await input.evaluate(e=>document.activeElement===e),false,'touch guest does not asynchronously summon keyboard');
   await log.tap({position:{x:30,y:30}});
   assert.equal(await input.evaluate(e=>document.activeElement===e),true,'trusted touch focuses actual native capture');
   await page.waitForFunction(()=>{const c=document.querySelector('.pt-native-row .pt-native-caret');if(!c)return false;let prefix='';for(let n=c.previousSibling;n;n=n.previousSibling)prefix=n.textContent+prefix;return prefix.trimEnd().endsWith('❯')},{},{timeout:60000});
   await page.keyboard.type('echo WEBKIT_NATIVE_OK',{delay:30});
   await page.waitForFunction(()=>{const c=document.querySelector('.pt-native-row .pt-native-caret');if(!c)return false;let prefix='';for(let n=c.previousSibling;n;n=n.previousSibling)prefix=n.textContent+prefix;return prefix.trimEnd().endsWith('echo WEBKIT_NATIVE_OK')},{},{timeout:60000});
   await page.keyboard.press('Enter');
   await page.waitForFunction(()=>Array.from(document.querySelectorAll('.pt-native-row')).some(el=>el.textContent.trim()==='WEBKIT_NATIVE_OK'),{},{timeout:60000});
   assert.ok((await log.innerText()).includes('CK Cameron (he/him/his)'));
   assert.ok(await log.locator('.pt-native-row span[class*="pt-bg-"]').count()>70);
   assert.equal(await page.locator('.terminal-identity').count(),0);
   await page.keyboard.type('clear',{delay:35});await page.keyboard.press('Enter');
   await page.waitForFunction(()=>document.querySelector('#portfolio-terminal-log').textContent.includes('CK Cameron (he/him/his)')&&!document.querySelector('#portfolio-terminal-log').textContent.includes('WEBKIT_NATIVE_OK'),{},{timeout:60000});
   assert.ok(await log.locator('.pt-native-row span[class*="pt-bg-"]').count()>70);
   await page.waitForFunction(()=>{const c=document.querySelector('.pt-native-row .pt-native-caret');if(!c)return false;let prefix='';for(let n=c.previousSibling;n;n=n.previousSibling)prefix=n.textContent+prefix;return prefix.trimEnd().endsWith('❯')},{},{timeout:60000});
   assert.equal(await log.locator('a.pt-native-public-link').count(),7);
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
  let frontMatrix=null;
  const expected={software:'Development',career:'Curriculum vitae',community:'Advocacy & activism',personal:'Values and worldview',home:'Services Offered',profile:'CK Cameron'};
  for(const key of ['software','career','community','personal','home','profile']){
   if(key!=='software')await desktop.locator('.cube-select[data-face-target="'+key+'"]').click();
   await desktop.waitForFunction(k=>{const cube=document.querySelector('#portfolio-cube'),face=document.querySelector('#cube-face-'+k);return cube.dataset.activeFace===k&&face.getBoundingClientRect().width>=face.offsetWidth*.85&&face.getBoundingClientRect().height>=face.offsetHeight*.85},key,{timeout:10000});
   const active=desktop.locator('#cube-face-'+key);
   // A side face can temporarily project at full width in mid-turn. Settle on
   // the same final camera-facing orientation, not merely the right DOM flag.
   if(frontMatrix)await desktop.waitForFunction(({key,frontMatrix})=>{const m=new DOMMatrix(getComputedStyle(document.querySelector('#cube-face-'+key)).transform).toFloat64Array();return Array.from(m).every((v,i)=>Math.abs(v-frontMatrix[i])<(i>=12&&i<=14?1:.015))}, {key,frontMatrix},{timeout:10000});
   else frontMatrix=await active.evaluate(e=>Array.from(new DOMMatrix(getComputedStyle(e).transform).toFloat64Array()));
   assert.match(await active.evaluate(e=>getComputedStyle(e).transform),/matrix3d/);
   assert.equal(await desktop.locator('.cube-object').evaluate(e=>getComputedStyle(e).transform),'none');
   assert.equal(await active.locator('.cube-face-body').evaluate(e=>getComputedStyle(e).visibility),'visible');
   for(const inactive of await desktop.locator('.cube-face[aria-hidden="true"]').all()){
    assert.match(await inactive.evaluate(e=>getComputedStyle(e).transform),/matrix3d/);
    assert.equal(await inactive.locator('.cube-face-body').evaluate(e=>getComputedStyle(e).visibility),'hidden');
   }
   assert.ok((await active.innerText()).includes(expected[key]));
   if(key==='profile'){
    await desktop.getByText('REAL ZSH / OFFLINE VM',{exact:true}).waitFor({timeout:185000});
    await desktop.waitForFunction(()=>document.querySelector('#portfolio-terminal-log').textContent.includes('CK Cameron (he/him/his)'));
    await desktop.locator('#portfolio-terminal-log').evaluate(e=>e.scrollTop=0);
   }
   if(process.env.HUD_SCREENSHOTS)await desktop.screenshot({path:process.env.HUD_SCREENSHOTS+'/webkit-cube-'+key+'.png'});
  }
  await desktop.emulateMedia({reducedMotion:'reduce'});
  assert.equal(await desktop.locator('#cube-face-profile').evaluate(e=>getComputedStyle(e).transform),'none');
  assert.equal(await desktop.locator('#cube-face-career').evaluate(e=>getComputedStyle(e).display),'none');
  await desktop.close();console.log('Real WebKit desktop all six composed 3D faces and reduced-motion fallback passed');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
