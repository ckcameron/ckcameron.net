/* Browser smoke for the actual Zsh/overlay code with the exact edge
 * function evaluated locally against documentation-range fixture IPs. */
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),http=require('node:http');
const root=path.resolve(__dirname,'../site');
const template=fs.readFileSync(path.join(__dirname,'../infrastructure/site.yaml'),'utf8');
const code=template.split('  ViewerInspect:'+String.fromCharCode(10))[1].split('  DemoOriginRequest:'+String.fromCharCode(10))[0].split('        - |'+String.fromCharCode(10))[1].split('        - HstsHeader:')[0]
 .split(String.fromCharCode(10)).map(line=>line.slice(10)).join(String.fromCharCode(10)).replace('${HstsHeader}','max-age=31536000');
const handler=vm.runInNewContext(code+String.fromCharCode(10)+'handler');
const calls=[];
const types={'.html':'text/html','.css':'text/css','.js':'text/javascript','.svg':'image/svg+xml','.jpg':'image/jpeg','.png':'image/png','.json':'application/json','.wasm':'application/wasm'};
const server=http.createServer((req,res)=>{
 const target=new URL(req.url,'http://127.0.0.1');
 if(target.pathname==='/api/inspect'){
  calls.push({method:req.method,path:req.url,headers:req.headers});
  const response=handler({viewer:{ip:'203.0.113.77'},request:{uri:target.pathname,method:req.method,querystring:Object.fromEntries(target.searchParams)}});
  res.writeHead(response.statusCode,Object.fromEntries(Object.entries(response.headers).map(([k,v])=>[k,v.value])));
  return res.end(response.body.data);
 }
 const file=path.resolve(root,'.'+target.pathname);
 if(!file.startsWith(root+path.sep)||!fs.existsSync(file)||!fs.statSync(file).isFile()){res.statusCode=404;return res.end();}
 res.setHeader('Content-Type',types[path.extname(file)]||'application/octet-stream');
 res.setHeader('Content-Security-Policy',target.pathname==='/assets/zsh/worker.js'?"default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; connect-src 'self'; worker-src 'self' blob:; base-uri 'none'; frame-ancestors 'none'; form-action 'none'; object-src 'none';":"default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; media-src 'self'; font-src 'self'; connect-src 'self'; worker-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'; object-src 'none';");
 fs.createReadStream(file).pipe(res);
});
(async()=>{
 await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
 const base='http://127.0.0.1:'+server.address().port;
 const executablePath=process.env.CHROMIUM_EXECUTABLE||undefined;
 const args=process.env.CHROMIUM_ARGS?JSON.parse(process.env.CHROMIUM_ARGS):[];
 try{
  for(const viewport of [{width:1280,height:800},{width:390,height:844}]){
   const browser=await chromium.launch({executablePath,args,headless:true});
   try{
    const context=await browser.newContext({viewport,reducedMotion:viewport.width===390?'reduce':'no-preference',hasTouch:viewport.width===390,isMobile:viewport.width===390});
    const page=await context.newPage(),external=[],errors=[];
    page.on('request',request=>{if(!request.url().startsWith(base+'/')&&!request.url().startsWith('blob:'+base+'/'))external.push(request.url())});
    page.on('pageerror',error=>errors.push(String(error)));
    await context.addCookies([{name:'test_fixture',value:'must-not-be-sent',url:base}]);
    await page.goto(base+'/terminal.html');await page.waitForSelector('#portfolio-terminal[data-terminal-mounted=true]');
    const input=page.locator('#portfolio-command'),log=page.locator('#portfolio-terminal-log'),prank=page.locator('.pt-prank');
    // Native redraw/scrollback can remove old bridge rows. Count each genuine
    // newly inserted sudo result instead of requiring retained DOM history.
    await page.evaluate(()=>{window.sudoEchoCount=0;new MutationObserver(records=>{for(const rec of records)for(const n of rec.addedNodes)if(n.nodeType===1&&n.matches?.('.pt-bridge-row')&&n.textContent==='Permission denied. One tiny rebellion authorized.')window.sudoEchoCount++;}).observe(document.querySelector('#portfolio-terminal-log'),{childList:true});});
    const ready=()=>page.waitForFunction(()=>{const caret=document.querySelector('.pt-native-row .pt-native-caret');if(!caret)return false;let prefix='';for(let n=caret.previousSibling;n;n=n.previousSibling)prefix=n.textContent+prefix;return prefix.trimEnd().endsWith('❯')},{},{timeout:60000});
    const run=async cmd=>{const before=await page.evaluate(()=>window.sudoEchoCount);await ready();await input.fill(cmd);await page.waitForFunction(v=>(()=>{const c=document.querySelector('.pt-native-row .pt-native-caret');if(!c)return false;let prefix='';for(let n=c.previousSibling;n;n=n.previousSibling)prefix=n.textContent+prefix;return prefix.trimEnd().endsWith(v)})(),cmd,{timeout:60000});await page.locator('#portfolio-command').press('Enter');if(cmd==='sudo')await page.waitForFunction(n=>window.sudoEchoCount===n+1,before,{timeout:60000});};
    const before=calls.length;
    assert.equal(await page.locator('#portfolio-command').isVisible(),false);
    assert.doesNotMatch(await page.locator('#portfolio-terminal').innerText(),/inspect|diagnostics|simulated shell/i);
    await page.getByText('REAL ZSH / OFFLINE VM',{exact:true}).waitFor({timeout:185000});
    if(viewport.width<500){
      // Model the soft keyboard reducing the content viewport.
      assert.notEqual(await input.evaluate(e=>e===document.activeElement),true,'mobile boot does not summon IME asynchronously');
      await log.tap({position:{x:20,y:35}});
      assert.equal(await input.evaluate(e=>e===document.activeElement),true,'trusted mobile tap focuses native keyboard');
      await ready();
      // insertText simulates soft keyboard/browser IME text input, not direct guest I/O.
      await page.keyboard.insertText('echo MOBILE_KEYBOARD_OK');
      await page.waitForFunction(()=>(()=>{const c=document.querySelector('.pt-native-row .pt-native-caret');if(!c)return false;let prefix='';for(let n=c.previousSibling;n;n=n.previousSibling)prefix=n.textContent+prefix;return prefix.trimEnd().endsWith('echo MOBILE_KEYBOARD_OK')})(),{},{timeout:60000});
      await page.keyboard.press('Enter');
      await page.waitForFunction(()=>[...document.querySelectorAll('.pt-native-row')].some(el=>el.textContent.trim()==='MOBILE_KEYBOARD_OK'),{},{timeout:60000});
      await ready();
      await page.setViewportSize({width:viewport.width,height:510});
      await page.getByRole('button',{name:'Focus terminal keyboard',exact:true}).tap();
      assert.equal(await input.evaluate(e=>e===document.activeElement),true,'explicit mobile keyboard fallback');
      await page.waitForTimeout(120);
      const bounds=await input.boundingBox();assert.ok(bounds&&bounds.y>=0&&bounds.y+bounds.height<=510,'native prompt must fit reduced mobile viewport');
      await page.setViewportSize(viewport);
    }
    await run('cats');await log.getByText('Ayka',{exact:true}).waitFor();await log.getByText('The Cattywampas',{exact:true}).waitFor();
    await log.getByText('Ayka & The Cattywampas',{exact:true}).waitFor();
    assert.equal(await log.locator('.pt-cat-caption').count(),3);
    await run('whoami');assert.equal(calls.length,before,'not automatic');
    await run('seq 1 400');await log.locator('.pt-native-row').filter({hasText:/^400$/}).waitFor();await ready();
    if(viewport.width<500){
      assert.ok(await log.evaluate(e=>e.scrollWidth>e.clientWidth),'160-column mobile horizontal scrollback');
      const rect=await log.boundingBox(),cdp=await context.newCDPSession(page),y=rect.y+rect.height*.5,x=rect.x+rect.width*.8;
      await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x,y}]});
      for(let i=1;i<=6;i++)await cdp.send('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:[{x:x-i*rect.width*.08,y}]});
      await cdp.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
      await page.waitForFunction(()=>document.querySelector('#portfolio-terminal-log').scrollLeft>10,{},{timeout:10000});
      // Return to the left via the scrollable surface; no synthetic approval.
      await log.evaluate(e=>e.scrollLeft=0);await cdp.detach();
    }
    await run('inspect');
    const approve=page.getByRole('button',{name:'Run browser action: inspect',exact:true});await approve.waitFor();await ready();assert.equal(calls.length,before);await approve.scrollIntoViewIfNeeded();
    const point=await approve.evaluate(el=>{const r=el.getBoundingClientRect(),x=(r.left+r.right)/2,y=(r.top+r.bottom)/2;return {x,y,hit:el.contains(document.elementFromPoint(x,y)),left:el.contains(document.elementFromPoint(r.left+r.width*.25,y)),right:el.contains(document.elementFromPoint(r.left+r.width*.75,y))}});
    assert.equal(point.hit,true,'real approval center is unobstructed');assert.equal(point.left,true,'real approval left interior hit');assert.equal(point.right,true,'real approval right interior hit');
    if(viewport.width<500)await page.touchscreen.tap(point.x,point.y);else await page.mouse.click(point.x,point.y);
    await log.getByText(/Public-facing connection IP \(CloudFront edge\): 203.0.113.77/).waitFor();
    assert.equal(calls.length,before+1);
    const request=calls.at(-1);
    assert.equal(request.method,'GET');assert.equal(request.path,'/api/inspect');
    assert.equal(request.headers.cookie,undefined);assert.equal(request.headers.referer,undefined);
    assert.match(await log.innerText(),/Browser family:.*OS family/);
    assert.match(await log.innerText(),/WebAuthn API:/);
    assert.match(await log.innerText(),/not observable/);
    await run('sudo');await prank.waitFor({state:'visible'});
    assert.equal(await prank.locator('a,audio,iframe').count(),0);
    assert.equal(await prank.locator('video').count(),1);
    await prank.locator('video[hidden]').waitFor({state:'attached'});
    assert.equal(await page.locator('dialog.pt-sudo').count(),0);
    assert.equal(await page.locator('.pt-log').evaluate(el=>el.inert),true);
    assert.match(await prank.innerText(),/YOU GOT ROLLED/);
    if(process.env.HUD_SCREENSHOTS)await page.screenshot({path:path.join(process.env.HUD_SCREENSHOTS,'prank-'+viewport.width+'.png')});
    const animation=await prank.locator('.pt-prank-pixels i').first().evaluate(el=>getComputedStyle(el).animationName);
    assert.equal(animation,viewport.width===390?'none':'pt-crt-bars');
    await page.keyboard.press('Escape');assert.equal(await prank.isVisible(),false);
    assert.equal(await input.evaluate(el=>el===document.activeElement),true);
    await run('sudo');await prank.waitFor({state:'visible'});await prank.getByRole('button',{name:'Close',exact:true}).click();
    assert.equal(await prank.isVisible(),false);assert.equal(await input.evaluate(el=>el===document.activeElement),true);
    await run('sudo');await prank.waitFor({state:'visible'});
    // Prove a physically visible outer-overlay hit, not its rounded corner
    // (which may resolve to the underlying face after viewport expansion).
    const outside=await prank.evaluate(el=>{
      const r=el.getBoundingClientRect(),left=Math.max(1,r.left),right=Math.min(innerWidth-1,r.right),top=Math.max(1,r.top),bottom=Math.min(innerHeight-1,r.bottom);
      const points=[.02,.08,.2,.8,.92,.98].flatMap(fx=>[.02,.08,.2,.8,.92,.98].map(fy=>{const x=left+(right-left)*fx,y=top+(bottom-top)*fy;return {x,y,hit:document.elementFromPoint(x,y)===el};}));
      return points.find(p=>p.hit)||null;
    });
    assert.ok(outside,'visible physical tap-outside point hits the overlay itself');
    if(viewport.width<500)await page.touchscreen.tap(outside.x,outside.y);else await page.mouse.click(outside.x,outside.y);
    assert.equal(await prank.isVisible(),false);assert.equal(await input.evaluate(el=>el===document.activeElement),true);
    assert.equal(await page.locator('.pt-log').evaluate(el=>el.inert),false);
    assert.equal(calls.length,before+1,'sudo does not request the inspect endpoint');
    assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
    console.log('Inspect and prank browser smoke passed',viewport);
   }finally{await browser.close()}
  }
 }finally{server.close()}
})().catch(error=>{console.error(error);server.close();process.exitCode=1});
