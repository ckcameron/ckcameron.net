/* Genuine native curl in the NIC-less guest. Mock only the already deployed
 * broker; never start a paid demo. Assert real HTTP request/result and safety. */
const assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const fs=require('node:fs');
const path=require('node:path');
let pw;try{pw=require('playwright');}catch{pw=require('playwright-core');}
(async()=>{
 const origin=new URL(process.env.TEST_PORTFOLIO_URL||'http://127.0.0.1:8912').origin;
 const opts={headless:true};if(process.env.CHROMIUM_EXECUTABLE)opts.executablePath=process.env.CHROMIUM_EXECUTABLE;
 if(process.env.CHROMIUM_NO_SANDBOX==='1')opts.args=['--no-sandbox','--disable-dev-shm-usage','--single-process'];
 const browser=await pw.chromium.launch(opts);
 try{
  const page=await browser.newPage({viewport:{width:1100,height:900}}),calls=[],errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.route('**/*',r=>r.request().url().startsWith(origin+'/')?r.continue():r.abort());
  const sid='curl-local-smoke',token='mock-curl-secret',expiresAt=Math.floor(Date.now()/1000)+1800;
  let mailbox=null,objects=new Map();
  const sample=fs.readFileSync(path.join(__dirname,'../scripts/zsh/kagi-samples/sample-1024.txt'));
  await page.route(origin+'/api/demo/**',async r=>{
   const req=r.request(),p=new URL(req.url()).pathname;let status=200,result={};
   if(p.endsWith('/health'))result={enabled:true};
   else if(p.endsWith('/sessions')){status=202;result={sessionId:sid,token,state:'starting',expiresAt};}
   else{
    assert.ok(p.includes('/'+sid));
    assert.equal(req.headers().authorization,'Bearer '+token);
    if(p.endsWith('/commands')){
      const command=req.postDataJSON();calls.push(command);
      const {key}=command;let output;
      if(command.command==='status')output=JSON.stringify({leader:'mock-verified-leader'});
      else if(command.command==='put'){objects.set(key,Buffer.from(command.value));output=JSON.stringify({status:'committed'});}
      else if(command.command==='import'){assert.equal(command.url,'https://www.ckcameron.net/assets/kagi-samples/sample-1024.txt');objects.set(key,sample);output=JSON.stringify({status:'committed'});}
      else if(command.command==='download')output=JSON.stringify({type:'kagi-download-v1',key,base64:objects.get(key).toString('base64')});
      else if(command.command==='delete'){objects.delete(key);output='DELETE '+key+': accepted.';}
      else throw Error('Unexpected command');
      mailbox={commandId:'curl-'+calls.length,commandState:'completed',output};status=202;result={commandId:mailbox.commandId};
    }else if(p.endsWith('/close')){status=202;result={state:'closing'};}
    else result={sessionId:sid,state:'ready',expiresAt,remainingCommands:24-calls.length,...mailbox};
   }
   await r.fulfill({status,contentType:'application/json',body:JSON.stringify(result)});
  });
  await page.goto(origin+'/terminal.html',{waitUntil:'domcontentloaded'});
  await page.getByText('REAL ZSH / OFFLINE VM',{exact:true}).waitFor({timeout:185000});
  const input=page.locator('#portfolio-command'),log=page.locator('#portfolio-terminal-log');
  async function ready(){await page.waitForFunction(()=>{const c=document.querySelector('.pt-native-caret');let s='';for(let n=c?.previousSibling;n;n=n.previousSibling)s=n.textContent+s;return s.trimEnd().endsWith('❯');},{},{timeout:60000});}
  // Native ZLE can wrap a long draft or temporarily move its caret while
  // redrawing syntax colours. Wait at the actual insertion point, as the
  // main native-shell smoke does, rather than searching historical rows.
  async function send(command){
   await ready();await input.fill(command);
   await page.waitForFunction(v=>{const c=document.querySelector('.pt-native-row .pt-native-caret');if(!c)return false;let prefix='';for(let n=c.previousSibling;n;n=n.previousSibling)prefix=n.textContent+prefix;const rows=[...document.querySelectorAll('.pt-native-row')],i=rows.indexOf(c.closest('.pt-native-row'));return (rows.slice(Math.max(0,i-3),i).map(el=>el.textContent).join('')+prefix).trimEnd().endsWith(v.trimEnd().slice(-20));},command,{timeout:60000}).catch(async e=>{console.error('Native input:',command,'\n', (await log.innerText()).slice(-4000));throw e;});
   await input.press('Enter');
  }
  async function see(text){await log.locator('.pt-native-row').filter({hasText:text}).last().waitFor({timeout:60000});}
  await send('curl --version | head -1');await see(/curl 8\.14\.1/);
  await send('kagi-demo up');
  await page.getByRole('button',{name:'Run browser action: kagi live start',exact:true}).click();
  await page.getByText(/KAGI \/ GETTING STARTED/).first().waitFor({timeout:15000});
  async function op(command,method,expected,out){
   await send(command);
   // Previous operations deliberately retain disabled approval buttons in
   // scrollback. Wait for the new live request, not a matching stale control.
   const button=page.getByRole('button',{name:'Allow curl '+method,exact:true}).and(page.locator('button:not([disabled])'));
   await button.waitFor({timeout:180000});
   assert.equal(await button.count(),1);
   assert.equal(calls.length,expected-1,'no action before trusted click');
   await button.click();await see(out);await ready();assert.equal(calls.length,expected);
   console.log('Native curl operation',expected,method,'verified');
  }
  const curl='curl -sS --unix-socket $KAGI_SOCKET ';
  await op(curl+'$KAGI_URL/v1/raft/status','GET',1,/mock-verified-leader/);
  await op(curl+"-T /opt/kagi/samples/sample-1024.txt $KAGI_URL/v1/object/demo/native",'PUT',2,/"committed"/);
  await op(curl+'-o /tmp/native $KAGI_URL/v1/object/demo/native; sha256sum /tmp/native','GET',3,new RegExp(createHash('sha256').update(sample).digest('hex')));
  await op(curl+'-X DELETE $KAGI_URL/v1/object/demo/native','DELETE',4,/DELETE demo\/native: accepted/);
  await send(curl+'-i $KAGI_URL/anything-else');await see(/403 Forbidden/);assert.equal(calls.length,4);
  await send(curl+'$KAGI_URL/v1/raft/status');
  const pending=page.getByRole('button',{name:'Allow curl GET',exact:true}).and(page.locator('button:not([disabled])'));
  await pending.waitFor({timeout:180000});assert.equal(await pending.count(),1);
  const cancel=pending.locator('..').getByRole('button',{name:'Cancel',exact:true});
  await cancel.click();await see(/Operation cancelled/);assert.equal(calls.length,4);
  assert.equal(objects.size,0);assert.deepEqual(errors,[]);assert.ok(!(await log.innerText()).includes(token));
  console.log('Genuine native curl, exact sample bytes, browser approval, rejection and cancellation verified.');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
