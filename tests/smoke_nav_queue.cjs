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
 const ready=()=>page.waitForFunction(()=>{const c=document.querySelector('.pt-native-caret');if(!c)return false;let text='';for(let n=c.previousSibling;n;n=n.previousSibling)text=n.textContent+text;return text.trim()==='❯';},{},{timeout:485000});
 const beforeCaret=value=>page.waitForFunction(value=>{const c=document.querySelector('.pt-native-caret');if(!c)return false;let text='';for(let n=c.previousSibling;n;n=n.previousSibling)text=n.textContent+text;return text.trimEnd().endsWith(value);},value,{timeout:60000});
 const face=key=>page.locator(`.cube-select[data-face-target=${key}]`);
 const waitFace=key=>page.waitForFunction(key=>document.querySelector('#portfolio-cube').dataset.activeFace===key,key,{timeout:180000});
 const visit=async key=>{await face(key).click();await waitFace(key);await ready();};
 const loading=page.locator('.pt-guest-loading');
 await loading.waitFor({state:'visible'});assert.match(await loading.innerText(),/Loading Zsh guest/);
 assert.notEqual(await loading.locator('.pt-guest-spinner').evaluate(el=>getComputedStyle(el).animationName),'none');
 // Real early click while guest boots. A visible pending state is useful but
 // may already be resolved on a particularly fast browser.
 await face('career').click();
 assert.match(await page.locator('.cube-nav-feedback').textContent(),/Opening Career|^$/);
 await waitFace('career');await ready();
 await loading.waitFor({state:'hidden'});console.log('Early boot career resolved');
 assert.match(await log.innerText(),/Languages spoken/);
 assert.match(await log.innerText(),/English: Native \| Japanese: Professional and literate \| German: Conversational \| Spanish: Conversational/);
 assert.match(await log.innerText(),/Cloud provider skills: AWS: 5\/5,  GCP: 4\/5,  Azure: 3.5\/5/);
 assert.match(await log.innerText(),/Object and distributed storage \| Data informatics and encoding/);
 assert.doesNotMatch(await log.innerText(),/AWS S3, Redshift, EC2, RDS/);
 assert.match(await log.innerText(),/Bachelor of Arts, Sociology/);
 assert.doesNotMatch(await log.innerText(),/Sociology taught me to understand/);
 const careerMenu=page.getByRole('button',{name:'Show Career pages'});
 if(await careerMenu.getAttribute('aria-expanded')!=='true')await careerMenu.click();
 await page.locator('#nav-menu-career').getByRole('link',{name:'Leadership and Accomplishments',exact:true}).click();
 await page.waitForURL('**/achievements.html',{timeout:90000});
 await page.waitForFunction(()=>document.querySelector('#portfolio-terminal-log').textContent.includes('Selected major accomplishments'),{},{timeout:90000});
 await ready();await visit('career');

 const command=async(line,result)=>{await ready();await input.fill(line);await beforeCaret(line);await input.press('Enter');await log.locator('.pt-native-row').filter({hasText:new RegExp('^'+result+'$')}).last().waitFor({timeout:60000});await ready();};
 await command('stty size','34 160');await command('date +%z','\\+0545');
 assert.ok(await log.evaluate(el=>el.clientHeight>=34*parseFloat(getComputedStyle(el.querySelector('.pt-native-row')).lineHeight)),'34 visible terminal rows');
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
 const dimensions=async label=>{await command('stty size','34 160');const d=await log.evaluate(el=>({height:el.clientHeight,rowHeight:parseFloat(getComputedStyle(el.querySelector('.pt-native-row')).lineHeight)}));assert.ok(d.height>=34*d.rowHeight&&d.height<37*d.rowHeight,label+' must expose the compact 34-row terminal viewport: '+JSON.stringify(d));};
 await dimensions('calendar');
 for(const key of ['home','software','career','community','personal','profile']){await visit(key);await dimensions(key);}
 // Real locale switch shares the same draft-safe native directory queue.
 await visit('software');await input.fill('echo LOCALE_DRAFT_UNSUBMITTED');await beforeCaret('echo LOCALE_DRAFT_UNSUBMITTED');
 await page.locator('[data-portfolio-language=de]').click();
 await page.waitForFunction(()=>document.querySelector('.pt-navigation-status')?.textContent.includes('your input is preserved'),{},{timeout:60000});
 assert.equal(await page.locator('#portfolio-terminal').getAttribute('data-guest-language'),'en');
 await beforeCaret('echo LOCALE_DRAFT_UNSUBMITTED');await input.focus();await page.keyboard.press('Control+u');
 await page.waitForFunction(()=>document.querySelector('#portfolio-terminal').dataset.guestLanguage==='de'&&document.querySelector('#portfolio-terminal-log').textContent.includes('Meine technischen Interessen'),{},{timeout:90000});await ready();
 assert.match(page.url(),/lang=de/);
 await page.locator('[data-portfolio-language=ja]').click();
 await page.waitForFunction(()=>document.querySelector('#portfolio-terminal').dataset.guestLanguage==='ja'&&document.querySelector('#portfolio-terminal-log').textContent.includes('分散ストレージ'),{},{timeout:90000});await ready();
 await command('echo LOCALE_NATIVE_RAW','LOCALE_NATIVE_RAW');assert.match(page.url(),/lang=ja/);
 await page.locator('[data-portfolio-language=es]').click();
 await page.waitForFunction(()=>document.querySelector('#portfolio-terminal').dataset.guestLanguage==='es'&&document.querySelector('#portfolio-terminal-log').textContent.includes('Mis intereses de ingeniería'),{},{timeout:90000});await ready();
 await visit('career');assert.match(page.url(),/lang=es/);assert.equal(await log.getAttribute('lang'),'es');
 await page.locator('[data-portfolio-language=en]').click();
 await page.waitForFunction(()=>document.querySelector('#portfolio-terminal').dataset.guestLanguage==='en'&&document.querySelector('#portfolio-terminal-log').textContent.includes('Professional experience'),{},{timeout:90000});await ready();
 await dimensions('career English restored');console.log('Verified all three actual guest locales, preserved typed draft, native command and same session locale navigation');
 // Stopping Zsh cannot make the tab buttons inert.
 await page.getByRole('button',{name:'Stop Zsh',exact:true}).click();
 await page.getByRole('button',{name:'Start Zsh',exact:true}).waitFor();
 await face('personal').click();await page.waitForURL('**/about.html?view=page');
 await waitFace('personal');assert.equal(await page.locator('.terminal-primary').count(),0);
 assert.deepEqual(errors,[]);console.log('Verified early boot, arrows, Ctrl-L, draft preservation, busy latest intent, calendar and all six native faces');
 }catch(e){console.error('Navigation failure',e);throw e;}finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1)});
