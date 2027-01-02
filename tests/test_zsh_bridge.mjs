import test from 'node:test';
import assert from 'node:assert/strict';
import{BrowserZsh,decodeBridgeLine,decodeCwdLine,SerialDecoder,ansiSegments,inflateRamdisk,nativeInflationAllowed}from'../site/assets/zsh/client.js';
const frame=args=>'PORTFOLIO_BRIDGE '+Buffer.from(args.join('\0')+'\0').toString('base64');
test('fixed pages and files; reject arbitrary URLs, paths, actions',()=>{
 assert.deepEqual(decodeBridgeLine(frame(['open','about'])),{args:['open','about'],command:'"open" "about"',confirmation:false});
 for(const args of [['open','https://evil.invalid'],['go','../../etc/passwd'],['cat','/etc/shadow'],['cat','/home/ck/.cats/other.svg'],['fetch','https://example.invalid'],['inspect','ports'],['sudo','rm'],['arch','extra'],['open','about','extra']])assert.equal(decodeBridgeLine(frame(args)),false);
});
test('sensitive bridge requires click and operations remain allowlisted',()=>{
 assert.equal(decodeBridgeLine(frame(['sudo'])).confirmation,false);
 for(const args of [['inspect'],['inspect','location'],['kagi','live','start'],['kagi','sim','put','demo/key','hello']])assert.equal(decodeBridgeLine(frame(args)).confirmation,true);
 for(const args of [['kagi','live','exec','whoami'],['kagi','live','put','/etc/hosts','x'],['kagi','live','start','extra'],['kagi','sim','put','demo/../bad','x']])assert.equal(decodeBridgeLine(frame(args)),false);
 const args=['kagi','sim','put','demo/key','quote " slash \\ ; go home'],r=decodeBridgeLine(frame(args));assert.deepEqual(r.args,args);assert.equal(r.command,'"kagi" "sim" "put" "demo/key" "quote \\" slash \\\\ ; go home"');
 for(const bad of ['PORTFOLIO_BRIDGE *****','PORTFOLIO_BRIDGE '+Buffer.from([255,0]).toString('base64'),frame(['kagi','sim','put','demo/key','x'.repeat(513)]),frame(['open','about\n'])])assert.equal(decodeBridgeLine(bad),false);
});
test('serial stream bounds partials, UTF-8 and lines',()=>{
 const lines=[],partials=[],d=new SerialDecoder({line:l=>lines.push(l),partial:p=>partials.push(p)});
 let bytes=new TextEncoder().encode('π\r\nPORTFOLIO_BRIDGE AAAA\nhello');d.push(bytes.slice(0,1));d.push(bytes.slice(1));
 assert.deepEqual(lines,['π','PORTFOLIO_BRIDGE AAAA']);assert.equal(partials.at(-1),'hello');
 d.push(new TextEncoder().encode('x'.repeat(5000)+'\n'));assert.equal(lines.at(-1),'[guest line exceeded display limit]');
});
test('guest controller lifecycle, input budget and bridge budget',()=>{
 let terminated=0;const sent=[],states=[],bridges=[],worker={postMessage:d=>sent.push(d),terminate:()=>terminated++};
 const guest=new BrowserZsh({createWorker:()=>worker,onState:s=>states.push(s),onBridge:r=>bridges.push(r)});
 assert.equal(guest.send('whoami'),false);guest.start();guest.start();
 const serial=s=>worker.onmessage({data:{type:'serial',bytes:new TextEncoder().encode(s)}});
 serial('PORTFOLIO_ZSH_READY\nPORTFOLIO_PROMPT_READY\n');assert.ok(guest.send('echo $ZSH_VERSION'));assert.equal(guest.send('one\ntwo'),false);assert.equal(guest.send('é'.repeat(300)),false);
 guest.interrupt();guest.pause(true);guest.pause(false);
 assert.deepEqual(sent,[{type:'boot-complete'},{type:'line',line:'echo $ZSH_VERSION'},{type:'interrupt'},{type:'pause'},{type:'resume'}]);
 for(let i=0;i<33;i++)serial(frame(['open','about'])+'\n');assert.equal(bridges.length,32);
 serial('PORTFOLIO_ZSH_EXIT\n');assert.deepEqual(states,['booting','ready','idle']);assert.equal(terminated,1);
});

test('ANSI renderer preserves only safe fixed palette SGR text and drops OSC',()=>{
 const seg=ansiSegments('\x1b[38;5;118;48;5;33mguest\x1b[0m <img>\x1b]8;;https://evil.invalid\x1b\\link\x1b]8;;\x07\x1b[2J');
 assert.deepEqual(seg,[{text:'guest',classes:['pt-fg-118','pt-bg-33']},{text:' <img>link',classes:[]}]);
 assert.deepEqual(ansiSegments('\x1b[31mred\x1b[39m plain'),[{text:'red',classes:['pt-fg-1']},{text:' plain',classes:[]}]);
});
test('native Zsh bridge permits only explicit bounded live object import/download',()=>{
 for(const args of [['kagi','import','demo/key','https://example.com/file'],['kagi','live','import','demo/key','https://example.com/file'],['kagi','download','demo/key'],['kagi','live','download','demo/key']])assert.equal(decodeBridgeLine(frame(args)).confirmation,true);
 for(const args of [['kagi','sim','import','demo/key','https://example.com/file'],['kagi','sim','download','demo/key'],['kagi','import','demo/key','http://example.com/file'],['kagi','download','https://example.com'],['kagi','import','demo/key','https://example.com/file','header'],['kagi','import','demo/key','https://example.com/file?secret=x']])assert.equal(decodeBridgeLine(frame(args)),false);
});


test('native guest remains ready past former idle and wall-clock limits',t=>{
 t.mock.timers.enable({apis:['setTimeout']});
 let terminated=0;const sent=[],output=[],partial=[],worker={postMessage:d=>sent.push(d),terminate:()=>terminated++};
 const guest=new BrowserZsh({createWorker:()=>worker,onOutput:s=>output.push(s),onPartial:s=>partial.push(s)});
 const serial=s=>worker.onmessage({data:{type:'serial',bytes:new TextEncoder().encode(s)}});
 guest.start();serial('PORTFOLIO_ZSH_READY\nPORTFOLIO_PROMPT_READY\n');
 t.mock.timers.tick(121000);assert.equal(guest.state,'ready');
 t.mock.timers.tick(600000);assert.equal(guest.state,'ready');assert.equal(terminated,0);
 serial('inspect (opt-in local diagnostics) / inspect location (browser permission)\n');
 assert.equal(output.some(s=>s.includes('opt-in local diagnostics')),false);
 serial('inspect (opt-in local diagnostics)');
 assert.equal(partial.at(-1),'');
 serial(' / inspect location (browser permission)\n');
 assert.ok(guest.send('echo still alive'));assert.deepEqual(sent.at(-1),{type:'line',line:'echo still alive'});
 serial('PORTFOLIO_ZSH_EXIT\n');assert.equal(guest.state,'idle');assert.equal(terminated,1);
});

test('terminal input transports bounded printable text and explicit native editing keys',()=>{
 let sent=[];const worker={postMessage:m=>sent.push(m),terminate(){}};
 const guest=new BrowserZsh({createWorker:()=>worker});guest.start();
 worker.onmessage({data:{type:'serial',bytes:new TextEncoder().encode('PORTFOLIO_ZSH_READY\nPORTFOLIO_PROMPT_READY\n')}});
 for(const key of ['Tab','ArrowUp','ArrowDown','ArrowLeft','ArrowRight','Enter','Escape','Ctrl+R','Shift+Tab','Backspace']){
  assert.equal(guest.key(key),true);assert.deepEqual(sent.at(-1),{type:'key',name:key});
 }
 assert.ok(guest.text('echo test'));assert.deepEqual(sent.at(-1),{type:'text',value:'echo test'});
 assert.ok(guest.paste('echo pasted'));assert.deepEqual(sent.at(-1),{type:'paste',value:'echo pasted'});assert.equal(guest.paste('a\nb'),false);
 for(const text of ['', '\x1b]52;clipboard\x07','echo x\necho y','\u0080','é'.repeat(300)])assert.equal(guest.text(text),false);
 for(const key of ['\x1b[A','toString','__proto__','Unknown'])assert.equal(guest.key(key),false);
 guest.close();
});

test('raw serial display retains CR and CSI for native editing, but never bridge or hidden help',()=>{
 const output=[],bridge=[],worker={postMessage(){},terminate(){}};
 const guest=new BrowserZsh({createWorker:()=>worker,onTerminal:v=>output.push(v),onBridge:r=>bridge.push(r)});
 guest.start();const serial=s=>worker.onmessage({data:{type:'serial',bytes:new TextEncoder().encode(s)}});
 serial('PORTFOLIO_ZSH_');serial('READY\nPORTFOLIO_PROMPT_READY\n');serial('my prompt> ');serial('a');serial('\r\x1b[2Kmy prompt> b\r\n');
 serial('PORTFOLIO_BR');serial('IDGE '+Buffer.from('cats\0').toString('base64')+'\r\n');
 serial('inspect (opt-in local diagnostics) / inspect location (browser permission)\r\n');
 assert.equal(output.join(''),'my prompt> a\r\x1b[2Kmy prompt> b\r\n');
 assert.deepEqual(bridge[0].args,['cats']);guest.close();
});

test('long ordinary ZLE redraws stream beyond metadata bound, private frames remain capped',()=>{
 const raw=[],lines=[],partials=[],d=new SerialDecoder({terminal:v=>raw.push(v),line:v=>lines.push(v),partial:v=>partials.push(v)});
 const enc=new TextEncoder(),push=s=>d.push(enc.encode(s));
 const redraw='\r\x1b[2Kprompt> '+('echo '+ 'x'.repeat(70));
 const long='prompt> '+redraw.repeat(150)+'LAST_KEY';
 // Deliberately split raw data across chunks and over the metadata boundary.
 for(let i=0;i<long.length;i+=37)push(long.slice(i,i+37));
 assert.equal(raw.join(''),long);assert.equal(partials.at(-1),'');
 push('\r\n');assert.equal(raw.join(''),long+'\r\n');
 assert.equal(lines.at(-1),'[guest line exceeded display limit]');
 const prior=raw.join('');
 push('PORTFOLIO_BRI');push('DGE '+'A'.repeat(6000));push('\n');
 assert.equal(raw.join(''),prior);assert.equal(lines.at(-1),'[guest line exceeded display limit]');
 push('inspect (opt-in local diagnostics) / inspect location (browser permission)\r\n');
 assert.equal(raw.join(''),prior);
 push(frame(['cats'])+'\r\n');assert.equal(raw.join(''),prior);assert.equal(lines.at(-1),frame(['cats']));
 push('next prompt> ok\n');assert.equal(raw.join(''),prior+'next prompt> ok\n');
 assert.ok(d.buffer.length<=4096);
});
test('bounded VT display redraws cursor, tab alignment, erasure, reverse color and completion rows',async()=>{
 const {TerminalScreen}=await import('../site/assets/zsh/display.js');
 const painted=new Map(),removed=[];
 const screen=new TerminalScreen({columns:80,rows:24,render:(id,cells,cursor)=>painted.set(id,{text:cells.map(c=>c.text).join(''),cursor,cells:cells.map(c=>({...c}))}),remove:id=>{removed.push(id);painted.delete(id)},clear:()=>painted.clear()});
 screen.write('\x1b[?2004h');assert.equal(screen.bracketedPaste,true);screen.write('\x1b[?2004l');assert.equal(screen.bracketedPaste,false);
 screen.write('prompt> cd al');screen.write('\r\x1b[2Kprompt> cd alpha');
 assert.equal(painted.get(0).text,'prompt> cd alpha');
 screen.write('\n\x1b[7malpha\x1b[0m  alpine\n');
 screen.write('\x1b[A\r\x1b[2Kalpha  \x1b[7malpine\x1b[0m');
 assert.equal(painted.get(1).text,'alpha  alpine');
 assert.ok(painted.get(1).cells[7].classes.includes('pt-ansi-reverse'));
 screen.write('\r\x1b[6C\x1b[P');assert.equal(painted.get(1).text,'alpha alpine');
 screen.write('\r\x1b[2Kx\ty');assert.equal(painted.get(1).text,'x       y');
 screen.write('\x1b]52;forbidden\x07');assert.equal(painted.get(1).text,'x       y');
 screen.write('\x1b[2J');assert.equal(painted.get(0).text,'');
 for(let i=0;i<100;i++)screen.write('bounded\n');
 assert.ok(screen.lines.length<=24&&removed.length>0);
});

test('Unicode wide and combining characters preserve terminal columns and cursor overwrite',async()=>{
 const {TerminalScreen}=await import('../site/assets/zsh/display.js');
 const {columnWidth}=await import('../site/assets/zsh/width.js');
 assert.equal(columnWidth('猫'),2);assert.equal(columnWidth('😺'),2);assert.equal(columnWidth('\u0301'),0);assert.equal(columnWidth('x'),1);
 const screen=new TerminalScreen();
 screen.write('猫😺e\u0301');assert.equal(screen.col,5);
 assert.equal(screen.lines[0].cells.map(c=>c.text).join(''),'猫😺e\u0301');
 screen.write('\r\x1b[4Cz');assert.equal(screen.lines[0].cells.map(c=>c.text).join(''),'猫😺z');
});

test('native guest can request node-link guidance but cannot issue arbitrary console actions',()=>{
 assert.equal(decodeBridgeLine(frame(['kagi','live','nodes'])).confirmation,true);
 for(const args of [['kagi','live','nodes','demo-host-1'],['kagi','live','console','demo-host-1','summary'],['kagi','sim','nodes']])assert.equal(decodeBridgeLine(frame(args)),false);
});

test('exact native portrait marker is a fixed ready-state signal, never general image bridge data',()=>{
 const output=[],bridges=[],portraits=[],worker={postMessage(){},terminate(){}};
 const guest=new BrowserZsh({createWorker:()=>worker,onTerminal:v=>output.push(v),onBridge:r=>bridges.push(r),onPortrait:()=>portraits.push(true)});
 guest.start();const serial=s=>worker.onmessage({data:{type:'serial',bytes:new TextEncoder().encode(s)}});
 serial('PORTFOLIO_PROFILE_PORTRAIT\n');assert.equal(portraits.length,0);serial('PORTFOLIO_ZSH_READY\n');
 for(const bad of ['PORTFOLIO_PROFILE_PORTRAIT https://evil.invalid/','PORTFOLIO_PROFILE_PORTRAIT <img>','PORTFOLIO_PROFILE_PORTRAIT_EXTRA'])serial(bad+'\n');
 serial(frame(['profile-photo','https://evil.invalid/'])+'\n');assert.equal(bridges.length,0);assert.equal(portraits.length,0);
 // PORTFOLIO_ is reserved for guest-private protocol metadata. Ordinary
 // output uses an unrelated sentinel, not a relaxed metadata classifier.
 serial('PORTFOLIO_TEMPLATES\nNATIVE_TEMPLATES_OK\n');assert.ok(output.join('').includes('NATIVE_TEMPLATES_OK'));
 serial('PORTFOLIO_PROFILE_');serial('PORTRAIT\n');assert.equal(portraits.length,1);serial('PORTFOLIO_PROFILE_PORTRAIT\n');assert.equal(portraits.length,2);assert.equal(guest.bridges,0);assert.equal(output.join('').includes('PORTFOLIO_'),false);
 guest.close();
});

test('default native screen matches 160-column tty without an artificial 80-column wrap',async()=>{
 const {TerminalScreen}=await import('../site/assets/zsh/display.js');
 const screen=new TerminalScreen();assert.equal(screen.columns,160);
 screen.write('a'.repeat(159)+'b');assert.equal(screen.row,0);assert.equal(screen.col,160);
 assert.equal(screen.lines[0].cells.map(c=>c.text).join(''),'a'.repeat(159)+'b');
 screen.write('c');assert.equal(screen.row,1);assert.equal(screen.col,1);assert.equal(screen.lines[1].cells[0].text,'c');
});

test('native directory metadata is bounded and cannot invoke a browser action',()=>{
 const encode=p=>'PORTFOLIO_CWD '+Buffer.from(p).toString('base64');
 assert.equal(decodeCwdLine(encode('/home/ckguest/CK Cameron')),'/home/ckguest/CK Cameron');
 for(const p of ['/etc','/home/ckguest/../root','/home/ckguest/evil\n','/home/ckguest/'+ 'x'.repeat(481)])assert.equal(decodeCwdLine(encode(p)),false);
 assert.equal(decodeCwdLine('PORTFOLIO_CWD !'),false);assert.equal(decodeCwdLine('ordinary'),null);
});

test('exact prompt readiness/probe signals are private and probe message uses no arbitrary bytes',()=>{
 const posts=[],prompts=[],raw=[],worker={postMessage:data=>posts.push(data),terminate(){}};
 const guest=new BrowserZsh({createWorker:()=>worker,onPrompt:v=>prompts.push(v),onTerminal:s=>raw.push(s)});
 const serial=s=>worker.onmessage({data:{type:'serial',bytes:new TextEncoder().encode(s)}});
 guest.start();assert.equal(guest.probeDirectory(),false);
 serial('PORTFOLIO_PROMPT_READY\n');assert.deepEqual(prompts,[]);
 serial('PORTFOLIO_ZSH_READY\n');serial('PORTFOLIO_PROMPT_');serial('READY\r\n');
 assert.deepEqual(prompts,['ready']);assert.equal(guest.probeDirectory(),true);
 assert.deepEqual(posts.at(-1),{type:'directory-probe'});
 serial('PORTFOLIO_PROMPT_DRAFT\n');serial('PORTFOLIO_PROMPT_EMPTY\n');serial('PORTFOLIO_PROMPT_EMPTY extra\n');
 assert.deepEqual(prompts,['ready','draft','empty']);assert.equal(raw.join(''),'');guest.close();
});

test('visitor clock accepts only bounded browser IANA identifiers and safe offset',async()=>{
 const {visitorClockSettings}=await import('../site/assets/zsh/client.js');
 assert.deepEqual(visitorClockSettings('Asia/Kathmandu',-345),{zone:'Asia/Kathmandu',offset:-345});
 assert.deepEqual(visitorClockSettings('Etc/GMT+5',300),{zone:'Etc/GMT+5',offset:300});
 for(const zone of ['../etc/passwd','America/../UTC','a b','a,b','x'.repeat(129)])assert.equal(visitorClockSettings(zone,Infinity).zone,'none');
});
test('native 34-row cursor geometry shares viewport with kernel TTY',async()=>{
 const {TerminalScreen}=await import('../site/assets/zsh/display.js');
 const screen=new TerminalScreen();
 assert.equal(screen.viewportRows,34);
 for(let i=0;i<65;i++)screen.write('row\n');
 screen.write('\x1b[1;1H');assert.equal(screen.row,32);
 screen.write('\x1b[34;1H');assert.equal(screen.row,65);
});

test('published image markers are hidden and cannot carry guest URLs or file paths',()=>{
 const images=[],output=[],worker={postMessage(){},terminate(){}};
 const guest=new BrowserZsh({createWorker:()=>worker,onTerminal:v=>output.push(v),onImage:id=>images.push(id)});
 const serial=line=>worker.onmessage({data:{type:'serial',bytes:new TextEncoder().encode(line+'\n')}});
 guest.start();serial('PORTFOLIO_IMAGE interest-goth');assert.deepEqual(images,[]);
 serial('PORTFOLIO_ZSH_READY');serial('PORTFOLIO_IMAGE interest-goth');
 for(const bad of ['https://evil.invalid/a.svg','../x.svg','/etc/passwd','a.svg','interest-goth extra','x'.repeat(65)])serial('PORTFOLIO_IMAGE '+bad);
 assert.deepEqual(images,['interest-goth']);assert.equal(output.join(''),'');guest.close();
});

test('native locale token is fixed, private and accepted only after the genuine shell marker',()=>{
 const states=[],output=[],worker={postMessage(){},terminate(){}};
 const guest=new BrowserZsh({createWorker:()=>worker,onLanguage:v=>states.push(v),onTerminal:v=>output.push(v)});
 guest.start();const serial=v=>worker.onmessage({data:{type:'serial',bytes:new TextEncoder().encode(v+'\n')}});
 serial('PORTFOLIO_LANGUAGE de');assert.deepEqual(states,[]);
 serial('PORTFOLIO_ZSH_READY');for(const language of ['en','de','ja','es'])serial('PORTFOLIO_LANGUAGE '+language);
 for(const bad of ['en; echo nope','../../etc/passwd','de extra','fr',''])serial('PORTFOLIO_LANGUAGE '+bad);
 assert.deepEqual(states,['en','de','ja','es']);assert.equal(output.join(''),'');guest.close();
});


function bootFixture(t){
 t.mock.timers.enable({apis:['setTimeout']});
 const states=[],phases=[],posts=[],closed=[];
 let terminated=0;
 const worker={postMessage:m=>posts.push(m),terminate:()=>terminated++};
 const guest=new BrowserZsh({createWorker:()=>worker,onState:s=>states.push(s),onBootProgress:p=>phases.push(p),onClose:r=>closed.push(r)});
 guest.start();
 const emit=data=>worker.onmessage({data});
 const serial=line=>emit({type:'serial',bytes:new TextEncoder().encode(line+'\n')});
 return {guest,worker,states,phases,posts,closed,emit,serial,terminated:()=>terminated,tick:ms=>t.mock.timers.tick(ms)};
}
test('download completion and VM construction alone never extend the no-progress watchdog',t=>{
 const f=bootFixture(t);
 f.emit({type:'boot-progress',counter:1}); // before the emulator-loaded protocol
 f.tick(60000);f.emit({type:'boot-phase',phase:'initializing'});
 f.tick(60000);f.emit({type:'boot-phase',phase:'loaded'});
 f.emit({type:'boot-progress',counter:0});
 f.emit({type:'boot-progress',counter:4.5});
 f.emit({type:'boot-progress',counter:Infinity});
 f.emit({type:'boot-progress',counter:-1});
 f.emit({type:'boot-progress',counter:0x100000000});
 f.tick(59999);assert.equal(f.guest.state,'booting');
 f.tick(1);assert.equal(f.guest.state,'idle');assert.equal(f.terminated(),1);
 assert.match(f.closed[0],/no observed CPU progress/);
 assert.deepEqual(f.phases,['download','initializing','loaded']);
});
test('actual instructions extend boot; only both native shell and first-prompt markers unlock input',t=>{
 const f=bootFixture(t);
 f.emit({type:'boot-phase',phase:'initializing'});f.emit({type:'boot-phase',phase:'loaded'});
 f.tick(170000);f.emit({type:'boot-progress',counter:0xffffffff}); // uint32 max
 f.tick(120000);f.emit({type:'boot-progress',counter:0}); // wrapping counter
 f.serial('PORTFOLIO_PROMPT_READY');assert.equal(f.guest.state,'booting');
 f.tick(21000);f.serial('PORTFOLIO_ZSH_READY');assert.equal(f.guest.state,'booting');
 assert.equal(f.guest.send('echo $ZSH_VERSION'),false);
 f.tick(10000);f.serial('PORTFOLIO_PROMPT_READY');
 assert.equal(f.guest.state,'ready');assert.equal(f.guest.send('echo $ZSH_VERSION'),true);
 assert.deepEqual(f.phases,['download','initializing','loaded','emulating','shell']);
 assert.deepEqual(f.posts,[{type:'boot-complete'},{type:'line',line:'echo $ZSH_VERSION'}]);
 f.tick(1000000);assert.equal(f.guest.state,'ready');assert.equal(f.terminated(),0);
 f.serial('PORTFOLIO_ZSH_EXIT');assert.equal(f.guest.state,'idle');
});
test('duplicate instruction samples do not extend the stall timer',t=>{
 const f=bootFixture(t);
 f.emit({type:'boot-phase',phase:'initializing'});f.emit({type:'boot-phase',phase:'loaded'});
 f.tick(120000);f.emit({type:'boot-progress',counter:42});
 for(let n=0;n<2;n++){f.tick(60000);f.emit({type:'boot-progress',counter:42});}
 f.tick(60000);assert.equal(f.guest.state,'idle');assert.equal(f.terminated(),1);assert.match(f.closed[0],/no observed CPU progress/);
});
test('eight-minute absolute cap remains even for ongoing CPU progress and ready-but-no-prompt',t=>{
 const f=bootFixture(t);
 f.emit({type:'boot-phase',phase:'initializing'});f.emit({type:'boot-phase',phase:'loaded'});
 for(let n=1;n<=4;n++){f.tick(100000);f.emit({type:'boot-progress',counter:n});}
 f.serial('PORTFOLIO_ZSH_READY');assert.equal(f.guest.state,'booting');
 f.tick(79999);assert.equal(f.guest.state,'booting');
 f.tick(1);assert.equal(f.guest.state,'idle');assert.equal(f.terminated(),1);assert.match(f.closed[0],/8-minute limit/);
});
test('hidden boot pauses, ignores late samples, resumes without granting fresh wall-clock budget',t=>{
 const f=bootFixture(t);
 f.tick(100000);f.guest.pause(true);assert.equal(f.phases.at(-1),'paused');
 f.emit({type:'boot-phase',phase:'initializing'});f.emit({type:'boot-phase',phase:'loaded'});
 f.tick(50000);f.emit({type:'boot-progress',counter:14});
 f.guest.pause(false);assert.equal(f.phases.at(-1),'loaded');assert.deepEqual(f.posts,[{type:'pause'},{type:'resume'}]);
 f.tick(30000);assert.equal(f.guest.state,'idle');assert.equal(f.terminated(),1);
});
test('error or stop during boot clears watchdog and stale worker messages cannot reopen guest',t=>{
 const f=bootFixture(t);
 f.emit({type:'error',message:'initialization failed'});
 assert.deepEqual(f.closed,['initialization failed']);assert.equal(f.terminated(),1);
 f.emit({type:'boot-progress',counter:4});f.serial('PORTFOLIO_ZSH_READY');f.serial('PORTFOLIO_PROMPT_READY');
 f.tick(500000);assert.equal(f.closed.length,1);assert.equal(f.guest.state,'idle');
});
test('native gzip inflation verifies the bounded raw CPIO size and SHA and otherwise uses compressed bytes',async()=>{
 const {gzipSync}=await import('node:zlib'),{createHash}=await import('node:crypto');
 const raw=Buffer.from('070701deterministic initrd bytes');
 const packed=gzipSync(raw),buffer=packed.buffer.slice(packed.byteOffset,packed.byteOffset+packed.byteLength);
 const plan={raw_size_bytes:raw.length,raw_sha256:createHash('sha256').update(raw).digest('hex')};
 const result=await inflateRamdisk(buffer,plan,4);
 assert.deepEqual(Buffer.from(result.buffer),raw);
 for(const invalid of [{...plan,raw_size_bytes:6},{...plan,raw_size_bytes:raw.length+1},{...plan,raw_size_bytes:64*1024*1024+1},{...plan,raw_sha256:'0'.repeat(64)},{}]){
  assert.equal((await inflateRamdisk(buffer,invalid,4)).buffer,buffer);
 }
 assert.equal((await inflateRamdisk(buffer,plan,2)).buffer,buffer);
 const corrupt=new Uint8Array(buffer.slice(0));corrupt[0]=0;
 assert.equal((await inflateRamdisk(corrupt.buffer,plan,4)).buffer,corrupt.buffer);
 const old=globalThis.DecompressionStream;try{
  globalThis.DecompressionStream=undefined;
  assert.equal((await inflateRamdisk(buffer,plan,4)).buffer,buffer);
 }finally{globalThis.DecompressionStream=old;}
});


test('native inflation uses a conservative local-only memory policy for touch-class browsers',()=>{
 assert.equal(nativeInflationAllowed({deviceMemory:2}),false);
 assert.equal(nativeInflationAllowed({deviceMemory:4,coarsePointer:true,maxTouchPoints:5}),true);
 assert.equal(nativeInflationAllowed({deviceMemory:undefined,coarsePointer:true}),false);
 assert.equal(nativeInflationAllowed({deviceMemory:undefined,maxTouchPoints:5}),false);
 assert.equal(nativeInflationAllowed({}),true);
 const posts=[],worker={postMessage:data=>posts.push(data),terminate(){}};
 const guest=new BrowserZsh({createWorker:()=>worker,allowNativeInflation:false});guest.start();
 assert.deepEqual(posts,[{type:'memory-policy',allowNative:false}]);guest.close();
 const oldClient=new BrowserZsh({createWorker:()=>worker});oldClient.start();assert.equal(posts.length,1);oldClient.close();
});

test('second UART accepts bounded Kagi HTTP frames, never general URLs',async()=>{
 const {decodeCurlRequest}=await import('../site/assets/zsh/client.js');
 const r={id:'a'.repeat(32),method:'PUT',path:'/v1/object/demo/object',body:'aGVsbG8='};
 assert.deepEqual(decodeCurlRequest(JSON.stringify(r)),r);
 assert.deepEqual(decodeCurlRequest(JSON.stringify({...r,method:'GET',body:'',path:'/v1/raft/status'})),{...r,method:'GET',body:'',path:'/v1/raft/status'});
 for(const x of [{...r,path:'http://admin.internal/'},{...r,path:'/v1/object/demo/../a'},{...r,path:'/v1/object/demo/a?x=1'},{...r,method:'POST'},{...r,body:'xxx'},{...r,body:'a'.repeat(4096)},{...r,token:'x'},{...r,id:5},{...r,method:'GET'}])assert.equal(decodeCurlRequest(JSON.stringify(x)),null);
});
