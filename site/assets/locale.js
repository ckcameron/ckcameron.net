/* Same-origin precomputed public prose translations. Never read or translate
 * native guest output, user input, filesystem names, scripts or code. */
(() => {
 'use strict';
 const catalogBase=new URL('./',document.currentScript.src);
 const allowed=new Set(['en','de','ja','es']);
 const parse=url=>{try{const l=new URL(url,location.href).searchParams.get('lang');return allowed.has(l)?l:'en';}catch(_){return 'en';}};
 let lang=parse(location.href),catalog={},generation=0,scheduled=false,titleState=null,available=true;
 const cache=new Map(),texts=new WeakMap(),attributes=new WeakMap();
 const excluded=element=>!element||!!element.closest('#portfolio-terminal-log,#portfolio-command,#site-map-tree,script,style,pre,code,svg,textarea,[data-portfolio-language],input,select');
 const labelAttrs=['aria-label','alt','title'];
 function translate(original){
  const trimmed=original.trim();
  if(!trimmed||!Object.hasOwn(catalog,trimmed))return original;
  return original.slice(0,original.indexOf(trimmed))+catalog[trimmed]+original.slice(original.indexOf(trimmed)+trimmed.length);
 }
 function walk(){
  scheduled=false;
  const walker=document.createTreeWalker(document.body||document.documentElement,NodeFilter.SHOW_TEXT);
  let n;
  while((n=walker.nextNode())){
   if(excluded(n.parentElement))continue;
   const state=texts.get(n);const original=state&&n.data===state.applied?state.original:n.data;
   const result=translate(original);texts.set(n,{original,applied:result});if(n.data!==result)n.data=result;
  }
  for(const el of document.querySelectorAll('[aria-label],[alt],[title]')){
   if(excluded(el))continue;
   const prev=attributes.get(el)||{};
   for(const a of labelAttrs){
    const current=el.getAttribute(a);if(current===null)continue;
    const state=prev[a];const original=state&&state.applied===current?state.original:current;
    const result=translate(original);prev[a]={original,applied:result};if(result!==current)el.setAttribute(a,result);
   }
   attributes.set(el,prev);
  }
  const titleOriginal=titleState&&document.title===titleState.applied?titleState.original:document.title;
  const titleApplied=translate(titleOriginal);titleState={original:titleOriginal,applied:titleApplied};if(document.title!==titleApplied)document.title=titleApplied;
  document.documentElement.lang=available?lang:'en';
  const note=document.querySelector('[data-locale-status]');
  if(note){if(note.hidden!==available)note.hidden=available;const status=available?'':'Translation unavailable; English interface shown.';if(note.textContent!==status)note.textContent=status;}
  for(const a of document.querySelectorAll('a[data-locale-link]')){const url=new URL(a.href,location.href);if(url.origin===location.origin){if(lang==='en')url.searchParams.delete('lang');else url.searchParams.set('lang',lang);a.href=url.href;}}
  for(const a of document.querySelectorAll('[data-portfolio-language]'))a.setAttribute('aria-current',String(a.dataset.portfolioLanguage===lang));
 }
 function schedule(){if(!scheduled){scheduled=true;requestAnimationFrame(walk);}}
 async function activate(next){
  if(!allowed.has(next))next='en';
  if(next===lang&&((next==='en')||cache.has(next))){catalog=cache.get(next)||{};schedule();return;}
  lang=next;const token=++generation;catalog={};available=true;schedule();
  if(next==='en')return;
  try{
   if(!cache.has(next)){
    const response=await fetch(new URL('locales/'+next+'.json',catalogBase),{credentials:'omit',redirect:'error'});
    if(!response.ok)throw Error('Translation unavailable');
    const raw=await response.text();if(raw.length>1000000)throw Error('Translation exceeds bound');
    const data=JSON.parse(raw);
    if(data.version!==1||data.language!==next||!data.entries||typeof data.entries!=='object'||Object.keys(data.entries).length>6000||!Object.values(data.entries).every(v=>typeof v==='string'&&v.length<=12000))throw Error('Invalid translation catalog');
    cache.set(next,data.entries);
   }
   if(token===generation){catalog=cache.get(next);schedule();}
  }catch(_){if(token===generation){catalog={};available=false;schedule();}}
 }
 window.PortfolioLocale=Object.freeze({current:()=>lang,parse,activate});
 document.addEventListener('click',event=>{
  const link=event.target.closest('[data-portfolio-language]');if(!link||event.button!==0||event.metaKey||event.ctrlKey||event.shiftKey||event.altKey)return;
  const next=link.dataset.portfolioLanguage;if(!allowed.has(next))return;
  event.preventDefault();event.stopPropagation();
  const url=new URL(location.href);url.searchParams.set('lang',next);
  if(document.querySelector('.cube-hub'))window.dispatchEvent(new CustomEvent('portfolio:language-request',{detail:url.href}));
  else{history.replaceState({},'',url.href);void activate(next);}
 },true);
 // Native serial redraws can be frequent; never rescan static page content
 // because of guest output. English mode has no translation work to do.
 new MutationObserver(records=>{
  if(lang!=='en'&&records.some(r=>!excluded(r.target.nodeType===Node.TEXT_NODE?r.target.parentElement:r.target)))schedule();
 }).observe(document.documentElement,{childList:true,subtree:true,characterData:true,attributes:true,attributeFilter:labelAttrs});
 void activate(lang);schedule();
})();
