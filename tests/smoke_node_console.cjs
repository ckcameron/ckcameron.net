/* Actual local Zsh + browser UI; all demo requests are intercepted. This tests
 * the adapter and controls, not native daemon/OCI/cloud correctness. */
const assert=require('node:assert/strict');
let pw;try{pw=require('playwright');}catch{pw=require('playwright-core');}
(async()=>{
 const origin=new URL(process.env.TEST_PORTFOLIO_URL||'http://127.0.0.1:8912').origin;
 const launch={headless:true};if(process.env.CHROMIUM_EXECUTABLE)launch.executablePath=process.env.CHROMIUM_EXECUTABLE;
 if(process.env.CHROMIUM_NO_SANDBOX==='1')launch.args=['--no-sandbox','--disable-dev-shm-usage','--single-process'];
 const browser=await pw.chromium.launch(launch);
 try{
  const context=await browser.newContext({viewport:{width:1100,height:900}});
  const page=await context.newPage(),errors=[],requests=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.route('**/*',r=>r.request().url().startsWith(origin+'/')?r.continue():r.abort());
  const sid='node-smoke-local',token='mock-only-sensitive-session-token',nodes=Array.from({length:7},(_,i)=>`demo-host-${i+1}`),views=['summary','cluster','telemetry','objects','buckets'];
  const expiresAt=Math.floor(Date.now()/1000)+1800;let state='starting',count=0,cid=null,payload=null,wrong=false,closed=false;
  const metrics={readBytesPerSecond:12,writeBytesPerSecond:0,readIops:2,writeIops:null};
  const complete=()=>payload.view==='summary'?{local:{id:payload.node,reachable:true,role:'follower',leader:nodes[0],site:'site1',rack:'rack1',term:2,commitIndex:88},metrics,cluster:{objects:1,logical_bytes:10,physical_bytes:30,capacity_bytes:100,fragments:6,healthy_resources:42},nodes:[]}:payload.view==='objects'?{objects:[{key:'demo/viewer-live-smoke',bytes:19,version:1,data_shards:2,parity_shards:4}],truncated:false}:{sampleUnixMs:100,metrics};
  await page.route(origin+'/api/demo/**',async r=>{
   const req=r.request(),path=new URL(req.url()).pathname;requests.push([path,req.method()]);
   let status=200,data={};
   if(path.endsWith('/health'))data={enabled:true};
   else if(path.endsWith('/sessions')){status=202;data={sessionId:sid,token,state:'starting',expiresAt};}
   else{
    assert.ok(path.includes('/'+sid),'only the admitted session may be accessed');
    if(path.endsWith('/close')){closed=true;state='closing';status=202;}
    else{
     assert.equal(req.headers().authorization,'Bearer '+token);
     if(path.endsWith('/commands')){payload=req.postDataJSON();assert.deepEqual(Object.keys(payload).sort(),['command','node','view']);assert.equal(payload.command,'console');assert.ok(nodes.includes(payload.node)&&views.includes(payload.view));count++;cid='mock-'+count;status=202;data={commandId:cid};}
     else if(path.endsWith('/heartbeat'))data={state,expiresAt};
     else{data={sessionId:sid,state,expiresAt,remainingCommands:24-count};if(state==='ready'){data.consoleNodes=nodes;data.consoleViews=views;}if(cid){data.commandId=cid;data.commandState='completed';data.output=JSON.stringify({type:'kagi-console-view-v1',node:wrong?nodes[6]:payload.node,view:payload.view,data:complete()});if(payload.view==='objects')data.output=data.output.replace('"version":1','"version":1798432384285557879');}}
    }
   }
   await r.fulfill({status,contentType:'application/json',body:JSON.stringify(data)});
  });
  await page.goto(origin+'/terminal.html',{waitUntil:'domcontentloaded'});
  await page.getByText('REAL ZSH / OFFLINE VM',{exact:true}).waitFor({timeout:185000});
  const input=page.locator('#portfolio-command'),panel=page.getByRole('region',{name:'Live Kagi node consoles'});
  await page.waitForFunction(()=>{const c=document.querySelector('.pt-native-row .pt-native-caret');if(!c)return false;let p='';for(let n=c.previousSibling;n;n=n.previousSibling)p=n.textContent+p;return p.trimEnd().endsWith('❯');},{},{timeout:60000});
  await input.fill('kagi-demo up');await page.waitForFunction(()=>[...document.querySelectorAll('.pt-native-row')].some(row=>row.textContent.includes('kagi-demo up')));await input.press('Enter');
  await page.getByRole('button',{name:'Run browser action: kagi live start',exact:true}).click();
  await page.getByText(/session starting; requesting/).waitFor();assert.equal(await panel.count(),0);
  state='ready';await panel.waitFor({timeout:15000});assert.equal(await panel.locator('.pt-node-links:not(.pt-node-tab-links) a').count(),7);assert.equal(await panel.locator('.pt-node-tab-links a').count(),7);assert.equal(count,0);
  await panel.getByRole('link',{name:'demo-host-3',exact:true}).click();await panel.getByText('demo-host-3 / Overview • Last completed native read',{exact:true}).waitFor();assert.equal(count,1);
  assert.equal(await panel.getByText('88',{exact:true}).count(),1);assert.equal(await panel.getByText('23 shared commands remaining',{exact:true}).count(),1);
  await page.waitForTimeout(3000);assert.equal(count,1,'no autonomous view polling');
  wrong=true;await panel.getByRole('button',{name:'Performance',exact:true}).click();await panel.getByText(/Read failed; no data displayed/).waitFor();assert.equal(count,2);assert.equal(await panel.locator('.pt-node-data').innerText(),'');
  wrong=false;await panel.getByRole('button',{name:'Objects',exact:true}).click();await panel.getByText('demo-host-3 / Objects • Last completed native read',{exact:true}).waitFor();assert.equal(count,3);assert.equal(await panel.getByText('1798432384285557879',{exact:true}).count(),1);assert.equal(await panel.getByText('21 shared commands remaining',{exact:true}).count(),1);
  for(const link of await panel.locator('.pt-node-links:not(.pt-node-tab-links) a').all())assert.match(await link.getAttribute('href'),/^#kagi-node-demo-host-[1-7]$/);
  for(const link of await panel.locator('.pt-node-tab-links a').all())assert.match(await link.getAttribute('href'),/assets\/kagi-node.html#demo-host-[1-7]$/);
  const popupPromise=page.waitForEvent('popup');
  await panel.getByRole('link',{name:'demo-host-5 ↗',exact:true}).click();
  const viewer=await popupPromise;
  viewer.on('pageerror',e=>errors.push(e.message));
  await viewer.getByText('demo-host-5 / Overview • Last completed native read',{exact:true}).waitFor({timeout:20000});
  assert.equal(count,4);assert.equal(await viewer.getByText('88',{exact:true}).count(),1);
  assert.equal(viewer.url(),origin+'/assets/kagi-node.html#demo-host-5');
  assert.equal((await viewer.locator('body').innerText()).includes(token),false);
  await viewer.getByRole('button',{name:'Objects',exact:true}).click();
  await viewer.getByText('demo-host-5 / Objects • Last completed native read',{exact:true}).waitFor({timeout:20000});
  assert.equal(count,5);assert.equal(await viewer.getByText('1798432384285557879',{exact:true}).count(),1);
  await viewer.waitForTimeout(3000);assert.equal(count,5);
  const unbound=await context.newPage();await unbound.goto(viewer.url());
  await unbound.getByText(/Open a node’s new-tab link from an active Kagi terminal session/).waitFor();assert.equal(count,5);await unbound.close();
  await page.bringToFront();
  assert.equal((await page.locator('body').innerText()).includes(token),false);assert.equal(page.url().includes(token),false);
  await page.getByRole('button',{name:'Stop Zsh'}).click();await panel.waitFor({state:'detached'});
  await viewer.getByText(/originating session ended/).waitFor();assert.equal(await viewer.locator('#node-data').innerText(),'');await viewer.close();
  await page.waitForFunction(()=>!document.querySelector('.pt-node-console'));
  for(let i=0;i<30&&!closed;i++)await page.waitForTimeout(100);assert.equal(closed,true,'stop requests session close');assert.deepEqual(errors,[]);
  console.log('Mock API only: seven READY links, actual native shell start bridge, one scoped read, manual refresh, wrong node rejection, exact uint64 object version display, stop and no token leakage.');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1);});
