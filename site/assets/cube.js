/* Whole-site cube: each geometric face contains real content and stays mounted.
 * Detail navigation is same-origin, using the static deep link as fallback.
 * There is exactly one native guest terminal, retained while faces rotate. */
(() => {
  'use strict';
  const hub=document.querySelector('.cube-hub');
  if(!hub)return;
  const cube=hub.querySelector('#portfolio-cube'),scene=hub.querySelector('.cube-scene');
  const controls=Array.from(hub.querySelectorAll('.cube-select'));
  const faces=Array.from(cube.querySelectorAll('.cube-face'));
  const status=hub.querySelector('#cube-status'),keys=controls.map(x=>x.dataset.faceTarget);
  const faceMap=new Map(faces.map(face=>[face.dataset.face,face]));
  const base=new URL('./',location.href);
  let navigation=0,request=null;
  const nativePrimary=new URL(location.href).searchParams.get('view')!=='page';
  const terminal=hub.querySelector('#portfolio-terminal');
  const wrapper=terminal?.closest('.cube-terminal-slot');
  const roots={profile:'CK Cameron',software:'Development',career:'Career',community:'Activism',personal:'Personal',home:'Services Offered'};
  const prefix='/home/ckguest';
  let pending=null,nativeTree=null,lastNativePath=null,guestState='idle',guestAttempted=false;
  // A failed guest must not swallow ordinary navigation. Preserve real shell
  // sessions when possible; expose an explicit document link while queued.
  const feedback=document.createElement('p');feedback.className='cube-nav-feedback';feedback.hidden=true;feedback.setAttribute('role','status');
  hub.querySelector('.cube-controls').after(feedback);
  const publicDocument=url=>{const target=new URL(url.href);target.searchParams.set('view','page');return target;};
  function navFeedback(message='',url=null){
    feedback.replaceChildren(document.createTextNode(message));feedback.hidden=!message;
    if(url){const link=document.createElement('a');link.href=publicDocument(url).href;link.target='_blank';link.rel='noopener noreferrer';link.textContent='Open page without Zsh ↗';feedback.append(document.createTextNode(' '),link);}
  }
  document.addEventListener('portfolio:guest-state',event=>{
    guestState=event.detail;if(guestState==='booting')guestAttempted=true;
    if(guestState==='idle'&&guestAttempted&&pending){navFeedback('Zsh stopped or failed to start.',pending.url);pending=null;}
  });
  const localeAPI=window.PortfolioLocale;
  const carryLocale=(url,{push=true}={})=>{if(push&&!url.searchParams.has('lang')&&(localeAPI?.current()||'en')!=='en')url.searchParams.set('lang',localeAPI.current());return url;};
  const allowedPath=p=>typeof p==='string'&&p.length<=480&&(p===prefix||p.startsWith(prefix+'/'))&&!/[\x00-\x1f\x7f]/.test(p)&&!p.split('/').some(x=>x==='.'||x==='..');
  const treeLoading=nativePrimary?fetch(new URL('assets/guest-tree.json',base),{credentials:'omit',redirect:'error'}).then(async r=>{
    if(!r.ok)throw Error('Filesystem index unavailable');const raw=await r.text();
    if(raw.length>2000000)throw Error('Filesystem index too large');const data=JSON.parse(raw);
    if(data.version!==1||!data.nodes||!data.routes)throw Error('Filesystem index invalid');
    nativeTree=data;
    terminal.nativeLinks=Array.isArray(data.links)?data.links.filter(x=>Array.isArray(x)&&x.length===3&&x.every(v=>typeof v==='string')&&/^https:\/\/[^\s]+$|^mailto:[^\s]+$/.test(x[1])):[];
    return data;
  }).catch(()=>null):Promise.resolve(null);
  function nativeFace(path){if(path===prefix+'/repos'||path.startsWith(prefix+'/repos/'))return 'software';return Object.keys(roots).find(k=>path===prefix+'/'+roots[k]||path.startsWith(prefix+'/'+roots[k]+'/'))||'profile';}
  function displayNative(path,url,push=false){
    const face=nativeFace(path),slot=faceMap.get(face).querySelector('.cube-terminal-slot');
    const focused=terminal.contains(document.activeElement);
    if(terminal.closest('.cube-terminal-slot')!==slot){
      const current=terminal.closest('.cube-terminal-slot');
      if(current!==slot){slot.append(...current.children);current.hidden=true;}
    }
    slot.hidden=false;select(face);
    terminal.dispatchEvent(new Event('portfolio:visible'));
    const accessible=new URL(path===prefix||path===prefix+'/CK Cameron'?'profile.html':url.href,base);accessible.searchParams.set('view','page');
    const language=localeAPI?.parse(url.href)||'en';if(language!=='en')accessible.searchParams.set('lang',language);
    terminal.querySelector('.pt-profile-link').href=accessible.href;
    if(push&&url.href!==location.href)history.pushState({},'',url.href);
    void localeAPI?.activate(localeAPI.parse(url.href));
    if(focused)terminal.querySelector('textarea:not([disabled])')?.focus({preventScroll:true});
  }
  function nativeURL(path){
    const entry=Object.entries(nativeTree.routes).find(([k,v])=>v===path);
    return carryLocale(new URL(entry?.[0]||(path===prefix?'index.html':'index.html#dir='+encodeURIComponent(path)),base));
  }
  async function nativeNavigate(url,{push=true}={}){
    carryLocale(url,{push});
    const selected=route(url);if(!selected)return false;
    const launch=++navigation;
    if(push)navFeedback('Opening '+roots[selected.face]+'…',url);
    if(guestState==='idle'&&guestAttempted){if(push)location.assign(publicDocument(url).href);return false;}
    const data=await treeLoading;
    if(launch!==navigation)return false;
    if(!data){navFeedback('Navigation index unavailable.',url);if(push&&guestState!=='ready')location.assign(publicDocument(url).href);return false;}
    let path;
    if(url.hash.startsWith('#dir=')){try{path=decodeURIComponent(url.hash.slice(5));}catch(_){return false;}}
    else path=(url.hash.startsWith('#face=')?null:data.routes[filename(url)+url.hash])||prefix+'/'+roots[selected.face];
    if(!allowedPath(path)||!Object.hasOwn(data.nodes,path)){navFeedback('Directory unavailable in this guest.',url);return false;}
    pending={path,url,push,language:localeAPI?.parse(url.href)||'en'};
    if(!terminal.requestNativeDirectory?.(path,localeAPI?.parse(url.href)||'en')){pending=null;navFeedback('Zsh navigation unavailable.',url);if(push&&guestState!=='ready')location.assign(publicDocument(url).href);return false;}return true;
  }
  if(nativePrimary){
    hub.classList.add('terminal-primary');for(const panel of hub.querySelectorAll('.cube-overview,.cube-detail,.cube-back'))panel.hidden=true;wrapper.hidden=false;
    terminal.addEventListener('portfolio:cwd',event=>{
      const path=event.detail;if(!nativeTree||!allowedPath(path)||!Object.hasOwn(nativeTree.nodes,path))return;
      if(pending&&path===pending.path&&(!terminal.dataset.guestLanguage||terminal.dataset.guestLanguage===pending.language)){const next=pending;pending=null;navFeedback();displayNative(path,next.url,next.push);}
      else if(!pending)displayNative(path,nativeURL(path),lastNativePath!==null&&path!==lastNativePath);
      lastNativePath=path;
    });
    hub.addEventListener('portfolio:navigate',event=>{
      if(nativeTree&&allowedPath(event.detail)&&Object.hasOwn(nativeTree.nodes,event.detail))void nativeNavigate(new URL('index.html#dir='+encodeURIComponent(event.detail),base));
    });
  }
  const filename=url=>url.pathname.split('/').at(-1)||'index.html';
  function route(url){
    const page=filename(url),hash=url.hash;
    if(url.origin!==location.origin||!url.pathname.startsWith(base.pathname)||!/^[a-z0-9-]+\.html$/.test(page))return null;
    const key=hash.startsWith('#face=')?hash.slice(6):null;
    if(page==='index.html'&&key==='calendar')return {face:'profile',page:'calendar.html',anchor:''};
    if(page==='index.html'&&keys.includes(key))return {face:key,page:null,anchor:''};
    if(page==='index.html')return {face:'profile',page:hash.startsWith('#profile-')?'profile.html':null,anchor:hash};
    if(page==='profile.html'||page==='blog.html')return {face:'profile',page,anchor:hash};
    if(page==='terminal.html')return {face:'profile',page:null,anchor:hash};
    if(page==='services.html')return {face:'home',page:null,anchor:hash};
    if(page==='calendar.html')return {face:'profile',page,anchor:hash};
    if(page==='about.html')return {face:'personal',page:null,anchor:hash};
    if(['personal-interests.html','personal-cats.html'].includes(page))return {face:'personal',page,anchor:hash};
    if(page==='privacy.html')return {face:'profile',page,anchor:hash};
    if(page==='advocacy.html')return {face:'community',page:null,anchor:hash};
    if(page==='commonwealth.html')return {face:'community',page,anchor:hash};
    if(page==='software.html')return {face:'software',page:null,anchor:hash};
    if(page==='career.html')return {face:'career',page:null,anchor:hash};
    if(/^software(?:-[a-z0-9-]+)?\.html$/.test(page)&&!['software-repositories.html','software-linuxulator.html'].includes(page))return {face:'software',page,anchor:hash};
    if(/^(career(?:-[a-z0-9-]+)?|case-[a-z0-9-]+|leadership|education|achievements|skills|services)\.html$/.test(page))return {face:'career',page,anchor:hash};
    return null;
  }
  function select(key,focus=false){
    const index=keys.indexOf(key);if(index<0)return;
    const previous=faceMap.get(cube.dataset.activeFace);
    if(previous&&previous.dataset.face!==key&&previous.contains(document.activeElement))controls[index].focus();
    cube.dataset.activeFace=key;
    for(const face of faces){
      const active=face.dataset.face===key;face.inert=!active;
      if(active)face.removeAttribute('aria-hidden');else face.setAttribute('aria-hidden','true');
    }
    for(const control of controls)control.setAttribute('aria-current',String(control.dataset.faceTarget===key));
    status.textContent='Face '+String(index+1).padStart(2,'0')+' / 06 · '+controls[index].textContent;
    if(focus)controls[index].focus();
  }
  function showOverview(key){
    const face=faceMap.get(key);
    face.querySelector('.cube-overview').hidden=false;
    face.querySelector('.cube-detail').hidden=true;
    face.querySelector('.cube-back').hidden=true;
    select(key);
  }
  function anchorTo(face,hash){
    const scroll=face.querySelector('.cube-face-body');
    if(!hash){scroll.scrollTop=0;return;}
    let id;try{id=decodeURIComponent(hash.slice(1));}catch(_){return;}
    const element=Array.from(face.querySelectorAll('[id]')).find(el=>el.id===id);
    if(element)requestAnimationFrame(()=>element.scrollIntoView({block:'start',behavior:'instant'}));
  }
  function faceURL(key){
    if(nativePrimary)return new URL({home:'services.html',profile:'index.html',software:'software.html',career:'career.html',community:'advocacy.html',personal:'about.html'}[key],base);
    return new URL(key==='home'?'services.html':key==='profile'?'profile.html':'index.html#face='+key,base);
  }
  async function navigate(url,{push=true,focus=false}={}){
    if(nativePrimary)return nativeNavigate(url,{push,focus});
    carryLocale(url,{push});void localeAPI?.activate(localeAPI.parse(url.href));
    url.searchParams.set('view','page');
    const target=route(url);if(!target)return false;
    const launch=++navigation;request?.abort();request=null;
    const face=faceMap.get(target.face);
    if(!target.page){
      showOverview(target.face);
      anchorTo(face,target.anchor);
      if(push)history.pushState({},'',url.href);
      document.title='CK Cameron Media, LLC';
      if(focus)controls[keys.indexOf(target.face)].focus();
      return true;
    }
    select(target.face,focus);
    const panel=face.querySelector('.cube-detail');
    const back=face.querySelector('.cube-back');
    const overview=face.querySelector('.cube-overview');
    try{
      if(panel.dataset.page!==target.page){
        request=new AbortController();
        const response=await fetch(new URL(target.page,base),{credentials:'same-origin',signal:request.signal,redirect:'error'});
        if(!response.ok||new URL(response.url).origin!==location.origin)throw Error('Detail unavailable');
        const doc=new DOMParser().parseFromString(await response.text(),'text/html');
        const source=Array.from(doc.querySelectorAll('.cube-detail')).find(el=>el.dataset.page===target.page);
        if(!source||source.querySelector('script,iframe,object,embed,base,meta,link'))throw Error('Detail unavailable');
        if(launch!==navigation)return false;
        // Public same-origin static HTML, never dynamically loaded scripts.
        const children=Array.from(source.children).map(el=>document.importNode(el,true));
        panel.replaceChildren(...children);panel.dataset.page=target.page;
        document.title=doc.title;
      }else{
        document.title='CK Cameron Media, LLC | '+(panel.querySelector('h1,h2')?.textContent||target.face);
      }
      if(launch!==navigation)return false;
      overview.hidden=true;panel.hidden=false;back.hidden=false;
      if(push)history.pushState({},'',url.href);
      anchorTo(face,target.anchor);
      return true;
    }catch(error){
      if(launch!==navigation||error.name==='AbortError')return false;
      // Keep ordinary static page access functional even without fetch.
      location.assign(url.href);return false;
    }
  }
  function selectControl(key,focus=false){if(keys.includes(key))void navigate(faceURL(key),{focus});}
  document.addEventListener('click',event=>{
    const link=event.target.closest('a[href]');
    if(!link||link.getAttribute('href')?.startsWith('#')||event.defaultPrevented||(event.button!=null&&event.button!==0)||event.ctrlKey||event.metaKey||event.altKey||event.shiftKey||link.download||link.target)return;
    if(link.classList.contains('interest-link'))return;
    if(link.dataset.faceTarget&&keys.includes(link.dataset.faceTarget)){
      event.preventDefault();selectControl(link.dataset.faceTarget,true);return;
    }
    // Respect fragment-only links on detail views; rotate only known routes.
    const href=new URL(link.href,location.href);
    if(!route(href))return;
    event.preventDefault();void navigate(href);
  });
  hub.querySelector('.cube-controls').addEventListener('keydown',event=>{
    const navControls=controls;
    let n=navControls.indexOf(document.activeElement);if(n<0)n=keys.indexOf(cube.dataset.activeFace);
    if(event.key==='ArrowRight'||event.key==='ArrowDown')n++;
    else if(event.key==='ArrowLeft'||event.key==='ArrowUp')n--;
    else if(event.key==='Home')n=0;
    else if(event.key==='End')n=navControls.length-1;
    else return;
    event.preventDefault();const next=navControls[(n+navControls.length)%navControls.length];
    selectControl(next.dataset.faceTarget,true);
  });
  let gesture=null;
  scene.addEventListener('pointerdown',event=>{
    if(event.button!==0||event.target.closest('a,button,input,select,textarea')||!event.target.closest('.cube-face-heading'))return;
    gesture={id:event.pointerId,x:event.clientX,y:event.clientY};
    scene.setPointerCapture?.(event.pointerId);
  });
  scene.addEventListener('pointerup',event=>{
    if(gesture?.id!==event.pointerId)return;
    const dx=event.clientX-gesture.x,dy=event.clientY-gesture.y;gesture=null;
    if(Math.abs(dx)>35&&Math.abs(dx)>Math.abs(dy)*1.2){
      const i=keys.indexOf(cube.dataset.activeFace);selectControl(keys[(i+(dx<0?1:-1)+keys.length)%keys.length]);
    }
  });
  scene.addEventListener('pointercancel',()=>{gesture=null;});
  window.addEventListener('portfolio:language-request',event=>{try{const url=new URL(event.detail);if(url.origin===location.origin&&route(url))void navigate(url);}catch(_){}});
  window.addEventListener('popstate',()=>void navigate(new URL(location.href),{push:false}));
  hub.classList.add('cube-ready');select(cube.dataset.activeFace);
  const initial=route(new URL(location.href));
  if(nativePrimary){terminal.dispatchEvent(new Event('portfolio:visible'));if(filename(new URL(location.href))!=='index.html'||location.hash)void navigate(new URL(location.href),{push:false});}
  else if(initial?.page||initial?.face!==cube.dataset.activeFace)void navigate(new URL(location.href),{push:false});
})();
