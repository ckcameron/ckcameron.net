/* Actual browser + native guest navigation queue regression. No remote demo. */
const assert=require('node:assert/strict');
let pw;try{pw=require('playwright');}catch(_){pw=require('playwright-core');}
const url=process.env.TEST_PORTFOLIO_URL||'http://127.0.0.1:8912/index.html';
(async()=>{
 const launch={headless:true};if(process.env.CHROMIUM_EXECUTABLE)launch.executablePath=process.env.CHROMIUM_EXECUTABLE;
 if(process.env.CHROMIUM_NO_SANDBOX==='1')launch.args=['--no-sandbox','--disable-dev-shm-usage','--single-process'];
 const browser=await pw.chromium.launch(launch);
 try{
 const page=await browser.newPage({viewport:{width:1100,height:900},timezoneId:'Asia/Kathmandu'}),errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.goto(url,{waitUntil:'domcontentloaded'});
 const input=page.locator('#portfolio-command'),log=page.locator('#portfolio-terminal-log'),status=page.locator('.pt-navigation-status');
 const ready=()=>page.waitForFunction(()=>{const c=document.querySelector('.pt-native-caret');if(!c)return false;let text='';for(let n=c.previousSibling;n;n=n.previousSibling)text=n.textContent+text;return text.trim()==='❯';},{},{timeout:180000});
 const beforeCaret=value=>page.waitForFunction(value=>{const c=document.querySelector('.pt-native-caret');if(!c)return false;let text='';for(let n=c.previousSibling;n;n=n.previousSibling)text=n.textContent+text;return text.trimEnd().endsWith(value);},value,{timeout:60000});
 const face=key=>page.locator(`.cube-select[data-face-target=${key}]`);
 const waitFace=key=>page.waitForFunction(key=>document.querySelector('#portfolio-cube').dataset.activeFace===key,key,{timeout:180000});
 const visit=async key=>{await face(key).click();await waitFace(key);await ready();};
 const loading=page.locator('.pt-guest-loading');
 await loading.waitFor({state:'visible'});assert.match(await loading.innerText(),/Loading Zsh guest/);
 assert.notEqual(await loading.locator('.pt-guest-spinner').evaluate(el=>getComputedStyle(el).animationName),'none');
 // Real early click while guest boots. A visible pending state is useful but
 // may already be resolved on a particularly fast browser.
 await visit('career');
 await loading.waitFor({state:'hidden'});console.log('Early boot career resolved');
 const command=async(line,result)=>{await ready();await input.fill(line);await beforeCaret(line);await input.press('Enter');await log.locator('.pt-native-row').filter({hasText:new RegExp('^'+result+'$')}).last().waitFor({timeout:60000});await ready();};
 await command('stty size','33 160');await command('date +%z','\\+0545');
 assert.ok(await log.evaluate(el=>el.clientHeight>=33*parseFloat(getComputedStyle(el.querySelector('.pt-native-row')).lineHeight)),'33 visible terminal rows');
 // Empty editing keys must never poison directory navigation.
 await input.focus();await page.keyboard.press('ArrowLeft');await page.keyboard.press('ArrowRight');await visit('personal');
 await input.focus();await page.keyboard.press('Control+l');await visit('software');
 // A queued tab must preserve a genuine unfinished native line, not run it.
 await input.fill('echo MUST_NOT_RUN_BEFORE_ENTER');await beforeCaret('echo MUST_NOT_RUN_BEFORE_ENTER');
 await face('community').click();await page.waitForFunction(()=>document.querySelector('.pt-navigation-status')?.textContent.includes('your input is preserved'),{},{timeout:60000});
 assert.equal(await page.locator('#portfolio-cube').getAttribute('data-active-face'),'software');
 await beforeCaret('echo MUST_NOT_RUN_BEFORE_ENTER');
 assert.equal(await log.locator('.pt-native-row').filter({hasText:/^MUST_NOT_RUN_BEFORE_ENTER$/}).count(),0);
 await input.focus();await page.keyboard.press('Control+u');await waitFace('community');await ready();
 // Busy foreground program must complete first; latest rapid request wins.
 await input.fill('sleep 3; echo BUSY_DONE > ~/nav-busy');await beforeCaret('sleep 3; echo BUSY_DONE > ~/nav-busy');await input.press('Enter');
 await face('home').click();await face('profile').click();
 await waitFace('profile');await ready();
 await command('cat ~/nav-busy','BUSY_DONE');
 // Primary cube navigation must stay a genuine shell; calendar submenu runs
 // the actual native directory renderer, without a separate pseudo page.
 const menu=page.getByRole('button',{name:'Show CK Cameron pages'});if(await menu.getAttribute('aria-expanded')!=='true')await menu.click();
 await page.locator('#nav-menu-profile').getByRole('link',{name:'Calendar',exact:true}).click();
 await page.waitForURL('**/profile.html#profile-calendar',{timeout:180000});await log.getByText(/CK Cameron \/ Calendar/).first().waitFor();await ready();
 assert.match(await log.innerText(),/Pacific Time \(America\/Los_Angeles\)/);assert.equal(await log.locator('.pt-native-row').filter({hasText:/^usage:$/}).last().evaluate(row=>row.previousElementSibling?.classList.contains('pt-native-row')&&row.previousElementSibling.textContent.trim()===''&&row.nextElementSibling?.textContent.startsWith('calendar YYYY-MM')),true,'usage is preceded by a real empty native row');
 const dimensions=async label=>{await command('stty size','33 160');const d=await log.evaluate(el=>({height:el.clientHeight,rowHeight:parseFloat(getComputedStyle(el.querySelector('.pt-native-row')).lineHeight)}));assert.ok(d.height>=33*d.rowHeight&&d.height<36*d.rowHeight,label+' must expose the compact 33-row terminal viewport: '+JSON.stringify(d));};
 await dimensions('calendar');
 for(const key of ['home','software','career','community','personal','profile']){await visit(key);await dimensions(key);}
 assert.deepEqual(errors,[]);console.log('Verified early boot, arrows, Ctrl-L, draft preservation, busy latest intent, calendar and all six native faces');
 }catch(e){console.error('Navigation failure',e);throw e;}finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1)});
