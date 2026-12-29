/* Optional Playwright smoke of playback lifecycle, no actual video distributed.
 * Native media browser policy is modeled with controlled play() promises.
 * Missing asset fallback is tested independently in smoke_inspect_prank.js. */
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {chromium}=require('playwright-core');
const root=path.resolve(__dirname,'../site');
const csp="default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; media-src 'self'; font-src 'self'; connect-src 'self'; worker-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'; object-src 'none';";
const types={'.html':'text/html','.js':'text/javascript','.css':'text/css','.svg':'image/svg+xml','.png':'image/png','.jpg':'image/jpeg','.json':'application/json','.wasm':'application/wasm'};
const server=http.createServer((req,res)=>{
 const url=new URL(req.url,'http://localhost'),file=path.resolve(root,'.'+url.pathname);
 if(!file.startsWith(root+path.sep)||!fs.existsSync(file)||!fs.statSync(file).isFile()){res.writeHead(404);return res.end();}
 res.setHeader('Content-Type',types[path.extname(file)]||'application/octet-stream');
 res.setHeader('Content-Security-Policy',url.pathname==='/assets/zsh/worker.js'?"default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; connect-src 'self'; worker-src 'self' blob:; base-uri 'none'; frame-ancestors 'none'; form-action 'none'; object-src 'none';":csp);fs.createReadStream(file).pipe(res);
});
(async()=>{
 await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
 const base='http://127.0.0.1:'+server.address().port;
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_EXECUTABLE||undefined,args:JSON.parse(process.env.CHROMIUM_ARGS||'[]')});
 try{
  const page=await browser.newPage({viewport:{width:1280,height:800}}),external=[];
  page.on('request',r=>{if(!r.url().startsWith(base+'/')&&!r.url().startsWith('blob:'+base+'/'))external.push(r.url());});
  // Prevent a real request to the optional owner-supplied file while modeling
  // browser autoplay outcomes independently of any audiovisual payload.
  await page.addInitScript(()=>{
    const media=HTMLMediaElement.prototype;let src='';
    const originalSet=Object.getOwnPropertyDescriptor(media,'src');
    Object.defineProperty(media,'src',{configurable:true,get(){return src;},set(value){src=value;this.setAttribute('data-test-src',value);}});
    const originalHas=Element.prototype.hasAttribute;
    Element.prototype.hasAttribute=function(n){return this instanceof HTMLVideoElement&&n==='src'?Boolean(src):originalHas.call(this,n)};
    const originalRemove=Element.prototype.removeAttribute;
    Element.prototype.removeAttribute=function(n){if(this instanceof HTMLVideoElement&&n==='src')src='';return originalRemove.call(this,n)};
    window.mediaTest={mode:'allow',attempts:[],paused:0,pending:[]};
    media.play=function(){
      window.mediaTest.attempts.push({muted:this.muted,src:this.src});
      if(window.mediaTest.mode==='pending')return new Promise((resolve,reject)=>window.mediaTest.pending.push({resolve,reject}));
      if(window.mediaTest.mode==='block-all'||(window.mediaTest.mode==='allow-muted'&&!this.muted))return Promise.reject(new DOMException('Autoplay blocked','NotAllowedError'));
      return Promise.resolve();
    };
    media.pause=function(){window.mediaTest.paused++};
    media.load=function(){};
  });
  await page.goto(base+'/terminal.html');
  await page.getByText('REAL ZSH / OFFLINE VM',{exact:true}).waitFor({timeout:185000});
  const prank=page.locator('.pt-prank'),input=page.locator('#portfolio-command'),video=prank.locator('video');
  // Native redraw/scrollback can remove old bridge rows. Count each genuine
    // newly inserted sudo result instead of requiring retained DOM history.
    await page.evaluate(()=>{window.sudoEchoCount=0;new MutationObserver(records=>{for(const rec of records)for(const n of rec.addedNodes)if(n.nodeType===1&&n.matches?.('.pt-bridge-row')&&n.textContent==='Permission denied. One tiny rebellion authorized.')window.sudoEchoCount++;}).observe(document.querySelector('#portfolio-terminal-log'),{childList:true});});
    const ready=()=>page.waitForFunction(()=>{const caret=document.querySelector('.pt-native-row .pt-native-caret');if(!caret)return false;let prefix='';for(let n=caret.previousSibling;n;n=n.previousSibling)prefix=n.textContent+prefix;return prefix.trimEnd().endsWith('❯')},{},{timeout:60000});
    const run=async()=>{const before=await page.evaluate(()=>window.sudoEchoCount);await ready();await input.fill('sudo');await page.waitForFunction(()=>(()=>{const c=document.querySelector('.pt-native-row .pt-native-caret');if(!c)return false;let prefix='';for(let n=c.previousSibling;n;n=n.previousSibling)prefix=n.textContent+prefix;return prefix.trimEnd().endsWith('sudo')})(),{},{timeout:60000});await page.locator('#portfolio-command').press('Enter');await prank.waitFor({state:'visible'});await page.waitForFunction(n=>window.sudoEchoCount===n+1,before,{timeout:60000});};
  const attempts=()=>page.evaluate(()=>window.mediaTest.attempts);
  const close=async()=>{await prank.getByRole('button',{name:'Close',exact:true}).click();assert.equal(await prank.isVisible(),false);assert.equal(await video.evaluate(el=>el.src),'');assert.equal(await input.evaluate(el=>el===document.activeElement),true);};
  await run();await prank.locator('.pt-prank-media-active').waitFor();
  assert.deepEqual(await attempts(),[{muted:false,src:base+'/assets/media/sudo-prank.mp4'}]);await close();
  await page.evaluate(()=>{window.mediaTest.mode='allow-muted';window.mediaTest.attempts=[];});
  await run();await prank.getByRole('button',{name:'Unmute'}).waitFor();
  assert.deepEqual((await attempts()).map(a=>a.muted),[false,true]);
  await page.evaluate(()=>window.mediaTest.mode='allow');
  await prank.getByRole('button',{name:'Unmute'}).click();await prank.getByRole('button',{name:'Unmute'}).waitFor({state:'hidden'});await close();
  await page.evaluate(()=>{window.mediaTest.mode='block-all';window.mediaTest.attempts=[];});
  await run();await prank.getByRole('button',{name:'Play video'}).waitFor();
  assert.deepEqual((await attempts()).map(a=>a.muted),[false,true]);
  await page.evaluate(()=>window.mediaTest.mode='allow');
  await prank.getByRole('button',{name:'Play video'}).click();await prank.locator('.pt-prank-media-active').waitFor();await close();
  await page.evaluate(()=>{window.mediaTest.mode='pending';window.mediaTest.attempts=[];});
  await run();await close();
  await page.evaluate(()=>{window.mediaTest.pending[0].reject(new DOMException('Autoplay blocked','NotAllowedError'));});
  assert.equal((await attempts()).length,1,'late rejection must not retry playback after dismissal');
  assert.ok(await page.evaluate(()=>window.mediaTest.paused)>=4);assert.deepEqual(external,[]);
  console.log('Sudo local playback: immediate, muted retry, explicit play/unmute fallback, clean close, stale-promise guard passed.');
 }finally{await browser.close();server.close();}
})().catch(e=>{console.error(e);server.close();process.exitCode=1});
