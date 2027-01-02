/* Actual local Zsh + browser UI; all demo requests are intercepted. This tests
 * the adapter and controls, not native daemon/OCI/cloud correctness. */
const assert=require('node:assert/strict');
const zlib=require('node:zlib');
const {assertKagiLaunchLayout}=require('./kagi_launch_layout.cjs');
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
  const expiresAt=Math.floor(Date.now()/1000)+1800;let state='starting',count=0,cid=null,payload=null,wrong=false,closed=false,admin=false,adminPolicy=null;
  const stageIds=['admitted','worker-started','plan-loaded','identities-created','storage-configured','daemons-launched','quorum-verified','object-smoke-verified','ready'];let stageCount=1;const stages=()=>stageIds.slice(0,stageCount).map((id,i)=>({id,elapsedSeconds:i}));
  const metrics={readBytesPerSecond:12,writeBytesPerSecond:0,readIops:2,writeIops:null};
  const complete=()=>payload.view==='summary'?{local:{id:payload.node,reachable:true,role:'follower',leader:nodes[0],site:'site1',rack:'rack1',term:2,commitIndex:88},metrics,cluster:{objects:1,logical_bytes:10,physical_bytes:30,capacity_bytes:100,fragments:6,healthy_resources:42},nodes:[]}:payload.view==='objects'?{objects:[{key:'demo/viewer-live-smoke',bytes:19,version:1,data_shards:2,parity_shards:4}],truncated:false}:{sampleUnixMs:100,metrics};
  const adminCalls=[];
  function nativeAdminResult(){
    const path=payload.path;
    let value;
    if(path==='/ui')value={authenticated:true};
    else if(path==='/ui/api/summary')value={local:{node_id:payload.node,role:'follower',site:'site1',rack:'rack1'},nodes:[],cluster:{objects:1,logical_bytes:19,physical_bytes:57,capacity_bytes:1000,fragments:6,healthy_resources:42}};
    else if(path==='/ui/api/buckets'){
      if(payload.method==='POST'){adminPolicy=JSON.parse(Buffer.from(payload.body,'base64').toString());value=adminPolicy;}
      else value=adminPolicy?{[adminPolicy.name]:adminPolicy}:{};
    }else throw Error('Unexpected admin request '+path);
    const raw=Buffer.from(JSON.stringify(value));
    return JSON.stringify({type:'kagi-admin-response-v1',node:payload.node,path,status:200,contentType:'application/json',size:raw.length,deflate:zlib.deflateSync(raw).toString('base64')});
  }
  await page.route(origin+'/api/demo/**',async r=>{
   const req=r.request(),path=new URL(req.url()).pathname;requests.push([path,req.method()]);
   let status=200,data={};
   if(path.endsWith('/health'))data={enabled:true};
   else if(path.endsWith('/sessions')){status=202;data={sessionId:sid,token,state:'starting',expiresAt,startupStages:stages()};}
   else{
    assert.ok(path.includes('/'+sid),'only the admitted session may be accessed');
    if(path.endsWith('/close')){closed=true;state='closing';status=202;}
    else{
     assert.equal(req.headers().authorization,'Bearer '+token);
     if(path.endsWith('/commands')){
       payload=req.postDataJSON();
       if(payload.command==='admin'){
        assert.deepEqual(Object.keys(payload).sort(),['body','command','method','node','path']);assert.equal(payload.node,nodes[3]);
        assert.ok(admin&&['/ui','/ui/api/summary','/ui/api/buckets'].includes(payload.path));
        adminCalls.push({...payload});
       }else if(payload.command==='get'){assert.deepEqual(payload,{command:'get',key:'demo/cli-test'});}else{assert.deepEqual(Object.keys(payload).sort(),['command','node','view']);assert.equal(payload.command,'console');assert.ok(nodes.includes(payload.node)&&views.includes(payload.view));}
       count++;cid='mock-'+count;status=202;data={commandId:cid};
     }
     else if(path.endsWith('/heartbeat'))data={state,expiresAt};
     else{data={sessionId:sid,state,expiresAt,remainingCommands:24-count,startupStages:stages()};if(state==='ready'){data.consoleNodes=nodes;data.consoleViews=views;if(admin)data.adminNodes=nodes;}if(cid){data.commandId=cid;data.commandState='completed';data.output=payload.command==='get'?'CLI object read succeeded':payload.command==='admin'?nativeAdminResult():JSON.stringify({type:'kagi-console-view-v1',node:wrong?nodes[6]:payload.node,view:payload.view,data:complete()});if(payload.view==='objects')data.output=data.output.replace('"version":1','"version":1798432384285557879');}}
    }
   }
   await r.fulfill({status,contentType:'application/json',body:JSON.stringify(data)});
  });
  await page.goto(origin+'/terminal.html',{waitUntil:'domcontentloaded'});
  await page.getByText('REAL ZSH / OFFLINE VM',{exact:true}).waitFor({timeout:185000});
  const input=page.locator('#portfolio-command'),panel=page.getByRole('region',{name:'Live Kagi node consoles'});
  await page.waitForFunction(()=>{const c=document.querySelector('.pt-native-row .pt-native-caret');if(!c)return false;let p='';for(let n=c.previousSibling;n;n=n.previousSibling)p=n.textContent+p;return p.trimEnd().endsWith('❯');},{},{timeout:60000});
  await input.fill('kagi-demo up');await page.waitForFunction(()=>[...document.querySelectorAll('.pt-native-row')].some(row=>row.textContent.includes('kagi-demo up')));await input.press('Enter');
  const launchButton=page.getByRole('button',{name:'Run browser action: kagi live start',exact:true});
  await launchButton.waitFor();
  const warning=launchButton.locator('..');
  assert.match(await warning.innerText(),/30 minutes.*90 seconds.*24 shared operations/);
  assert.equal(await warning.getByRole('link',{name:'Verify human ↗'}).getAttribute('href'),origin+'/assets/kagi-verify.html');
  const localDownload=await assertKagiLaunchLayout(launchButton,origin);
  const downloadPromise=page.waitForEvent('download');
  await localDownload.click();
  const download=await downloadPromise;
  assert.equal(download.suggestedFilename(),'kagi-local-demo.sh');
  const fs=require('node:fs');
  assert.deepEqual(fs.readFileSync(await download.path()),fs.readFileSync(require('node:path').resolve(__dirname,'../site/assets/kagi-local-demo.sh')));
  assert.ok(!requests.some(([path,method])=>path.endsWith('/sessions')&&method==='POST'),'local download never admits a hosted session');

  await launchButton.click();
  await page.getByText(/session starting; requesting/).waitFor();assert.equal(await panel.count(),0);
  // Keep typing a native command while actual broker milestones and READY
  // node panels arrive asynchronously. The original ZLE buffer must survive,
  // the caret must remain visible and the only keyboard target stay enabled.
  const caretText=()=>page.evaluate(()=>{const c=document.querySelector('.pt-native-caret');let text='';for(let n=c?.previousSibling;n;n=n.previousSibling)text=n.textContent+text;return text.trimEnd();});
  const waitForDraft=()=>page.waitForFunction(()=>{const c=document.querySelector('.pt-native-caret');if(!c)return false;let prefix='';for(let n=c.previousSibling;n;n=n.previousSibling)prefix=n.textContent+prefix;return prefix.trimEnd().endsWith('echo PROMPT_DURING_STARTUP');},{},{timeout:60000});
  const caretVisible=()=>page.waitForFunction(()=>{const c=document.querySelector('.pt-native-caret'),l=document.querySelector('#portfolio-terminal-log');if(!c||!l)return false;const x=c.getBoundingClientRect(),b=l.getBoundingClientRect();return x.top>=b.top-1&&x.bottom<=b.bottom+1;},{},{timeout:30000});
  await input.focus();await input.fill('echo PROMPT_DURING_STARTUP');
  // Observe a fully settled draft at the insertion point before triggering
  // another broker milestone; checking the whole row can catch ZLE midway
  // through its syntax-highlight redraw.
  await page.waitForFunction(()=>{const c=document.querySelector('.pt-native-caret');if(!c)return false;let prefix='';for(let n=c.previousSibling;n;n=n.previousSibling)prefix=n.textContent+prefix;return prefix.trimEnd().endsWith('echo PROMPT_DURING_STARTUP');},{},{timeout:60000});
  stageCount=5;await page.getByText(/5\/9 verified milestones/).waitFor({timeout:15000});
  // A broker milestone can be painted during a native ZLE serial redraw.
  // Require the entire original draft to settle, then assert it unchanged.
  await waitForDraft();assert.match(await caretText(),/echo PROMPT_DURING_STARTUP$/);await caretVisible();assert.equal(await input.isEnabled(),true);
  state='ready';stageCount=9;await panel.waitFor({timeout:15000});
  await page.getByText(/KAGI \/ GETTING STARTED/).first().waitFor({timeout:15000});
  assert.match(await page.locator('#portfolio-terminal-log').innerText(),/kagi-sample put sample-1024.txt/);
  const restart=page.getByRole('button',{name:'Restart cluster',exact:true});assert.equal(await restart.isVisible(),true);
  // A broker milestone can be painted during a native ZLE serial redraw.
  // Require the entire original draft to settle, then assert it unchanged.
  await waitForDraft();assert.match(await caretText(),/echo PROMPT_DURING_STARTUP$/);await caretVisible();assert.equal(await input.isEnabled(),true);
  assert.equal(await page.evaluate(()=>{const c=document.querySelector('.pt-native-caret');return [...document.querySelectorAll('#portfolio-terminal-log .pt-node-console')].every(panel=>Boolean(panel.compareDocumentPosition(c)&Node.DOCUMENT_POSITION_FOLLOWING));}),true);
  await input.press('Enter');await page.locator('.pt-native-row').filter({hasText:/^PROMPT_DURING_STARTUP$/}).last().waitFor({timeout:30000});
  // Powerlevel10k may independently render a right prompt on this row.
  // Check the actual native ZLE insertion point, not the entire display row.
  // The preceding assertion already required a real native echo result.
  await page.waitForFunction(()=>{const c=document.querySelector('.pt-native-caret');if(!c)return false;let prefix='';for(let n=c.previousSibling;n;n=n.previousSibling)prefix=n.textContent+prefix;return prefix.trimEnd().endsWith('❯');},{},{timeout:60000}).catch(async error=>{console.error('Native caret prefix after echo:',await caretText());throw error;});
  await caretVisible();assert.equal(await input.isEnabled(),true);assert.equal(await panel.locator('.pt-node-links:not(.pt-node-tab-links) a').count(),7);assert.equal(await panel.locator('.pt-node-tab-links a').count(),7);assert.equal(count,0);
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
  const adminPanel=page.getByRole('region',{name:'Native node administration'});
  assert.equal(await adminPanel.count(),0,'old backend must not advertise administrator links');
  admin=true;
  await adminPanel.waitFor({timeout:15000});assert.equal(await adminPanel.locator('a').count(),7);
  const adminPromise=page.waitForEvent('popup');
  await adminPanel.getByRole('link',{name:'demo-host-4 admin ↗',exact:true}).click();
  const native=await adminPromise;native.on('pageerror',e=>errors.push(e.message));
  await native.getByRole('button',{name:'Sign in',exact:true}).waitFor();
  await native.locator('#demo-user').fill('admin');await native.locator('#demo-password').fill('not-the-demo-password');
  await native.getByRole('button',{name:'Sign in',exact:true}).click();
  await native.getByText('Use the isolated demo username and password shown above.').waitFor();
  assert.equal(adminCalls.length,0);
  await native.locator('#demo-password').fill('admin');await native.getByRole('button',{name:'Sign in',exact:true}).click();
  await native.locator('#node').filter({hasText:'demo-host-4 · follower · site1/rack1'}).waitFor({timeout:30000});
  assert.equal(native.url(),origin+'/assets/kagi-admin.html#demo-host-4');
  assert.equal(adminCalls[0].path,'/ui');assert.equal(adminCalls[0].body,'');
  assert.equal(adminCalls[1].path,'/ui/api/summary');assert.equal(await native.getByText('Distributed Object Storage Console',{exact:true}).isVisible(),true);
  await native.waitForTimeout(3000);assert.equal(adminCalls.length,2,'no implicit native browser polling');
  await native.getByRole('button',{name:'Buckets & Lifecycle'}).click();
  await native.locator('#buckets table').waitFor({timeout:20000});
  await native.locator('#bucketName').fill('demo-native');
  native.once('dialog',dialog=>dialog.accept());
  await native.getByRole('button',{name:'Save (admin)',exact:true}).click();
  await native.getByText('Bucket policy saved.').waitFor({timeout:20000});
  await native.locator('#buckets').getByText('demo-native',{exact:true}).waitFor({timeout:20000});
  assert.equal(adminPolicy.name,'demo-native');
  assert.ok(adminCalls.some(c=>c.path==='/ui/api/buckets'&&c.method==='POST'));
  assert.equal((await native.locator('body').innerText()).includes(token),false);
  assert.equal(native.url().includes(token),false);
  const noOpener=await context.newPage();await noOpener.goto(native.url());
  await noOpener.getByText('Open a node administration link from the active Kagi terminal.').waitFor();await noOpener.close();
  await page.bringToFront();
  assert.equal((await page.locator('body').innerText()).includes(token),false);assert.equal(page.url().includes(token),false);
  const beforeCli=count;
  await input.focus();await input.fill('kagi-get demo/cli-test');
  await page.waitForFunction(()=>document.querySelector('.pt-native-caret')?.parentElement.textContent.includes('kagi-get demo/cli-test'));
  await input.press('Enter');
  await page.getByRole('button',{name:'Run browser action: kagi live get demo/cli-test',exact:true}).click();
  await page.getByText(/LIVE KAGI COMMAND COMPLETED:[\s\S]*CLI object read succeeded/).waitFor({timeout:30000});
  assert.equal(count,beforeCli+1);await caretVisible();assert.equal(await input.isEnabled(),true);
  await page.getByRole('button',{name:'Stop Zsh'}).click();await panel.waitFor({state:'detached'});
  await viewer.getByText(/originating session ended/).waitFor();assert.equal(await viewer.locator('#node-data').innerText(),'');await viewer.close();await adminPanel.waitFor({state:'detached'});await native.getByText(/Originating session ended/).waitFor();assert.equal(await native.locator('main').isVisible(),false);assert.equal(await native.getByRole('button',{name:'Sign in',exact:true}).isDisabled(),true);await native.close();
  await page.waitForFunction(()=>!document.querySelector('.pt-node-console'));
  for(let i=0;i<30&&!closed;i++)await page.waitForTimeout(100);assert.equal(closed,true,'stop requests session close');assert.deepEqual(errors,[]);
  console.log('Mock API only: seven READY links, real Zsh start, scoped reads, native administration login and bucket mutation, manual refresh, wrong node rejected, stop and no token leakage.');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1);});
