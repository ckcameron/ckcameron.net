import test from 'node:test';
import assert from 'node:assert/strict';
import{BrowserZsh,decodeBridgeLine,SerialDecoder,ansiSegments}from'../site/assets/zsh/client.js';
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
