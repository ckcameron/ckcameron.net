'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const {Shell,Simulation,LiveDemo,tokenize,resolvePath,kagiRequest,sameOriginApi,inspectConnectionIp,validConnectionIp}=require('../site/assets/terminal.js');

test('strict parser, virtual paths and hidden cat assets',async()=>{
  assert.deepEqual(tokenize('cat ".cats/byte.svg"'),['cat','.cats/byte.svg']);
  assert.deepEqual(tokenize('echo a\\ b "c d"'),['echo','a b','c d']);
  assert.throws(()=>tokenize('echo "unterminated'),/Unfinished/);
  assert.throws(()=>tokenize('x'.repeat(513)),/too long/);
  assert.equal(resolvePath('/home/ck','../../../../etc'),'/etc');
  const shell=new Shell();
  assert.match(await shell.execute('ls'),/projects/);
  assert.doesNotMatch(await shell.execute('ls'),/\.cats/);
  assert.match(await shell.execute('ls -a'),/\.cats/);
  assert.equal((await shell.execute('cat .cats/byte.svg')).cats[0].name,'Ayka');
  assert.equal((await shell.execute('cat .cats/packet.svg')).cats[0].name,'The Cattywampas');
  assert.deepEqual((await shell.execute('cats')).cats.map(g=>[g.name,g.photos.map(p=>p.file)]),[['Ayka',['ayka-1.jpg','ayka-2.jpg']],['The Cattywampas',['cattywampas-1.jpg','cattywampas-2.jpg']],['Ayka & The Cattywampas',['together.jpg']]]);
  assert.equal(await shell.execute('cd .cats'),'');
  assert.equal(await shell.execute('pwd'),'/home/ck/.cats');
  assert.match(await shell.execute('ls'),/packet.svg/);
  await assert.rejects(shell.execute('cat /etc/passwd'),/not found/);
  await assert.rejects(shell.execute('curl https://example.invalid'),/command not found/);
  assert.equal(await shell.execute('echo <script>alert(1)</script>'),'<script>alert(1)</script>');
});

test('navigation, games, crypto and bounded local exercises',async()=>{
  const shell=new Shell({random:()=>.4,now:()=>100000});
  assert.deepEqual(await shell.execute('arch'),{link:'https://github.com/ckcameron/ckcameron.net/blob/main/README.md#aws-architecture',label:'Portfolio architecture documentation on GitHub'});
  assert.equal((await shell.execute('deploy')).link,'downloads/portfolio-deployment.zip');
  assert.deepEqual(await shell.execute('go about'),{link:'about.html',label:'Open about',navigate:true});
  assert.deepEqual(await shell.execute('sudo rm -rf /'),{sudo:true});
  assert.equal(await shell.execute('base64 encode hello'),'aGVsbG8=');
  assert.equal(await shell.execute('base64 decode aGVsbG8='),'hello');
  assert.equal(await shell.execute('hex decode 6869'),'hi');
  assert.equal(await shell.execute('rot13 Hello'),'Uryyb');
  await assert.rejects(shell.execute('base64 decode !!!'),/Invalid/);
  assert.match(await shell.execute('hash abc'),/ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad/);
  assert.match(await shell.execute('guess start'),/1 to 20/);
  assert.equal(await shell.execute('guess 1'),'Higher.');
  assert.match(await shell.execute('guess 9'),/Correct!/);
  assert.match(await shell.execute('ports'),/no probes or network requests/);
});

test('simulation explicitly distinguishes synthetic quorum and object state',async()=>{
  const shell=new Shell();
  assert.match(await shell.execute('kagi live start'),/API unavailable/);
  assert.match(await shell.execute('kagi sim start'),/SIMULATION ONLY/);
  assert.match(await shell.execute('kagi sim put demo/hello "hello world"'),/commit 1/);
  assert.equal(await shell.execute('kagi sim get demo/hello'),'SIMULATION: hello world');
  for(let i=0;i<4;i++) await shell.execute('kagi sim failover');
  await assert.rejects(shell.execute('kagi sim get demo/hello'),/no metadata quorum/);
  await shell.execute('kagi sim restore');
  assert.match(await shell.execute('kagi sim delete demo/hello'),/commit 2/);
  assert.match(await shell.execute('kagi sim get demo/hello'),/404/);
  assert.match(await shell.execute('kagi sim stop'),/cleared all in-memory/);
  await assert.rejects(shell.execute('kagi sim status'),/start/i);
  assert.throws(()=>kagiRequest('put',['/etc/passwd','oops']),/key like/);
  assert.throws(()=>kagiRequest('put',['demo/x','x'.repeat(513)]),/512/);
  assert.throws(()=>kagiRequest('status',['anything']),/Usage/);
});

const res=(status,data)=>({ok:status>=200&&status<300,status,json:async()=>data});
test('disabled live API does not launch session or use external origins',async()=>{
  assert.equal(sameOriginApi('https://other.invalid/api/demo'),null);
  assert.equal(sameOriginApi('//other.invalid/api/demo'),null);
  const calls=[];
  const client=new LiveDemo('/api/demo',()=>{},{fetch:async(path,opts)=>{calls.push([path,opts]);return res(404,{});}});
  assert.match(await client.start(),/unavailable or disabled/);
  assert.deepEqual(calls.map(x=>x[0]),['/api/demo/health']);
  assert.equal(calls[0][1].redirect,'error');
  assert.equal(calls[0][1].credentials,'same-origin');
});

test('live session exact allowlist, command result, lease and close contract',async()=>{
  const calls=[],messages=[];let current='starting',commandState=null;
  const expiresAt=2000,token='private-token-that-must-not-be-displayed';
  const fetch=async(path,opts)=>{
    calls.push([path,opts]);
    if(path==='/api/demo/health')return res(200,{enabled:true,maxSeconds:1800});
    if(path==='/api/demo/sessions')return res(202,{sessionId:'abc123',token,state:'starting',expiresAt});
    if(path.endsWith('/commands'))return res(202,{commandId:'cmd1'});
    if(path.endsWith('/heartbeat'))return res(200,{state:current,expiresAt});
    if(path.endsWith('/close'))return res(202,{state:'closing'});
    if(path==='/api/demo/sessions/abc123')return res(200,{state:current,expiresAt,commandId:commandState?'cmd1':null,commandState,output:'worker actual result '+token,remainingCommands:23});
    throw Error('unexpected path '+path);
  };
  const client=new LiveDemo('/api/demo',m=>messages.push(m),{fetch,now:()=>1000});
  try{
    assert.match(await client.start(),/session starting/);
    await assert.rejects(client.command('status',[]),/not ready/);
    current='ready';await client.poll();
    assert.match(client.summary(),/ready/);
    assert.match(messages.join('\n'),/LIVE KAGI SETUP:/);
    assert.match(await client.command('put',['demo/hello','actual text']),/accepted/);
    assert.deepEqual(JSON.parse(calls.at(-1)[1].body),{command:'put',key:'demo/hello',value:'actual text'});
    assert.equal(calls.at(-1)[1].headers.Authorization,'Bearer '+token);
    await assert.rejects(client.command('delete',['demo/hello']),/in progress/);
    commandState='completed';await client.poll();
    assert.match(messages.join('\n'),/worker actual result \[redacted\]/);
    assert.doesNotMatch(messages.join('\n'),new RegExp(token));
    await client.heartbeat();
    assert.match(await client.stop(),/close requested/);
    assert.equal(client.session,null);
  }finally{client.clearSession();}
});

test('CAPTCHA rejection does not launch or retry, and restart requires a verified preflight',async()=>{
  const calls=[];let human=false,launches=0;
  const client=new LiveDemo('/api/demo',()=>{},{now:()=>1000,fetch:async(path,opts)=>{
    calls.push([path,opts.method]);
    if(path.endsWith('/health'))return res(200,{enabled:true});
    if(path==='/assets/kagi-verify.html')return res(human?200:405,{});
    if(path.endsWith('/close'))return res(202,{state:'closing'});
    if(path.endsWith('/sessions')){
      if(!human)return res(405,{});
      return res(202,{sessionId:'session'+(++launches),token:'private-token',state:'starting',expiresAt:2000});
    }
    throw Error('unexpected path '+path);
  }});
  try{
    await assert.rejects(client.start(),/Human verification required/);
    assert.equal(client.session,null);assert.equal(launches,0);
    assert.equal(calls.filter(([p])=>p.endsWith('/sessions')).length,1);
    human=true;await client.start();assert.equal(launches,1);
    human=false;await assert.rejects(client.restart(),/current cluster was not closed/);
    assert.equal(client.session.id,'session1');assert.equal(calls.filter(([p])=>p.endsWith('/close')).length,0);
    human=true;await client.restart();assert.equal(launches,2);assert.equal(client.session.id,'session2');
    assert.deepEqual(calls.slice(-3),[['/assets/kagi-verify.html','GET'],['/api/demo/sessions/session1/close','POST'],['/api/demo/sessions','POST']]);
  }finally{client.clearSession();}
});

test('ambiguous creation never automatically launches again and pagehide requests cleanup',async()=>{
  let posts=0;
  const client=new LiveDemo('/api/demo',()=>{},{now:()=>0,fetch:async(path,opts)=>{
    if(path.endsWith('/health'))return res(200,{enabled:true});
    if(path.endsWith('/sessions')){posts++;throw Error('connection lost');}
    throw Error('unexpected request');
  }});
  await assert.rejects(client.start(),/connection lost/);
  assert.match(await client.start(),/prior launch outcome is unknown/);
  assert.equal(posts,1);
  const requests=[];
  const closer=new LiveDemo('/api/demo',()=>{},{fetch:async(path,opts)=>{requests.push([path,opts]);return res(202,{});}});
  closer.session={id:'abc123',token:'secret-token',state:'ready',expiresAt:2000};
  closer.closeOnPageHide();
  assert.equal(requests[0][0],'/api/demo/sessions/abc123/close');
  assert.equal(requests[0][1].keepalive,true);
  assert.deepEqual(JSON.parse(requests[0][1].body),{token:'secret-token'});
  assert.equal(closer.session,null);
});

test('inspect explicitly requests only connection IP and reports local capabilities without permission or credential reads',async()=>{
  let geoCalls=0,permissionCalls=0,credentialCalls=0;
  const calls=[],notices=[];
  const inspectEnv={
    isSecureContext:true,location:{protocol:'https:'},crypto:{subtle:{}},
    PublicKeyCredential:function PublicKeyCredential(){},
    Intl:{DateTimeFormat:()=>({resolvedOptions:()=>({timeZone:'America/Los_Angeles'})})},
    navigator:{
      userAgent:'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/123.4.5678.99 TestFingerprint',
      platform:'Win32',onLine:true,permissions:{query(){permissionCalls++;throw Error('unexpected');}},
      credentials:{get(){credentialCalls++;throw Error('unexpected');}},
      geolocation:{getCurrentPosition(success,_failure,options){geoCalls++;
        assert.equal(options.enableHighAccuracy,false);assert.equal(options.timeout,10000);
        success({coords:{latitude:34.16945371041566,longitude:-118.38171176773358,altitude:14,accuracy:3}});
      }}
    }
  };
  const shell=new Shell({inspectEnv,notify:n=>notices.push(n),inspectFetch:async(path,opts)=>{
    assert.match(notices.at(-1),/credentialless request/);
    calls.push([path,opts]);
    return new Response(JSON.stringify({ip:'2001:db8::1'}),{status:200,headers:{'content-type':'application/json; charset=utf-8'}});
  }});
  assert.deepEqual(calls,[]);
  const result=await shell.execute('inspect');
  assert.match(result,/Public-facing connection IP.*2001:db8::1/);
  assert.match(result,/Chromium-family.*Windows/);
  assert.match(result,/Timezone: America\/Los_Angeles/);
  assert.match(result,/Secure context: yes/);
  assert.match(result,/WebCrypto.*available.*WebAuthn API: exposed/);
  assert.match(result,/TLS version.*not observable/);
  assert.match(result,/Open ports.*not observable/);
  assert.match(result,/ordinary access and WAF handling applies/);
  assert.match(result,/:-P/);
  assert.doesNotMatch(result,/123\.4|TestFingerprint|Win64|34\.169|118\.381/);
  assert.equal(geoCalls,0);assert.equal(permissionCalls,0);assert.equal(credentialCalls,0);
  assert.equal(calls.length,1);assert.equal(calls[0][0],'/api/inspect');
  const {signal,...opts}=calls[0][1];assert.ok(signal);
  assert.deepEqual(opts,{method:'GET',mode:'same-origin',credentials:'omit',cache:'no-store',redirect:'error',referrerPolicy:'no-referrer',headers:{Accept:'application/json'}});
  const location=await shell.execute('inspect location');
  assert.match(location,/34° latitude, -118° longitude/);
  assert.match(location,/No location was transmitted or persisted/);
  assert.doesNotMatch(location,/34\.169|118\.381|altitude|accuracy/);
  assert.equal(geoCalls,1);assert.equal(permissionCalls,0);assert.equal(credentialCalls,0);
  assert.equal(calls.length,1,'separate geolocation does not request IP');
  assert.deepEqual(shell.history,['inspect','inspect location']);
});

test('inspect rejects malformed/oversized/non-JSON responses and has no third-party fallback',async()=>{
  for(const ip of ['203.0.113.7','2001:db8::1','::ffff:192.0.2.1'])assert.equal(validConnectionIp(ip),true);
  for(const ip of ['https://example.invalid','not-an-ip','999.1.1.1','2001:db8::oops','::1%eth0','1.2.3.4:443','<script>'])assert.equal(validConnectionIp(ip),false);
  const env={isSecureContext:true};
  for(const [status,type,data] of [
    [404,'application/json','{"ip":"203.0.113.1"}'],
    [200,'text/html','{"ip":"203.0.113.1"}'],
    [200,'application/json','{"ip":"203.0.113.1","other":"unexpected"}'],
    [200,'application/json','{"ip":"<script>"}'],
    [200,'application/json','{"ip":"'+('x'.repeat(300))+'"}'],
  ]){
    let count=0;
    assert.equal(await inspectConnectionIp(env,async()=>{count++;return new Response(data,{status,headers:{'content-type':type}});}),null);
    assert.equal(count,1);
  }
  assert.equal(await inspectConnectionIp(env,async()=>{throw Error('offline')}),null);
  assert.equal(await inspectConnectionIp({isSecureContext:false},async()=>{throw Error('must not request')}),null);
});
test('inspect location permission denial or unavailable context is not a fabricated location',async()=>{
  let calls=0;
  const shell=new Shell({inspectEnv:{isSecureContext:true,navigator:{geolocation:{
    getCurrentPosition(_success,failure){calls++;failure({code:1,message:'private device details'});}
  }}}});
  const result=await shell.execute('inspect location');
  assert.match(result,/permission denied/);
  assert.doesNotMatch(result,/private device details|latitude/);
  assert.equal(calls,1);
  const unavailable=new Shell({inspectEnv:{isSecureContext:false,navigator:{geolocation:{
    getCurrentPosition(){throw Error('must not request');}
  }}}});
  assert.match(await unavailable.execute('inspect location'),/unavailable/);
  assert.match(await unavailable.execute('inspect'),/insecure browser context/);
});
test('live imports are command-scoped and downloads decode only matching bounded worker response',async()=>{
  const messages=[],calls=[];let result=null,currentId=0;
  const client=new LiveDemo('/api/demo',m=>messages.push(m),{now:()=>1000,fetch:async(path,opts)=>{
    calls.push([path,opts]);
    if(path.endsWith('/commands'))return res(202,{commandId:'cmd'+(++currentId)});
    return res(200,{state:'ready',expiresAt:2000,commandId:'cmd'+currentId,commandState:'completed',output:result});
  }});
  client.session={id:'abc123',token:'secret-token',state:'ready',expiresAt:2000};
  assert.deepEqual(kagiRequest('import',['demo/x','https://example.com/file']),{command:'import',key:'demo/x',url:'https://example.com/file'});
  assert.throws(()=>kagiRequest('download',['https://example.com']),/key like/);
  await client.command('import',['demo/x','https://example.com/file']);result='committed';await client.poll();
  await client.command('download',['demo/x']);result=JSON.stringify({type:'kagi-download-v1',key:'demo/x',base64:'AP8B'});await client.poll();
  assert.deepEqual(messages.at(-1),{download:Uint8Array.from([0,255,1]),label:'x.bin'});
  await client.command('get',['demo/x']);await client.poll();assert.equal(typeof messages.at(-1),'string');
  await client.command('download',['demo/x']);result=JSON.stringify({type:'kagi-download-v1',key:'demo/y',base64:'AP8B'});await client.poll();assert.match(messages.at(-1),/invalid download/);
  await client.command('download',['demo/x']);result=JSON.stringify({type:'kagi-download-v1',key:'demo/x',base64:'A'.repeat(2736)});await client.poll();assert.match(messages.at(-1),/invalid download/);
  client.clearSession();
});


test('CloudFront inspect reflection uses trusted viewer IP only, rejects non-GET/query and never caches',()=>{
  const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
  const template=fs.readFileSync(path.join(__dirname,'../infrastructure/site.yaml'),'utf8');
  const code=template.split('  ViewerInspect:'+String.fromCharCode(10))[1].split('  DemoOriginRequest:'+String.fromCharCode(10))[0].split('        - |'+String.fromCharCode(10))[1].split('        - HstsHeader:')[0]
    .split(String.fromCharCode(10)).map(line=>line.slice(10)).join(String.fromCharCode(10)).replace('${HstsHeader}','max-age=31536000');
  const handler=vm.runInNewContext(code+String.fromCharCode(10)+'handler');
  const event=(ip,method='GET',uri='/api/inspect',querystring={})=>({
    viewer:{ip},request:{method,uri,querystring,headers:{
      'x-forwarded-for':{value:'198.51.100.9'},'true-client-ip':{value:'192.0.2.9'}
    }}
  });
  for(const ip of ['203.0.113.7','2001:db8::4']){
    const result=handler(event(ip));
    assert.equal(result.statusCode,200);assert.deepEqual(JSON.parse(result.body.data),{ip});
    assert.match(result.headers['cache-control'].value,/private.*no-store/);
    assert.equal(result.headers['cross-origin-resource-policy'].value,'same-origin');
    assert.equal(result.headers['access-control-allow-origin'],undefined);
    assert.equal(result.headers['set-cookie'],undefined);
  }
  for(const method of ['HEAD','POST','OPTIONS','PUT']){
    const denied=handler(event('203.0.113.7',method));
    assert.equal(denied.statusCode,405);assert.equal(denied.headers.allow.value,'GET');
    assert.doesNotMatch(denied.body.data,/203\.0\.113\.7/);
  }
  assert.equal(handler(event('203.0.113.7','GET','/api/inspect')).statusCode,200);
  assert.equal(handler(event('203.0.113.7','GET','/api/inspect/')).statusCode,404);
  assert.equal(handler(event('203.0.113.7','GET','/api/inspect',{secret:{value:'not-reflected'}})).statusCode,400);
  assert.equal(handler(event(undefined)).statusCode,503);
  assert.doesNotMatch(code,/console\.|request\.headers|fetch\(/);
});


test('terminal keyboard focus policy preserves desktop typing, touch gesture and unrelated controls',()=>{
  const {keyboardEligible,keyboardFocusDecision,keyboardHint}=require('../site/assets/terminal.js');
  const ready={state:'ready',visible:true,prank:false,hidden:false,coarse:false,target:'document',manual:false};
  assert.equal(keyboardEligible(ready),true);
  for(const change of [{state:'booting'},{visible:false},{prank:true},{hidden:true}]){
    assert.equal(keyboardEligible({...ready,...change}),false);
    assert.equal(keyboardFocusDecision({...ready,...change}),null);
  }
  assert.equal(keyboardFocusDecision(ready),'input');
  assert.equal(keyboardFocusDecision({...ready,target:'log'}),'input');
  assert.equal(keyboardFocusDecision({...ready,target:'start',manual:true}),'input');
  assert.equal(keyboardFocusDecision({...ready,target:'start',manual:false}),null);
  assert.equal(keyboardFocusDecision({...ready,target:'other',manual:true}),null);
  assert.equal(keyboardFocusDecision({...ready,coarse:true}),null);
  assert.equal(keyboardFocusDecision({...ready,state:'idle',target:'input',manual:true}),'start');
  assert.equal(keyboardFocusDecision({...ready,state:'idle',target:'other',manual:true}),null);
  assert.match(keyboardHint('ready',true),/Keyboard active/);
  assert.match(keyboardHint('ready',false),/Click or tap/);
  assert.match(keyboardHint('booting',false),/Booting/);
  assert.match(keyboardHint('idle',false),/Start Zsh/);
});

test('native browser bridge never pretends simulated maintenance touched real fragments',async()=>{
  const shell=new Shell();
  await shell.execute('kagi sim start');
  assert.match(await shell.execute('kagi sim scrub demo/missing'),/404 object not found/);
  await shell.execute('kagi sim put demo/keyboard "ok"');
  assert.match(await shell.execute('kagi sim repair demo/keyboard'),/no physical fragments or IO exist/);
  assert.match(await shell.execute('kagi sim smoke'),/no real smoke test was run/);
  await shell.execute('kagi sim stop');
});

test('startup stage history rejects forged/reordered/regressive data',()=>{
  const {validatedStages,verifiedProvenance,STARTUP_IDS}=require('../site/assets/terminal.js');
  const stages=STARTUP_IDS.map((id,i)=>({id,elapsedSeconds:i}));
  assert.deepEqual(validatedStages(stages),stages);
  assert.equal(validatedStages(stages.slice(0,1),stages),null);
  assert.equal(validatedStages([{id:'ready',elapsedSeconds:0}]),null);
  assert.equal(validatedStages([{id:'admitted',elapsedSeconds:0,raw:'secret'}]),null);
  assert.equal(validatedStages([...stages,{id:'ready',elapsedSeconds:9}]),null);
  assert.equal(verifiedProvenance({mode:'prebuilt',sourceRevision:'a'.repeat(40),imageDigest:'sha256:'+'b'.repeat(64)}).sourceRevision,'a'.repeat(40));
  assert.equal(verifiedProvenance({mode:'build',sourceRevision:'a'.repeat(40),imageDigest:'sha256:'+'b'.repeat(64)}),null);
});
test('live startup retains observed stages through skipped polls and stops animation on close',async()=>{
  const {STARTUP_IDS}=require('../site/assets/terminal.js');
  let count=1;
  const messages=[];
  const fetch=async(path,opts)=>{
    if(path.endsWith('/health'))return res(200,{enabled:true});
    const fields={sessionId:'abc123',token:'test-token',state:'starting',expiresAt:2000,startupStages:STARTUP_IDS.slice(0,count).map((id,i)=>({id,elapsedSeconds:i}))};
    if(path.endsWith('/sessions'))return res(202,fields);
    if(path.endsWith('/close'))return res(202,{state:'closing'});
    return res(200,fields);
  };
  const client=new LiveDemo('/api/demo',x=>messages.push(x),{fetch,now:()=>1000});
  try{
    await client.start();count=5;await client.poll();await client.poll();
    assert.equal(messages.filter(m=>m.startupProgress).length,2);
    assert.equal(messages.at(-1).startupProgress.stages.length,5);
    await client.stop();assert.equal(messages.at(-1).startupProgress.state,'ended');
  }finally{client.clearSession();}
});

test('Kagi stage updates validate elapsed times and preserve the exact observed prefix',async()=>{
  const {validatedStages,LiveDemo,STARTUP_IDS}=require('../site/assets/terminal.js');
  const first={id:'admitted',elapsedSeconds:0};
  for(const malformed of [null,{},[null],[{id:'admitted',elapsedSeconds:-1}],
      [{id:'admitted',elapsedSeconds:1801}],[{id:'admitted',elapsedSeconds:0.5}],
      [{id:'admitted',elapsedSeconds:2},{id:'worker-started',elapsedSeconds:1}]])
    assert.equal(validatedStages(malformed),null);
  assert.equal(validatedStages([{id:'admitted',elapsedSeconds:1}],[first]),null);
  const out=[],client=new LiveDemo('/api/demo',value=>out.push(value),{now:()=>1000});
  client.updateStartup({startupStages:[first]});
  assert.equal(out.length,0);
  client.session={id:'abc123',state:'starting',expiresAt:2000};
  client.updateStartup({startupStages:[]});
  assert.equal(out.length,0);
  client.updateStartup({startupStages:[first],provenance:{mode:'prebuilt',sourceRevision:'a'.repeat(40),imageDigest:'sha256:'+'b'.repeat(64)}});
  assert.equal(out.at(-1).startupProgress.provenance.imageDigest,'sha256:'+'b'.repeat(64));
  client.updateStartup({startupStages:[{id:'worker-started',elapsedSeconds:0}]});
  assert.equal(out.length,1);
  client.session.state='ready';
  client.updateStartup({startupStages:STARTUP_IDS.map((id,i)=>({id,elapsedSeconds:i}))});
  assert.equal(out.at(-1).startupProgress.state,'ready');
  assert.equal(out.at(-1).startupProgress.stages.length,9);
  client.clearSession();
  assert.equal(out.length,2);
});

test('expired startup stops the progress indicator; temporary poll errors are not repeated',async()=>{
  const {LiveDemo}=require('../site/assets/terminal.js');
  let status=500;
  const notices=[];
  const client=new LiveDemo('/api/demo',x=>notices.push(x),{now:()=>1000,fetch:async()=>res(status,{})});
  client.session={id:'abc123',token:'test-token',state:'starting',expiresAt:2000,startupStages:[{id:'admitted',elapsedSeconds:0}]};
  await client.poll();await client.poll();
  assert.equal(notices.filter(x=>typeof x==='string'&&x.includes('status unavailable')).length,1);
  status=410;await client.poll();
  assert.equal(client.session,null);
  assert.equal(notices.at(-2).startupProgress.state,'ended');
  assert.match(notices.at(-1),/session expired/);
  client.session={id:'abc123',state:'starting',expiresAt:2000,startupStages:[{id:'admitted',elapsedSeconds:0}]};
  assert.match(await client.stop(),/already expired/);
  assert.equal(client.session,null);
});

test('educational build walkthrough is always simulated and shows only validated cached provenance',()=>{
  const {buildWalkthrough}=require('../site/assets/terminal.js');
  const valid=buildWalkthrough({mode:'prebuilt',sourceRevision:'a'.repeat(40),imageDigest:'sha256:'+'b'.repeat(64)},[{id:'admitted',elapsedSeconds:0}]);
  assert.match(valid.label,/SIMULATION ONLY/);
  assert.match(valid.lines.at(-1),/No source checkout, compilation, scan or new image build/);
  assert.match(valid.evidence,/Actual cached release: source a{40}/);
  assert.match(valid.telemetry,/real observations separately/);
  const invalid=buildWalkthrough({mode:'prebuilt',sourceRevision:'<script>',imageDigest:'invalid'});
  assert.match(invalid.evidence,/not reported/);
  assert.match(invalid.telemetry,/Structured startup milestones are not reported/);
  // Reject the whole malformed provenance value, not selected HTML tags.
  assert.deepEqual(invalid,buildWalkthrough(null));
  const mixedCase=buildWalkthrough({mode:'prebuilt',sourceRevision:'<ScRiPt>',imageDigest:'sha256:'+'b'.repeat(64)});
  const badDigest=buildWalkthrough({mode:'prebuilt',sourceRevision:'a'.repeat(40),imageDigest:'<SCRIPT>'});
  assert.deepEqual(mixedCase,buildWalkthrough(null));
  assert.deepEqual(badDigest,buildWalkthrough(null));
});
test('walkthrough is emitted once for accepted live launch and independent of actual readiness',async()=>{
  const {LiveDemo}=require('../site/assets/terminal.js');
  let state='starting',posts=0;const notifications=[];
  const client=new LiveDemo('/api/demo',x=>notifications.push(x),{now:()=>1000,fetch:async(path,opts)=>{
    if(path.endsWith('/health'))return res(200,{enabled:true});
    if(path.endsWith('/sessions')){posts++;return res(202,{sessionId:'abc123',token:'secret',state:'starting',expiresAt:2000});}
    return res(200,{state,expiresAt:2000});
  }});
  try{
    await client.start();await client.start();
    assert.equal(posts,1);
    assert.equal(notifications.filter(x=>x.buildWalkthrough).length,1);
    assert.match(notifications[0].buildWalkthrough.telemetry,/not reported/);
    assert.match(notifications[0].buildWalkthrough.evidence,/not reported/);
    assert.match(client.summary(),/starting/);
    await assert.rejects(client.command('status',[]),/not ready/);
    state='ready';await client.poll();
    assert.match(client.summary(),/ready/);
  }finally{client.clearSession();}
});

const {consoleCapability,consoleResult,CONSOLE_NODES,CONSOLE_VIEWS}=require('../site/assets/terminal.js');
const consoleCap=id=>({sessionId:id,state:'ready',consoleNodes:[...CONSOLE_NODES],consoleViews:[...CONSOLE_VIEWS]});
const metric={readBytesPerSecond:1.25,writeBytesPerSecond:0,readIops:null,writeIops:3};
const nodeRow={id:'demo-host-1',reachable:true,role:'leader',leader:'demo-host-1',site:'site1',rack:'rack1',term:2,commitIndex:10};
const nativeViews={summary:{local:nodeRow,metrics:metric,cluster:{objects:2,logical_bytes:10,physical_bytes:20,capacity_bytes:30,fragments:6,healthy_resources:42},nodes:[nodeRow]},cluster:{viewer:true,leader:'demo-host-1',term:2,quorum:4,commitIndex:10,appliedIndex:10,voters:[...CONSOLE_NODES],nodes:[nodeRow],taskCounts:{'demo-host-1':{queued:0,running:1,recent:2}}},telemetry:{sampleUnixMs:12000,metrics:metric},objects:{objects:[{key:'demo/hello',bytes:10,version:1,data_shards:2,parity_shards:4}],truncated:false},buckets:{buckets:[{name:'demo',versioning:true,retentionMode:'none',retainUntilUnixMs:null,legalHold:false}],truncated:true}};
const consoleEnvelope=(view,data=nativeViews[view],node='demo-host-1')=>JSON.stringify({type:'kagi-console-view-v1',node,view,data});
test('native node view schemas are exact, bounded, fixed and session scoped',()=>{
 assert.equal(consoleCapability(consoleCap('session1'),'session1'),true);
 for(const data of [consoleCap('session2'),{}, {...consoleCap('session1'),state:'starting'}, {...consoleCap('session1'),consoleNodes:['demo-host-1']}, {...consoleCap('session1'),consoleViews:['summary','admin']}])assert.equal(consoleCapability(data,'session1'),false);
 for(const view of CONSOLE_VIEWS){const expected={node:'demo-host-1',view};const normalized=JSON.parse(consoleEnvelope(view));if(view==='objects')normalized.data.objects[0].version='1';assert.deepEqual(consoleResult(consoleEnvelope(view),expected,'secret'),normalized);assert.equal(consoleResult(consoleEnvelope(view),{...expected,node:'demo-host-2'},'secret'),null);assert.equal(consoleResult(consoleEnvelope(view,{...nativeViews[view],unknown:'x'}),expected,'secret'),null);}
 const expected={node:'demo-host-1',view:'summary'};
 for(const raw of ['{','x'.repeat(4097),consoleEnvelope('summary',{...nativeViews.summary,local:{...nodeRow,id:'demo-host-2'}}),consoleEnvelope('summary',{...nativeViews.summary,nodes:[nodeRow,nodeRow]}),consoleEnvelope('summary',{...nativeViews.summary,metrics:{...metric,readIops:-1}}),consoleEnvelope('summary',{...nativeViews.summary,local:{...nodeRow,site:'<> unsafe'}})])assert.equal(consoleResult(raw,expected,'secret'),null);
 assert.equal(consoleResult(consoleEnvelope('summary'),expected,'site1'),null);
 assert.equal(consoleResult(consoleEnvelope('cluster',{...nativeViews.cluster,viewer:false}),{node:'demo-host-1',view:'cluster'}),null);
 assert.equal(consoleResult(consoleEnvelope('objects',{objects:Array(13).fill(nativeViews.objects.objects[0]),truncated:true}),{node:'demo-host-1',view:'objects'}),null);
 assert.equal(consoleResult(consoleEnvelope('buckets',{buckets:[{...nativeViews.buckets.buckets[0],retentionMode:'other'}],truncated:false}),{node:'demo-host-1',view:'buckets'}),null);
});
test('node links require verified READY and manual reads share the mailbox budget; stale and wrong results never render',async()=>{
 const messages=[],calls=[];let current={state:'starting'},now=1000,seq=0;
 const client=new LiveDemo('/api/demo',m=>messages.push(m),{now:()=>now,fetch:async(path,opts)=>{
  calls.push([path,opts]);if(path.endsWith('/health'))return res(200,{enabled:true});
  if(path.endsWith('/sessions'))return res(202,{sessionId:'session1',token:'private-token',state:'starting',expiresAt:2000});
  if(path.endsWith('/commands'))return res(202,{commandId:'c'+(++seq)});
  if(path.endsWith('/close'))return res(202,{});
  return res(200,{expiresAt:2000,remainingCommands:24,...current});
 }});
 try{
  await client.start();await assert.rejects(client.console('demo-host-1','summary'),/unavailable/);
  current={state:'ready'};await client.poll();assert.equal(client.consoleState(),null);assert.match(client.showNodes(),/unavailable/);
  current=consoleCap('session2');await client.poll();assert.equal(client.consoleState(),null);
  current={...consoleCap('session1'),remainingCommands:25};await client.poll();assert.equal(client.consoleState(),null);
  current=consoleCap('session1');await client.poll();assert.equal(client.consoleState().remaining,24);assert.match(client.showNodes(),/kagi live put/);
  await assert.rejects(client.console('127.0.0.1','summary'),/Unknown/);await assert.rejects(client.console('demo-host-1','admin'),/Unknown/);assert.equal(seq,0);
  await client.console('demo-host-1','summary');assert.equal(seq,1);assert.deepEqual(JSON.parse(calls.at(-1)[1].body),{command:'console',node:'demo-host-1',view:'summary'});assert.equal(calls.at(-1)[1].headers.Authorization,'Bearer private-token');
  await assert.rejects(client.console('demo-host-2','summary'),/in progress/);
  current={...consoleCap('session1'),commandId:'wrong-id',commandState:'completed',output:consoleEnvelope('summary'),remainingCommands:23};await client.poll();assert.equal(messages.filter(x=>x.consoleResult).length,0);
  current={...current,commandId:'c1'};await client.poll();assert.equal(messages.filter(x=>x.consoleResult).length,1);assert.equal(client.consoleState().remaining,23);
  await client.console('demo-host-1','objects');current={...current,commandId:'c2',output:consoleEnvelope('buckets'),remainingCommands:22};await client.poll();assert.equal(messages.filter(x=>x.consoleResult).length,1);assert.equal(messages.filter(x=>x.consoleFailure).length,1);
  current={...current,remainingCommands:0};await client.poll();await assert.rejects(client.console('demo-host-1','summary'),/limit/);assert.equal(seq,2);
  current={...current,state:'closing'};await client.poll();assert.equal(client.session,null);assert.deepEqual(messages.at(-1),{consoleState:null});
  assert.equal(JSON.stringify(messages).includes('private-token'),false);
  await client.start();current=consoleCap('session1');await client.poll();assert.ok(client.consoleState());now=2000001;await client.poll();assert.equal(client.session,null);assert.equal(client.consoleState(),null);
 }finally{client.clearSession();}
});

test('node viewer renderer uses bounded text-only controls, disables during reads and clears on owner loss',async()=>{
 // Small DOM contract double; browser CI separately exercises real DOM and Zsh.
 class E {
  constructor(tag,cls='',text=''){this.tag=tag;this.cls=cls;this.textContent=text;this.children=[];this.attrs={};this.events={};this.isConnected=true;}
  append(...items){this.children.push(...items);}prepend(...items){this.children.unshift(...items);}
  setAttribute(k,v){this.attrs[k]=v;}getAttribute(k){return this.attrs[k]??(k==='href'?this.href:null);}
  addEventListener(k,f){this.events[k]=f;}replaceChildren(...items){this.children=items;}
  remove(){this.isConnected=false;}
  all(){return this.children.flatMap(c=>[c,...c.all()]);}
  querySelectorAll(q){return this.all().filter(x=>q==='.pt-node-links a'?x.tag==='a':x.cls===q.slice(1));}
  querySelector(q){return this.querySelectorAll(q)[0]||null;}
  click(trusted=true){this.events.click?.({isTrusted:trusted,preventDefault(){},stopPropagation(){}});}
 }
 const {createNodeView}=require('../site/assets/terminal.js');
 const log=new E('div');log.insertBefore=x=>log.append(x);let state={generation:1,remaining:24,busy:false},requests=[];
 const owner={consoleState:()=>state,console:async(n,v)=>requests.push([n,v])};
 const v=createNodeView({make:(...x)=>new E(...x),log,input:new E('textarea'),getOwner:()=>owner});
 v.renderState(state);const panel=log.children[0],links=panel.querySelectorAll('.pt-node-links a'),controls=panel.all().filter(e=>e.tag==='button');
 assert.equal(links.length,7);assert.equal(links[2].href,'#kagi-node-demo-host-3');assert.ok(controls.every(x=>x.disabled));assert.match(panel.querySelector('.pt-node-guide').textContent,/kagi live put/);
 links[2].click(false);assert.deepEqual(requests,[]);links[2].click();await Promise.resolve();assert.deepEqual(requests,[['demo-host-3','summary']]);
 state={...state,busy:true};v.renderState(state);assert.ok(controls.every(x=>x.disabled));assert.equal(links[2].attrs['aria-current'],'true');assert.equal(links[2].attrs['aria-disabled'],'true');links[1].click();assert.equal(requests.length,1);
 v.renderResult({generation:2,consoleResult:{node:'demo-host-3',view:'summary',data:{bad:'stale'}}});assert.equal(panel.querySelector('.pt-node-data').children.length,0);
 v.renderResult({generation:1,consoleResult:{node:'demo-host-2',view:'summary',data:{bad:'other node'}}});assert.equal(panel.querySelector('.pt-node-data').children.length,0);
 v.renderResult({generation:1,consoleResult:{node:'demo-host-3',view:'summary',data:{...nativeViews.summary,local:{...nodeRow,id:'demo-host-3'},sampleValues:[1,2],empty:[]}}});
 assert.ok(panel.all().some(e=>e.textContent==='Not reported'));assert.ok(panel.all().some(e=>e.textContent==='No entries observed.'));assert.ok(panel.all().some(e=>e.textContent==='1'));assert.ok(panel.all().some(e=>e.textContent==='commit Index'));
 state={...state,remaining:23,busy:false};v.renderState(state);assert.ok(controls.every(x=>!x.disabled));controls[2].click();await Promise.resolve();assert.equal(requests.at(-1)[1],'telemetry');
 v.renderResult({generation:1,consoleFailure:{node:'demo-host-3',view:'telemetry'}});assert.match(panel.querySelector('.pt-node-status').textContent,/Read failed/);assert.equal(panel.querySelector('.pt-node-data').children.length,0);
 controls[3].click();await Promise.resolve();assert.equal(requests.at(-1)[1],'objects');
 const exact=consoleResult(consoleEnvelope('objects',nativeViews.objects,'demo-host-3').replace('"version":1','"version":1798432384285557879'),{node:'demo-host-3',view:'objects'},'secret');
 v.renderResult({generation:1,consoleResult:exact});assert.ok(panel.all().some(e=>e.textContent==='1798432384285557879'));
 state={...state,remaining:0};v.renderState(state);assert.ok(controls.every(x=>x.disabled));links[1].click();assert.equal(requests.length,3);
 v.renderState(null);assert.equal(panel.isConnected,false);state={generation:2,remaining:24,busy:false};v.renderState(state);assert.equal(log.children.length,2);assert.equal(log.children[1].isConnected,true);
});

test('native MOTD links are exact fixed destinations, never arbitrary guest OSC or URL parsing',()=>{
  const {nativeMotdLink}=require('../site/assets/terminal.js');
  assert.deepEqual(nativeMotdLink('GitHub: https://github.com/ckcameron'),['GitHub: ','https://github.com/ckcameron','']);
  assert.ok(nativeMotdLink('GPG keygrip (last 8): 8A91206E | Public key: https://www.ckcameron.net/assets/ck-cameron-public.asc'));
  assert.ok(nativeMotdLink('Post-quantum OpenPGP key ID: E35C6C140D07987F | Public key: https://www.ckcameron.net/assets/ck-cameron-pq-public.asc'));
  assert.equal(nativeMotdLink('Public key: https://www.ckcameron.net/assets/ck-cameron-public.asc | Discord: ckcameron'),null);
  for(const line of ['GitHub: https://github.com/ckcameron.evil.test','GitHub: javascript:alert(1)','GitHub: https://github.com/ckcameron extra','https://github.com/ckcameron'])assert.equal(nativeMotdLink(line),null);
});


test('centered native contact rows allow only complete fixed public links',()=>{
 const {nativeMotdLinks}=require('../site/assets/terminal.js');
 const groups=[['LinkedIn: https://www.linkedin.com/in/ckcameron','CommonWealth Collective: https://commonwealthcollective.org/'],['GitHub: https://github.com/ckcameron','Substack: https://substack.com/@ckcameron','Patreon: https://patreon.com/CKCameron']];
 for(const group of groups){const line=group.join(' '.repeat(8))+(group.length===2?' '.repeat(8)+'Discord: ckcameron':''),row=' '.repeat(Math.floor((160-line.length)/2))+line,links=nativeMotdLinks(row);assert.equal(links.length,group.length);assert.equal(links.map(x=>x.join('')).join(''),row);assert.equal(nativeMotdLinks(row+'.evil'),null);assert.equal(nativeMotdLinks('x'+row),null);}
 assert.equal(nativeMotdLinks('CommonWealth Collective: https://commonwealthcollective.website/'),null);
 assert.equal(nativeMotdLinks('Public profile / original portrait: https://www.ckcameron.net/profile.html?view=page'),null);
});


test('object version is exact uint64 text before JSON parsing, including legacy native integer and future strings',()=>{
 const expected={node:'demo-host-1',view:'objects'},raw=consoleEnvelope('objects');
 const withVersion=token=>raw.replace('"version":1','"version":'+token);
 for(const digits of ['0','1','9007199254740991','9007199254740992','1798432384285557879','18446744073709551615']){
  for(const token of [digits,JSON.stringify(digits)]){
   const parsed=consoleResult(withVersion(token),expected,'secret');assert.equal(parsed.data.objects[0].version,digits);assert.equal(typeof parsed.data.objects[0].version,'string');
  }
 }
 assert.equal(consoleResult(withVersion('null'),expected,'secret').data.objects[0].version,null);
 // The native object key may itself mention version; lexical conversion applies
 // only to the real version property, never to string data or nested fields.
 assert.equal(consoleResult(withVersion('1798432384285557879').replace('demo/hello','demo/version'),expected,'secret').data.objects[0].key,'demo/version');
 for(const token of ['18446744073709551616','123456789012345678901','-1','-0','01','1.0','1e2','true','{}','[]','"01"','"1.0"','"-1"','"18446744073709551616"','"\\u0031"','""','"1e2"','nullnull','1x'])assert.equal(consoleResult(withVersion(token),expected,'secret'),null,token);
 for(const bad of [
  raw.replace('"version":1','"version":1,"version":2'),
  raw.replace('"version":1','"version":1,"\\u0076ersion":2'),
  raw.replace('"version":1','"\\u0076ersion":1'),
  raw.replace('"version":1','"version":1,"extra\\"version":2'),
  raw.replace('"version":1','"version":1,"hidden":{"version":2}'),
  raw.replace('"version":1','"version":"\\"version\\":1798432384285557879"'),
  raw.replace('"data":','"data":{},"data":'),
  raw.replace('"objects":[','"objects":[],"objects":['),
  raw.replace('demo/hello','demo/hello\\"version'),
  raw.replace('"version":1','"version":1,'),raw+'x',raw.slice(0,-1),raw.replace('"version":1','"version":"unterminated')
 ])assert.equal(consoleResult(bad,expected,'secret'),null,bad);
 // Whitespace is JSON grammar, but noncanonical version forms are not allowed.
 assert.equal(consoleResult(withVersion('1798432384285557879  \n'),expected,'secret').data.objects[0].version,'1798432384285557879');
 assert.equal(consoleResult(withVersion('1798432384285557879'),expected,'1798432384285557879'),null);
 assert.equal(consoleResult(raw.replace('demo/hello','demo/se\\u0063ret'),expected,'secret'),null);
});

test('native image allowlist matches the reviewed static inventory, with no external URL',()=>{
 const {NATIVE_IMAGES}=require('../site/assets/terminal.js');
 const records=require('../scripts/zsh/public-images.json');
 assert.deepEqual(NATIVE_IMAGES,Object.fromEntries(records.map(r=>[r.id,[r.asset,r.caption]])));
 for(const [path,caption] of Object.values(NATIVE_IMAGES)){
  assert.match(path,/^(native-images\/[a-z0-9-]+\.svg|cats\/(ayka-1|cattywampas-1|together)\.jpg)$/);
  assert.ok(caption.length>0);
 }
 assert.equal(Object.hasOwn(NATIVE_IMAGES,'https://evil.invalid'),false);
 assert.equal(Object.hasOwn(NATIVE_IMAGES,'__proto__'),false);
});


test('CloudFront public shortcuts are exact and never forward viewer input',()=>{
 const fs=require('node:fs'),vm=require('node:vm');
 const yaml=fs.readFileSync(require('node:path').join(__dirname,'../infrastructure/site.yaml'),'utf8');
 const resource=yaml.split('  ViewerGithubRedirect:\n')[1].split('  ViewerInspect:\n')[0];
 const code=resource.split('        - |\n')[1].split('        - HstsHeader:')[0].replaceAll('${HstsHeader}','max-age=31536000');
 const handler=vm.runInNewContext(code+'\nhandler');
 const paths={'/github':'https://github.com/ckcameron','/linkedin':'https://www.linkedin.com/in/ckcameron','/resume':'https://ckcameron.net/career.html#resume-downloads','/pubkey':'https://ckcameron.net/assets/ck-cameron-public.asc','/patreon':'https://patreon.com/CKCameron',...Object.fromEntries(['ckcameron.net','freebsd-src','kagi-object-store','python-blocklists','spamalot','XNUBSD'].map(name=>['/'+name,'https://github.com/ckcameron/'+name]))};
 for(const method of ['GET','HEAD'])for(const [path,expected] of Object.entries(paths))for(const uri of [path,path+'/']){
  const result=handler({request:{method,uri,querystring:{next:{value:'https://evil.invalid/'}},headers:{host:{value:'evil.invalid'}}}});
  assert.equal(result.statusCode,302);assert.equal(result.headers.location.value,expected);
  assert.equal(result.headers['cache-control'].value,'no-store');
 }
 for(const [uri,method] of [['/','GET'],['/githubx','GET'],['/github/other','GET'],['/GitHub','GET'],['/api/inspect','GET'],['/github','POST'],['/github','OPTIONS'],['/linkedin//','GET'],['/github%2F','GET'],['/xnubsd','GET'],['/kagi-object-store/other','HEAD'],['/not-a-public-repo','GET'],['/__proto__','GET'],['/constructor','GET']]){
  const request={uri,method};assert.equal(handler({request}),request);
 }
 const behavior=yaml.split('        DefaultCacheBehavior:')[1].split('        ViewerCertificate:')[0];
 assert.match(behavior,/FunctionARN: !GetAtt ViewerGithubRedirect.FunctionMetadata.FunctionARN/);
});


test('decorative shader yields to native boot until real readiness or cancellation',()=>{
 const fs=require('node:fs'),vm=require('node:vm');
 const callbacks=new Map(),frames=new Map();let id=0,draws=0,mediaListener;
 const noop=()=>{};
 const gl=new Proxy({drawArrays(){draws++;},getShaderParameter:()=>true,getProgramParameter:()=>true,
  createShader:()=>({}),createProgram:()=>({}),createBuffer:()=>({}),createTexture:()=>({})},
 {get:(target,key)=>target[key]??noop});
 const canvas={getContext:()=>gl,addEventListener:noop};
 const media={matches:false,addEventListener:(name,cb)=>{mediaListener=cb;}};
 const document={hidden:false,querySelector:()=>canvas,
  createElement:()=>({getContext:()=>({fillText:noop})}),
  documentElement:{classList:{toggle:noop}},
  addEventListener:(name,cb)=>callbacks.set(name,cb)};
 const source=fs.readFileSync(require('node:path').join(__dirname,'../site/assets/ascii-shader.js'),'utf8');
 const requestAnimationFrame=cb=>{frames.set(++id,cb);return id;};
 const cancelAnimationFrame=n=>frames.delete(n);
 vm.runInNewContext(source,{document,window:{addEventListener:noop},matchMedia:()=>media,
  requestAnimationFrame,cancelAnimationFrame,innerWidth:1100,innerHeight:900,performance:{now:()=>1}});
 const state=detail=>callbacks.get('portfolio:guest-state')({detail});
 const tick=()=>{const next=[...frames.values()];frames.clear();for(const fn of next)fn(1000);};
 assert.equal(frames.size,1,'normal backdrop animates');
 state('booting');assert.equal(frames.size,0,'initial boot freezes decorative backdrop');
 const frozen=draws;
 for(const phase of ['download','initializing','loaded','emulating','shell']){state(phase);tick();}
 assert.equal(draws,frozen,'intermediate CPU/shell phases cannot animate backdrop');
 state('ready');assert.equal(frames.size,1,'the real ready prompt restores animation');
 state('booting');assert.equal(frames.size,0,'retry freezes again');
 state('idle');assert.equal(frames.size,1,'cancellation or error restores animation');
 state('booting');mediaListener({matches:true});state('idle');assert.equal(frames.size,0,'reduced motion still respected');
});

test('native admin capability and responses are scoped to exact session, node and command',async()=>{
 const {validateAdminResult}=require('../site/assets/terminal.js'),zlib=require('node:zlib');
 const encoded=JSON.stringify({type:'kagi-admin-response-v1',node:'demo-host-1',path:'/ui',status:200,
   contentType:'application/json',size:22,deflate:zlib.deflateSync('{"authenticated":true}').toString('base64')});
 const request={node:'demo-host-1',path:'/ui'};
 assert.ok(validateAdminResult(encoded,request,'private-token'));
 for(const invalid of ['{','x'.repeat(24577),encoded.replace('demo-host-1','demo-host-2'),encoded.replace('"/ui"','"/v1"'),
  encoded.replace('"size":22','"size":524289'),encoded.replace('"status":200','"status":100'),encoded.replace('"application/json"','"text/html"'),
  encoded.replace('"deflate":','"extra":0,"deflate":')])assert.equal(validateAdminResult(invalid,request,'private-token'),null);
 assert.equal(validateAdminResult(encoded,request,'demo-host-1'),null);
 let current=consoleCap('session1'),seq=0;const messages=[],calls=[];
 const client=new LiveDemo('/api/demo',m=>messages.push(m),{now:()=>1000,fetch:async(path,opts)=>{
  calls.push([path,opts]);if(path.endsWith('/health'))return res(200,{enabled:true});
  if(path.endsWith('/sessions'))return res(202,{sessionId:'session1',token:'private-token',state:'starting',expiresAt:2000});
  if(path.endsWith('/commands'))return res(202,{commandId:'a'+(++seq)});
  return res(200,{expiresAt:2000,remainingCommands:24,...current});
 }});
 try{
  await client.start();await client.poll();
  await assert.rejects(client.admin('demo-host-1','GET','/ui',''),/not available/);
  current={...current,adminNodes:[...CONSOLE_NODES]};await client.poll();assert.equal(client.consoleState().admin,true);
  for(const args of [['other','GET','/ui',''],['demo-host-1','TRACE','/ui',''],['demo-host-1','GET','https://test.invalid',''],['demo-host-1','POST','/ui','x'.repeat(2733)]])
   await assert.rejects(client.admin(...args),/not available/);
  await client.admin('demo-host-1','GET','/ui','');
  assert.deepEqual(JSON.parse(calls.at(-1)[1].body),{command:'admin',node:'demo-host-1',method:'GET',path:'/ui',body:''});
  await assert.rejects(client.admin('demo-host-1','GET','/ui',''),/not available/);
  current={...current,commandId:'a1',commandState:'completed',output:encoded,remainingCommands:23};
  await client.poll();assert.equal(messages.filter(x=>x.adminResult).length,1);
  assert.equal(messages.find(x=>x.adminResult).adminResult.result.status,200);
  await client.admin('demo-host-1','GET','/ui/api/summary','');
  current={...current,commandId:'a2',commandState:'completed',output:encoded,remainingCommands:22};
  await client.poll();assert.equal(messages.filter(x=>x.adminResult).at(-1).adminResult.result,null);
  current={...current,adminNodes:['demo-host-1']};await client.poll();
  assert.equal(client.consoleState().admin,undefined);
 }finally{client.clearSession();}
});

test('native admin launcher validates trusted popup, exact node, generation and login',async()=>{
 const {createAdminLauncher}=require('../site/assets/terminal.js');
 class E{
  constructor(tag,cls='',text=''){this.tag=tag;this.cls=cls;this.textContent=text;this.children=[];this.attrs={};this.events={};this.isConnected=true;}
  append(...items){this.children.push(...items);}setAttribute(k,v){this.attrs[k]=v;}remove(){this.isConnected=false;}
  all(){return this.children.flatMap(c=>[c,...c.all()]);}querySelectorAll(){return this.all().filter(x=>x.tag==='a');}
  addEventListener(k,f){this.events[k]=f;}click(trusted=true){this.events.click?.({isTrusted:trusted,preventDefault(){},stopPropagation(){}});}
 }
 const origin='https://example.test',sent=[],requests=[];
 let state={generation:1,remaining:24,busy:false,admin:true},popup;
 const win={location:{origin},events:{},addEventListener(k,f){this.events[k]=f;},open(href){
  popup={location:{href},document:{visibilityState:'visible'},closed:false,postMessage:m=>sent.push(m),focus(){}};
  return popup;
 }};
 const log=new E('div');log.insertBefore=x=>log.append(x);
 const owner={consoleState:()=>state,admin:async(...request)=>requests.push(request)};
 const launch=createAdminLauncher({make:(...args)=>new E(...args),log,input:new E('input'),getOwner:()=>owner,viewerWindow:win,adminURL:new URL(origin+'/assets/kagi-admin.html')});
 launch.renderState({...state,admin:false});assert.equal(log.children.length,0);
 launch.renderState(state);const row=log.children[0],links=row.querySelectorAll();
 assert.equal(links.length,7);links[3].click(false);assert.equal(popup,undefined);links[3].click();assert.match(popup.location.href,/#demo-host-4$/);
 assert.equal(launch.visibleChild(),true);
 const event=async(m,source=popup,o=origin)=>win.events.message({data:{node:'demo-host-4',...m},source,origin:o});
 await event({type:'kagi-admin-ready'});assert.equal(sent.at(-1).state.admin,true);
 const requestId='11111111-1111-1111-1111-111111111111';
 const req={type:'kagi-admin-request',requestId,path:'/ui/api/summary',method:'GET',body:''};
 await event(req);assert.equal(requests.length,0);assert.equal(sent.at(-1).result,null);
 await event({...req,path:'/ui'},{});assert.equal(requests.length,0);
 await event({...req,path:'/ui'},popup,'https://evil.test');assert.equal(requests.length,0);
 await event({...req,path:'/ui'});assert.deepEqual(requests[0],['demo-host-4','GET','/ui','']);
 launch.renderResult({generation:2,adminResult:{node:'demo-host-4',path:'/ui',result:{status:200}}});assert.equal(sent.at(-1).result,null);
 launch.renderResult({generation:1,adminResult:{node:'demo-host-4',path:'/ui',result:{status:200}}});assert.equal(sent.at(-1).result.status,200);
 await event(req);assert.equal(requests.length,2);
 launch.renderResult({generation:1,adminResult:{node:'demo-host-4',path:'/ui/api/summary',result:null}});assert.equal(sent.at(-1).result,null);
 state={...state,busy:true};launch.renderState(state);assert.equal(links[0].attrs['aria-disabled'],'true');
 await event(req);assert.equal(requests.length,2);
 launch.renderState(null);assert.equal(sent.at(-1).state,null);assert.equal(row.isConnected,false);assert.equal(launch.visibleChild(),false);
});

test('native curl routes map only bounded operations and exact shipped sample bytes',async()=>{
 const {curlPayload,curlResponse}=require('../site/assets/terminal.js');
 const {createHash}=require('node:crypto');
 const hash=async b=>createHash('sha256').update(b).digest('hex');
 const req=(method,path,body='')=>({method,path,body:Buffer.from(body).toString('base64')});
 assert.deepEqual(await curlPayload(req('GET','/v1/raft/status'),hash),{command:'status'});
 assert.deepEqual(await curlPayload(req('GET','/v1/object/demo/a'),hash),{command:'download',key:'demo/a'});
 assert.deepEqual(await curlPayload(req('DELETE','/v1/object/demo/a'),hash),{command:'delete',key:'demo/a'});
 assert.deepEqual(await curlPayload(req('GET','/v1/scrub/demo/a'),hash),{command:'scrub',key:'demo/a'});
 assert.deepEqual(await curlPayload(req('PUT','/v1/repair/demo/a'),hash),{command:'repair',key:'demo/a'});
 assert.deepEqual(await curlPayload(req('PUT','/v1/object/demo/a','hello\n'),hash),{command:'put',key:'demo/a',value:'hello\n'});
 const sample=require('node:fs').readFileSync(require('node:path').join(__dirname,'../scripts/zsh/kagi-samples/sample-1024.txt'));
 assert.deepEqual(await curlPayload(req('PUT','/v1/object/demo/a',sample),hash),{command:'import',key:'demo/a',url:'https://www.ckcameron.net/assets/kagi-samples/sample-1024.txt'});
 for(const r of [req('GET','https://evil.test'),req('GET','/v1/object/demo/../x'),req('POST','/v1/object/demo/a','x'),req('GET','/v1/object/demo/a','x'),req('PUT','/v1/object/demo/a','x'.repeat(513)),req('PUT','/v1/object/demo/a',Buffer.from([0])),req('PUT','/v1/object/demo/a',Buffer.from([255]))])await assert.rejects(curlPayload(r,hash));
 const data={commandState:'completed',output:JSON.stringify({type:'kagi-download-v1',key:'demo/a',base64:'AAH/'})};
 const raw=curlResponse({command:'download',key:'demo/a'},data,'secret');assert.equal(raw.code,200);assert.deepEqual([...raw.body],[0,1,255]);
 assert.equal(curlResponse({command:'download',key:'demo/b'},data,'secret').code,502);
 assert.equal(curlResponse({command:'get'},{commandState:'failed',output:'Kagi returned HTTP 404. Inspect object state before retrying a mutation.'},'secret').code,404);
 assert.equal(curlResponse({command:'status'},{commandState:'completed',output:'{"leader":"demo-host-1"}'},'secret').type,'application/json');
 assert.equal(curlResponse({command:'status'},{commandState:'completed',output:'secret'},'secret').code,502);
});
test('native curl waits for exact broker command, shares budget and preserves raw bytes',async()=>{
 const {LiveDemo}=require('../site/assets/terminal.js');
 const events=[],calls=[];let mailbox={sessionId:'session',state:'ready',expiresAt:10000,remainingCommands:23};
 const client=new LiveDemo('/api/demo',x=>events.push(x),{now:()=>0,fetch:async(path,opts)=>{
  if(path.endsWith('/commands')){calls.push(JSON.parse(opts.body));return res(202,{commandId:'curl-op'});}
  return res(200,mailbox);
 }});
 client.session={id:'session',token:'private-test-token',state:'ready',expiresAt:10000};
 const result=client.curl({command:'download',key:'demo/a'},client.session);
 await new Promise(resolve=>setImmediate(resolve));
 assert.deepEqual(calls,[{command:'download',key:'demo/a'}]);assert.ok(client.uncertainCommand);
 mailbox={...mailbox,commandId:'wrong-id',commandState:'completed',output:'must not resolve'};
 await client.poll();assert.ok(client.curlPending);
 mailbox={...mailbox,commandId:'curl-op',commandState:'completed',output:JSON.stringify({type:'kagi-download-v1',key:'demo/a',base64:'AAH/'})};
 await client.poll();const r=await result;assert.equal(r.code,200);assert.deepEqual([...r.body],[0,1,255]);assert.equal(client.curlPending,null);
 assert.ok(!events.some(x=>x?.download));
});
