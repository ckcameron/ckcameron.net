import test from 'node:test';
import assert from 'node:assert/strict';
import{BrowserZsh,decodeBridgeLine,decodeCwdLine,SerialDecoder,ansiSegments}from'../site/assets/zsh/client.js';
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
 serial('PORTFOLIO_ZSH_READY\n');assert.ok(guest.send('echo $ZSH_VERSION'));assert.equal(guest.send('one\ntwo'),false);assert.equal(guest.send('é'.repeat(300)),false);
 guest.interrupt();guest.pause(true);guest.pause(false);
 assert.deepEqual(sent,[{type:'line',line:'echo $ZSH_VERSION'},{type:'interrupt'},{type:'pause'},{type:'resume'}]);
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
 guest.start();serial('PORTFOLIO_ZSH_READY\n');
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
 worker.onmessage({data:{type:'serial',bytes:new TextEncoder().encode('PORTFOLIO_ZSH_READY\n')}});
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
 serial('PORTFOLIO_ZSH_');serial('READY\n');serial('my prompt> ');serial('a');serial('\r\x1b[2Kmy prompt> b\r\n');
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
test('native 40-row cursor geometry shares viewport with kernel TTY',async()=>{
 const {TerminalScreen}=await import('../site/assets/zsh/display.js');
 const screen=new TerminalScreen();
 assert.equal(screen.viewportRows,40);
 for(let i=0;i<65;i++)screen.write('row\n');
 screen.write('\x1b[1;1H');assert.equal(screen.row,26);
 screen.write('\x1b[40;1H');assert.equal(screen.row,65);
});

test('published image markers are hidden and cannot carry guest URLs or file paths',()=>{
 const images=[],output=[],worker={postMessage(){},terminate(){}};
 const guest=new BrowserZsh({createWorker:()=>worker,onTerminal:v=>output.push(v),onImage:id=>images.push(id)});
 const serial=line=>worker.onmessage({data:{type:'serial',bytes:new TextEncoder().encode(line+'\n')}});
 guest.start();serial('PORTFOLIO_IMAGE kagi-architecture');assert.deepEqual(images,[]);
 serial('PORTFOLIO_ZSH_READY');serial('PORTFOLIO_IMAGE kagi-architecture');
 for(const bad of ['https://evil.invalid/a.svg','../x.svg','/etc/passwd','a.svg','kagi-architecture extra','x'.repeat(65)])serial('PORTFOLIO_IMAGE '+bad);
 assert.deepEqual(images,['kagi-architecture']);assert.equal(output.join(''),'');guest.close();
});

test('native locale token is fixed, private and accepted only in ready state',()=>{
 const states=[],output=[],worker={postMessage(){},terminate(){}};
 const guest=new BrowserZsh({createWorker:()=>worker,onLanguage:v=>states.push(v),onTerminal:v=>output.push(v)});
 guest.start();const serial=v=>worker.onmessage({data:{type:'serial',bytes:new TextEncoder().encode(v+'\n')}});
 serial('PORTFOLIO_LANGUAGE de');assert.deepEqual(states,[]);
 serial('PORTFOLIO_ZSH_READY');for(const language of ['en','de','ja','es'])serial('PORTFOLIO_LANGUAGE '+language);
 for(const bad of ['en; echo nope','../../etc/passwd','de extra','fr',''])serial('PORTFOLIO_LANGUAGE '+bad);
 assert.deepEqual(states,['en','de','ja','es']);assert.equal(output.join(''),'');guest.close();
});
