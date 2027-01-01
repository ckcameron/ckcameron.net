/* Month navigator for the public personal calendar.
 * Date keys are Pacific civil dates from the approved static snapshot. UTC is
 * used only for artificial grid arithmetic to avoid browser-local DST. */
(()=>{
 'use strict';
 const monthFormat=new Intl.DateTimeFormat('en-US',{month:'long',year:'numeric',timeZone:'UTC'});
 const dayFormat=new Intl.DateTimeFormat('en-US',{dateStyle:'full',timeZone:'UTC'});
 const pacificNow=new Intl.DateTimeFormat('en-US',{year:'numeric',month:'numeric',timeZone:'America/Los_Angeles'});
 const pad=n=>String(n).padStart(2,'0');
 const dateKey=(y,m,d)=>String(y)+'-'+pad(m+1)+'-'+pad(d);
 function mount(workbench){
  if(workbench.dataset.ready)return;
  workbench.dataset.ready='true';
  const days=workbench.querySelector('[data-month-days]'),title=workbench.querySelector('[data-month-title]'),status=workbench.querySelector('[data-month-status]');
  const calendar=workbench.querySelector('.public-calendar');
  if(!days||!title||!status||!calendar)return;
  const eventRows=[...calendar.querySelectorAll('[data-date]')];
  const reference=workbench.dataset.month;
  const now=Object.fromEntries(pacificNow.formatToParts(new Date()).map(p=>[p.type,p.value])),valid=/^\d{4}-(?:0[1-9]|1[0-2])$/.test(reference||'');
  let year=valid?Number(reference.slice(0,4)):Number(now.year),month=valid?Number(reference.slice(5))-1:Number(now.month)-1,selected='';
  function filter(){
   const prefix=dateKey(year,month,1).slice(0,7),period=selected||prefix;
   const match=row=>selected?row.dataset.date===selected:row.dataset.date?.startsWith(prefix+'-');
   let events=0;
   for(const row of eventRows){const show=match(row);row.hidden=!show;if(show)events++;}
   const eventEmpty=calendar.querySelector('[data-calendar-empty]');
   eventEmpty.classList.toggle('hidden',events!==0);
   eventEmpty.textContent=calendar.querySelector('.meta')?.textContent.includes('not configured')?'Personal public calendar not configured; no events are available.':'No verified personal public events match '+period+'.';
   status.textContent=(selected?'Selected '+selected:'Month '+prefix)+' · '+events+' personal public events';
   for(const day of days.querySelectorAll('button[data-day]'))day.setAttribute('aria-pressed',String(day.dataset.day===selected));
  }
  function render(){
   const first=new Date(Date.UTC(year,month,1)),limit=new Date(Date.UTC(year,month+1,0)).getUTCDate();
   title.textContent=monthFormat.format(first);days.replaceChildren();
   for(let i=0;i<first.getUTCDay();i++){const blank=document.createElement('span');blank.setAttribute('aria-hidden','true');days.append(blank);}
   for(let d=1;d<=limit;d++){
    const key=dateKey(year,month,d),events=eventRows.filter(row=>row.dataset.date===key).length,b=document.createElement('button');
    b.type='button';b.dataset.day=key;b.textContent=String(d)+(events?' ◆':'');
    b.setAttribute('aria-label',dayFormat.format(new Date(Date.UTC(year,month,d)))+', '+events+' personal public events');
    b.setAttribute('aria-pressed',String(key===selected));b.addEventListener('click',()=>{selected=key;filter();});days.append(b);
   }
   filter();
  }
  function move(delta){const d=new Date(Date.UTC(year,month+delta,1));if(d.getUTCFullYear()<1900||d.getUTCFullYear()>2100)return;year=d.getUTCFullYear();month=d.getUTCMonth();selected='';render();}
  workbench.querySelector('[data-month-prev]').addEventListener('click',()=>move(-1));
  workbench.querySelector('[data-month-next]').addEventListener('click',()=>move(1));
  workbench.querySelector('[data-month-all]').addEventListener('click',()=>{selected='';filter();});
  days.addEventListener('keydown',e=>{
   const key=e.target.closest('[data-day]');if(!key)return;
   const delta={ArrowLeft:-1,ArrowRight:1,ArrowUp:-7,ArrowDown:7}[e.key];if(delta===undefined)return;
   e.preventDefault();const buttons=[...days.querySelectorAll('[data-day]')],index=buttons.indexOf(key);buttons[Math.min(buttons.length-1,Math.max(0,index+delta))]?.focus();
  });
  render();
 }
 function init(root){root.querySelectorAll('.calendar-workbench').forEach(mount);}
 init(document);
 // Same-origin cube details are replaced without remounting other faces.
 document.querySelectorAll('.cube-detail').forEach(detail=>new MutationObserver(()=>init(detail)).observe(detail,{childList:true}));
})();
