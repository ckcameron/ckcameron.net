/* Public navigation disclosure and exact shipped, read-only filesystem tree.
 * Tree nodes are loaded from a hash-pinned guest image index; no visitor state,
 * shell injection, remote requests or tracking. */
(()=>{
 'use strict';
 const hub=document.querySelector('.cube-hub'),drawer=document.querySelector('#site-map-drawer'),toggle=document.querySelector('#site-map-toggle');
 if(!hub||!drawer||!toggle)return;
 const tree=document.querySelector('#site-map-tree'),feedback=document.querySelector('#site-map-feedback'),closeButton=document.querySelector('#site-map-close');
 const navItems=[...hub.querySelectorAll('.cube-nav-item')];
 const fine=matchMedia('(hover:hover) and (pointer:fine)');
 const reduced=matchMedia('(prefers-reduced-motion:reduce)');
 const make=(tag,cls,text)=>{const el=document.createElement(tag);if(cls)el.className=cls;if(text!==undefined)el.textContent=text;return el;};
 function menu(item,open){const btn=item.querySelector('.cube-menu-toggle'),panel=item.querySelector('.cube-dropdown');btn.setAttribute('aria-expanded',String(open));panel.hidden=!open;}
 function closeMenus(except){for(const item of navItems)if(item!==except)menu(item,false);}
 for(const item of navItems){
  const btn=item.querySelector('.cube-menu-toggle');
  item.addEventListener('pointerenter',()=>{if(fine.matches){closeMenus(item);menu(item,true);}});
  item.addEventListener('pointerleave',()=>{if(fine.matches&&!item.querySelector('.cube-dropdown').contains(document.activeElement))menu(item,false);});
  btn.addEventListener('click',event=>{
   const open=btn.getAttribute('aria-expanded')!=='true';closeMenus(item);menu(item,open);
   // Touch activation need not move focus. Safari may blur a focused link
   // before delivering the tap on another link, with relatedTarget=null.
   if(open&&event.detail===0)item.querySelector('.cube-dropdown a')?.focus({preventScroll:true});
  });
  item.addEventListener('focusout',e=>{
   // A null destination is not proof that focus left the menu. Outside
   // clicks, Escape, and explicit navigation close it independently.
   if(e.relatedTarget&&!item.contains(e.relatedTarget))menu(item,false);
  });
  item.addEventListener('keydown',e=>{if(e.key==='Escape'){e.preventDefault();menu(item,false);btn.focus();}});
 }
 let state=null,loading=null,closingTimer;
 const allowedPath=p=>typeof p==='string'&&p.length<=512&&!/[\u0000-\u001f\u007f]/.test(p)&&!p.split('/').includes('..')&&(p==='/home/ckguest'||p.startsWith('/home/ckguest/')||p==='/bin'||p.startsWith('/bin/')||p==='/usr/bin'||p.startsWith('/usr/bin/')||p==='/opt'||p==='/opt/kagi'||p.startsWith('/opt/kagi/'));
 const approvedExternal=new Set(['https://github.com/ckcameron','https://www.linkedin.com/in/ckcameron','https://commonwealthcollective.org/','https://substack.com/@ckcameron','https://patreon.com/CKCameron']);
 const allowedPage=url=>typeof url==='string'&&(/^[a-z0-9-]+\.html(?:#[a-z0-9-]+)?$/.test(url)||approvedExternal.has(url));
 const shellQuote=p=>"'"+p.replaceAll("'","'\\''")+"'";
 async function copy(path,directory){
  const value=directory?'cd -- '+shellQuote(path):path;
  try{await navigator.clipboard.writeText(value);feedback.textContent='Copied: '+value;}
  catch(_){feedback.textContent='Copy manually: '+value;}
 }
 function pathAction(path,directory){const b=make('button','map-copy',directory?'Copy cd':'Copy path');b.type='button';b.setAttribute('aria-label',(directory?'Copy cd command for ':'Copy path for ')+path);b.addEventListener('click',()=>copy(path,directory));return b;}
 function renderChildren(path,container){
  const children=state.nodes[path]||[];
  // Stable folder-first partition preserves the builder's Career chronology.
  const directory=item=>item?.kind==='directory'||item?.kind==='symlink'&&item.directory_target===true;
  for(const item of [...children.filter(directory),...children.filter(item=>!directory(item))]){
   if(!item||!allowedPath(item.path)||typeof item.name!=='string'||item.name!==item.path.split('/').at(-1)||!/^(directory|file|symlink|program)$/.test(item.kind))continue;
   if(item.kind==='directory'){
    const details=make('details','map-directory'),summary=make('summary','','▸ '+item.name+'/');summary.textContent=item.name+'/';details.append(summary);
    const actions=make('div','map-actions');actions.append(pathAction(item.path,true));
    if(hub.classList.contains('terminal-primary')&&item.path.startsWith('/home/ckguest/')){
      const go=make('button','map-copy','Go to directory');go.type='button';go.addEventListener('click',()=>{hub.dispatchEvent(new CustomEvent('portfolio:navigate',{detail:item.path}));closeDrawer();});actions.append(go);
    }
    if(allowedPage(item.url)&&(!hub.classList.contains('terminal-primary')||approvedExternal.has(item.url))){const a=make('a','','Open page ↗');a.href=item.url;if(approvedExternal.has(item.url)){a.target='_blank';a.rel='noopener';a.addEventListener('click',()=>closeDrawer());}actions.append(a);}
    const contents=make('div','map-children');details.append(actions,contents);
    details.addEventListener('toggle',()=>{if(details.open&&!contents.dataset.loaded){contents.dataset.loaded='true';renderChildren(item.path,contents);}});
    container.append(details);
   }else{
    const row=make('div','map-file');const label=make('code','',(item.kind==='program'?'$ ':item.kind==='symlink'?'↳ ':'')+item.name);if(item.kind==='symlink'&&item.directory_target===true)label.textContent+='/' ;row.append(label,pathAction(item.path,item.kind==='symlink'&&item.directory_target===true));container.append(row);
   }
  }
 }
 function renderRoots(){
  tree.replaceChildren();
  for(const path of state.roots){
   const details=make('details','map-root'),summary=make('summary','',path==='/home/ckguest'?'~ / /home/ckguest · website & repositories':path==='/opt'?'/opt / guest demonstration toolkit':path+' / selected programs');details.append(summary);
   const contents=make('div','map-children');details.append(contents);
   details.addEventListener('toggle',()=>{if(details.open&&!contents.dataset.loaded){contents.dataset.loaded='true';renderChildren(path,contents);}});
   tree.append(details);
   if(path==='/home/ckguest')details.open=true;
  }
 }
 async function load(){
  if(state)return;
  if(loading)return loading;
  tree.textContent='Loading the shipped filesystem index…';
  loading=(async()=>{
   try{const url=new URL('assets/guest-tree.json',location.href);const res=await fetch(url,{credentials:'omit',redirect:'error'});if(!res.ok)throw Error();
    const text=await res.text();if(text.length>2000000)throw Error();const data=JSON.parse(text);
    if(data.version!==1||!Array.isArray(data.roots)||data.roots.join(',')!=='/home/ckguest,/bin,/usr/bin,/opt'||!data.nodes||typeof data.nodes!=='object'||Object.keys(data.nodes).length>20000||!Object.entries(data.nodes).every(([p,c])=>allowedPath(p)&&Array.isArray(c)&&c.length<=10000))throw Error();
    state=data;renderRoots();
   }catch(_){tree.textContent='The shipped filesystem index is unavailable. Use ls in the native shell.';}
   finally{loading=null;}
  })();return loading;
 }
 function openDrawer(){
  clearTimeout(closingTimer);drawer.hidden=false;drawer.inert=false;drawer.removeAttribute('aria-hidden');toggle.setAttribute('aria-expanded','true');
  requestAnimationFrame(()=>drawer.classList.add('map-open'));void load();closeButton.focus({preventScroll:true});closeMenus();
 }
 function closeDrawer(focus=false){
  if(drawer.hidden)return;
  drawer.classList.remove('map-open');drawer.inert=true;drawer.setAttribute('aria-hidden','true');toggle.setAttribute('aria-expanded','false');
  if(focus)toggle.focus({preventScroll:true});clearTimeout(closingTimer);
  if(reduced.matches)drawer.hidden=true;else closingTimer=setTimeout(()=>{drawer.hidden=true;},220);
 }
 toggle.addEventListener('click',()=>toggle.getAttribute('aria-expanded')==='true'?closeDrawer(true):openDrawer());
 closeButton.addEventListener('click',()=>closeDrawer(true));
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&toggle.getAttribute('aria-expanded')==='true'){e.preventDefault();closeDrawer(true);}});
 document.addEventListener('click',e=>{const a=e.target.closest('a[href]');if(a&&new URL(a.href,location.href).origin===location.origin&&new URL(a.href,location.href).pathname.endsWith('.html')){closeDrawer();closeMenus();}else if(!e.target.closest('.cube-nav-item'))closeMenus();});
 window.addEventListener('popstate',()=>{closeDrawer();closeMenus();});
 // Includes face changes via keyboard/gesture navigation, not just clicks.
 const cube=hub.querySelector('#portfolio-cube');let activeFace=cube.dataset.activeFace;
 new MutationObserver(()=>{
  if(cube.dataset.activeFace===activeFace)return;
  activeFace=cube.dataset.activeFace;closeDrawer();closeMenus();
 }).observe(cube,{attributes:true,attributeFilter:['data-active-face']});
})();
