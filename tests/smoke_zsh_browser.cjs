/* Real local guest integration smoke; run against strict path-specific CSP.
 * Never invokes a live Kagi operation or location request. */
const assert=require('node:assert/strict');
let pw;try{pw=require('playwright');}catch(_){pw=require('playwright-core');}
const url=process.env.TEST_PORTFOLIO_URL||'http://127.0.0.1:8912/index.html';
(async()=>{
 const launch={headless:true};if(process.env.CHROMIUM_EXECUTABLE)launch.executablePath=process.env.CHROMIUM_EXECUTABLE;
 if(process.env.CHROMIUM_NO_SANDBOX==='1')launch.args=['--no-sandbox','--disable-dev-shm-usage','--single-process'];
 const browser=await pw.chromium.launch(launch);
 try{
 const page=await browser.newPage({viewport:{width:1100,height:900}}),origin=new URL(url).origin,errors=[],external=[];
 page.on('pageerror',e=>errors.push(e.message));page.on('request',r=>{if(!r.url().startsWith(origin+'/')&&!r.url().startsWith('blob:'+origin+'/'))external.push(r.url());});
 await page.route(origin+'/api/inspect',route=>route.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ip:'203.0.113.7'}),headers:{'Cache-Control':'private, no-store'}}));
 await page.goto(url,{waitUntil:'domcontentloaded'});
 const log=page.locator('#portfolio-terminal-log');
 assert.equal(await page.locator('.pt-form').isVisible(),false);assert.doesNotMatch(await log.innerText(),/diagnostics|inspect/i);
 const boot=async()=>{await page.getByRole('button',{name:'Start Zsh'}).click();await page.getByText('REAL ZSH / OFFLINE VM',{exact:true}).waitFor({timeout:95000});};
 const send=async(line,pattern)=>{await page.locator('#portfolio-command').fill(line);await page.locator('.pt-form .pt-run').click();if(pattern)try{await page.waitForFunction(p=>Array.from(document.querySelectorAll('#portfolio-terminal-log .pt-output')).some(el=>new RegExp(p).test(el.textContent)),pattern,{timeout:25000});}catch(e){console.log(await log.innerText());throw e;}console.log('Zsh:',line);};
 await boot();await page.locator('.pt-log .pt-bg-33').first().waitFor({timeout:25000});
 await send('help','exit \\(discard local VM\\)');assert.doesNotMatch(await log.innerText(),/opt-in local diagnostics|inspect location/);
 for(const [line,pattern] of [
 ['echo "VERSION=$ZSH_VERSION"','VERSION=5\\.9'],['whence -w omz p10k','p10k: function'],['print -r -- "$ZSH_THEME"','powerlevel10k/powerlevel10k'],['id','uid=1000\\(guest\\)'],['pwd','/home/guest'],
 ['a=hello; print -r -- ${a:u}','HELLO'],['printf "a\\nb\\n" | wc -l','2$'],
 ['cd projects && ls','commonwealth\\.txt.*kagi\\.txt'],['print -r -- "$PWD"','/home/guest/projects'],
 ['cat kagi.txt','Kagi is an open-source'],['printf "GUEST_NICS="; /bin/ls /sys/class/net | tr "\\n" ","; echo','GUEST_NICS=lo,$'],
 ['fc -l','echo "VERSION=\\$ZSH_VERSION"'],['hash sha256 abc','ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad'],
 ['base64 encode hi','aGk=$'],['base64 decode aGk=','hi$'],['hex encode hello','68656c6c6f$'],['hex decode 68656c6c6f','hello$'],['rot13 hello','uryyb$']
 ])await send(line,pattern);
 await send('open about');await page.getByRole('link',{name:'Open about ↗'}).waitFor();
 await send('cats');await page.getByText('The Cattywampas',{exact:true}).waitFor();await send('cat ~/.cats/byte.svg');await page.locator('.pt-cat-caption').filter({hasText:'Ayka'}).last().waitFor();
 await send('kagi sim start');await page.getByRole('button',{name:'Run browser action: kagi sim start',exact:true}).click();
 await page.waitForFunction(()=>document.querySelector('#portfolio-terminal-log').textContent.includes('SIMULATION ONLY'));
 await send('inspect');await page.getByRole('button',{name:'Run browser action: inspect',exact:true}).click();await page.waitForFunction(()=>document.querySelector('#portfolio-terminal-log').textContent.includes('Public-facing connection IP (CloudFront edge): 203.0.113.7'));
 await send('sudo');await page.locator('.pt-prank:not([hidden])').waitFor();assert.equal(await page.getByRole('button',{name:'Run browser action: sudo',exact:true}).count(),0);assert.equal(await page.locator('.pt-prank a, .pt-prank audio, .pt-prank iframe, dialog.pt-sudo').count(),0);await page.getByRole('button',{name:'Close',exact:true}).click();assert.equal(await page.locator('.pt-prank').isVisible(),false);assert.equal(await page.locator('#portfolio-command').evaluate(e=>e===document.activeElement),true);
 await send('echo ephemeral > ~/ephemeral.txt; cat ~/ephemeral.txt','ephemeral$');
 // Face navigation and a real deep-link must not recreate the native VM.
 await page.locator('.cube-select[data-face-target=profile]').click();
 await page.locator('#cube-face-profile').getByRole('link',{name:'About me',exact:true}).click();
 await page.waitForURL('**/about.html');await page.locator('.cube-select[data-face-target=home]').click();
 await page.waitForURL('**/index.html');
 await send('if [[ -f ~/ephemeral.txt ]]; then echo PERSISTED_ACROSS_FACES; fi','PERSISTED_ACROSS_FACES$');
 await page.getByRole('button',{name:'Stop Zsh'}).click();await page.getByText('ZSH / DISCONNECTED',{exact:true}).waitFor();
 await boot();await send('if [[ -e ~/ephemeral.txt ]]; then echo FAILED_PERSIST; else echo RAM_CLEAN; fi','RAM_CLEAN$');
 await send('exit');await page.getByText('ZSH / DISCONNECTED',{exact:true}).waitFor();assert.equal(await page.locator('.pt-form').isVisible(),false);assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
 console.log('Verified real Zsh, non-root, native commands, loopback-only, constrained bridges, restart and exit.');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1)});
