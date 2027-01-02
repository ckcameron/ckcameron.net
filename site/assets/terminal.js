/* Real Zsh in a disposable offline VM.
 * Trust boundaries:
 *  - Native serial cells are untrusted text, not host commands or HTML.
 *  - The client bridge accepts only fixed helper arguments and known routes.
 *  - A real visitor Kagi lease is a separate, bounded remote session; its
 *    browser capability never enters the guest filesystem or terminal output.
 * The simulation model is used only for explicitly labeled local practice.
 */
(() => {
  'use strict';

  const BANNER = String.raw`
  ____ _  __    ____    _    __  __ _____ ____   ___  _   _
 / ___| |/ /   / ___|  / \  |  \/  | ____|  _ \ / _ \| \ | |
| |   | ' /   | |     / _ \ | |\/| |  _| | |_) | | | |  \| |
| |___| . \   | |___ / ___ \| |  | | |___|  _ <| |_| | |\  |
 \____|_|\_\   \____/_/   \_\_|  |_|_____|_| \_\\___/|_| \_|
`.trimEnd();
  const HOME = '/home/ck';
  const MAX_LINE = 512;
  const COMMANDS = ['help','whoami','pwd','ls','cd','cat','cats','open','go','architecture','arch','deploy',
    'history','clear','date','uptime','echo','hash','base64','hex','rot13','ports','inspect','guess','dice','coin','rps','sudo','kagi'];
  const PAGES = Object.freeze({
    home:'index.html', about:'about.html', experience:'career.html', career:'career.html',
    skills:'career.html#career-skills', education:'career.html#career-education', leadership:'achievements.html', achievements:'achievements.html',
    software:'software.html', kagi:'software-kagi.html', architecture:'https://github.com/ckcameron/ckcameron.net/blob/main/README.md#aws-architecture', arch:'https://github.com/ckcameron/ckcameron.net/blob/main/README.md#aws-architecture',
    deploy:'downloads/portfolio-deployment.zip', commonwealth:'software-commonwealth.html',
    advocacy:'advocacy.html', privacy:'privacy.html', terminal:'terminal.html'
  });
  // Fixed operator-supplied photo paths only. Existing guest SVG aliases
  // intentionally point to these named photo groups, not arbitrary URLs.
  const CAT_GROUPS=Object.freeze([
    {name:'Ayka',photos:[{file:'ayka-1.jpg',alt:'Ayka, the blue-eyed cat'},{file:'ayka-2.jpg',alt:'Another portrait of Ayka'}]},
    {name:'The Cattywampas',photos:[{file:'cattywampas-1.jpg',alt:'The Cattywampas, the big green-eyed gray cat'},{file:'cattywampas-2.jpg',alt:'Another portrait of The Cattywampas'}]},
    {name:'Ayka & The Cattywampas',photos:[{file:'together.jpg',alt:'Ayka in the foreground with The Cattywampas grooming behind'}]}
  ]);
  const FILES = new Map([
    [HOME+'/readme.txt','CK Cameron | operations engineering, enterprise architecture and distributed systems.\nThis is a browser simulation. Type help for the allowed commands.'],
    [HOME+'/skills.txt','Rust • Python • shell • cloud architecture • observability • SRE • distributed object storage'],
    [HOME+'/projects/kagi.txt','Kagi is an open-source distributed object store. Try kagi help, or open kagi.\nLive demo sessions require a deployed, budget-limited API; the local simulation is intentionally not a real storage cluster.'],
    [HOME+'/projects/commonwealth.txt','CommonWealth Collective — community engagement and volunteer coordination. Open commonwealth for details.'],
    [HOME+'/.cats/byte.svg',{cats:[CAT_GROUPS[0]]}],
    [HOME+'/.cats/packet.svg',{cats:[CAT_GROUPS[1]]}],
    [HOME+'/.cats/readme.txt','You found the cat directory. Try cats, or cat .cats/byte.svg (Ayka) or cat .cats/packet.svg (The Cattywampas).'],
    ['/etc/motd','Be excellent to each other.'],
    ['/etc/hostname','ckcameron.net (virtual terminal)']
  ]);
  const DIRS = new Set(['/','/home',HOME,HOME+'/projects',HOME+'/.cats','/etc']);

  function tokenize(text) {
    if (typeof text !== 'string' || text.length > MAX_LINE) throw Error('Command is too long (512 characters maximum).');
    if (/[\x00-\x1f\x7f]/.test(text)) throw Error('Control characters are not accepted.');
    const out=[]; let word='', quote=null, escaped=false, started=false;
    for(const ch of text) {
      if (escaped) {word+=ch;escaped=false;started=true;continue;}
      if(ch==='\\' && quote!=="'") {escaped=true;started=true;continue;}
      if(quote) {if(ch===quote)quote=null;else word+=ch;continue;}
      if(ch==='"'||ch==="'"){quote=ch;started=true;continue;}
      if(/\s/.test(ch)){if(started){out.push(word);word='';started=false;}continue;}
      word+=ch;started=true;
    }
    if(escaped||quote)throw Error('Unfinished escape or quote.');
    if(started)out.push(word);
    return out;
  }
  function resolvePath(cwd, input='') {
    let target=input||cwd;
    if(target==='~')target=HOME;
    else if(target.startsWith('~/'))target=HOME+target.slice(1);
    if(!target.startsWith('/'))target=cwd+'/'+target;
    const parts=[];
    for(const part of target.split('/')){
      if(!part||part==='.')continue;
      if(part==='..'){parts.pop();continue;}
      parts.push(part);
    }
    return '/'+parts.join('/');
  }
  const bytes=s=>new TextEncoder().encode(s);
  const text=b=>new TextDecoder('utf-8',{fatal:true}).decode(b);
  function toBase64(value){return btoa(Array.from(bytes(value),b=>String.fromCharCode(b)).join(''));}
  function fromBase64(value){
    if(!/^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/.test(value))
      throw Error('Invalid Base64. Use standard padded Base64.');
    return text(Uint8Array.from(atob(value),c=>c.charCodeAt(0)));
  }
  function toHex(value){return Array.from(bytes(value),b=>b.toString(16).padStart(2,'0')).join('');}
  function fromHex(value){
    if(!/^(?:[0-9a-fA-F]{2})*$/.test(value))throw Error('Hex must contain complete byte pairs.');
    return text(Uint8Array.from(value.match(/../g)||[],x=>parseInt(x,16)));
  }
  async function sha256(value){
    if(!globalThis.crypto?.subtle)throw Error('SHA-256 requires a secure browser context.');
    return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes(value))),x=>x.toString(16).padStart(2,'0')).join('');
  }
  const INSPECT_NOTICE='Inspect uses one credentialless request to this site’s edge for your public-facing connection IP; ordinary access/WAF handling still applies. Browser capability details stay in this terminal, and no ports are probed.';
  function browserTimezone(env){
    try{
      const value=env.Intl?.DateTimeFormat?.().resolvedOptions?.().timeZone;
      return typeof value==='string'&&/^[A-Za-z0-9_+\/-]{1,64}$/.test(value)?value:'unknown (not exposed)';
    }catch(_){return 'unknown (not exposed)';}
  }
  // Accept only literal IPv4/IPv6 addresses, never URLs, hostnames or
  // arbitrary response text. The URL constructor only parses IPv6 locally.
  function validConnectionIp(value){
    if(typeof value!=='string'||value.length>45)return false;
    if(/^\d{1,3}(?:\.\d{1,3}){3}$/.test(value))
      return value.split('.').every(part=>Number(part)<=255);
    if(!value.includes(':')||!/^[a-fA-F0-9:.]{2,45}$/.test(value))return false;
    try{return new URL('http://['+value+']/').hostname.startsWith('[');}
    catch(_){return false;}
  }
  async function inspectConnectionIp(env=globalThis,fetcher){
    // No third-party requests or lookup fallbacks, cookies, body, custom
    // browser attributes, referrer or redirects. The edge reflects only
    // trusted connection metadata already available for normal HTTP requests.
    if(!fetcher||env.isSecureContext===false)return null;
    const controller=new AbortController();
    const timer=setTimeout(()=>controller.abort(),4000);
    try{
      const response=await fetcher('/api/inspect',{
        method:'GET',mode:'same-origin',credentials:'omit',cache:'no-store',
        redirect:'error',referrerPolicy:'no-referrer',headers:{Accept:'application/json'},
        signal:controller.signal
      });
      if(response.status!==200||!response.ok||
          !/^application\/json(?:\s*;|$)/i.test(response.headers?.get('content-type')||''))return null;
      // The trusted endpoint returns a tiny JSON object. Still bound parsing
      // so an unavailable/misconfigured origin cannot fill the terminal.
      let raw;
      if(response.body?.getReader){
        const reader=response.body.getReader(),chunks=[];
        let total=0;
        while(true){
          const {done,value}=await reader.read();
          if(done)break;
          total+=value.byteLength;
          if(total>256){void reader.cancel();return null;}
          chunks.push(value);
        }
        const payload=new Uint8Array(total);let offset=0;
        for(const chunk of chunks){payload.set(chunk,offset);offset+=chunk.byteLength;}
        raw=new TextDecoder('utf-8',{fatal:true}).decode(payload);
      }else raw=await response.text();
      if(typeof raw!=='string'||raw.length>256)return null;
      const data=JSON.parse(raw);
      return data&&Object.keys(data).length===1&&validConnectionIp(data.ip)?data.ip:null;
    }catch(_){return null;}
    finally{clearTimeout(timer);}
  }
  // Only coarse, locally derived labels are displayed. Do not output raw UA,
  // hardware identifiers, credential state, screen fingerprint, or local IP.
  function inspectClient(env=globalThis,connectionIp=null){
    const nav=env.navigator||{};
    const ua=String(nav.userAgent||'');
    const platform=String(nav.userAgentData?.platform||nav.platform||'');
    const browser=/Edg(?:e|A|iOS)?\//i.test(ua)?'Edge':
      /Firefox|FxiOS/i.test(ua)?'Firefox':
      /Chrome|CriOS|Chromium/i.test(ua)?'Chromium-family':
      /Safari/i.test(ua)?'Safari':'Unknown browser';
    const system=/iPhone|iPad|iPod/i.test(ua+' '+platform)?'iOS/iPadOS':
      /Android/i.test(ua+' '+platform)?'Android':
      /Windows|Win32|Win64/i.test(ua+' '+platform)?'Windows':
      /Macintosh|Mac OS|macOS|MacIntel/i.test(ua+' '+platform)?'macOS':
      /CrOS/i.test(ua+' '+platform)?'ChromeOS':
      /Linux|X11/i.test(ua+' '+platform)?'Linux-family':'Unknown platform';
    const secure=typeof env.isSecureContext==='boolean'?(env.isSecureContext?'yes':'no'):'unknown';
    const protocol=env.location?.protocol;
    const transport=protocol==='https:'?'HTTPS':protocol==='http:'?'HTTP':'unknown';
    const online=typeof nav.onLine==='boolean'?(nav.onLine?'online (browser hint)':'offline (browser hint)'):'unknown';
    const cryptoAvailable=Boolean(env.crypto?.subtle);
    const webAuthnAvailable=typeof env.PublicKeyCredential==='function'&&typeof nav.credentials?.get==='function';
    return [
      'LOCAL BROWSER DIAGNOSTICS — voluntarily requested by you',
      'Public-facing connection IP (CloudFront edge): '+(validConnectionIp(connectionIp)?connectionIp:'unavailable (no third-party fallback)'),
      'This may be a VPN, proxy, NAT or other shared connection; it is not a local address or a person’s identity.',
      'Browser family: '+browser+' | OS family: '+system+' (self-reported, approximate)',
      'Timezone: '+browserTimezone(env)+' (browser setting, not a location fix)',
      'Transport URL: '+transport+' | Secure context: '+secure,
      'WebCrypto (SubtleCrypto): '+(cryptoAvailable?'available':'unavailable')+
        ' | WebAuthn API: '+(webAuthnAvailable?'exposed':'not exposed'),
      'WebAuthn presence is not proof of a passkey or authenticator; no credentials were read or requested.',
      'TLS version, cipher and post-quantum negotiation are not observable from this page.',
      'Connectivity: '+online+' (no connectivity probe beyond the requested IP echo)',
      'Permissions API: '+(nav.permissions?.query?'available':'unavailable')+' | Geolocation API: '+(nav.geolocation?.getCurrentPosition?'available':'unavailable'),
      secure==='no'?'Observation: insecure browser context may disable protected web APIs.':
        'Observation: a secure context is not evidence that your machine is patched or secure.',
      !cryptoAvailable?'Observation: local WebCrypto operations are unavailable.':'Observation: local WebCrypto exists; this is not a cryptographic security audit.',
      'Open ports, local network, firewall rules, OS patches and vulnerabilities: not observable from this browser sandbox. No scan was run.',
      'Location is not collected here. Run inspect location to explicitly request a coarse browser-permitted location.',
      'The IP echo is not cached; ordinary access and WAF handling applies. Other diagnostic details stay local.',
      'Your firewall’s secrets are safe from my imaginary trench coat. Not a security audit. :-P'
    ].join('\n');
  }
  function inspectLocation(env=globalThis){
    const geo=env.navigator?.geolocation;
    if(env.isSecureContext===false||!geo?.getCurrentPosition)
      return Promise.resolve('Location unavailable in this browser/context. No location collected. :-P');
    return new Promise(resolve=>{
      let settled=false;
      const finish=message=>{if(settled)return;settled=true;clearTimeout(timer);resolve(message);};
      const timer=setTimeout(()=>finish('Location request timed out while waiting for the browser. No location collected. :-P'),15000);
      const failure=error=>{
        const reasons={1:'permission denied',2:'position unavailable',3:'request timed out'};
        finish('Location not obtained ('+(reasons[error?.code]||'browser error')+'). No location collected. :-P');
      };
      try{
        geo.getCurrentPosition(position=>{
          if(settled)return;
          // Read only the two fields required and immediately quantize to
          // integer degrees (~100 km grid). Never log/store the Position object.
          const lat=position?.coords?.latitude,lon=position?.coords?.longitude;
          if(!Number.isFinite(lat)||!Number.isFinite(lon)||Math.abs(lat)>90||Math.abs(lon)>180){failure();return;}
          finish('COARSE LOCATION (browser permission; local display only)\nApproximate '+Math.round(lat)+'° latitude, '+Math.round(lon)+'° longitude; rounded to whole degrees, not an address.\nNo location was transmitted or persisted by this terminal. Browser/OS controls its location provider. :-P');
        },failure,{enableHighAccuracy:false,timeout:10000,maximumAge:0});
      }catch{failure();}
    });
  }
  function sameOriginApi(value){
    // Only the explicitly configured origin-relative route is accepted.
    return typeof value==='string' && /^\/api\/demo\/?$/.test(value)?'/api/demo':null;
  }
  const validKey=k=>typeof k==='string'&&/^demo\/[A-Za-z0-9][A-Za-z0-9._-]{0,63}$/.test(k);
  const CONSOLE_NODES=Object.freeze(Array.from({length:7},(_,i)=>'demo-host-'+(i+1)));
  const CONSOLE_VIEWS=Object.freeze(['summary','cluster','telemetry','objects','buckets']);
  const NODE_LABELS=Object.freeze({summary:'Overview',cluster:'Raft & tasks',telemetry:'Performance',objects:'Objects',buckets:'Buckets'});
  function exactList(value,expected){return Array.isArray(value)&&value.length===expected.length&&value.every((v,i)=>v===expected[i]);}
  function consoleCapability(data,id){return data?.sessionId===id&&data.state==='ready'&&exactList(data.consoleNodes,CONSOLE_NODES)&&exactList(data.consoleViews,CONSOLE_VIEWS);}
  // Treat even the bounded worker projection as untrusted. Reject additional
  // fields and wrong types rather than propagating arbitrary JSON to the DOM.
  const nullable=f=>v=>v===null||f(v), natural=v=>Number.isSafeInteger(v)&&v>=0,
    number=v=>typeof v==='number'&&Number.isFinite(v)&&v>=0&&v<=Number.MAX_SAFE_INTEGER,
    label=v=>typeof v==='string'&&/^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$/.test(v),
    node=v=>CONSOLE_NODES.includes(v),bool=v=>typeof v==='boolean',
    role=v=>['leader','follower','candidate'].includes(v),
    object=(v,schema)=>v!==null&&typeof v==='object'&&!Array.isArray(v)&&Object.keys(v).length===Object.keys(schema).length&&Object.entries(schema).every(([key,check])=>Object.hasOwn(v,key)&&check(v[key])),
    array=(f,max)=>v=>Array.isArray(v)&&v.length<=max&&v.every(f);
  const rowSchema={id:node,reachable:bool,role:nullable(role),leader:nullable(node),site:nullable(label),rack:nullable(label),term:nullable(natural),commitIndex:nullable(natural)};
  const metricSchema=Object.fromEntries(['readBytesPerSecond','writeBytesPerSecond','readIops','writeIops'].map(k=>[k,nullable(number)]));
  const rows=v=>array(r=>object(r,rowSchema),7)(v)&&new Set(v.map(r=>r.id)).size===v.length;
  const metrics=v=>object(v,metricSchema);
  const taskCounts=v=>v!==null&&typeof v==='object'&&!Array.isArray(v)&&Object.keys(v).length<=7&&Object.entries(v).every(([k,x])=>node(k)&&object(x,{queued:nullable(natural),running:nullable(natural),recent:nullable(natural)}));
  // A native object version is an unsigned integer, not a JavaScript Number.
  // Preserve the exact decimal lexeme before JSON.parse can round it. The
  // bounded grammar below recognizes *only* data.objects[i].version values;
  // strings (including escaped quotes/keys) are consumed as whole tokens.
  // It also rejects duplicate object keys and malformed/noncanonical versions.
  const UINT64_MAX='18446744073709551615';
  const uint64Text=v=>typeof v==='string'&&/^(?:0|[1-9][0-9]{0,19})$/.test(v)&&
    (v.length<20||v<=UINT64_MAX);
  function parseObjectProjection(raw){
    let pos=0;const out=[];
    const fail=()=>{throw Error('Invalid object projection JSON');};
    const ws=()=>{while(pos<raw.length&&[' ','\t','\n','\r'].includes(raw[pos]))pos++;};
    function str(){
      if(raw[pos]!== '"')fail();const start=pos++;
      while(pos<raw.length){
        const c=raw[pos++];
        if(c==='\\'){if(pos>=raw.length)fail();pos++;continue;}
        if(c==='"'){const token=raw.slice(start,pos);return {token,value:JSON.parse(token)};}
      }
      fail();
    }
    function take(c){ws();if(raw[pos]!==c)fail();out.push(c);pos++;}
    function value(path,depth){
      if(depth>16)fail();ws();const c=raw[pos];
      const exactVersion=path.length===4&&path[0]==='data'&&path[1]==='objects'&&Number.isInteger(path[2])&&path[3]==='version';
      if(exactVersion){
        if(c==='"'){const s=str();if(!uint64Text(s.value)||s.token!==JSON.stringify(s.value))fail();out.push(s.token);return;}
        if(raw.startsWith('null',pos)){out.push('null');pos+=4;return;}
        const digits=raw.slice(pos).match(/^(?:0|[1-9][0-9]*)/)?.[0];
        if(!uint64Text(digits))fail();pos+=digits.length;ws();if(raw[pos]!==','&&raw[pos]!=='}')fail();
        out.push(JSON.stringify(digits));return;
      }
      if(c==='{'){
        take('{');ws();const keys=new Set();
        if(raw[pos]==='}'){take('}');return;}
        while(true){
          ws();const k=str();if(keys.has(k.value))fail();keys.add(k.value);
          if(path.length===3&&path[0]==='data'&&path[1]==='objects'&&Number.isInteger(path[2])&&k.value==='version'&&k.token!=='"version"')fail();
          out.push(k.token);take(':');value([...path,k.value],depth+1);ws();
          if(raw[pos]==='}'){take('}');return;}take(',');
        }
      }
      if(c==='['){
        take('[');ws();if(raw[pos]===']'){take(']');return;}let index=0;
        while(true){value([...path,index++],depth+1);ws();if(raw[pos]===']'){take(']');return;}take(',');}
      }
      if(c==='"'){out.push(str().token);return;}
      for(const literal of ['true','false','null'])if(raw.startsWith(literal,pos)){out.push(literal);pos+=literal.length;return;}
      const number=raw.slice(pos).match(/^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?/)?.[0];
      if(!number)fail();out.push(number);pos+=number.length;
    }
    value([],0);ws();if(pos!==raw.length)fail();return JSON.parse(out.join(''));
  }
  function consoleResult(raw,expected,secret){
    if(typeof raw!=='string'||raw.length>4096||!expected||!CONSOLE_NODES.includes(expected.node)||!CONSOLE_VIEWS.includes(expected.view)||secret&&raw.includes(secret))return null;
    let r;try{r=expected.view==='objects'?parseObjectProjection(raw):JSON.parse(raw);if(secret&&JSON.stringify(r).includes(secret))return null;}catch{return null;}
    if(!object(r,{type:v=>v==='kagi-console-view-v1',node:v=>v===expected.node,view:v=>v===expected.view,data:v=>v!==null&&typeof v==='object'}))return null;
    const d=r.data;let ok=false;
    switch(r.view){
      case 'summary':ok=object(d,{local:v=>object(v,rowSchema)&&v.id===r.node,metrics,cluster:v=>object(v,Object.fromEntries(['objects','logical_bytes','physical_bytes','capacity_bytes','fragments','healthy_resources'].map(k=>[k,nullable(natural)]))),nodes:rows});break;
      case 'cluster':ok=object(d,{viewer:v=>v===true,leader:nullable(node),term:nullable(natural),quorum:nullable(natural),commitIndex:nullable(natural),appliedIndex:nullable(natural),voters:v=>array(node,7)(v)&&new Set(v).size===v.length,nodes:rows,taskCounts});break;
      case 'telemetry':ok=object(d,{sampleUnixMs:nullable(natural),metrics});break;
      case 'objects':ok=object(d,{objects:array(v=>object(v,{key:validKey,bytes:nullable(natural),version:nullable(uint64Text),data_shards:nullable(natural),parity_shards:nullable(natural)}),12),truncated:bool});break;
      case 'buckets':ok=object(d,{buckets:array(v=>object(v,{name:label,versioning:bool,retentionMode:nullable(v=>['none','governance','compliance'].includes(v)),retainUntilUnixMs:nullable(natural),legalHold:bool}),12),truncated:bool});break;
    }
    return ok?r:null;
  }
  const DEMO_LIMITS='Temporary demo: up to 30 minutes total (including startup), 90 seconds without a heartbeat, and 24 shared operations. Data is disposable; restart erases existing objects. Four concurrent clusters; 24 new launches per UTC day across all visitors.';
  const HUMAN_CHECK='/assets/kagi-verify.html';
  const CAPTCHA_REQUIRED='Human verification required or expired. Open Verify human, complete the puzzle, return, then retry the launch. No cluster was started.';
  const GET_STARTED='KAGI / GETTING STARTED\n'+DEMO_LIMITS+'\nThe CLI is available at the existing Zsh prompt. Type kagi-tools for the suite or man kagi-tools for usage.\nNative curl: curl --unix-socket $KAGI_SOCKET $KAGI_URL/v1/raft/status\nRemote requests require a browser approval. See man kagi-curl.\nFive sample files (64, 256, 512, 1024, 2048 bytes) are shipped under /opt/kagi/samples; run kagi-sample list to see their paths.\n  kagi-sample put sample-1024.txt\n  kagi-get demo/sample-1024.txt\n  kagi-delete demo/sample-1024.txt\n  kagi-put demo/hello "Hello Kagi" (or kagi live put demo/hello "Hello Kagi")\n  kagi-status\n  kagi-nodes\n  kagi-demo down\nEvery live view and operation shares the same command budget. Never submit secrets.';
  const liveCommands=new Set(['status','put','get','delete','scrub','repair','smoke','import','download']);
  function kagiRequest(command,args) {
    if(!liveCommands.has(command))throw Error('Unknown Kagi operation. Type kagi help.');
    const keyRequired=['put','get','delete','scrub','repair','import','download'].includes(command);
    if(!keyRequired && args.length)throw Error('Usage: kagi live '+command);
    if(keyRequired&&!validKey(args[0]))throw Error('Use a key like demo/hello (letters, numbers, dots, underscores, hyphens).');
    if(command==='import'){
      if(args.length!==2||args[1].length>400||!/^https:\/\/[^\s?#]+$/.test(args[1]))throw Error('Usage: kagi import demo/key https://public-host/path (no query or credentials)');
      return {command,key:args[0],url:args[1]};
    }
    if(command==='put'){
      const value=args.slice(1).join(' ');
      if(!value||bytes(value).length>512)throw Error('Provide 1–512 UTF-8 bytes of text.');
      return {command,key:args[0],value};
    }
    if(keyRequired&&args.length!==1)throw Error('Usage: kagi live '+command+' demo/key');
    return keyRequired?{command,key:args[0]}:{command};
  }

  // Map native curl HTTP requests to the same finite session command mailbox.
  // No general proxy: destination, credentials, and native cluster ports stay
  // exclusively in the already authenticated browser/backend transport.
  const curlSamples=Object.freeze({
    '3ec4b13c555fbbfeda8295d16e8ba28e3a8d517c50789334cc5541be797a2bd6':'sample-64.txt',
    '602e669915b7f87daf72cc0176a93e0fa35911c5f8da59a8154fdee30be4c61c':'sample-256.txt',
    '65cc756e6e00ddc9fc735723bc6f8ff64306a0698167e520b08907df154e7c8e':'sample-512.txt',
    '0db86faef7d6d510691f5e67a815e6968cadeeb74c3b171a3df0e3b83c92488d':'sample-1024.txt',
    'dc9c02abaf8b6932c69ecd4a0726e7b30060ce17e1e93942309b0d8213775767':'sample-2048.txt'
  });
  async function curlPayload(request,digest=async body=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',body)),b=>b.toString(16).padStart(2,'0')).join('')){
    const {method,path,body}=request;
    if(typeof method!=='string'||typeof path!=='string'||typeof body!=='string'||body.length>2732)throw Error('Invalid request.');
    if(method==='GET'&&path==='/v1/raft/status'&&!body)return {command:'status'};
    const match=/^\/v1\/(object|scrub|repair)\/(demo\/[A-Za-z0-9][A-Za-z0-9._-]{0,63})$/.exec(path);
    if(!match||!validKey(match[2]))throw Error('Unsupported Kagi demo path.');
    const [,operation,key]=match;
    if(!body){
      if(operation==='object'&&method==='GET')return {command:'download',key};
      if(operation==='object'&&method==='DELETE')return {command:'delete',key};
      if(operation==='scrub'&&method==='GET')return {command:'scrub',key};
      if(operation==='repair'&&method==='PUT')return {command:'repair',key};
    }
    if(operation!=='object'||method!=='PUT'||!body||! /^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/.test(body))throw Error('Unsupported HTTP method or body.');
    const raw=Uint8Array.from(atob(body),c=>c.charCodeAt(0));
    if(raw.length<1||raw.length>2048)throw Error('Demo body limit is 2048 bytes.');
    const name=curlSamples[await digest(raw)];
    if(name)return {command:'import',key,url:'https://www.ckcameron.net/assets/kagi-samples/'+name};
    if(raw.length>512)throw Error('Only exact shipped samples may exceed 512 bytes.');
    let value;try{value=new TextDecoder('utf-8',{fatal:true}).decode(raw,{stream:false});}catch{throw Error('Use UTF-8 text or an exact shipped sample.');}
    if(bytes(value).length!==raw.length||/[\x00-\x08\x0b-\x1f\x7f]/.test(value))throw Error('Unsupported text bytes.');
    return {command:'put',key,value};
  }
  function curlResponse(payload,data,token){
    const response=(code,type,body)=>({code,type,body:typeof body==='string'?bytes(body):body});
    const failure=(code,message)=>response(code,'text/plain',message);
    if(data.commandState!=='completed'){
      const code=/^Kagi returned HTTP ([45][0-9]{2})\. Inspect object state before retrying a mutation\.$/.exec(data.output||'');
      return failure(code?Number(code[1]):502,'Kagi operation failed; inspect state before retrying.\n');
    }
    const raw=data.output;
    if(typeof raw!=='string'||raw.includes(token)||raw.length>4096)return failure(502,'Invalid worker result.');
    if(payload.command==='download'){
      try{
        const r=JSON.parse(raw);
        if(Object.keys(r).sort().join(',')!=='base64,key,type'||r.type!=='kagi-download-v1'||r.key!==payload.key||
           typeof r.base64!=='string'||r.base64.length>2732||! /^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/.test(r.base64))throw Error();
        const body=Uint8Array.from(atob(r.base64),c=>c.charCodeAt(0));
        if(body.length>2048||new TextDecoder().decode(body).includes(token))throw Error();
        return response(200,'application/octet-stream',body);
      }catch{return failure(502,'Invalid download result.');}
    }
    const body=bytes(raw+'\n');
    if(body.length>2048)return failure(502,'Worker result exceeds the guest transport limit.');
    let type='text/plain';try{JSON.parse(raw);type='application/json';}catch{}
    return response(200,type,body);
  }

  class Simulation {
    constructor(){this.active=false;this.objects=new Map();this.term=1;this.leader=1;this.offline=new Set();this.commit=0;}
    start(){
      if(this.active)return 'Simulation is already running. No real cluster resources exist.';
      this.active=true;this.objects.clear();this.term=1;this.leader=1;this.offline.clear();this.commit=0;
      return 'SIMULATION ONLY — created 7 virtual voters, quorum 4, RS(2,4) example geometry.\nNo real containers, disks, Kagi binary, or network operations.\nTry kagi sim put demo/hello "Hello, Kagi!"';
    }
    stop(){this.active=false;this.objects.clear();this.offline.clear();return 'SIMULATION: cleared all in-memory objects and virtual nodes.';}
    status(){return 'SIMULATION | '+(7-this.offline.size)+'/7 virtual voters | quorum 4 | term '+this.term+' | leader '+(this.leader?'node'+this.leader:'none')+' | commit '+this.commit+'\nObjects: '+this.objects.size+' (browser memory only)';}
    run(command,args){
      if(command==='start'){if(args.length)throw Error('Usage: kagi sim start');return this.start();}
      if(command==='stop'){if(args.length)throw Error('Usage: kagi sim stop');return this.stop();}
      if(!this.active)throw Error('Start the local simulation: kagi sim start');
      if(command==='status'){if(args.length)throw Error('Usage: kagi sim status');return this.status();}
      if(command==='ls'){if(args.length)throw Error('Usage: kagi sim ls');return 'SIMULATION: '+([...this.objects.keys()].sort().join('  ')||'(empty)');}
      if(command==='failover'){
        if(args.length)throw Error('Usage: kagi sim failover');
        if(!this.leader)return 'SIMULATION: no quorum; use kagi sim restore.';
        this.offline.add(this.leader);
        this.term++;
        this.leader=this.offline.size<=3?[1,2,3,4,5,6,7].find(i=>!this.offline.has(i)):null;
        return this.status();
      }
      if(command==='restore'){
        if(args.length)throw Error('Usage: kagi sim restore');
        this.offline.clear();if(!this.leader){this.term++;this.leader=1;}
        return this.status();
      }
      if(['import','download'].includes(command))throw Error('Live demo only; simulation never accesses the network.');
      const request=kagiRequest(command,args);
      if(!this.leader||this.offline.size>3)throw Error('SIMULATION: no metadata quorum. No operation performed.');
      if(command==='put'){
        if(this.objects.size>=32&&!this.objects.has(request.key))throw Error('SIMULATION: 32-object limit; delete one first.');
        this.objects.set(request.key,request.value);this.commit++;
        return 'SIMULATION: PUT '+request.key+' | '+bytes(request.value).length+' bytes | commit '+this.commit;
      }
      if(command==='get'){
        if(!this.objects.has(request.key))return 'SIMULATION: 404 object not found';
        return 'SIMULATION: '+this.objects.get(request.key);
      }
      if(command==='delete'){
        if(!this.objects.delete(request.key))return 'SIMULATION: 404 object not found';
        this.commit++;return 'SIMULATION: DELETE '+request.key+' | commit '+this.commit;
      }
      if(command==='scrub'||command==='repair'){
        if(!this.objects.has(request.key))return 'SIMULATION: 404 object not found';
        return 'SIMULATION: '+command+' would inspect '+request.key+'; no physical fragments or IO exist.';
      }
      if(command==='smoke')return 'SIMULATION: no real smoke test was run. '+this.status();
      return this.status();
    }
  }

  // Completion milestones are actual server observations, not time-based percentages.
  const STARTUP_LABELS=Object.freeze({
    admitted:'Session admitted within quota',
    'worker-started':'Prebuilt container started (no compilation in guest)',
    'plan-loaded':'Validated 7-node / 42-directory placement loaded',
    'identities-created':'Fresh private TLS, ML-DSA and cluster identities generated',
    'storage-configured':'7 node configs and 42 storage directories created',
    'daemons-launched':'7 native Kagi daemons launched on loopback HTTPS',
    'quorum-verified':'Raft leader, 7 voters and modeled protection verified',
    'object-smoke-verified':'Real PUT / exact GET / download / DELETE-404 verified',
    ready:'Live status collected; cluster ready'
  });
  const STARTUP_IDS=Object.keys(STARTUP_LABELS);
  function validatedStages(raw, previous=[]){
    if(!Array.isArray(raw)||raw.length<previous.length||raw.length>STARTUP_IDS.length)return null;
    let elapsed=0;
    for(let i=0;i<raw.length;i++){
      const x=raw[i];
      if(!x||Object.keys(x).length!==2||x.id!==STARTUP_IDS[i]||!Number.isInteger(x.elapsedSeconds)||
         x.elapsedSeconds<elapsed||x.elapsedSeconds>1800||
         (i<previous.length&&previous[i].elapsedSeconds!==x.elapsedSeconds))return null;
      elapsed=x.elapsedSeconds;
    }
    return raw.map(x=>({id:x.id,elapsedSeconds:x.elapsedSeconds}));
  }
  function verifiedProvenance(raw){
    return raw&&raw.mode==='prebuilt'&&/^[a-f0-9]{40}$/.test(raw.sourceRevision||'')&&
      /^sha256:[a-f0-9]{64}$/.test(raw.imageDigest||'')?
      {sourceRevision:raw.sourceRevision,imageDigest:raw.imageDigest}:null;
  }
  // The educational build sequence is fixed, explicitly simulated, and never
  // executes guest commands. Evidence from the backend is separate.
  function buildWalkthrough(raw,stageHistory){
    const provenance=verifiedProvenance(raw);
    return {
      label:'BUILD WALKTHROUGH · SIMULATION ONLY (collapse to skip)',
      lines:[
        '01 / SOURCE: a release builder checks out and verifies the pinned Kagi revision.',
        '02 / COMPILE: a builder compiles the portable Rust/native components and packages the worker.',
        '03 / VALIDATE: a builder generates the placement plan and runs real quorum and object smoke tests.',
        '04 / PUBLISH: the operator reviews the image scan and publishes an immutable digest.',
        'No source checkout, compilation, scan or new image build is occurring for this guest.'
      ],
      evidence:provenance?'Actual cached release: source '+provenance.sourceRevision+' • image '+provenance.imageDigest:
        'Actual cached release digest is not reported by this backend version.',
      telemetry:validatedStages(stageHistory)?.length?'Live startup milestones will report real observations separately.':
        'Structured startup milestones are not reported by this backend version; the following legacy status text is actual, not simulated.'
    };
  }
  class LiveDemo {
    constructor(api, notify, deps={}){
      this.base=sameOriginApi(api);this.notify=notify;
      this.fetch=deps.fetch||globalThis.fetch?.bind(globalThis);
      this.now=deps.now||Date.now;
      this.session=null;this.inFlight=false;this.pollTimer=null;this.heartbeatTimer=null;
      this.pollBusy=false;this.heartbeatBusy=false;this.uncertainUntil=0;this.uncertainCommand=false;this.lastCommand=null;
      this.curlPending=null;this.consoleGeneration=0;this.restarting=false;this.pendingCommand=null;this.pendingPayload=null;this.serverCommandActive=false;this.healthState=this.base?"unknown":"unavailable";this.healthPromise=null;this.pageHidden=false;this.viewerActive=()=>false;
    }
    async call(path,method='GET',body,token=this.session?.token){
      if(!this.base||!this.fetch)throw Error('Live Kagi API is not configured. Try kagi sim start.');
      const controller=new AbortController();
      const timer=setTimeout(()=>controller.abort(),10000);
      try{
        const headers={Accept:'application/json'};
        if(body!==undefined)headers['Content-Type']='application/json';
        if(token)headers.Authorization='Bearer '+token;
        const response=await this.fetch(this.base+path,{method,headers,body:body===undefined?undefined:JSON.stringify(body),
          credentials:'same-origin',cache:'no-store',redirect:'error',signal:controller.signal});
        if(!response.ok){
          const errors={404:'Live Kagi API is unavailable.',410:'Session expired.',429:'Live demo is at capacity or its command budget was exhausted.',409:'Session is starting or already running a command.'};
          const e=Error(response.status===405&&path==='/sessions'&&method==='POST'?CAPTCHA_REQUIRED:errors[response.status]||'Live demo API error (HTTP '+response.status+').');
          e.httpStatus=response.status;throw e;
        }
        try{return await response.json();}catch{throw Error('Live demo API unavailable (invalid response). Try kagi sim start.');}
      }catch(error){
        if(controller.signal.aborted)throw Error('Live demo request timed out; outcome may be unknown. It was not retried.');
        throw error;
      }finally{clearTimeout(timer);}
    }
    clearTimers(){clearInterval(this.pollTimer);clearInterval(this.heartbeatTimer);this.pollTimer=null;this.heartbeatTimer=null;}
    clearSession(){
      this.finishCurl({code:410,type:'text/plain',body:bytes('Session expired or closed.')});
      if(this.session?.consolePublished||this.session?.consoleAvailable)this.notify({consoleState:null});
      if(this.session?.startupStages&&this.session.state!=='ready')
        this.notify({startupProgress:{stages:this.session.startupStages,state:'ended',provenance:this.session.provenance}});
      this.clearTimers();this.session=null;this.lastCommand=null;this.pendingCommand=null;this.pendingPayload=null;this.serverCommandActive=false;this.uncertainCommand=false;}
    async checkHealth(refresh=false){
      if(!this.base)return this.summary();
      if(this.healthPromise)return this.healthPromise;
      if(!refresh&&this.healthState!=='unknown')return this.summary();
      this.healthPromise=(async()=>{
        try{
          const data=await this.call('/health','GET',undefined,null);
          this.healthState=data?.enabled===true?'enabled':'unavailable';
        }catch{this.healthState='unavailable';}
        return this.summary();
      })();
      try{return await this.healthPromise;}finally{this.healthPromise=null;}
    }
    summary(){
      if(!this.base)return 'Live Kagi API unavailable: no endpoint configured. Try kagi sim start.';
      if(!this.session&&this.healthState==='unavailable')return 'Live Kagi API unavailable or disabled. Try kagi sim start; no real resources will be created.';
      if(!this.session&&this.healthState==='unknown')return 'Checking live Kagi API availability…';
      if(!this.session)return 'Live Kagi API enabled. No live session. Try kagi live start.';
      const remaining=Math.max(0,Math.ceil(this.session.expiresAt-this.now()/1000));
      return 'LIVE KAGI SESSION | '+this.session.state+' | '+remaining+'s lease remaining'+
        (Number.isInteger(this.session.remainingCommands)?' | '+this.session.remainingCommands+' commands remaining':'')+
        (this.uncertainCommand?' | previous command outcome unknown; poll session state':'');
    }
    async start(fromRestart=false){
      if(this.pageHidden)return 'This terminal session ended.';
      if(this.restarting&&!fromRestart)return 'A restart is already in progress.';
      if(!this.base)return this.summary();
      if(this.session)return this.summary();
      if(this.inFlight)return 'Live session launch is in progress.';
      await this.checkHealth(this.healthState==='unavailable');
      if(this.healthState!=='enabled')return this.summary();
      if(this.restarting&&!fromRestart)return 'A restart is already in progress.';
      if(this.inFlight)return 'Live session launch is in progress.';
      if(this.session)return this.summary();
      if(this.now()<this.uncertainUntil)return 'A prior launch outcome is unknown. Wait for its idle lease to expire; no duplicate launch was made.';
      this.inFlight=true;
      try{
        const data=await this.call('/sessions','POST',{},null);
        if(!/^[A-Za-z0-9_-]{1,128}$/.test(data?.sessionId||'')||typeof data.token!=='string'||!data.token||
           !Number.isFinite(data.expiresAt)||data.state!=='starting'){
          throw Error('Live demo API returned an invalid session response.');
        }
        this.session={id:data.sessionId,token:data.token,state:data.state,expiresAt:data.expiresAt,consoleGeneration:++this.consoleGeneration};
        if(this.pageHidden){this.closeOnPageHide();return 'Live launch interrupted by page navigation; close requested.';}
        this.notify({buildWalkthrough:buildWalkthrough(data.provenance,data.startupStages)});
        this.updateStartup(data,true);
        this.pollTimer=setInterval(()=>this.poll(),2500);
        this.heartbeatTimer=setInterval(()=>this.heartbeat(),20000);
        return 'LIVE KAGI: session starting; requesting the immutable, prebuilt container image. A source build is not running in this visitor session. Polling for real bootstrap observations.\n'+DEMO_LIMITS+'\nUse kagi live session for state, or kagi live stop to close.';
      }catch(error){
        if(!error.httpStatus)this.uncertainUntil=this.now()+90000;
        throw error;
      }finally{this.inFlight=false;}
    }
    updateStartup(data,force=false){
      const s=this.session;
      if(!s)return;
      const stages=validatedStages(data.startupStages,s.startupStages||[]);
      if(!stages||!stages.length)return;
      const provenance=verifiedProvenance(data.provenance)||s.provenance||null;
      const changed=force||stages.length!==(s.startupStages||[]).length||s.startupState!==s.state;
      s.startupStages=stages;s.provenance=provenance;s.startupState=s.state;
      if(changed)this.notify({startupProgress:{stages,state:s.state,provenance}});
    }
    consoleState(){
      const s=this.session;
      if(!s?.consoleAvailable||s.state!=='ready'||s.expiresAt<=this.now()/1000)return null;
      return {generation:s.consoleGeneration,remaining:s.remainingCommands,busy:this.restarting||this.inFlight||this.serverCommandActive||this.uncertainCommand,...(s.adminAvailable?{admin:true}:{})};
    }
    publishConsole(){if(this.session?.consoleAvailable||this.session?.consolePublished)this.notify({consoleState:this.consoleState()});}
    showNodes(){
      if(!this.consoleState())return 'Native node views unavailable. Start a live demo and wait for verified READY node capability.';
      this.publishConsole();return GET_STARTED;
    }
    async console(nodeId,view){
      const state=this.consoleState();
      if(!state)throw Error('Native node views unavailable for this session.');
      if(!CONSOLE_NODES.includes(nodeId)||!CONSOLE_VIEWS.includes(view))throw Error('Unknown node or read-only view.');
      if(!Number.isInteger(state.remaining)||state.remaining<=0)throw Error('Session command limit reached.');
      return this.submit({command:'console',node:nodeId,view});
    }
    async admin(node,method,path,body){
      const state=this.consoleState();
      if(!state?.admin||!CONSOLE_NODES.includes(node)||!['GET','POST','PUT','DELETE'].includes(method)||
         typeof path!=='string'||path.length>220||!path.startsWith('/ui')||
         typeof body!=='string'||body.length>2732||state.busy||!(state.remaining>0))throw Error('Administration not available.');
      return this.submit({command:'admin',node,method,path,body});
    }
    async poll(){
      if(!this.session||this.pollBusy)return;
      const s=this.session;this.pollBusy=true;
      try{
        if(this.now()/1000>=s.expiresAt){this.clearSession();this.notify('LIVE KAGI: session lease expired.');return;}
        const data=await this.call('/sessions/'+s.id);
        if(this.session!==s)return;
        // Never accept a status or command mailbox attributed to a different session.
        if(data?.sessionId!==undefined&&data.sessionId!==s.id){s.consoleAvailable=false;this.publishConsole();return;}
        const previous=s.state;
        if(['starting','ready','closing','closed','failed'].includes(data.state))s.state=data.state;
        if(Number.isFinite(data.expiresAt))s.expiresAt=data.expiresAt;
        if(Number.isInteger(data.remainingCommands))s.remainingCommands=data.remainingCommands;
        this.serverCommandActive=['queued','running'].includes(data.commandState);
        s.consoleAvailable=consoleCapability(data,s.id)&&s.expiresAt>this.now()/1000&&Number.isInteger(data.remainingCommands)&&data.remainingCommands>=0&&data.remainingCommands<=24;
        s.adminAvailable=s.consoleAvailable&&exactList(data.adminNodes,CONSOLE_NODES);
        if(previous!==s.state){this.notify('LIVE KAGI: '+s.state+'.');if(s.state==='ready'){this.notify(GET_STARTED);this.notify({localDemoDownload:true});}}
        this.updateStartup(data);
        if((!s.startupStages||s.startupStages.length===1||s.state==='ready'||['closing','closed','failed'].includes(s.state)) && !data.commandId && typeof data.output==='string' && data.output && data.output!==s.startupOutput){
          s.startupOutput=data.output;
          this.notify('LIVE KAGI SETUP:\n'+data.output.split(s.token).join('[redacted]').slice(0,12000));
        }
        if(!this.inFlight&&data.commandId&&['completed','failed'].includes(data.commandState)&&data.commandId!==this.lastCommand&&
           (!this.pendingCommand||data.commandId===this.pendingCommand)){
          const download=this.pendingCommand===data.commandId&&this.pendingPayload?.command==='download'&&data.commandState==='completed';
          const expectedKey=this.pendingPayload?.key;
          const consoleRequest=this.pendingCommand===data.commandId&&this.pendingPayload?.command==='console'?this.pendingPayload:null;
          const adminRequest=this.pendingCommand===data.commandId&&this.pendingPayload?.command==='admin'?this.pendingPayload:null;
          this.lastCommand=data.commandId;this.pendingCommand=null;this.pendingPayload=null;this.uncertainCommand=false;
          const raw=typeof data.output==='string'?data.output:'(no output returned)';
          const safe=raw.split(s.token).join('[redacted]').slice(0,12000);
          if(this.curlPending?.id===data.commandId){
            this.finishCurl(curlResponse(this.curlPending.payload,data,s.token));
          }else if(adminRequest){
            const result=data.commandState==='completed'&&s.adminAvailable?validateAdminResult(raw,adminRequest,s.token):null;
            this.notify({adminResult:{node:adminRequest.node,path:adminRequest.path,result},generation:s.consoleGeneration});
          }else if(consoleRequest){
            const result=data.commandState==='completed'&&s.consoleAvailable?consoleResult(raw,consoleRequest,s.token):null;
            if(result)this.notify({consoleResult:result,generation:s.consoleGeneration});
            else this.notify({consoleFailure:{node:consoleRequest.node,view:consoleRequest.view},generation:s.consoleGeneration});
          }else if(download){
            try{
              const result=JSON.parse(raw);
              if(result.type!=='kagi-download-v1'||result.key!==expectedKey||!validKey(result.key)||typeof result.base64!=='string'||result.base64.length>2732||! /^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/.test(result.base64))throw Error('Invalid download');
              const dataBytes=Uint8Array.from(atob(result.base64),c=>c.charCodeAt(0));
              if(dataBytes.length>2048)throw Error('Download too large');
              this.notify({download:dataBytes,label:result.key.slice(5)+'.bin'});
            }catch{this.notify('LIVE KAGI: invalid download response; no file was created.');}
          }else this.notify('LIVE KAGI COMMAND '+data.commandState.toUpperCase()+':\n'+safe);
        }
        if(s.consoleAvailable||s.consolePublished){this.publishConsole();s.consolePublished=s.consoleAvailable;}
        s.reportedPollError=false;
        if(['closed','failed','closing'].includes(s.state))this.clearSession();
      }catch(error){
        if(this.session!==s)return;
        if([401,403,410].includes(error.httpStatus)){this.clearSession();this.notify('LIVE KAGI: session expired or authorization unavailable.');}
        else if(!s.reportedPollError){s.consoleAvailable=false;this.publishConsole();s.reportedPollError=true;this.notify('LIVE KAGI: status unavailable; waiting for bounded lease.');}
      }finally{this.pollBusy=false;}
    }
    async heartbeat(){
      if(!this.session||this.heartbeatBusy||
         (typeof document!=='undefined'&&document.visibilityState==='hidden'&&!this.viewerActive()))return;
      const s=this.session;this.heartbeatBusy=true;
      try{
        const data=await this.call('/sessions/'+s.id+'/heartbeat','POST',{});
        if(this.session===s&&Number.isFinite(data.expiresAt))s.expiresAt=data.expiresAt;
      }catch(error){
        if(this.session===s&&error.httpStatus===410){this.clearSession();this.notify('LIVE KAGI: session expired.');}
      }finally{this.heartbeatBusy=false;}
    }
    finishCurl(result){
      const pending=this.curlPending;if(!pending)return;
      this.curlPending=null;clearTimeout(pending.timer);pending.resolve(result);
    }
    async curl(payload,session){
      if(this.session!==session||!session||session.state!=='ready')throw Error('No live Kagi session.');
      // Existing broker admission, lease, one-command mailbox and quotas apply.
      await this.submit(payload);
      if(this.session!==session||!this.pendingCommand)throw Error('Session closed before response.');
      return new Promise(resolve=>{
        const id=this.pendingCommand;
        const timer=setTimeout(()=>this.finishCurl({code:504,type:'text/plain',body:bytes('Operation timed out; inspect state before retrying.')}),35000);
        this.curlPending={id,payload,resolve,timer};
      });
    }
    async command(command,args){
      if(!this.session)throw Error('No live Kagi session. Try kagi live start.');
      if(this.session.state!=='ready')throw Error('Live demo is not ready. Type kagi live session.');
      if(this.restarting||this.inFlight||this.uncertainCommand||this.serverCommandActive)throw Error('A command is in progress or its outcome is unknown. Wait for session polling.');
      return this.submit(kagiRequest(command,args));
    }
    async submit(payload){
      const s=this.session;
      if(!s||s.state!=='ready'||s.expiresAt<=this.now()/1000)throw Error('Live demo is not ready.');
      if(this.restarting||this.inFlight||this.uncertainCommand||this.serverCommandActive)throw Error('A command is in progress or its outcome is unknown. Wait for session polling.');
      this.inFlight=true;this.publishConsole();
      try{
        const data=await this.call('/sessions/'+s.id+'/commands','POST',payload);
        if(this.session!==s)return 'Live session closed before the command response.';
        if(typeof data?.commandId!=='string'||!data.commandId)throw Error('Invalid command response; operation may have been accepted.');
        this.pendingCommand=data.commandId;this.pendingPayload=payload;
        this.uncertainCommand=true;
        return 'LIVE KAGI: command accepted; waiting for actual worker output.';
      }catch(error){
        if(this.session===s&&!error.httpStatus)this.uncertainCommand=true;
        throw error;
      }finally{this.inFlight=false;this.publishConsole();}
    }
    async restart(){
      if(this.pageHidden||!this.base||!this.fetch)throw Error('Live demo unavailable.');
      if(this.restarting||this.inFlight||this.serverCommandActive||this.uncertainCommand)throw Error('A launch, restart, or operation is in progress. Wait for it to finish.');
      this.restarting=true;this.publishConsole();
      const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),10000);
      try{
        // A non-interactive preflight must pass the same WAF CAPTCHA rule
        // before we close a useful session. POST admission is separately
        // enforced by WAF; a successful preflight never overrides it.
        const response=await this.fetch(HUMAN_CHECK,{method:'GET',headers:{Accept:'application/json'},credentials:'same-origin',cache:'no-store',redirect:'error',signal:controller.signal});
        if(!response.ok)throw Error(response.status===405?'Human verification required or expired. Open Verify human and retry; the current cluster was not closed.':'Human verification unavailable; the current cluster was not closed.');
        clearTimeout(timer);
        if(this.pageHidden)throw Error('This terminal session ended.');
        if(this.session)await this.stop();
        // One fresh admission after an acknowledged close. Existing global
        // capacity and daily caps remain authoritative: never retry 429s.
        return await this.start(true);
      }finally{clearTimeout(timer);this.restarting=false;this.publishConsole();}
    }
    async stop(){
      const s=this.session;
      if(!s)return 'No live Kagi session to close.';
      try{
        await this.call('/sessions/'+s.id+'/close','POST',{});
        this.clearSession();return 'LIVE KAGI: close requested. Server lease will terminate resources.';
      }catch(error){
        if(error.httpStatus===410){this.clearSession();return 'LIVE KAGI: session already expired.';}
        throw error;
      }
    }
    closeOnPageHide(){
      this.pageHidden=true;
      const s=this.session;
      if(!s||!this.base)return;
      const path=this.base+'/sessions/'+s.id+'/close';
      const body=JSON.stringify({token:s.token});
      let accepted=false;
      try{accepted=Boolean(globalThis.navigator?.sendBeacon?.(path,new Blob([body],{type:'application/json'})));}catch{}
      if(!accepted&&this.fetch)this.fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},
        credentials:'same-origin',redirect:'error',keepalive:true,body}).catch(()=>{});
      this.clearSession();
    }
  }

  class Shell {
    constructor({notify=()=>{},api='',random=Math.random,now=Date.now,fetch,inspectEnv=globalThis,inspectFetch}={}){
      this.cwd=HOME;this.history=[];this.created=now();this.now=now;this.random=random;this.inspectEnv=inspectEnv;this.notify=notify;
      this.inspectFetch=inspectFetch||(inspectEnv.location&&typeof inspectEnv.fetch==='function'?inspectEnv.fetch.bind(inspectEnv):null);
      this.sim=new Simulation();this.live=new LiveDemo(api,notify,{now,fetch});
      this.guessTarget=null;this.guessAttempts=0;
    }
    prompt(){const path=this.cwd===HOME?'~':this.cwd.startsWith(HOME+'/')?'~'+this.cwd.slice(HOME.length):this.cwd;
      return 'guest@ckcameron.net:'+path+'$';}
    list(args){
      const all=args.includes('-a')||args.includes('-la');
      const names=args.filter(x=>!['-a','-la','-l'].includes(x));
      if(names.length>1||names[0]?.startsWith('-'))throw Error('Usage: ls [-a] [path]');
      const path=resolvePath(this.cwd,names[0]||this.cwd);
      if(FILES.has(path))return path.split('/').pop();
      if(!DIRS.has(path))throw Error('ls: path not found');
      const prefix=path==='/'?'/':path+'/';
      const children=[];
      for(const item of [...DIRS,...FILES.keys()]){
        if(item===path||!item.startsWith(prefix))continue;
        const sub=item.slice(prefix.length);
        if(!sub||sub.includes('/')||(!all&&sub.startsWith('.')))continue;
        children.push(sub+(DIRS.has(item)?'/':''));
      }
      return children.sort().join('  ')||'(empty)';
    }
    async execute(line){
      const args=tokenize(line);
      if(!args.length)return '';
      this.history.push(line);if(this.history.length>100)this.history.shift();
      const command=args.shift().toLowerCase();
      const value=args.join(' ');
      switch(command){
        case 'help':
          return 'Portfolio shell (simulated; no arbitrary commands)\n'+
            'whoami  pwd  ls [-a]  cd [path]  cat <file>  cats  echo <text>\n'+
            'open <page>  go <page>  architecture / arch  deploy  history  clear  date  uptime\n'+
            'hash [sha256] <text>  base64 encode|decode <text>  hex encode|decode <text>  rot13 <text>\n'+
            'ports  guess start|<1–20>  dice  coin  rps rock|paper|scissors\n'+
            'kagi help  — bounded live API + separately labelled local simulation\n'+
            '↑/↓ command history; Tab completes command names. Try ls -a.';
        case 'whoami':return 'guest (public portfolio visitor)\nHost: ckcameron.net | Owner: CK Cameron\nPrivileges: browser simulation only.';
        case 'pwd':return this.cwd;
        case 'ls':return this.list(args);
        case 'cd':{
          if(args.length>1)throw Error('Usage: cd [path]');
          const p=resolvePath(this.cwd,args[0]||HOME);
          if(!DIRS.has(p))throw Error('cd: directory not found');
          this.cwd=p;return '';
        }
        case 'cats':{if(args.length)throw Error('Usage: cats');return {cats:CAT_GROUPS};}
        case 'cat':{
          if(args.length!==1)throw Error('Usage: cat <virtual file>');
          const p=resolvePath(this.cwd,args[0]),file=FILES.get(p);
          if(file===undefined)throw Error('cat: file not found');
          return file;
        }
        case 'open':case 'go':{
          const page=args[0]?.toLowerCase();
          if(args.length!==1||!Object.hasOwn(PAGES,page))return 'Usage: open <'+Object.keys(PAGES).join('|')+'>';
          return {link:PAGES[page],label:'Open '+page, navigate:command==='go'};
        }
        case 'architecture':case 'arch':return {link:PAGES.architecture,label:'Portfolio architecture documentation on GitHub'};
        case 'deploy':return {link:PAGES.deploy,label:'Download portfolio source and IaC'};
        case 'history':return this.history.map((h,i)=>(i+1)+'  '+h).join('\n');
        case 'clear':return {clear:true};
        case 'date':return new Date(this.now()).toISOString();
        case 'uptime':return 'Terminal open '+Math.max(0,Math.floor((this.now()-this.created)/1000))+' seconds (not server uptime).';
        case 'echo':return value;
        case 'hash':{
          const content=args[0]?.toLowerCase()==='sha256'?args.slice(1).join(' '):value;
          if(!content)throw Error('Usage: hash [sha256] <text>');
          return 'SHA-256 (local browser): '+await sha256(content);
        }
        case 'base64':case 'hex':{
          const mode=args.shift(),input=args.join(' ');
          if(!['encode','decode'].includes(mode)||!input)throw Error('Usage: '+command+' encode|decode <text>');
          try{return command==='base64'?(mode==='encode'?toBase64(input):fromBase64(input)):(mode==='encode'?toHex(input):fromHex(input));}
          catch{throw Error('Invalid '+command+' or non-UTF-8 data.');}
        }
        case 'rot13':return value.replace(/[A-Za-z]/g,c=>String.fromCharCode((c.charCodeAt(0)-(c<='Z'?65:97)+13)%26+(c<='Z'?65:97)));
        case 'inspect':
          if(!args.length){this.notify(INSPECT_NOTICE);return inspectClient(this.inspectEnv,await inspectConnectionIp(this.inspectEnv,this.inspectFetch));}
          if(args.length===1&&args[0]==='location')return inspectLocation(this.inspectEnv);
          throw Error('Usage: inspect [location]');
        case 'ports':return 'TOY EXAMPLE — fictional services, no probes or network requests\n22/tcp  SSH   closed\n443/tcp HTTPS open\n7400/tcp Kagi example (not a live port scan).';
        case 'dice':return 'Rolled '+(1+Math.floor(this.random()*6))+' (local toy game).';
        case 'coin':return this.random()<.5?'Heads':'Tails';
        case 'rps':{
          const choices=['rock','paper','scissors'],player=args[0]?.toLowerCase();
          if(!choices.includes(player)||args.length!==1)throw Error('Usage: rps rock|paper|scissors');
          const computer=choices[Math.floor(this.random()*3)],difference=(choices.indexOf(player)-choices.indexOf(computer)+3)%3;
          return 'You: '+player+' | Computer: '+computer+' | '+['Draw','You win','Computer wins'][difference];
        }
        case 'guess':{
          if(args[0]==='start'&&args.length===1){this.guessTarget=1+Math.floor(this.random()*20);this.guessAttempts=0;return 'Guess a number from 1 to 20 with guess <number>.';}
          if(this.guessTarget===null)throw Error('Start a game: guess start');
          const n=Number(args[0]);
          if(args.length!==1||!Number.isInteger(n)||n<1||n>20)throw Error('Choose a whole number from 1 to 20.');
          this.guessAttempts++;
          if(n===this.guessTarget){this.guessTarget=null;return 'Correct! '+this.guessAttempts+' guesses.';}
          return n<this.guessTarget?'Higher.':'Lower.';
        }
        case 'sudo':return {sudo:true};
        case 'kagi':{
          let mode=args.shift()||'help';
          if(mode==='help')return 'Kagi demo commands\nLIVE (requires deployed endpoint; short-lived bounded session; max 30 minutes, 90s idle, 24 commands):\n  kagi live start | health | session | status | nodes | stop\n  kagi live put demo/key "text" | get demo/key | delete demo/key\n  kagi live scrub demo/key | repair demo/key | smoke\n  kagi import demo/key https://public-host/path | download demo/key (2048 bytes, no redirects or credentials)\nSIMULATION (browser memory, never a real cluster):\n  kagi sim start | status | ls | stop | failover | restore\n  kagi sim put demo/key "text" | get demo/key | delete demo/key\nNo arbitrary shell commands. Live data is disposable; never submit secrets.';
          if(mode==='sim')return this.sim.run(args.shift()||'status',args);
          if(mode==='live')mode=args.shift()||'session';
          if(['start','stop','close','session','health','nodes'].includes(mode)&&args.length)throw Error('Usage: kagi live '+mode);
          if(mode==='nodes')return this.live.showNodes();
          if(mode==='health')return this.live.checkHealth(true);
          if(mode==='start')return this.live.start();
          if(mode==='stop'||mode==='close')return this.live.stop();
          if(mode==='session'||(mode==='status'&&!this.live.session))return this.live.summary();
          return this.live.command(mode,args);
        }
        default:throw Error(command+': command not found. Type help.');
      }
    }
  }

  // Focus policy is evaluated independently of DOM event timing so both
  // automatic and explicit focus paths have one auditable set of rules.
  function keyboardEligible({state,visible,prank,hidden}){
    if(state!=='ready')return false;
    if(!visible||prank||hidden)return false;
    return true;
  }
  function keyboardFocusDecision({state,visible,prank,hidden,coarse,target,manual}){
    if(!visible||prank||hidden)return null;
    if(state==='idle'&&manual&&['input','log','start'].includes(target))return 'start';
    if(state!=='ready'||coarse)return null;
    if(['document','log'].includes(target))return 'input';
    if(manual&&target==='start')return 'input';
    return null;
  }
  function keyboardHint(state,active){
    if(state==='ready'){
      return active?'Keyboard active · native Tab and arrows · Shift+Esc releases focus · Ctrl-C interrupts · exit discards':
        'Click or tap the terminal to type · Oh My Zsh + Powerlevel10k · native Tab and arrows · Shift+Esc releases focus';
    }
    if(state==='booting')return 'Booting Linux locally (about 37 MiB downloads). No server shell or visitor uploads.';
    return 'Start Zsh to launch a new offline Linux guest. No remote shell or persistent state.';
  }
  function validateAdminResult(raw,request,token){
    try{
      if(typeof raw!=='string'||raw.length>24576||raw.includes(token))return null;
      const o=JSON.parse(raw);
      if(Object.keys(o).sort().join(',')!=='contentType,deflate,node,path,size,status,type'||
        o.type!=='kagi-admin-response-v1'||o.node!==request.node||o.path!==request.path||
        !Number.isInteger(o.status)||o.status<200||o.status>599||
        !['application/json','application/octet-stream'].includes(o.contentType)||
        !Number.isInteger(o.size)||o.size<0||o.size>524288||
        typeof o.deflate!=='string'||o.deflate.length>24576||!/^[A-Za-z0-9+/]+={0,2}$/.test(o.deflate))return null;
      return o;
    }catch(_){return null;}
  }
  function createAdminLauncher({make,log,input,getOwner,viewerWindow,adminURL,insertOutput=row=>{log.insertBefore(row,input);log.scrollTop=log.scrollHeight;}}){
    // Only the originating tab holds the broker token. A registered tab may
    // submit bounded native admin operations for its own node and generation.
    const children=new Map(),origin=viewerWindow.location.origin;
    let state=null,row=null;
    function send(child,type,extra={}){
      try{if(!child.window.closed)child.window.postMessage({type,node:child.node,...extra},origin);}catch(_){}
    }
    function validChild(child){
      try{return !child.window.closed&&child.generation===state?.generation&&child.window.location.href===child.href;}catch(_){return false;}
    }
    function renderState(next){
      const was=state;state=next?.admin?next:null;
      if(!state||was?.generation!==state.generation){
        for(const child of children.values())send(child,'kagi-admin-state',{state:null});
        children.clear();row?.remove();row=null;
      }
      if(!state)return;
      if(!row?.isConnected){
        row=make('section','pt-node-console');row.setAttribute('aria-label','Native node administration');
        row.append(make('h3','','KAGI / NATIVE ADMINISTRATION'),
          make('p','pt-hint-output','These prominent links are solely for the visitor demo. In a normal production deployment, administration would be private, access-controlled, and not Internet-exposed. The isolated demo uses admin / admin only through its scoped broker; no public management ports. Each action consumes one existing session command.'));
        const links=make('nav','pt-node-links pt-admin-tab-links');links.setAttribute('aria-label','Open native administration tabs');
        for(const node of CONSOLE_NODES){
          const href=new URL(adminURL);href.hash=node;
          const link=make('a','pt-link',node+' admin ↗');link.href=href.href;link.target='_blank';link.rel='noopener';links.append(link);
          link.addEventListener('click',event=>{
            event.preventDefault();event.stopPropagation();if(!event.isTrusted||!state||state.busy||!(state.remaining>0))return;
            const old=children.get(node);if(old&&validChild(old)){old.window.focus();return;}
            let popup;try{popup=viewerWindow.open(href.href,'_blank');}catch(_){}
            if(!popup)return;
            children.set(node,{node,window:popup,href:href.href,generation:state.generation,authenticated:false,pending:null});
          });
        }
        row.append(links);insertOutput(row);
      }
      for(const link of row.querySelectorAll('a'))link.setAttribute('aria-disabled',String(state.busy||!(state.remaining>0)));
      for(const [node,child] of children){
        if(!validChild(child)){children.delete(node);continue;}
        send(child,'kagi-admin-state',{state});
      }
    }
    function visibleChild(){return [...children.values()].some(child=>{try{return validChild(child)&&child.window.document.visibilityState==='visible';}catch(_){return false;}});}
    viewerWindow.addEventListener('message',async event=>{
      const m=event.data;
      if(event.origin!==origin||!state||!m||typeof m!=='object'||!CONSOLE_NODES.includes(m.node))return;
      const child=children.get(m.node);
      if(!child||event.source!==child.window||!validChild(child))return;
      const keys=Object.keys(m).sort().join(',');
      if(m.type==='kagi-admin-ready'&&keys==='node,type'){send(child,'kagi-admin-state',{state});return;}
      if(m.type!=='kagi-admin-request'||keys!=='body,method,node,path,requestId,type'||typeof m.requestId!=='string'||
         !/^[a-f0-9-]{36}$/.test(m.requestId)||!['GET','POST','PUT','DELETE'].includes(m.method)||
         typeof m.path!=='string'||m.path.length>220||typeof m.body!=='string'||m.body.length>2732)return;
      const owner=getOwner();
      const reject=()=>send(child,'kagi-admin-result',{requestId:m.requestId,result:null});
      if(!owner||owner.consoleState()?.generation!==child.generation||state.busy||!(state.remaining>0)||child.pending||
         (!child.authenticated&&(m.path!=='/ui'||m.method!=='GET'||m.body!==''))){reject();return;}
      child.pending={id:m.requestId,path:m.path};
      try{await owner.admin(child.node,m.method,m.path,m.body);}
      catch(_){child.pending=null;reject();}
    });
    function renderResult(value){
      const {node,path,result}=value.adminResult,child=children.get(node);
      if(!state||value.generation!==state.generation||!child||!validChild(child)||child.pending?.path!==path)return;
      const requestId=child.pending.id;child.pending=null;
      if(path==='/ui'&&result?.status===200)child.authenticated=true;
      send(child,'kagi-admin-result',{requestId,result});
    }
    return {renderState,renderResult,visibleChild};
  }
  function createNodeView({make,log,input,getOwner,viewerWindow=null,viewerURL=null,insertOutput=row=>{log.insertBefore(row,input);log.scrollTop=log.scrollHeight;}}){
    // The terminal alone retains the broker credentials. The child can only
    // request read-only projections of its registered fixed node and generation.
    const children=new Map(),origin=viewerWindow?.location.origin;
    let popupLinks=[];
    function sendChild(child,type,extra={}){
      try{if(child.window.closed){children.delete(child.node);return;}child.window.postMessage({type,node:child.node,...extra},origin);}catch(_){children.delete(child.node);}
    }
    function stateForChildren(){
      for(const child of children.values()){
        if(child.generation!==consoleState?.generation){sendChild(child,'kagi-node-state',{state:null});children.delete(child.node);}
        else sendChild(child,'kagi-node-state',{state:consoleState});
      }
    }
    function visibleChild(){
      for(const child of children.values()){
        try{if(child.window.closed){children.delete(child.node);continue;}
          if(child.generation===consoleState?.generation&&child.window.location.href===child.href&&child.window.document.visibilityState==='visible')return true;
        }catch(_){children.delete(child.node);}
      }
      return false;
    }
    async function childRead(child,view){
      const owner=getOwner(),state=consoleState;
      if(!owner||!state||state.generation!==child.generation||owner.consoleState()?.generation!==state.generation||state.busy||!(state.remaining>0)||!CONSOLE_VIEWS.includes(view)){
        sendChild(child,'kagi-node-unavailable',{generation:child.generation});return;
      }
      child.pending=view;sendChild(child,'kagi-node-reading',{generation:child.generation,view});
      try{await owner.console(child.node,view);}catch(_){child.pending=null;sendChild(child,'kagi-node-unavailable',{generation:child.generation});}
    }
    viewerWindow?.addEventListener('message',event=>{
      const m=event.data;
      if(event.origin!==origin||!m||typeof m!=='object'||!CONSOLE_NODES.includes(m.node))return;
      const child=children.get(m.node);
      if(!child||event.source!==child.window||child.generation!==consoleState?.generation)return;
      try{if(child.window.location.href!==child.href)return;}catch(_){return;}
      const keys=Object.keys(m).sort().join(',');
      if(m.type==='kagi-node-ready'&&keys==='node,type'){
        sendChild(child,'kagi-node-state',{state:consoleState});
        if(child.initial){child.initial=false;void childRead(child,'summary');}
      }else if(m.type==='kagi-node-read'&&keys==='node,type,view'&&CONSOLE_VIEWS.includes(m.view))void childRead(child,m.view);
    });
    let consoleRow=null,consoleSelection=null,consoleState=null,consoleStatus=null,consoleData=null,consoleButtons=[];
    function refreshConsoleControls(){
      const disabled=!consoleState||consoleState.busy||!Number.isInteger(consoleState.remaining)||consoleState.remaining<=0;
      for(const anchor of consoleRow?.querySelectorAll('.pt-node-links a')||[])anchor.setAttribute('aria-disabled',String(disabled));
      for(const anchor of popupLinks)anchor.setAttribute('aria-disabled',String(disabled));
      for(const button of consoleButtons)button.disabled=!consoleState||consoleState.busy||!Number.isInteger(consoleState.remaining)||consoleState.remaining<=0;
    }
    function consoleFields(parent,data){
      for(const [key,value] of Object.entries(data)){
        const name=key.replace(/([a-z])([A-Z])/g,'$1 $2').replaceAll('_',' ');
        if(value!==null&&typeof value==='object'){
          const group=make('div','pt-node-group');group.append(make('h5','',name));parent.append(group);
          if(Array.isArray(value)){
            if(!value.length)group.append(make('p','','No entries observed.'));
            for(const item of value){if(item!==null&&typeof item==='object'){const card=make('dl','pt-node-fields');consoleFields(card,item);group.append(card);}else group.append(make('span','pt-node-tag',String(item)));}
          }else{const card=make('dl','pt-node-fields');consoleFields(card,value);group.append(card);}
        }else{
          const pair=make('div','pt-node-pair');pair.append(make('dt','',name),make('dd','',value===null?'Not reported':String(value)));parent.append(pair);
        }
      }
    }
    async function requestNode(nodeId,view){
      const owner=getOwner(),state=consoleState;
      if(!owner||!state||owner.consoleState()?.generation!==state.generation)return;
      consoleSelection={node:nodeId,view,generation:state.generation};
      for(const anchor of consoleRow.querySelectorAll('.pt-node-links a'))anchor.setAttribute('aria-current',String(anchor.getAttribute('href')==='#kagi-node-'+nodeId));
      consoleData.replaceChildren();consoleStatus.textContent='Reading '+nodeId+' / '+NODE_LABELS[view]+'…';
      try{await owner.console(nodeId,view);}
      catch(e){if(consoleSelection?.generation===state.generation&&consoleSelection.node===nodeId&&consoleSelection.view===view)consoleStatus.textContent=e.message||'Native view unavailable.';}
    }
    function renderConsoleState(state){
      if(!state){consoleRow?.remove();consoleRow=null;consoleSelection=null;consoleState=null;consoleStatus=null;consoleData=null;consoleButtons=[];popupLinks=[];stateForChildren();return;}
      if(consoleState?.generation!==state.generation){consoleRow?.remove();consoleRow=null;consoleSelection=null;}
      consoleState=state;stateForChildren();
      if(!consoleRow?.isConnected){
        consoleRow=make('section','pt-node-console');consoleRow.setAttribute('aria-label','Live Kagi node consoles');
        consoleRow.append(make('h3','','KAGI / LIVE NODE VIEWS'),make('p','pt-hint-output','Seven native listeners verified. Read-only selected views, not the full upstream admin console. Choose inline views or dedicated browser tabs; no public node ports. Each read costs one command.'));
        const links=make('nav','pt-node-links');links.setAttribute('aria-label','Open a node overview');
        const anchors=make('div','pt-node-anchors');
        for(const nodeId of CONSOLE_NODES){
          const anchor=make('a','pt-link',nodeId);anchor.href='#kagi-node-'+nodeId;links.append(anchor);
          const target=make('span','');target.id='kagi-node-'+nodeId;anchors.append(target);
          anchor.addEventListener('click',event=>{event.preventDefault();event.stopPropagation();if(!event.isTrusted||consoleState?.busy||!(consoleState?.remaining>0))return;void requestNode(nodeId,'summary');});
        }
        consoleRow.append(links,anchors);popupLinks=[];
        if(viewerWindow&&viewerURL){
          const nav=make('nav','pt-node-links pt-node-tab-links');nav.setAttribute('aria-label','Open live node interfaces in new tabs');
          for(const nodeId of CONSOLE_NODES){
            const link=make('a','pt-link',nodeId+' ↗'),href=new URL(viewerURL);href.hash=nodeId;
            link.href=href.href;link.target='_blank';link.rel='noopener';popupLinks.push(link);nav.append(link);
            link.addEventListener('click',event=>{
              event.preventDefault();event.stopPropagation();if(!event.isTrusted||consoleState?.busy||!(consoleState?.remaining>0))return;
              const previous=children.get(nodeId);
              try{if(previous&&!previous.window.closed&&previous.generation===consoleState.generation&&previous.window.location.href===href.href){previous.window.focus();return;}}catch(_){}
              let popup=null;try{popup=viewerWindow.open(href.href,'_blank');}catch(_){}
              if(!popup){void requestNode(nodeId,'summary');return;}
              children.set(nodeId,{node:nodeId,href:href.href,window:popup,generation:consoleState.generation,initial:true,pending:null});
            });
          }
          consoleRow.append(nav);
        }
        consoleRow.append(make('p','pt-node-guide',GET_STARTED));
        consoleStatus=make('p','pt-node-status','Choose a node to read its live overview.');consoleStatus.setAttribute('role','status');
        const controls=make('div','pt-node-controls');consoleButtons=[];
        for(const view of CONSOLE_VIEWS){const button=make('button','pt-chip',NODE_LABELS[view]);button.type='button';button.addEventListener('click',event=>{if(event.isTrusted&&consoleSelection&&!button.disabled)void requestNode(consoleSelection.node,view);});controls.append(button);consoleButtons.push(button);}
        consoleData=make('div','pt-node-data');consoleRow.append(consoleStatus,controls,consoleData);
        insertOutput(consoleRow);
      }
      let quota=consoleRow.querySelector('.pt-node-quota');if(!quota){quota=make('p','pt-node-quota');consoleRow.prepend(quota);}
      quota.textContent=Number.isInteger(state.remaining)?state.remaining+' shared commands remaining'+(state.busy?' • command in progress':''):'Command budget unavailable';
      refreshConsoleControls();if(!consoleSelection)for(const button of consoleButtons)button.disabled=true;
    }
    function renderConsoleResult(value){
      const chosen=consoleSelection,result=value.consoleResult||value.consoleFailure,child=children.get(result.node);
      if(child&&consoleState&&child.generation===consoleState.generation&&value.generation===child.generation&&child.pending===result.view){
        child.pending=null;sendChild(child,'kagi-node-result',{generation:child.generation,view:result.view,failed:!!value.consoleFailure,data:value.consoleResult?.data||null});
      }
      if(!consoleState||!chosen||value.generation!==consoleState.generation||chosen.node!==result.node||chosen.view!==result.view||!consoleData)return;
      consoleData.replaceChildren();
      consoleStatus.textContent=result.node+' / '+NODE_LABELS[result.view]+(value.consoleFailure?' • Read failed; no data displayed.':' • Last completed native read');
      if(value.consoleResult){const fields=make('dl','pt-node-fields');consoleFields(fields,result.data);consoleData.append(fields);}
    }
    return {renderState:renderConsoleState,renderResult:renderConsoleResult,visibleChild};
  }
  // Native OSC hyperlinks remain rejected. Only fixed, exact public
  // MOTD lines can become anchors. No guest-controlled destination or markup.
  const MOTD_LINKS=Object.freeze([
    ['LinkedIn: ','https://www.linkedin.com/in/ckcameron',''],
    ['GitHub: ','https://github.com/ckcameron',''],
    ['CommonWealth Collective: ','https://commonwealthcollective.org/',''],
    ['Substack: ','https://substack.com/@ckcameron',''],
    ['Patreon: ','https://patreon.com/CKCameron',''],
    ['GPG keygrip (last 8): 8A91206E | Public key: ','https://www.ckcameron.net/assets/ck-cameron-public.asc',''],
    ['Post-quantum OpenPGP key ID: E35C6C140D07987F | Public key: ','https://www.ckcameron.net/assets/ck-cameron-pq-public.asc','']
  ].map(Object.freeze));
  // Exact approved image identifiers, never guest-controlled URLs or HTML.
  const NATIVE_IMAGES=Object.freeze({"visual-development":["native-images/visual-development.svg","Distributed systems"],"visual-career":["native-images/visual-career.svg","Engineering leadership and architecture"],"visual-activism":["native-images/visual-activism.svg","Community and mutual aid"],"interest-goth":["native-images/interest-goth.svg","Goth"],"interest-synth":["native-images/interest-synth.svg","Synthpop"],"interest-punk":["native-images/interest-punk.svg","Punk"],"interest-carnivorous":["native-images/interest-carnivorous.svg","Carnivorous plants"],"interest-cacti":["native-images/interest-cacti.svg","Cacti"],"interest-food":["native-images/interest-food.svg","Growing food"],"interest-leather":["native-images/interest-leather.svg","Leatherworking"],"interest-martial":["native-images/interest-martial.svg","Martial arts"],"interest-motorcycle":["native-images/interest-motorcycle.svg","Motorcycles"],"interest-euc":["native-images/interest-euc.svg","Electric unicycles"],"interest-whiskey":["native-images/interest-whiskey.svg","Good whiskey"],"interest-travel":["native-images/interest-travel.svg","Travel"],"interest-hikes":["native-images/interest-hikes.svg","Trail hikes"],"interest-resist":["native-images/interest-resist.svg","Sticking it to the man"],"cat-ayka-1":["cats/ayka-1.jpg","Ayka"],"cat-cattywampas-1":["cats/cattywampas-1.jpg","The Cattywampas"],"cat-together":["cats/together.jpg","Ayka & The Cattywampas"]});
  function nativeMotdLink(text){return MOTD_LINKS.find(([label,url,suffix])=>text===label+url+suffix)||null;}
  // Match the entire centered contact row, not a URL-looking substring.
  // These fixed groups mirror the canonical guest's 160-column formatter;
  // 8 spaces are a terminal-safe tab-width separation with no hidden OSC.
  const CONTACT_ROWS=Object.freeze([[0,2],[1,3,4]].map(indices=>{
    const group=indices.map(i=>i===2?[...MOTD_LINKS[i].slice(0,2),' '.repeat(8)+'Discord: ckcameron']:MOTD_LINKS[i]);
    const width=group.map(([label,url,suffix])=>label+url+suffix).join(' '.repeat(8)).length;
    const parts=group.map(([label,url,suffix],i)=>Object.freeze([' '.repeat(i?8:Math.floor((160-width)/2))+label,url,suffix]));
    return Object.freeze({text:parts.map(part=>part.join('')).join(''),parts:Object.freeze(parts)});
  }));
  function nativeMotdLinks(text){
    const row=CONTACT_ROWS.find(item=>text===item.text);if(row)return row.parts;
    const one=nativeMotdLink(text);return one?[one]:null;
  }

  function mount(root, scriptUrl){
    if(!root||root.dataset.terminalMounted==='true')return;
    root.dataset.terminalMounted='true';
    // Load only fixed local Meslo files, then register their decoded bytes.
    // This avoids early CSS FontFace initialization races in browser guests.
    if(typeof FontFace==='function'&&document.fonts){
      const loadFace=async(file,weight)=>{
        const response=await fetch(new URL('fonts/'+file,scriptUrl),{mode:'same-origin',credentials:'omit',redirect:'error',referrerPolicy:'no-referrer'});
        if(!response.ok||Number(response.headers.get('content-length'))>3*1024*1024)throw Error('Local terminal font unavailable');
        const bytes=await response.arrayBuffer();if(!bytes.byteLength||bytes.byteLength>3*1024*1024)throw Error('Local terminal font invalid');
        const face=new FontFace('MesloLGS NF',bytes,{weight,style:'normal'});
        await face.load();document.fonts.add(face);
      };
      void Promise.all([loadFace('MesloLGS-NF-Regular.ttf','400'),loadFace('MesloLGS-NF-Bold.ttf','700')]).then(()=>{root.dataset.terminalFont='meslo'}).catch(()=>{});
    }
    const assetBase=new URL('terminal/',scriptUrl);
    const siteBase=new URL('../',scriptUrl);
    const make=(tag,cls,value)=>{
      const el=document.createElement(tag);if(cls)el.className=cls;if(value!==undefined)el.textContent=value;return el;
    };
    const header=make('div','pt-window');
    const lights=make('span','pt-lights');lights.setAttribute('aria-hidden','true');
    for(let i=0;i<3;i++)lights.append(make('i'));
    const title=make('span','pt-title','ckcameron.net / CK Cameron');
    const badge=make('span','pt-badge','ZSH / DISCONNECTED');
    const startZsh=make('button','pt-run pt-zsh-control','Start Zsh');
    startZsh.type='button';startZsh.setAttribute('aria-pressed','false');
    const interruptZsh=make('button','pt-run pt-zsh-interrupt','Ctrl-C');
    interruptZsh.type='button';interruptZsh.hidden=true;
    const profileLink=make('a','pt-profile-link','Accessible page');profileLink.href='profile.html?view=page';profileLink.target='_blank';profileLink.rel='noopener';
    const verifyKagi=make('a','pt-link pt-kagi-verify','Verify human ↗');verifyKagi.href=new URL(HUMAN_CHECK,location.origin).href;verifyKagi.target='_blank';verifyKagi.rel='noopener noreferrer';verifyKagi.hidden=true;
    const restartKagi=make('button','pt-run pt-kagi-restart','Restart cluster');restartKagi.type='button';restartKagi.hidden=true;
    header.append(lights,title,profileLink,badge,startZsh,interruptZsh,verifyKagi,restartKagi);
    const loading=make('div','pt-guest-loading');
    loading.hidden=true;loading.setAttribute('role','status');loading.setAttribute('aria-live','polite');
    const loadingSpinner=make('span','pt-guest-spinner');loadingSpinner.setAttribute('aria-hidden','true');
    const loadingText=make('span','','Loading Zsh guest…');
    loading.append(loadingSpinner,loadingText);
    // Fixed host-side status only. CPU activity is not an estimated percentage
    // or proof of a prompt; the real guest protocol unlocks interaction.
    const bootLabels={
      download:'Loading Zsh guest… Checking local downloads.',
      initializing:'Loading Zsh guest… Preparing the verified Linux filesystem.',
      loaded:'Loading Zsh guest… Starting the Linux emulator.',
      emulating:'Loading Zsh guest… Linux is executing; slower devices may take several minutes.',
      shell:'Loading Zsh guest… Preparing the first native prompt.',
      paused:'Loading Zsh guest… Paused while this tab is hidden.'
    };
    const log=make('div','pt-log');
    log.id='portfolio-terminal-log';log.setAttribute('role','log');log.setAttribute('aria-live','polite');
    log.setAttribute('aria-label','Terminal output');log.tabIndex=0;
    // The sole text target is an assistive/mobile keyboard capture. It is
    // inside the serial display, never a separate visible command form.
    const input=make('textarea','pt-key-capture');input.id='portfolio-command';input.rows=1;
    input.autocomplete='off';input.autocapitalize='off';input.spellcheck=false;input.disabled=true;input.hidden=true;
    input.setAttribute('autocorrect','off');input.setAttribute('inputmode','text');input.setAttribute('enterkeyhint','enter');
    input.setAttribute('aria-label','Zsh terminal keyboard');input.setAttribute('aria-describedby','portfolio-terminal-hint');
    log.append(input);
    const keybar=make('div','pt-native-keys');keybar.hidden=true;
    keybar.setAttribute('aria-label','Terminal keys');
    const keyboardButton=make('button','pt-chip pt-keyboard-focus','Type');
    keyboardButton.type='button';keyboardButton.setAttribute('aria-label','Focus terminal keyboard');
    keyboardButton.addEventListener('click',()=>focusInput());keybar.append(keyboardButton);
    for(const [key,text,label] of [['Tab','Tab','Complete command'],['ArrowUp','↑','Up / history'],['ArrowDown','↓','Down / history'],['ArrowLeft','←','Left'],['ArrowRight','→','Right'],['Escape','Esc','Escape'],['Backspace','⌫','Backspace'],['Enter','↵','Enter']]){
      const button=make('button','pt-chip',text);button.type='button';button.setAttribute('aria-label',label);button.addEventListener('click',()=>{sendKey(key);focusInput();});keybar.append(button);
    }
    const hint=make('p','pt-hint pt-sr-only','The local Zsh guest boots automatically when the CK Cameron face opens. No remote shell or persistent state.');
    hint.id='portfolio-terminal-hint';
    let partialRow=null;
    function appendAnsi(row,segments){
      // Guest-controlled text and bounded numeric CSS classes only. No innerHTML.
      row.replaceChildren();
      for(const segment of segments){
        const span=make('span','',segment.text);
        span.classList.add(...segment.classes.filter(c=>/^pt-(?:fg|bg)-(?:[0-9]|[1-9][0-9]|1[0-9]{2}|2[0-4][0-9]|25[0-5])$|^pt-ansi-(?:bold|reverse)$/.test(c)));
        row.append(span);
      }
    }
    function setPartial(value,segments){
      if(screen)return;
      if(!value){partialRow?.remove();partialRow=null;return;}
      if(!partialRow){partialRow=make('div','pt-output pt-zsh-partial');log.insertBefore(partialRow,input);}
      if(segments)appendAnsi(partialRow,segments);else partialRow.textContent=value;log.scrollTop=log.scrollHeight;
    }
    // Browser-action output is asynchronous with the real guest. Never
    // append a growing Kagi panel below an already displayed native prompt:
    // doing so scrolls that prompt out of sight while its ZLE input is active.
    // Insert before the current two-line prompt; neither move native cells
    // nor synthesize or submit visitor input.
    function followingOutput(){
      return document.activeElement===input||log.scrollHeight-log.clientHeight-log.scrollTop<40;
    }
    let followFrame=0;
    function revealPrompt(){
      const caret=log.querySelector('.pt-native-caret');
      if(!caret){log.scrollTop=log.scrollHeight;return;}
      const bounds=log.getBoundingClientRect(),position=caret.getBoundingClientRect();
      // The cube projects the face through a CSS transform. DOM rectangles
      // are visual pixels, whereas scrollTop is measured in layout pixels.
      const scale=bounds.height/log.offsetHeight;
      if(!Number.isFinite(scale)||scale<=0)return;
      const bottom=bounds.top+(log.clientTop+log.clientHeight)*scale;
      const top=bounds.top+log.clientTop*scale;
      if(position.bottom>bottom)log.scrollTop+=(position.bottom-bottom)/scale+4;
      else if(position.top<top)log.scrollTop-=(top-position.top)/scale+4;
    }
    function followPrompt(){
      revealPrompt();
      // Complete layout (including scroll anchoring and the quota/header
      // updates that follow insertion) before making the final correction.
      if(!followFrame)followFrame=requestAnimationFrame(()=>{
        followFrame=0;
        if(document.activeElement===input&&promptReady)revealPrompt();
      });
    }
    function insertBrowserOutput(row,follow=followingOutput()){
      const current=promptReady&&screen?rows.get(screen.lines[screen.row]?.id):null;
      // The line preceding the caret is the Powerlevel10k context line.
      // Keep both together, even when the command line already has a draft.
      const previous=current?.previousElementSibling;
      const anchor=previous?.classList.contains('pt-native-row')?previous:current;
      log.insertBefore(row,anchor||input);
      if(follow)followPrompt();
    }
    function localClusterDownload(){
      const option=make('div','pt-kagi-local-option');
      const note=make('p','pt-hint-output','Local cluster: runs on your own computer, separate from the hosted browser demo. Requires Docker Compose or Podman. Download the launcher, then run sh kagi-local-demo.sh up; the first run fetches source and builds a portable CPU image. Use status, smoke, or down to manage it.');
      const link=make('a','pt-chip pt-kagi-local-download','Download local Kagi cluster launcher ↓');
      link.href=new URL('kagi-local-demo.sh',scriptUrl).href;link.download='kagi-local-demo.sh';
      option.append(note,link);
      return option;
    }
    let progressRow=null;
    function renderStartup(progress){
      const stages=validatedStages(progress.stages);
      if(!stages)return;
      const follow=followingOutput();
      if(!progressRow||!progressRow.isConnected||progress.state==='starting'&&stages.length===1){
        progressRow=make('div','pt-output pt-bridge-row pt-kagi-progress');
        insertBrowserOutput(progressRow,false);
      }
      const running=progress.state==='starting';
      progressRow.replaceChildren();
      const summary=make('div','pt-kagi-progress-title','KAGI SETUP • '+stages.length+'/'+STARTUP_IDS.length+' verified milestones');
      summary.setAttribute('role','status');
      if(running){const spinner=make('span','pt-kagi-spinner');spinner.setAttribute('aria-hidden','true');summary.prepend(spinner);}
      else summary.append(make('span','',progress.state==='ready'?(stages.length===STARTUP_IDS.length?' • ready':' • ready (legacy worker; partial history)'):' • stopped'));
      progressRow.append(summary);
      const bar=make('progress','pt-kagi-progress-meter');bar.max=STARTUP_IDS.length;bar.value=stages.length;
      bar.setAttribute('aria-label','Verified Kagi startup milestones');progressRow.append(bar);
      for(const stage of stages){
        const line=make('div','pt-kagi-stage');
        line.append(make('span','pt-kagi-ok','✓ '),make('span','',STARTUP_LABELS[stage.id]),make('span','pt-kagi-elapsed',' +'+stage.elapsedSeconds+'s'));
        progressRow.append(line);
      }
      if(running)progressRow.append(make('div','pt-kagi-pending','Awaiting next verified milestone…'));
      const p=verifiedProvenance(progress.provenance?{...progress.provenance,mode:'prebuilt'}:null);
      if(p)progressRow.append(make('div','pt-kagi-provenance','Pinned release • source '+p.sourceRevision+' • image '+p.imageDigest));
      if(follow)followPrompt();
    }
    const nodeView=createNodeView({make,log,input,getOwner:()=>guestShell?.live,viewerWindow:window,viewerURL:new URL('kagi-node.html',scriptUrl),insertOutput:insertBrowserOutput});
    const adminLauncher=createAdminLauncher({make,log,input,getOwner:()=>guestShell?.live,viewerWindow:window,adminURL:new URL('kagi-admin.html',scriptUrl),insertOutput:insertBrowserOutput});
    function append(value,cls='pt-output',segments=null){
      if(value===undefined||value===null||value==='')return;
      if(value.startupProgress){renderStartup(value.startupProgress);return;}
      if(typeof value==='object'&&Object.hasOwn(value,'consoleState')){const follow=followingOutput();nodeView.renderState(value.consoleState);adminLauncher.renderState(value.consoleState);if(follow)followPrompt();return;}
      if(value.consoleResult||value.consoleFailure){nodeView.renderResult(value);return;}
      if(value.adminResult){adminLauncher.renderResult(value);return;}
      setPartial('');
      const row=make('div',cls+' pt-bridge-row');
      if(typeof value==='string'){if(segments)appendAnsi(row,segments);else row.textContent=value;}
      else if(value.localDemoDownload===true){
        row.append(localClusterDownload());
      }
      else if(value.buildWalkthrough){
        const details=make('details','pt-kagi-walkthrough');details.open=true;details.append(make('summary','pt-kagi-walkthrough-title',value.buildWalkthrough.label));
        for(const line of value.buildWalkthrough.lines)details.append(make('div','pt-kagi-walkthrough-step',line));
        details.append(make('div','pt-kagi-provenance',value.buildWalkthrough.evidence),make('div','pt-kagi-pending',value.buildWalkthrough.telemetry));row.append(details);
      }
      else if(value.download instanceof Uint8Array && value.download.length<=2048){
        const button=make('button','pt-run','Save '+value.label+' ('+value.download.length+' bytes)');
        button.type='button';
        button.addEventListener('click',event=>{
          if(!event.isTrusted||button.disabled)return;
          button.disabled=true;
          const url=URL.createObjectURL(new Blob([value.download],{type:'application/octet-stream'}));
          const anchor=document.createElement('a');anchor.href=url;anchor.download=value.label;anchor.rel='noopener';
          row.append(anchor);anchor.click();anchor.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
        },{once:true});row.append(button);
      }else if(value.cats){
        const gallery=make('div','pt-cat-gallery');gallery.setAttribute('role','group');gallery.setAttribute('aria-label','CK Cameron’s cats');
        for(const group of value.cats){
          const figure=make('figure','pt-cat-group');
          const photos=make('div','pt-cat-photos');if(group.photos.length===1)photos.classList.add('pt-cat-together');
          for(const photo of group.photos){
            const img=make('img','pt-cat');img.src=new URL('cats/'+photo.file,scriptUrl).href;img.alt=photo.alt;img.loading='lazy';photos.append(img);
            img.addEventListener('error',()=>{img.replaceWith(make('span','pt-hint-output','Photo not supplied in this installation.'));},{once:true});
          }
          figure.append(make('figcaption','pt-cat-caption',group.name),photos);gallery.append(figure);
        }
        row.append(gallery);
      }else if(value.image){
        const img=make('img','pt-cat');img.src=new URL(value.image,assetBase).href;img.alt=value.alt;img.loading='lazy';row.append(img);
      }else if(value.link){
        const anchor=make('a','pt-link',value.label+' ↗');anchor.href=new URL(value.link,siteBase).href;
        row.append(anchor);if(value.navigate)window.location.assign(anchor.href);
      }else if(value.clear){if(screen)screen.reset();else log.replaceChildren(input);return;}
      else if(value.sudo){
        row.textContent='Permission denied. One tiny rebellion authorized.';
        // A directly submitted native sudo already used the visitor's click
        // to begin playback. Its subsequent guest bridge must not replay it,
        // even if the viewer immediately dismisses the overlay.
        if(pendingSudoEchoUntil>performance.now())pendingSudoEchoUntil=0;else showSudo();
      }
      else row.textContent=String(value);
      insertBrowserOutput(row);
      while(log.querySelectorAll('.pt-bridge-row').length>100)log.querySelector('.pt-bridge-row').remove();
    }
    // Local operator-supplied video, with the original silent CRT gag as fallback.
    // No external embed, confirmation, or privileged operation.
    const prank=make('div','pt-prank');prank.hidden=true;
    const prankScreen=make('section','pt-prank-screen');prankScreen.setAttribute('aria-label','You got rolled');
    const prankLabel=make('p','pt-prank-kicker','GUEST TERMINAL // PRIVILEGE ESCALATION');
    const prankPixels=make('div','pt-prank-pixels');prankPixels.setAttribute('aria-hidden','true');
    for(let i=0;i<7;i++)prankPixels.append(make('i'));
    const prankTitle=make('h3','pt-prank-title','YOU GOT ROLLED');prankTitle.id='portfolio-prank-title';prankTitle.setAttribute('role','status');
    const prankText=make('p','pt-prank-text','ROOT? In this economy? Nice try. :-P');
    const close=make('button','pt-run pt-prank-close','Close');close.type='button';close.setAttribute('aria-describedby',prankTitle.id);
    const video=make('video','pt-prank-video');video.hidden=true;
    video.playsInline=true;video.preload='none';video.setAttribute('aria-label','Sudo prank video');
    video.disablePictureInPicture=true;video.setAttribute('disableRemotePlayback','');
    const playControl=make('button','pt-run pt-prank-play','Play video');playControl.type='button';playControl.hidden=true;
    const clipUrl=new URL('media/sudo-prank.mp4',scriptUrl).href;
    prankScreen.append(prankLabel,prankPixels,prankTitle,prankText,video,playControl,close);prank.append(prankScreen);
    let prankOpen=false,mediaGeneration=0,pendingSudoEchoUntil=0;const savedInert=new Map();
    // A generation token prevents a deferred autoplay rejection from reviving a
    // dismissed clip or changing a subsequent playback attempt.
    function resetPrankMedia(){
      mediaGeneration++;video.pause();try{video.currentTime=0;}catch(_){}
      video.removeAttribute('src');video.load();video.muted=false;video.hidden=true;
      playControl.hidden=true;prankPixels.hidden=false;prankText.hidden=false;
      prankScreen.classList.remove('pt-prank-media-active');
    }
    function useSilentFallback(){
      if(!prankOpen)return;
      resetPrankMedia();
    }
    function showPlayingVideo(muted){
      video.hidden=false;prankPixels.hidden=true;prankText.hidden=true;
      prankScreen.classList.add('pt-prank-media-active');
      playControl.textContent='Unmute';playControl.hidden=!muted;
    }
    async function startPrankMedia(generation,muted=false){
      if(!prankOpen||generation!==mediaGeneration)return;
      video.muted=muted;
      try{
        await video.play();
        if(prankOpen&&generation===mediaGeneration)showPlayingVideo(video.muted);
      }catch(error){
        if(!prankOpen||generation!==mediaGeneration)return;
        if(error?.name==='NotAllowedError'){
          if(!muted)return startPrankMedia(generation,true);
          playControl.textContent='Play video';playControl.hidden=false;
        }else useSilentFallback();
      }
    }
    video.addEventListener('error',()=>{if(prankOpen&&video.hasAttribute('src')&&video.error)useSilentFallback();});
    playControl.addEventListener('click',()=>{
      if(!prankOpen||!video.hasAttribute('src'))return;
      void startPrankMedia(++mediaGeneration,false);
    });
    function closeSudo(){
      if(!prankOpen)return;
      prankOpen=false;prank.hidden=true;resetPrankMedia();
      for(const [el,inert] of savedInert)el.inert=inert;savedInert.clear();
      focusInput();drainDirectory();
    }
    function showSudo(){
      if(prankOpen)return;
      prankOpen=true;prank.hidden=false;
      for(const el of root.children)if(el!==prank){savedInert.set(el,el.inert);el.inert=true;}
      close.focus();
      video.src=clipUrl;video.hidden=false;
      // Invoke immediately in the submit/guest bridge task. Browsers can deny
      // autoplay audio; try muted playback before exposing an inline control.
      void startPrankMedia(++mediaGeneration);
    }
    close.addEventListener('click',closeSudo);
    window.addEventListener('pagehide',closeSudo);
    prank.addEventListener('pointerdown',event=>{if(event.target===prank){event.preventDefault();closeSudo();}});
    document.addEventListener('pointerdown',event=>{if(prankOpen&&!root.contains(event.target)){if(!event.target.closest('a[href],button,input,select,textarea,[tabindex]'))event.preventDefault();closeSudo();}});
    document.addEventListener('keydown',event=>{
      if(prankOpen&&event.key==='Escape'){event.preventDefault();event.stopPropagation();closeSudo();}
    });
    let draft='',draftKnown=true,composing=false;
    let zsh=null,guestShell=null,zshState='idle',generation=0,screen=null;
    let autoAttempted=false,focusAfterBoot=false;
    const cube=root.closest('#portfolio-cube');
    const terminalVisible=()=>!cube||root.closest('.cube-face')?.dataset.face===cube.dataset.activeFace&&!root.closest('.cube-terminal-slot')?.hidden;
    let pendingDirectory=null,promptReady=false,revision=0,probeRevision=null,probeTimer=null,retryTimer=null;
    const navStatus=make('p','pt-hint-output pt-navigation-status');navStatus.setAttribute('role','status');navStatus.hidden=true;
    function navigationStatus(message=''){navStatus.textContent=message;navStatus.hidden=!message;}
    function resetDirectoryProbe(){clearTimeout(probeTimer);clearTimeout(retryTimer);probeTimer=retryTimer=null;probeRevision=null;promptReady=false;revision++;}
    function inputChanged(key){
      revision++;
      if(key==='Enter'||key==='Ctrl+C'){promptReady=false;navigationStatus(pendingDirectory?'Navigation queued until the current command finishes.':'');}
      // Don't issue a probe during an unfinished IME composition or while keys
      // are arriving. The probe reply must match this exact input revision.
      clearTimeout(retryTimer);retryTimer=setTimeout(drainDirectory,120);
    }
    root.requestNativeDirectory=(path,language="en")=>{
      if(!["en","de","ja","es"].includes(language))return false;
      if(typeof path!=='string'||!(path==='/home/ckguest'||path.startsWith('/home/ckguest/'))||/[\x00-\x1f\x7f]/.test(path)||path.split('/').some(x=>x==='.'||x==='..'))return false;
      const quote="'"+path.replaceAll("'","'\\''")+"'";
      const command='_portfolio_open_page '+quote+' '+language;
      if(new TextEncoder().encode(command).length>512)return false;
      pendingDirectory={path,command};
      navigationStatus(zshState==='ready'?'Navigation queued; checking the native prompt.':'Navigation queued until Zsh is ready.');
      drainDirectory();return true;
    };
    function drainDirectory(){
      if(!pendingDirectory||!promptReady||zshState!=='ready'||!zsh||prankOpen||composing||probeRevision!==null)return;
      probeRevision=revision;
      if(!zsh.probeDirectory()){probeRevision=null;return;}
      // Do not automatically flood a busy or overridden keymap with probes.
      clearTimeout(probeTimer);probeTimer=setTimeout(()=>{
        navigationStatus('Navigation queued. Finish the current command or press Ctrl-C to return to a fresh native prompt.');
      },10000);
    }
    function directoryPrompt(signal){
      if(signal==='ready'){
        loading.hidden=true;
        clearTimeout(probeTimer);probeRevision=null;promptReady=true;
        // Let buffered native prompt bytes / queued UI input settle before probe.
        clearTimeout(retryTimer);retryTimer=setTimeout(drainDirectory,120);return;
      }
      if(probeRevision===null)return;
      const checked=probeRevision;probeRevision=null;clearTimeout(probeTimer);
      if(!pendingDirectory||!promptReady)return;
      if(checked!==revision||composing){clearTimeout(retryTimer);retryTimer=setTimeout(drainDirectory,120);return;}
      if(signal==='draft'){navigationStatus('Navigation queued. Finish the current command or clear the line (Ctrl-U); your input is preserved.');return;}
      if(signal==='empty'&&!prankOpen){
        const next=pendingDirectory;pendingDirectory=null;promptReady=false;
        if(zsh.send(next.command)){navigationStatus('Opening '+next.path.split('/').at(-1)+'…');revision++;}
        else{pendingDirectory=next;navigationStatus('Navigation queued; retry when the terminal is ready.');}
      }
    }
    const coarsePointer=()=>matchMedia('(pointer:coarse)').matches||matchMedia('(hover:none)').matches;
    function focusInput(){
      if(!keyboardEligible({state:zshState,visible:terminalVisible(),prank:prankOpen,hidden:document.hidden}))return false;
      // The capture stays in the real terminal viewport. Desktop pointer focus
      // must happen after the click's default action, not only on pointerdown.
      // Touch uses a synchronous trusted click so mobile browsers can open the IME.
      input.focus({preventScroll:true});
      followPrompt();
      return document.activeElement===input;
    }
    function showKeyboardFocus(){
      const active=document.activeElement===input&&zshState==='ready';
      root.classList.toggle('pt-keyboard-focused',active);
      keyboardButton.textContent=active?'Typing':'Type';
      hint.textContent=keyboardHint(zshState,active);
    }
    input.addEventListener('focus',showKeyboardFocus);
    input.addEventListener('blur',showKeyboardFocus);
    const rows=new Map();
    function clearNativeRows(){rows.clear();for(const child of Array.from(log.children))if(child!==input)child.remove();partialRow=null;}
    // The guest may emit exactly one fixed portrait marker per display. It
    // cannot supply URLs or pixels, and the image lives inside real scrollback.
    function renderNativePortrait(){
      if(log.querySelector('.pt-native-portrait'))return;
      const row=make('div','pt-output pt-native-portrait');
      const portrait=make('img','');portrait.src=new URL('assets/brands/ck.jpg',siteBase).href;
      portrait.alt='CK Cameron, original full-color profile portrait';portrait.width=460;portrait.height=460;portrait.decoding='async';
      const name=make('div','pt-portrait-name','CK Cameron');
      row.append(portrait,name);
      // The next guest text overwrites the current blank serial row. Insert
      // before that row so the portrait precedes identity text, not after it.
      const current=screen?.lines[screen.row];
      log.insertBefore(row,rows.get(current?.id)||input);log.scrollTop=log.scrollHeight;
    }

    function renderNativeImage(id){
      if(!Object.hasOwn(NATIVE_IMAGES,id))return;
      const [asset,caption]=NATIVE_IMAGES[id];
      const row=make('div','pt-output pt-native-image');
      row.dataset.imageId=id;
      const image=make('img','');image.src=new URL('assets/'+asset,siteBase).href;image.alt=caption;image.decoding='async';
      image.addEventListener('error',()=>{image.remove();row.append(make('span','pt-error','Published image unavailable.'));},{once:true});
      row.append(image,make('div','pt-image-caption',caption));
      const current=screen?.lines[screen.row];log.insertBefore(row,rows.get(current?.id)||input);
      // Bounded image history prevents malicious guest redraws from growing DOM.
      while(log.querySelectorAll('.pt-native-image').length>16)log.querySelector('.pt-native-image').remove();
      log.scrollTop=log.scrollHeight;
    }

    function renderRow(id,cells,cursor){
      let row=rows.get(id);
      if(!row){row=make('div','pt-output pt-native-row');rows.set(id,row);log.insertBefore(row,input);}
      // Render only fixed palette classes and text. The visible caret belongs
      // to the guest screen; textarea is exclusively a keyboard capture.
      row.replaceChildren();let text='',classes=[];
      function flush(){if(!text)return;const span=make('span','',text);span.classList.add(...classes);row.append(span);text='';}
      for(let i=0;i<=Math.max(cells.length-1,cursor??-1);i++){
        const cell=cells[i]||{text:' ',classes:[]};
        if(i===cursor){flush();const caret=make('span','pt-native-caret',cell.text);caret.setAttribute('aria-hidden','true');row.append(caret);continue;}
        const same=classes.join(' ')===cell.classes.join(' ');if(!same){flush();classes=cell.classes;}
        text+=cell.text;
      }
      flush();
      const single=cursor==null?root.nativeLinks?.find(([label,url,suffix])=>row.textContent===label+url+suffix):null;
      const links=cursor==null?(nativeMotdLinks(row.textContent)||(single?[single]:null)):null;
      if(links){const content=[];for(const [label,url,suffix] of links){const anchor=make('a','pt-native-public-link',url);const known=new URL(url);
        if(known.origin==='https://www.ckcameron.net'&&/^[\/][a-z0-9-]+\.html$/.test(known.pathname)&&!known.search){
          anchor.href=new URL(known.pathname.slice(1)+known.hash,siteBase).href;
        }else{anchor.href=url;anchor.target='_blank';anchor.rel='noopener noreferrer';}
        content.push(document.createTextNode(label),anchor,document.createTextNode(suffix));}
        row.replaceChildren(...content);}
    }

    function sendText(value){
      if(zshState!=='ready'||prankOpen||!zsh)return false;
      const sent=screen?.bracketedPaste&&Array.from(value).length>1?zsh.paste(value):zsh.text(value);
      if(!sent)return false;
      inputChanged();
      if(draftKnown){draft+=value;if(draft.length>MAX_LINE)draftKnown=false;}
      followPrompt();return true;
    }
    function sendKey(key){
      if(zshState!=='ready'||prankOpen||!zsh?.key(key))return false;
      inputChanged(key);
      if(key==='Enter'){
        // Direct, unedited sudo retains the user-activation opportunity.
        // All other editing/history/completion paths rely on the guest bridge.
        if(draftKnown&&/^\s*sudo(?:\s|$)/.test(draft)){pendingSudoEchoUntil=performance.now()+30000;showSudo();}
        draft='';draftKnown=true;
      }else if(key==='Backspace'&&draftKnown)draft=Array.from(draft).slice(0,-1).join('');
      else if(key==='Ctrl+C'||key==='Ctrl+U'){draft='';draftKnown=true;}
      else draftKnown=false;
      followPrompt();return true;
    }
    function updateZsh(state){
      zshState=state;document.dispatchEvent(new CustomEvent('portfolio:guest-state',{detail:state}));if(state!=='ready')resetDirectoryProbe();if(state==='idle'){pendingDirectory=null;navigationStatus();}const active=state!=='idle';
      // Keep the loading status until the first genuine native prompt, not
      // merely the guest's early READY marker. Cancellation/failure hides it.
      if(state==='booting'){loadingText.textContent='Loading Zsh guest…';loading.hidden=false;}
      else if(state==='idle')loading.hidden=true;
      badge.textContent=state==='ready'?'REAL ZSH / OFFLINE VM':active?'BOOTING ZSH':'ZSH / DISCONNECTED';
      startZsh.textContent=active?'Stop Zsh':'Start Zsh';
      startZsh.setAttribute('aria-pressed',String(active));interruptZsh.hidden=state!=='ready';
      input.hidden=state!=='ready';input.disabled=state!=='ready';keybar.hidden=state!=='ready';
      draft='';draftKnown=true;showKeyboardFocus();
      const focused=document.activeElement;
      // On a directly opened desktop Home face, the terminal is the primary
      // interaction. Do not steal focus from navigation links or other buttons,
      // and never summon the mobile keyboard asynchronously during VM boot.
      const target=focused===document.body||focused===document.documentElement?'document':
        focused===log?'log':focused===startZsh?'start':focused===input?'input':'other';
      const decision=keyboardFocusDecision({state,visible:terminalVisible(),prank:prankOpen,hidden:document.hidden,coarse:coarsePointer(),target,manual:focusAfterBoot});
      if(decision==='input')focusInput();
      else if(decision==='start')startZsh.focus();
    }
    function discardGuestBrowserState(){
      curlPrompt=null;
      nodeView.renderState(null);verifyKagi.hidden=true;restartKagi.hidden=true;restartKagi.disabled=false;
      // The generation is already invalidated during Stop Zsh, so the live
      // client's notification is ignored. Explicitly revoke both tab types.
      adminLauncher.renderState(null);
      if(guestShell){guestShell.sim.stop();guestShell.live.closeOnPageHide();guestShell=null;}
    }
    function stopZsh(reason){
      generation++;discardGuestBrowserState();
      if(zsh){const running=zsh;zsh=null;running.close(reason);}
      else if(zshState!=='idle'){updateZsh('idle');append(reason||'Guest launch cancelled.');}
    }
    async function handleBridge(request,launch){
      if(zshState!=='ready'||generation!==launch)return;
      async function executeBridge(){
        if(zshState!=='ready'||generation!==launch||!guestShell)return;
        try{
          const result=await guestShell.execute(request.command);
          if(zshState!=='ready'||generation!==launch)return;
          if(result&&typeof result==='object'&&result.navigate)append({...result,navigate:false});else append(result);
        }catch(e){append(e instanceof Error?e.message:'Browser action failed.','pt-error');}
      }
      if(request.confirmation){
        setPartial('');
        const row=make('div','pt-output pt-zsh-action pt-bridge-row');
        if(request.args[0]==='inspect'&&request.args.length===1)row.append(make('p','pt-hint-output',INSPECT_NOTICE));
        const button=make('button','pt-run','Run browser action: '+request.args.join(' '));
        button.type='button';
        const launchRequest=request.args.join(' ')==='kagi live start';
        if(launchRequest){
          row.append(make('p','pt-hint-output',DEMO_LIMITS));
          const verify=make('a','pt-link','Verify human ↗');
          verify.href=new URL(HUMAN_CHECK,location.origin).href;verify.target='_blank';verify.rel='noopener noreferrer';
          row.append(verify,make('p','pt-hint-output','Complete the human verification in a separate tab first, then launch. The server independently rejects missing or expired verification.'));
          button.addEventListener('click',async event=>{
            if(!event.isTrusted||button.disabled||generation!==launch)return;
            button.disabled=true;restartKagi.disabled=true;
            await executeBridge();
            if(generation===launch){button.disabled=false;restartKagi.disabled=false;verifyKagi.hidden=false;restartKagi.hidden=false;}
          });
          row.append(button,localClusterDownload());
        }else{
          button.addEventListener('click',event=>{
            if(!event.isTrusted||button.disabled)return;button.disabled=true;void executeBridge();
          },{once:true});
          row.append(button);
        }
        insertBrowserOutput(row);
        while(log.querySelectorAll('.pt-bridge-row').length>100)log.querySelector('.pt-bridge-row').remove();
      }else await executeBridge();
    }
    let curlPrompt=null;
    async function handleCurl(request,launch){
      const reply=(code,type,body)=>{
        if(generation===launch&&zsh)zsh.curlReply(request.id,code,type,typeof body==='string'?bytes(body):body);
      };
      if(generation!==launch||zshState!=='ready')return;
      const live=guestShell?.live,session=live?.session;
      if(!session||session.state!=='ready')return reply(409,'text/plain','Start a live Kagi demo and wait for READY.\n');
      if(curlPrompt||live.inFlight||live.uncertainCommand||live.serverCommandActive)return reply(409,'text/plain','A browser operation is pending.\n');
      const pending={};curlPrompt=pending;
      let payload;
      try{payload=await curlPayload(request);}catch(e){if(curlPrompt===pending)curlPrompt=null;return reply(400,'text/plain',e.message+'\n');}
      if(generation!==launch||live.session!==session){if(curlPrompt===pending)curlPrompt=null;return reply(410,'text/plain','Session ended.\n');}
      const row=make('div','pt-output pt-zsh-action pt-bridge-row');
      row.append(make('p','pt-hint-output','Native curl requests '+request.method+' '+request.path+
        (payload.command==='put'?' ('+bytes(payload.value).length+' text bytes)':payload.command==='import'?' (verified shipped sample)':'')+'. Approve this one live operation.'));
      if(payload.command==='put')row.append(make('pre','pt-hint-output',payload.value));
      const approve=make('button','pt-run','Allow curl '+request.method),cancel=make('button','pt-run','Cancel');
      approve.type=cancel.type='button';row.append(approve,document.createTextNode(' '),cancel);
      let finished=false;
      const release=()=>{if(curlPrompt===pending)curlPrompt=null;approve.disabled=cancel.disabled=true;};
      const timer=setTimeout(()=>{if(finished)return;finished=true;release();reply(408,'text/plain','Approval timed out. No operation submitted.\n');},35000);
      cancel.addEventListener('click',event=>{if(!event.isTrusted||finished)return;finished=true;clearTimeout(timer);release();reply(403,'text/plain','Operation cancelled.\n');});
      approve.addEventListener('click',async event=>{
        if(!event.isTrusted||finished)return;finished=true;clearTimeout(timer);approve.disabled=cancel.disabled=true;
        try{
          if(generation!==launch||live.session!==session)throw Error('Session ended.');
          const result=await live.curl(payload,session);reply(result.code,result.type,result.body);
        }catch(e){reply(e.httpStatus||502,'text/plain',String(e.message||'Operation failed.').slice(0,350)+'\n');}
        finally{release();}
      });
      // Native curl is awaiting its response, so there is no usable shell
      // prompt. Bring the operation approval into view without stealing focus.
      insertBrowserOutput(row,false);log.scrollTop=log.scrollHeight;
    }
    async function launchZsh(manual=false){
      if(zshState!=='idle')return;
      autoAttempted=true;focusAfterBoot=manual;
      const launch=++generation;delete root.dataset.guestLanguage;screen=null;pendingSudoEchoUntil=0;rows.clear();log.replaceChildren(input);partialRow=null;updateZsh('booting');
      append('Starting a real local Linux/Zsh guest. Resources are discarded on stop or exit; no persistent data.');
      try{
        const [{BrowserZsh,nativeInflationAllowed},{TerminalScreen}]=await Promise.all([import(new URL('zsh/client.js',scriptUrl).href),import(new URL('zsh/display.js',scriptUrl).href)]);
        if(launch!==generation)return;
        guestShell=new Shell({api:root.dataset.kagiApi||'',notify:message=>{if(generation===launch)append(message,'pt-output');}});
        guestShell.live.viewerActive=()=>nodeView.visibleChild()||adminLauncher.visibleChild();
        screen=new TerminalScreen({render:renderRow,remove:id=>{rows.get(id)?.remove();rows.delete(id);},clear:clearNativeRows});
        const workerUrl=new URL('zsh/worker.js',scriptUrl);workerUrl.searchParams.set('lang',window.PortfolioLocale?.current()||'en');
        // Pinned v86 recognizes this fixed opt-in and uses scheduler.postTask
        // where supported, avoiding a nested scheduling-worker round trip per
        // tick. Engines without the API retain the existing v86 fallback.
        workerUrl.searchParams.set('use-scheduling-api','1');
        zsh=new BrowserZsh({workerUrl,allowNativeInflation:nativeInflationAllowed({deviceMemory:navigator.deviceMemory,coarsePointer:coarsePointer(),maxTouchPoints:navigator.maxTouchPoints}),onTerminal:raw=>{if(generation===launch){const follow=followingOutput();screen.write(raw);if(follow)followPrompt();}},onOutput:(value,segments)=>append(value,'pt-output',segments),onPartial:setPartial,onState:updateZsh,onBootProgress:phase=>{if(generation===launch&&zshState==='booting'&&Object.hasOwn(bootLabels,phase)&&loadingText.textContent!==bootLabels[phase])loadingText.textContent=bootLabels[phase];},
          onBridge:request=>handleBridge(request,launch),onCurl:request=>void handleCurl(request,launch),
          onPrompt:signal=>{if(generation===launch)directoryPrompt(signal);},
          onDirectory:path=>{if(generation===launch){if(!pendingDirectory)navigationStatus();root.dispatchEvent(new CustomEvent('portfolio:cwd',{bubbles:true,detail:path}));}},
          onPortrait:()=>{if(generation===launch&&zshState!=='idle')renderNativePortrait();},
          onImage:id=>{if(generation===launch&&zshState!=='idle')renderNativeImage(id);},
          onLanguage:language=>{if(generation===launch&&zshState!=='idle'){root.dataset.guestLanguage=language;log.lang=language;}},
          onClose:message=>{zsh=null;generation++;discardGuestBrowserState();append(message,'pt-hint-output');}});
        zsh.start();
        if(document.hidden)zsh.pause(true);
      }catch(_){if(launch===generation)stopZsh('Zsh unavailable in this browser. Check WebAssembly support and retry Start Zsh.');}
    }
    startZsh.addEventListener('click',()=>{
      focusAfterBoot=true;
      if(zshState!=='idle')return stopZsh();
      void launchZsh(true);
    });
    restartKagi.addEventListener('click',async event=>{
      if(!event.isTrusted||restartKagi.disabled||!guestShell||zshState!=='ready')return;
      if(!window.confirm('Restart the disposable Kagi cluster? All existing demo objects will be lost. A fresh launch uses the daily quota.'))return;
      const launch=generation,owner=guestShell.live;restartKagi.disabled=true;
      try{const result=await owner.restart();if(generation===launch)append(result);}
      catch(e){if(generation===launch)append(e instanceof Error?e.message:'Restart failed.','pt-error');}
      finally{if(generation===launch)restartKagi.disabled=false;}
    });
    interruptZsh.addEventListener('click',()=>{if(sendKey('Ctrl+C'))focusInput();});

    // Direct keyboard input is delivered as actual serial text/keys, not
    // local command history or browser-side completion.
    function flushInput(){
      if(composing||!input.value)return;
      const value=input.value;input.value='';
      if(!sendText(value))append('Only bounded single-line text (512 UTF-8 bytes per input) is accepted.','pt-error');
    }
    input.addEventListener('compositionstart',()=>{composing=true;});
    input.addEventListener('compositionend',()=>{composing=false;flushInput();});
    input.addEventListener('input',flushInput);
    input.addEventListener('paste',event=>{event.preventDefault();if(!sendText(event.clipboardData?.getData('text')||''))append('Paste only bounded single-line text.','pt-error');});
    input.addEventListener('beforeinput',event=>{
      if(event.inputType==='insertLineBreak'||event.inputType==='insertParagraph'){event.preventDefault();sendKey('Enter');}
      else if(event.inputType==='deleteContentBackward'&&!input.value&&!composing){event.preventDefault();sendKey('Backspace');}
    });
    input.addEventListener('keydown',event=>{
      if(zshState!=='ready'||event.isComposing)return;
      // Escape the keyboard capture using Shift+Escape: Tab itself belongs
      // to native ZLE and must not move browser focus.
      if(event.shiftKey&&event.key==='Escape'){event.preventDefault();startZsh.focus();return;}
      if((event.ctrlKey||event.metaKey)&&event.key.toLowerCase()==='v')return;
      if(event.metaKey)return;
      let key=event.key;
      if(event.ctrlKey)key='Ctrl+'+key.toUpperCase();
      else if(event.altKey)key='Alt+'+key.toUpperCase();
      else if(event.shiftKey&&key==='Tab')key='Shift+Tab';
      if(sendKey(key)){event.preventDefault();event.stopPropagation();}
    });
    log.addEventListener('focus',()=>{
      // Tab focus entering the output should lead to the inline keyboard.
      // On touch, wait for the trusted click to open the virtual keyboard.
      if(!coarsePointer())focusInput();
    });
    log.addEventListener('click',event=>{
      if(event.target.closest('button,a,textarea,video'))return;
      if(zshState==='booting'){focusAfterBoot=true;return;}
      const selection=window.getSelection();
      // Preserve normal native text selection in the output.
      if(selection&&!selection.isCollapsed&&log.contains(selection.anchorNode))return;
      focusInput();
    });
    root.replaceChildren(header,navStatus,loading,log,keybar,hint,prank);
    append('Starting Zsh…','pt-hint-output');
    // Defer the first launch until cube routing has resolved a direct deep link.
    // A visitor who explicitly stops/exits will never be restarted automatically.
    function maybeAutoStart(){
      if(!autoAttempted&&terminalVisible()&&!document.hidden)void launchZsh();
    }
    const faceObserver=cube?new MutationObserver(maybeAutoStart):null;
    faceObserver?.observe(cube,{attributes:true,attributeFilter:['data-active-face']});
    root.addEventListener('portfolio:visible',maybeAutoStart);
    setTimeout(maybeAutoStart,0);
    window.addEventListener('pagehide',()=>{faceObserver?.disconnect();autoAttempted=true;stopZsh('Page closed; guest discarded.');});
    document.addEventListener('visibilitychange',()=>{zsh?.pause(document.hidden);maybeAutoStart();});

  }
  const exported={nativeMotdLink,nativeMotdLinks,NATIVE_IMAGES,Shell,Simulation,LiveDemo,createNodeView,createAdminLauncher,validateAdminResult,consoleCapability,consoleResult,CONSOLE_NODES,CONSOLE_VIEWS,validatedStages,verifiedProvenance,buildWalkthrough,STARTUP_IDS,tokenize,resolvePath,kagiRequest,curlPayload,curlResponse,sameOriginApi,validKey,inspectClient,inspectConnectionIp,validConnectionIp,inspectLocation,keyboardEligible,keyboardFocusDecision,keyboardHint,COMMANDS,PAGES};
  if(typeof module!=='undefined'&&module.exports)module.exports=exported;
  if(typeof document!=='undefined'){
    const scriptUrl=document.currentScript?.src;
    const boot=()=>{const root=document.getElementById('portfolio-terminal');if(root&&scriptUrl)mount(root,scriptUrl);};
    if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',boot,{once:true});else boot();
  }
})();
