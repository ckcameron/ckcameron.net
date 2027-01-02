/* Real local guest integration smoke; run against strict path-specific CSP.
 * Never invokes a live Kagi operation or location request. */
const assert=require('node:assert/strict');
let pw;try{pw=require('playwright');}catch(_){pw=require('playwright-core');}
const url=process.env.TEST_PORTFOLIO_URL||'http://127.0.0.1:8912/terminal.html';
(async()=>{
 const launch={headless:true};if(process.env.CHROMIUM_EXECUTABLE)launch.executablePath=process.env.CHROMIUM_EXECUTABLE;
 if(process.env.CHROMIUM_NO_SANDBOX==='1')launch.args=['--no-sandbox','--disable-dev-shm-usage','--single-process'];
 const browser=await pw.chromium.launch(launch);
 try{
 const page=await browser.newPage({viewport:{width:1100,height:900},timezoneId:"Asia/Kathmandu"}),origin=new URL(url).origin,errors=[],external=[];
 // Count background draws during the real guest boot. The shader may use a
 // CPU-backed WebGL renderer, so continuous animation must not steal CPU.
 await page.addInitScript(()=>{
  const probe=window.__guestBackdropProbe={draws:0,start:null,initial:null};
  const original=window.WebGLRenderingContext?.prototype.drawArrays;
  if(original)WebGLRenderingContext.prototype.drawArrays=function(...args){
   if(this.canvas?.id==='ascii-field')probe.draws++;
   return original.apply(this,args);
  };
  document.addEventListener('portfolio:guest-state',e=>{
   if(e.detail==='booting')probe.start=probe.draws;
   if(e.detail==='ready'&&probe.initial===null&&probe.start!==null)
    probe.initial={before:probe.start,during:probe.draws-probe.start};
  });
 });
 page.on('pageerror',e=>errors.push(e.message));page.on('request',r=>{if(!r.url().startsWith(origin+'/')&&!r.url().startsWith('blob:'+origin+'/'))external.push(r.url());});
 await page.route(origin+'/api/inspect',route=>route.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ip:'203.0.113.7'}),headers:{'Cache-Control':'private, no-store'}}));
 await page.goto(url,{waitUntil:'domcontentloaded'});
 const log=page.locator('#portfolio-terminal-log');
 await page.locator('.pt-guest-loading').waitFor({state:'visible'});
 assert.doesNotMatch(await log.innerText(),/diagnostics|inspect/i);
 const boot=async()=>{await page.getByRole('button',{name:'Start Zsh'}).click();await page.locator('.pt-guest-loading').waitFor({state:'visible'});await page.getByText('REAL ZSH / OFFLINE VM',{exact:true}).waitFor({timeout:485000});await page.locator('.pt-guest-loading').waitFor({state:'hidden'});};
 const input=page.locator('#portfolio-command');
 if(await page.locator('.pt-guest-loading').isVisible())assert.equal(await input.isDisabled(),true,'native keyboard stays gated during initial boot');
 const ready=()=>page.waitForFunction(()=>{const caret=document.querySelector('.pt-native-row .pt-native-caret');if(!caret)return false;let prefix='';for(let n=caret.previousSibling;n;n=n.previousSibling)prefix=n.textContent+prefix;return prefix.trimEnd().endsWith('❯')},{},{timeout:60000});
 const send=async(line,pattern,timeout=60000)=>{
  await ready();
  await input.fill(line);
  // Native ZLE must consume paste/text before the next physical key.
  await page.waitForFunction(v=>{const caret=document.querySelector('.pt-native-row .pt-native-caret');if(!caret)return false;let prefix='';for(let n=caret.previousSibling;n;n=n.previousSibling)prefix=n.textContent+prefix;const rows=[...document.querySelectorAll('.pt-native-row')],i=rows.indexOf(caret.closest('.pt-native-row'));return (rows.slice(Math.max(0,i-3),i).map(el=>el.textContent).join('')+prefix).trimEnd().endsWith(v.trimEnd().slice(-20))},line,{timeout:60000}).catch(async e=>{console.log(await log.innerText());throw e});
  await input.press('Enter');
  if(pattern)try{await page.waitForFunction(p=>Array.from(document.querySelectorAll('#portfolio-terminal-log .pt-output')).some(el=>!el.textContent.includes('❯')&&new RegExp(p).test(el.textContent.trim())),pattern,{timeout});}catch(e){console.log(await log.innerText());throw e;}
  console.log('Zsh:',line);
 };
 await page.getByText('REAL ZSH / OFFLINE VM',{exact:true}).waitFor({timeout:485000});
 const backdrop=await page.evaluate(()=>window.__guestBackdropProbe.initial);
 assert.ok(backdrop,'boot-state transitions observed by decorative shader');
 if(backdrop.before>0)assert.ok(backdrop.during<=2,'background remains static during native guest boot');
 assert.equal(await input.evaluate(e=>e===document.activeElement),true,'desktop Home auto-focuses only the native keyboard');
 await ready();await page.locator('.pt-guest-loading').waitFor({state:'hidden'});
 const motd=async()=>{
  await ready();
  const text=await log.innerText();
  for(const value of ['(he/him/his)','chase@ckcameron.net | +1(213)875-1186','Los Angeles, California','Sr. Staff Engineer @ GrayMatter Robotics','Founder & Executive Director @ CommonWealth Collective LA','Discord: ckcameron','GPG keygrip (last 8): 8A91206E | Public key:','Post-quantum OpenPGP key ID: E35C6C140D07987F | Public key:','linkedin.com/in/ckcameron','github.com/ckcameron','commonwealthcollective.org','substack.com/@ckcameron','patreon.com/CKCameron'])assert.ok(text.replace(/\n/g,'').includes(value),value);
  await page.waitForFunction(()=>{const images=document.querySelectorAll('#portfolio-terminal-log .pt-native-portrait img');return images.length===1&&images[0].complete&&images[0].naturalWidth===460&&images[0].naturalHeight===460&&images[0].src.endsWith('/assets/brands/ck.jpg')&&Math.abs(parseFloat(getComputedStyle(images[0]).width)-184.5)<0.1&&Math.abs(parseFloat(getComputedStyle(images[0]).width)-parseFloat(getComputedStyle(images[0]).height))<0.1&&images[0].nextElementSibling?.textContent==='CK Cameron'},{},{timeout:60000});
  assert.equal(await page.locator('.terminal-identity').count(),0);
  assert.equal(await log.locator('.pt-native-portrait + .pt-native-row').innerText(),'(he/him/his)');
  assert.equal(await log.locator('.pt-native-row').filter({hasText:/^CK Cameron \(he\/him\/his\)$/}).count(),0);
  // The two-line transient P10k prompt can become ready before the final
  // serial row has been linkified. Wait for all seven genuine MOTD links.
  await page.waitForFunction(()=>document.querySelectorAll('#portfolio-terminal-log a.pt-native-public-link').length===7&&document.querySelector('#portfolio-terminal-log').textContent.includes('CK Cameron subdirectories:'),{},{timeout:60000});
  assert.equal(await log.locator('a.pt-native-public-link').count(),7);
  assert.doesNotMatch(text,/Public profile \/ original portrait|^Explore:|^Top tabs/m);
  const rows=await log.locator('.pt-native-row').evaluateAll(rows=>rows.filter(row=>row.querySelectorAll('a.pt-native-public-link').length>1).map(row=>({text:row.textContent,links:[...row.querySelectorAll('a.pt-native-public-link')].map(a=>[a.textContent,a.href,a.getClientRects().length]),whiteSpace:getComputedStyle(row).whiteSpace})));
  assert.deepEqual(rows.map(row=>row.links.length),[2,3]);assert.ok(rows[0].text.endsWith(' '.repeat(8)+'Discord: ckcameron'));assert.equal(await log.locator('.pt-native-row').filter({hasText:/^GPG keygrip/}).locator('a.pt-native-public-link').getAttribute('href'),'https://www.ckcameron.net/assets/ck-cameron-public.asc');
  assert.equal(await log.locator('.pt-native-row').filter({hasText:/^Post-quantum OpenPGP key ID/}).locator('a.pt-native-public-link').getAttribute('href'),'https://www.ckcameron.net/assets/ck-cameron-pq-public.asc');
  for(const row of rows){const leading=row.text.length-row.text.trimStart().length;assert.ok(Math.abs(leading-(160-row.text.length))<=1);assert.ok(row.text.length<=160);assert.ok(row.text.trim().includes(' '.repeat(8)));assert.equal(row.whiteSpace,'pre');for(const [label,href,rects] of row.links){assert.equal(label,href);assert.equal(rects,1);}}

 };
 await motd();
 assert.doesNotMatch(await log.innerText(),/prompt_vcs:\d+:.*function.*not found/i);
 await page.waitForSelector('#portfolio-terminal[data-terminal-font=meslo]',{timeout:60000});
 const font=await log.evaluate(async el=>{await document.fonts.load('400 14px "MesloLGS NF"');await document.fonts.load('700 14px "MesloLGS NF"');return {family:getComputedStyle(el).fontFamily,regular:document.fonts.check('400 14px "MesloLGS NF"'),bold:document.fonts.check('700 14px "MesloLGS NF"'),faces:[...document.fonts].filter(f=>f.family.includes('MesloLGS NF')).map(f=>f.status)}});
 assert.match(font.family,/MesloLGS NF/);assert.equal(font.regular,true);assert.equal(font.bold,true);assert.deepEqual(font.faces,['loaded','loaded']);
 await send('print -r -- "$POWERLEVEL9K_LEFT_PROMPT_ELEMENTS|$POWERLEVEL9K_MULTILINE_FIRST_PROMPT_GAP_CHAR"','os_icon dir vcs newline prompt_char\\|·');
 await send('stty size','34 160');
 await send('echo $TZ; date +%z','Asia/(Kathmandu|Katmandu)');
 await log.getByText('+0545',{exact:true}).waitFor();
 const physical=async(line,result)=>{
  await ready();
  assert.equal(await input.evaluate(e=>e===document.activeElement),true,'physical keys must target native keyboard');
  await page.keyboard.type(line,{delay:20});
  await page.waitForFunction(v=>{const caret=document.querySelector('.pt-native-row .pt-native-caret');if(!caret)return false;let prefix='';for(let n=caret.previousSibling;n;n=n.previousSibling)prefix=n.textContent+prefix;const rows=[...document.querySelectorAll('.pt-native-row')],i=rows.indexOf(caret.closest('.pt-native-row'));return (rows.slice(Math.max(0,i-3),i).map(el=>el.textContent).join('')+prefix).trimEnd().endsWith(v.trimEnd().slice(-20))},line,{timeout:60000});
  await page.keyboard.press('Enter');
  await page.waitForFunction(v=>[...document.querySelectorAll('.pt-native-row')].some(el=>el.textContent.trim()===v),result,{timeout:60000});
 };
 await physical('echo KEYBOARD_AUTO_FOCUS','KEYBOARD_AUTO_FOCUS');
 await ready();
 await page.keyboard.press('Shift+Escape');
 assert.notEqual(await input.evaluate(e=>e===document.activeElement),true,'explicit keyboard escape releases focus');
 // A real pointer click must retain the keyboard focus after default focus.
 // locator.fill() would focus by itself and mask the reported regression.
 // The 34-row 3D face can be taller than the viewport. Select
 // an actual visible point, prove its native hit target and use a trusted
 // pointer click, rather than an element-local coordinate clipped by scrolling.
 const clickVisibleLog=async()=>{
  await log.evaluate(el=>el.scrollIntoView({block:'start',inline:'nearest'}));
  const point=await log.evaluate(el=>{
   const r=el.getBoundingClientRect(),left=Math.max(0,r.left),right=Math.min(innerWidth,r.right),top=Math.max(0,r.top),bottom=Math.min(innerHeight,r.bottom);
   const points=[.5,.2,.8].flatMap(fx=>[.5,.2,.8].map(fy=>{const x=left+(right-left)*fx,y=top+(bottom-top)*fy,target=document.elementFromPoint(x,y);return {x,y,hit:el.contains(target),interactive:!!target?.closest('a,button,input,textarea,select')};}));
   const choice=points.find(p=>p.hit&&!p.interactive);
   return {...choice,hit:left<right&&top<bottom&&!!choice&&points.every(p=>p.hit),inside:r.left>=0&&r.right<=innerWidth};
  });
  assert.equal(point.inside,true,'expanded desktop console does not clip its first columns');
  assert.equal(point.hit,true,'all nine ordinary visible native log points are valid real pointer targets');
  await page.mouse.click(point.x,point.y);
 };
 await clickVisibleLog();
 await physical('echo KEYBOARD_TRUSTED_CLICK','KEYBOARD_TRUSTED_CLICK');
 await ready();
 await page.keyboard.type('echo KEYBOARD_EDITx',{delay:20});
 await page.waitForFunction(()=>(()=>{const c=document.querySelector('.pt-native-row .pt-native-caret');if(!c)return false;let prefix='';for(let n=c.previousSibling;n;n=n.previousSibling)prefix=n.textContent+prefix;return prefix.trimEnd().endsWith('KEYBOARD_EDITx')})(),{},{timeout:60000});
 await page.keyboard.press('Backspace');
 await page.waitForFunction(v=>{const caret=document.querySelector('.pt-native-row .pt-native-caret');if(!caret)return false;let prefix='';for(let n=caret.previousSibling;n;n=n.previousSibling)prefix=n.textContent+prefix;const rows=[...document.querySelectorAll('.pt-native-row')],i=rows.indexOf(caret.closest('.pt-native-row'));return (rows.slice(Math.max(0,i-3),i).map(el=>el.textContent).join('')+prefix).trimEnd().endsWith(v.trimEnd().slice(-20))},'KEYBOARD_EDIT',{timeout:60000});
 await page.keyboard.press('Enter');
 await page.waitForFunction(()=>[...document.querySelectorAll('.pt-native-row')].some(el=>el.textContent.trim()==='KEYBOARD_EDIT'),{},{timeout:60000});
 console.log('Native physical keyboard auto focus, click, release and editing passed');
 // A long physical command forces ZLE redraws over the metadata capture
 // boundary. Verify exact bytes with the guest's native hash, not just echo.
 const longText='0123456789abcdef'.repeat(12);
 const longLine="printf %s '"+longText+"' | sha256sum";
 const expectedHash=require('node:crypto').createHash('sha256').update(longText).digest('hex');
 await ready();await page.keyboard.press('Shift+Escape');await clickVisibleLog();
 assert.equal(await input.evaluate(e=>e===document.activeElement),true);
 await page.keyboard.type(longLine,{delay:20});
 await page.waitForFunction(v=>{const c=document.querySelector('.pt-native-row .pt-native-caret');if(!c)return false;let prefix='';for(let n=c.previousSibling;n;n=n.previousSibling)prefix=n.textContent+prefix;const rows=[...document.querySelectorAll('.pt-native-row')],i=rows.indexOf(c.closest('.pt-native-row'));return (rows.slice(Math.max(0,i-4),i).map(el=>el.textContent).join('')+prefix).trimEnd().endsWith(v.trimEnd().slice(-20))},longLine,{timeout:60000});
 await page.keyboard.press('Enter');
 await page.waitForFunction(hash=>[...document.querySelectorAll('.pt-native-row')].some(el=>el.textContent.trim().startsWith(hash)),expectedHash,{timeout:60000});
 console.log('Long physical keyboard command verified by native SHA-256');

 await send('help');
 // Help remains in genuine less until q, even if it fits one screen.
 // Separately exercise actual paging on longer input.
 await page.waitForFunction(()=>{const t=document.querySelector('#portfolio-terminal-log').textContent;return t.includes('REAL ZSH 5.9 / Oh My Zsh')&&(t.includes('standard input')||t.includes('(END)'))},{},{timeout:60000});
 if(!(await log.innerText()).includes('exit (discard local VM)'))await page.keyboard.press('Space');
 await log.locator('.pt-native-row').filter({hasText:/^exit \(discard local VM\)$/}).last().waitFor({timeout:60000});
 assert.doesNotMatch(await log.innerText(),/sudo \(harmless|fictional example, not a scan|CommonWealth Collective is under Activism/);
 await page.keyboard.press('q');await ready();
 await send("seq 1 120 | sed 's/^/PAGER_ROW_/' | less -X");
 const pagerHas=n=>page.waitForFunction(n=>[...document.querySelectorAll('.pt-native-row')].some(row=>row.textContent.trim()==='PAGER_ROW_'+n),n,{timeout:60000});
 await pagerHas(32);
 assert.equal(await log.locator('.pt-native-row').filter({hasText:/^PAGER_ROW_80$/}).count(),0);
 await page.keyboard.press('Space');await pagerHas(63);
 assert.equal(await log.locator('.pt-native-row').filter({hasText:/^PAGER_ROW_120$/}).count(),0);
 await page.keyboard.press('q');await ready();
 await send('help | tail -n 1','exit \\(discard local VM\\)');assert.doesNotMatch(await log.innerText(),/opt-in local diagnostics|inspect location|sudo \(harmless/);
 for(const [line,pattern] of [
 ['echo "VERSION=$ZSH_VERSION"','VERSION=5\\.9'],['whence -w fuck','fuck: function'],['whence -w _zsh_autosuggest_start history-substring-search-up','history-substring-search-up: function'],['whence -w omz p10k','p10k: function'],['print -r -- "$ZSH_THEME"','powerlevel10k/powerlevel10k'],['print -r -- "$COMPLETION_WAITING_DOTS|$HIST_STAMPS"','true\\|dd/mm/yyyy'],['id','uid=1000\\(ckguest\\)'],['whoami','^ckguest$'],['pwd','/home/ckguest/CK Cameron'],
 ['a=hello; print -r -- ${a:u}','HELLO'],['printf "a\\nb\\n" | wc -l','2$'],
 ['cd ~/projects && ls','commonwealth\\.txt.*kagi\\.txt'],['print -r -- "$PWD"','/home/ckguest/projects'],
 ['cat kagi.txt','Kagi is an open-source'],['printf "GUEST_NICS="; /bin/ls /sys/class/net | tr "\\n" ","; echo','GUEST_NICS=lo,$'],
 ['fc -l','echo "VERSION=\\$ZSH_VERSION"'],['hash sha256 abc','ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad'],
 ['base64 encode hi','aGk=$'],['base64 decode aGk=','hi$'],['hex encode hello','68656c6c6f$'],['hex decode 68656c6c6f','hello$'],['rot13 hello','uryyb$']
 ])await send(line,pattern);
 await send('thefuck --version','The Fuck 3\\.32',180000);
 await send('cd ~','CK Cameron subdirectories:');
 await send('test -d ~/Development && test ! -L ~/Development && test -d ~/Career && test ! -L ~/Career && test ! -e /srv/Development && echo HOME_TABS_NATIVE','HOME_TABS_NATIVE$');
 await send('cd "/home/ckguest/CK Cameron"','CK Cameron subdirectories:');
 await send('cd ~/Development/"Kagi Object Store"','https://github.com/ckcameron/kagi-object-store');
 await log.locator('a[href="https://github.com/ckcameron/kagi-object-store"]').last().waitFor({state:'visible'});
 await send('find . -mindepth 1 -type d | wc -l','^0$');
 await send('cd /home/ckguest/Development','My engineering interests');
 await ready();assert.doesNotMatch(await log.innerText(),/FEATURED: Kagi Object Store|Run kagi-demo up/);
 await send('test ! -e Repositories && test ! -e Diagrams && test ! -e Templates && echo SIMPLIFIED_DEVELOPMENT','SIMPLIFIED_DEVELOPMENT');
 await send('cd ~/repos/kagi-object-store','https://github.com/ckcameron/kagi-object-store');
 await send('git status --porcelain >/tmp/kagi-repo-status && test ! -s /tmp/kagi-repo-status && echo DEVELOPMENT_GIT_CLEAN','DEVELOPMENT_GIT_CLEAN');
 await send('cd ~/Personal/"Interests and Hobbies"/Goth','Personal interest: Goth');
 await page.locator('.pt-native-image[data-image-id=interest-goth] img').last().waitFor({state:'visible'});
 await send('clear');await ready();await page.waitForFunction(()=>document.querySelectorAll('.pt-native-image[data-image-id=interest-goth]').length===1);
 await send('open ../../../../etc/passwd');assert.equal(await log.locator('.pt-native-image').count(),1);
 await send('architecture');
 await log.locator('a[href="https://github.com/ckcameron/ckcameron.net/blob/main/README.md#aws-architecture"]').last().waitFor({state:'visible'});
 await send('deploy');
 await log.locator('a[href$="/downloads/portfolio-deployment.zip"]').last().waitFor({state:'visible'});
 await send('cd ~/"CK Cameron"/Blog','Most recent posts:');
 // The serial renderer can expose the heading before the remaining output.
 await log.locator('.pt-native-row').filter({hasText:/2026-12-27 — Four role-focused resumes/}).last().waitFor({timeout:60000});
 assert.match(await log.innerText(),/2026-12-27 — Four role-focused resumes/);
 await send('test -d 2026-12-27 && echo BLOG_DATE','BLOG_DATE');
 await send('test ! -d ~/"CK Cameron"/"Recent Activity" && echo NO_ACTIVITY_FEED','NO_ACTIVITY_FEED');

 // Test markers must not use the guest bridge's reserved PORTFOLIO_ metadata prefix.
 await send('cd ~/Development/"Kagi demo"','Explore the Kagi Object Store visitor demo');
 await ready();assert.match(await log.innerText(),/FEATURED: Kagi Object Store/);assert.match(await log.innerText(),/Run kagi-demo up/);
 await send('MANPAGER=cat man kagi-demo | head -n 25','KAGI-DEMO');
 await send('MANPAGER=cat man kagi-config | head -n 15','KAGI-CONFIG');
 await send('test -x /opt/kagi/bin/kagi-demo && test -L /usr/bin/kagi-demo && echo KAGI_LAUNCHER','KAGI_LAUNCHER');
 await send('command -v kagi-put','/usr/bin/kagi-put');
 await send('MANPAGER=cat man kagi-sample | head -n 8','KAGI-TOOLS');
 await send('wc -c <samples/sample-2048.txt','^2048$');
 await send('kagi-tools source kagi-config','/home/ckguest/repos/kagi-object-store/src/main.rs');
 await send('kagi-sample put sample-2048.txt demo/largest');
 await page.getByRole('button',{name:'Run browser action: kagi live import demo/largest https://www.ckcameron.net/assets/kagi-samples/sample-2048.txt',exact:true}).waitFor();
 // Native launcher must create an explicit browser confirmation, not a live
 // request. Never approve the command in CI.
 await send('kagi-demo up');
 await page.getByRole('button',{name:'Run browser action: kagi live start',exact:true}).waitFor();


 await send('cd ~/Activism/"CommonWealth Collective"','Community platform and founding work');
 await send('cd ~/"Services Offered"','Available for commissioned consulting and engineering engagements');
 await send('cd ~/"Services Offered"/"Enterprise cloud and systems architecture"','Reliability, disaster recovery, security and cost tradeoffs');
 await send('clear','Read: cat README.txt');
 // Empty native terminal rows have a genuine CSS line box, but innerText
 // omits an empty div. Measure actual rendered blank rows and vertical gap
 // in terminal-local coordinates: projected 3-D cube AABBs can overlap in Y.
 const spacing=await log.evaluate(el=>{const rows=[...el.querySelectorAll('.pt-native-row')];const end=rows.findLastIndex(r=>r.textContent.trim().endsWith('Reliability, disaster recovery, security and cost tradeoffs'));const start=rows.findIndex((r,i)=>i>end&&r.textContent.startsWith('Read: cat README.txt'));if(end<0||start<=end)return null;const before=rows[end],after=rows[start];if(before.offsetParent!==after.offsetParent)return null;return {blank:rows.slice(end+1,start).map(r=>({text:r.textContent.trim(),height:r.offsetHeight,visible:r.getClientRects().length>0})),gap:after.offsetTop-before.offsetTop-before.offsetHeight,rowHeight:before.offsetHeight};});
 assert.ok(spacing&&spacing.blank.length>=1&&spacing.blank.every(row=>row.text===''&&row.height>0&&row.visible)&&spacing.gap>=0.9*spacing.rowHeight,JSON.stringify(spacing));
 assert.doesNotMatch(await log.innerText(),/Public site:/);
 await send('cd ~/\"CK Cameron\"');
 await send("find . -mindepth 1 -maxdepth 1 -type d | sort",'^./Calendar$');
 assert.match(await log.innerText(),/\.\/Blog\n\.\/Calendar/);
 await send("MANPAGER=cat man portfolio | head -n 18",'PORTFOLIO');
 await send('cd /home/ckguest/Career/"GrayMatter Robotics"','Sr. Staff Engineer · Engineering and corporate infrastructure leadership');
 await send('clear','Sr. Staff Engineer · Engineering and corporate infrastructure leadership');
 await send('pwd','/home/ckguest/Career/GrayMatter Robotics');
 await send('cd ~');
 await send('git --version','git version 2\\.49\\.1');
 await send('cd ~/kagi-object-store');await ready();
 // The visible prompt, not only `git branch` output, must show the real branch.
 await page.waitForFunction(()=>{const caret=document.querySelector('.pt-native-row .pt-native-caret');const row=caret?.closest('.pt-native-row')?.previousElementSibling;return row?.textContent.includes('main')&&row.textContent.includes('kagi-object-store')},{},{timeout:60000});
 await send('vcs_info; print -r -- "$vcs_info_msg_0_"','main');
 assert.doesNotMatch(await log.innerText(),/prompt_vcs:\d+:.*function.*not found/i);
 const repos=JSON.parse(require('node:fs').readFileSync(require('node:path').resolve(__dirname,'../scripts/zsh/repositories.json'),'utf8')).repositories;
 for(const repo of repos){
  await send('cd ~/'+repo.name+' && git rev-parse HEAD',repo.revision);
  await send('git status --porcelain >/tmp/repo-status && test ! -s /tmp/repo-status && echo REPO_CLEAN_'+repo.name.replace(/[^A-Za-z0-9]/g,'_'),'REPO_CLEAN_'+repo.name.replace(/[^A-Za-z0-9]/g,'_'));
  await send('git --no-pager log -1 --format=%H',repo.revision);
  await send('git ls-files --sparse | head -n 1 | grep -q . && echo TRACKED_'+repo.name.replace(/[^A-Za-z0-9]/g,'_'),'TRACKED_'+repo.name.replace(/[^A-Za-z0-9]/g,'_'));
 }
 await send('git fetch origin || echo REMOTE_DISABLED','REMOTE_DISABLED');
 await send('test ! -e ~/freebsd-src && test ! -e /home/ckguest/repos/freebsd-src && echo EXCLUDED_REPO_ABSENT','EXCLUDED_REPO_ABSENT');
 await send('cd ~/kagi-object-store && test -f src/main.rs && test ! -e fuzz/target && echo KAGI_SOURCE_PRESENT','KAGI_SOURCE_PRESENT');
 await send('cd ~');

 // Native ZLE owns completion and history, not a browser-side history list.
 await send('[[ -o zle ]] && echo NATIVE_ZLE_READY','NATIVE_ZLE_READY$');
 await send('cd ~');await ready();
 await page.keyboard.type('cd proj',{delay:20});await page.waitForFunction(()=>(()=>{const c=document.querySelector('.pt-native-row .pt-native-caret');if(!c)return false;let prefix='';for(let n=c.previousSibling;n;n=n.previousSibling)prefix=n.textContent+prefix;return prefix.trimEnd().endsWith('cd proj')})(),{},{timeout:60000});
 await page.keyboard.press('Tab');await page.waitForFunction(()=>(()=>{const c=document.querySelector('.pt-native-row .pt-native-caret');if(!c)return false;let prefix='';for(let n=c.previousSibling;n;n=n.previousSibling)prefix=n.textContent+prefix;return /cd projects\/?$/.test(prefix.trimEnd())})(),{},{timeout:60000});
 await page.keyboard.press('Enter');
 await send('pwd','/home/ckguest/projects$');
 // A build-time completion index must not freeze live filename completion.
 await send("printf 'DYNAMIC_COMPLETION_OK\\n' > fresh-completion-proof.txt");await ready();
 await page.keyboard.type('cat fresh-completion-pro',{delay:15});await page.keyboard.press('Tab');
 await page.waitForFunction(()=>{const c=document.querySelector('.pt-native-row .pt-native-caret');if(!c)return false;let prefix='';for(let n=c.previousSibling;n;n=n.previousSibling)prefix=n.textContent+prefix;return prefix.trimEnd().endsWith('cat fresh-completion-proof.txt')},{},{timeout:60000});
 await page.keyboard.press('Enter');await log.locator('.pt-native-row').filter({hasText:/^DYNAMIC_COMPLETION_OK$/}).last().waitFor({timeout:60000});
 await send('echo NATIVE_HISTORY_MARKER','NATIVE_HISTORY_MARKER$');
 const count=await log.locator('.pt-native-row').filter({hasText:/^NATIVE_HISTORY_MARKER$/}).count();
 await ready();await page.keyboard.press('ArrowUp');await page.waitForFunction(()=>(()=>{const c=document.querySelector('.pt-native-row .pt-native-caret');if(!c)return false;let prefix='';for(let n=c.previousSibling;n;n=n.previousSibling)prefix=n.textContent+prefix;return prefix.trimEnd().endsWith('echo NATIVE_HISTORY_MARKER')})(),{},{timeout:60000});
 await page.keyboard.press('Enter');
 await page.waitForFunction(n=>Array.from(document.querySelectorAll('.pt-native-row')).filter(el=>el.textContent==='NATIVE_HISTORY_MARKER').length>n,count,{timeout:25000});
 await send('open about');await page.getByRole('link',{name:'Open about ↗'}).waitFor();
 await send('cats');await log.getByText('The Cattywampas',{exact:true}).waitFor();await send('cat ~/.cats/byte.svg');await page.locator('.pt-cat-caption').filter({hasText:'Ayka'}).last().waitFor();
 await send('kagi sim start');await page.getByRole('button',{name:'Run browser action: kagi sim start',exact:true}).click();
 await page.waitForFunction(()=>document.querySelector('#portfolio-terminal-log').textContent.includes('SIMULATION ONLY'));
 await send('inspect');await ready();
 const approveInspect=page.getByRole('button',{name:'Run browser action: inspect',exact:true});
 await approveInspect.waitFor();await approveInspect.scrollIntoViewIfNeeded();
 // The transparent cube carrier must never intercept the visible center of
 // a projected confirmation. Verify actual hit testing, not a synthetic click.
 const point=await approveInspect.evaluate(el=>{const r=el.getBoundingClientRect(),x=(r.left+r.right)/2,y=(r.top+r.bottom)/2;return {x,y,hit:el.contains(document.elementFromPoint(x,y))}});
 assert.equal(point.hit,true,'actual consent button center is hit-testable after native scrollback');
 const inspectResponse=page.waitForResponse(r=>r.url()===origin+'/api/inspect'&&r.request().method()==='GET').catch(e=>({error:e.message}));
 await page.mouse.click(point.x,point.y);
 try{await page.waitForFunction(()=>document.querySelector('#portfolio-terminal-log').textContent.includes('Public-facing connection IP (CloudFront edge): 203.0.113.7'));const response=await inspectResponse;assert.equal(response.error,undefined);assert.equal(response.status(),200);}catch(e){console.log('Inspect approval state:',await approveInspect.count()?await approveInspect.isDisabled():'removed','Recent terminal output:',(await log.innerText()).slice(-5000));throw e;}
 await send('sudo');await page.locator('.pt-prank:not([hidden])').waitFor();assert.equal(await page.getByRole('button',{name:'Run browser action: sudo',exact:true}).count(),0);assert.equal(await page.locator('.pt-prank a, .pt-prank audio, .pt-prank iframe, dialog.pt-sudo').count(),0);await page.getByRole('button',{name:'Close',exact:true}).click();assert.equal(await page.locator('.pt-prank').isVisible(),false);assert.equal(await page.locator('#portfolio-command').evaluate(e=>e===document.activeElement),true);
 await send('echo ephemeral > ~/ephemeral.txt; cat ~/ephemeral.txt','ephemeral$');
 await send('cd ~ && clear','CK Cameron subdirectories:');await motd();assert.ok(!(await log.innerText()).includes('ephemeral >'));
 await send('test -f ~/ephemeral.txt && echo CLEAR_PRESERVES_STATE','CLEAR_PRESERVES_STATE');
 await ready();await page.keyboard.press('Control+l');
 // Home subdirectory listing was already visible before Ctrl-L. Require the prior marker
 // to disappear as well as the new native MOTD and prompt before asserting.
 await page.waitForFunction(()=>{const text=document.querySelector('#portfolio-terminal-log').textContent;return text.includes('CK Cameron subdirectories:')&&!text.includes('CLEAR_PRESERVES_STATE')},{},{timeout:60000});await motd();assert.ok(!(await log.innerText()).includes('CLEAR_PRESERVES_STATE'));
 await send('test -f ~/ephemeral.txt && echo CTRL_L_PRESERVES_STATE','CTRL_L_PRESERVES_STATE');
 await send('cd /home/ckguest/Career/"GrayMatter Robotics"','Sr. Staff Engineer · Engineering and corporate infrastructure leadership');
 await send('clear','Sr. Staff Engineer · Engineering and corporate infrastructure leadership');
 await page.getByRole('button',{name:'Site map / guest files'}).click();const map=page.locator('#site-map-drawer');
 const careerNode=map.locator('details.map-directory').filter({has:page.getByText('Career/',{exact:true})}).first();
 await careerNode.locator('summary').first().click();await careerNode.getByRole('button',{name:'Go to directory'}).first().click();
 await page.waitForURL(url=>url.hash.startsWith('#dir='));await map.waitFor({state:'hidden'});
 await page.goBack();await page.waitForURL('**/career-graymatter.html');await log.getByText(/Sr. Staff Engineer · Engineering and corporate infrastructure leadership/).waitFor();await ready();
 await send('pwd','/home/ckguest/Career/GrayMatter Robotics');
 await send('test -f ~/ephemeral.txt && echo DRAWER_BACK_PRESERVED','DRAWER_BACK_PRESERVED');
 await send('cd ~');

 // Face navigation and a real deep-link must not recreate the native VM.
 await page.locator('.cube-select[data-face-target=personal]').click();
 await page.waitForURL('**/about.html');await page.waitForFunction(()=>document.querySelector('#portfolio-cube').dataset.activeFace==='personal');await page.locator('.cube-select[data-face-target=profile]').click();
 await page.waitForURL('**/index.html');
 const profileMenu=page.getByRole('button',{name:'Show CK Cameron pages'});if(await profileMenu.getAttribute('aria-expanded')!=='true')await profileMenu.press('Enter');
 await page.locator('#nav-menu-profile').getByRole('link',{name:'Calendar',exact:true}).click();
 await page.waitForURL('**/profile.html#profile-calendar');
 await log.getByText('No verified public personal calendar configured.',{exact:true}).waitFor();
 await send('pwd','/home/ckguest/CK Cameron/Calendar');
 await send('calendar 2024-02-29','CK Cameron / Calendar — February 2024');
 await send('calendar next','CK Cameron / Calendar — March 2024');
 await send('calendar prev','Selected: 2024-02-29');await send('clear','CK Cameron / Calendar — February 2024');await ready();
 assert.match(await log.innerText(),/Selected: 2024-02-29/);
 await page.locator('.cube-select[data-face-target=profile]').click();await page.waitForURL('**/index.html');
 await send('if [[ -f ~/ephemeral.txt ]]; then echo PERSISTED_ACROSS_FACES; fi','PERSISTED_ACROSS_FACES$');
 await page.getByRole('button',{name:'Stop Zsh'}).click();await page.getByText('ZSH / DISCONNECTED',{exact:true}).waitFor();
 await boot();await send('if [[ -e ~/ephemeral.txt ]]; then echo FAILED_PERSIST; else echo RAM_CLEAN; fi','RAM_CLEAN$');
 await send('exit');await page.getByText('ZSH / DISCONNECTED',{exact:true}).waitFor();assert.equal(await page.locator('#portfolio-command').isVisible(),false);assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
 console.log('Verified real Zsh, non-root, native commands, loopback-only, constrained bridges, restart and exit.');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1)});
