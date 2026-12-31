/* No credential or API route exists here. The originating same-origin
 * terminal owns the lease, validates each projection and sends text data. */
(()=>{
 'use strict';
 const node=/^#(demo-host-[1-7])$/.exec(location.hash)?.[1],origin=location.origin,opener=window.opener;
 const labels=Object.freeze({summary:'Overview',cluster:'Cluster',telemetry:'Performance',objects:'Objects',buckets:'Buckets'});
 const status=document.querySelector('#node-status'),quota=document.querySelector('#node-quota'),controls=document.querySelector('#node-controls'),data=document.querySelector('#node-data');
 let generation=null,pending=null,active=false,ended=false,lastHeard=0;
 const make=(tag,cls,text)=>{const el=document.createElement(tag);if(cls)el.className=cls;if(text!==undefined)el.textContent=text;return el;};
 function send(type,view){if(opener&&!opener.closed&&node)opener.postMessage(view?{type,node,view}:{type,node},origin);}
 function buttons(){for(const b of controls.querySelectorAll('button'))b.disabled=ended||!active||pending!==null;}
 function close(message,permanent=true){ended=permanent;active=false;pending=null;generation=null;data.replaceChildren();quota.textContent='';status.textContent=message;buttons();}
 function fields(parent,row,depth=0){
  if(depth>7||!row||typeof row!=='object')return;
  for(const [key,value] of Object.entries(row).slice(0,70)){
   const label=key.replace(/([a-z])([A-Z])/g,'$1 $2').replaceAll('_',' ');
   if(value!==null&&typeof value==='object'){
    const group=make('div','pt-node-group');group.append(make('h5','',label));parent.append(group);
    if(Array.isArray(value)){
     if(!value.length)group.append(make('p','','No entries observed.'));
     for(const item of value.slice(0,20)){if(item!==null&&typeof item==='object'){const rows=make('dl','pt-node-fields');fields(rows,item,depth+1);group.append(rows);}else group.append(make('span','pt-node-tag',String(item)));}
    }else{const rows=make('dl','pt-node-fields');fields(rows,value,depth+1);group.append(rows);}
   }else{const pair=make('div','pt-node-pair');pair.append(make('dt','',label),make('dd','',value===null?'Not reported':String(value)));parent.append(pair);}
  }
 }
 if(!node||!opener||opener.closed){close('Open a node’s new-tab link from an active Kagi terminal session.');return;}
 document.querySelector('#node-title').textContent=node;document.title=node+' · Kagi live node viewer';
 for(const [view,label] of Object.entries(labels)){const b=make('button','',label);b.type='button';b.disabled=true;b.addEventListener('click',event=>{if(event.isTrusted&&active&&!b.disabled){pending=view;buttons();data.replaceChildren();status.textContent='Reading '+node+' / '+label+'…';send('kagi-node-read',view);}});controls.append(b);}
 window.addEventListener('message',event=>{
  if(event.origin!==origin||event.source!==opener||event.data?.node!==node||ended)return;
  const m=event.data;
  if(m.type==='kagi-node-state'){
   if(!m.state){close('The originating session ended. Open a new live node link.');return;}
   if(!Number.isInteger(m.state.generation)||!Number.isInteger(m.state.remaining)||m.state.remaining<0||m.state.remaining>24||typeof m.state.busy!=='boolean')return;
   if(generation!==null&&m.state.generation!==generation){close('The originating session changed. Open a new node link.');return;}
   generation=m.state.generation;lastHeard=Date.now();active=!m.state.busy&&m.state.remaining>0;quota.textContent=m.state.remaining+' shared commands remaining'+(m.state.busy?' • command in progress':'');
   if(status.textContent.startsWith('Waiting for'))status.textContent='Choose a read-only view.';buttons();
  }else if(m.generation===generation&&generation!==null){
   if(m.type==='kagi-node-reading'&&Object.hasOwn(labels,m.view)){pending=m.view;status.textContent='Reading '+node+' / '+labels[m.view]+'…';data.replaceChildren();buttons();}
   else if(m.type==='kagi-node-result'&&Object.hasOwn(labels,m.view)&&(pending===m.view||pending===null)){
    pending=null;data.replaceChildren();status.textContent=node+' / '+labels[m.view]+(m.failed?' • Read failed; no data displayed.':' • Last completed native read');
    if(!m.failed&&m.data&&typeof m.data==='object'){const rows=make('dl','pt-node-fields');fields(rows,m.data);data.append(rows);}buttons();
   }else if(m.type==='kagi-node-unavailable'){pending=null;status.textContent='No read admitted; wait and try again.';buttons();}
  }
 });
 send('kagi-node-ready');let attempts=0;
 const timer=setInterval(()=>{
  if(ended){clearInterval(timer);return;}
  if(opener.closed){close('The originating terminal closed.');clearInterval(timer);return;}
  if(lastHeard&&Date.now()-lastHeard>35000&&generation!==null)close('No recent update. Return to the originating terminal or reopen the viewer.',false);
  if(!lastHeard&&++attempts>10){close('No active originating terminal.');clearInterval(timer);return;}
  if(generation===null)send('kagi-node-ready');
 },2000);
})();
