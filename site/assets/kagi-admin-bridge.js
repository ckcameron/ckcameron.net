/* Native console transport for a disposable visitor session.
 * No token, AWS identity, node address, or public management port exists here.
 * Only the bound opener may relay a request through its existing mailbox. */
const KagiConsoleTransport=(()=>{
  'use strict';
  const node=/^#(demo-host-[1-7])$/.exec(location.hash)?.[1],origin=location.origin,opener=window.opener;
  const login=document.querySelector('#demo-login'),status=document.querySelector('#demo-login-status');
  const banner=document.querySelector('#demo-session-banner'),sessionStatus=document.querySelector('#demo-session-status');
  const button=document.querySelector('#demo-login-button');
  const heading=document.querySelector('.console-header'),main=document.querySelector('main');
  let state=null,authenticated=false,pending=null,ended=false,lastHeard=0;
  function send(message){if(!node||!opener||opener.closed)throw Error('Open this console from a running Kagi terminal.');opener.postMessage({node,...message},origin);}
  function controls(){button.disabled=ended||!state||state.busy||!(state.remaining>0)||!!pending;}
  function close(message){
    ended=true;authenticated=false;state=null;
    if(pending){const p=pending;pending=null;clearTimeout(p.timer);p.reject(Error(message));}
    heading.hidden=main.hidden=banner.hidden=true;login.hidden=false;status.textContent=message;controls();
  }
  async function decode(result){
    if(!result||result.type!=='kagi-admin-response-v1'||result.node!==node||
      !Number.isInteger(result.status)||result.status<200||result.status>599||
      !Number.isInteger(result.size)||result.size<0||result.size>524288||
      !['application/json','application/octet-stream'].includes(result.contentType)||
      typeof result.deflate!=='string'||result.deflate.length>24576)throw Error('Invalid or unavailable native response.');
    if(typeof DecompressionStream!=='function')throw Error('This browser cannot decode the bounded native response.');
    const compressed=Uint8Array.from(atob(result.deflate),c=>c.charCodeAt(0));
    const reader=new Blob([compressed]).stream().pipeThrough(new DecompressionStream('deflate')).getReader();
    const chunks=[];let count=0;
    try{
      for(;;){const next=await reader.read();if(next.done)break;count+=next.value.length;
        if(count>result.size||count>524288)throw Error('Native response exceeded its declared size.');chunks.push(next.value);}
    }finally{await reader.cancel().catch(()=>{});}
    if(count!==result.size)throw Error('Native response size mismatch.');
    const body=new Uint8Array(count);let offset=0;for(const chunk of chunks){body.set(chunk,offset);offset+=chunk.length;}
    return new Response([204,205,304].includes(result.status)?null:body,{status:result.status,headers:{'content-type':result.contentType}});
  }
  async function rpc(method,path,body=''){
    if(ended||!state||state.busy||!(state.remaining>0)||pending)throw Error('Session busy, ended or out of shared commands.');
    if(!authenticated&&path!=='/ui')throw Error('Native administrator login required.');
    if(!['GET','POST','PUT','DELETE'].includes(method)||typeof path!=='string'||path.length>220||!path.startsWith('/ui')||typeof body!=='string'||body.length>2732)throw Error('This route is unavailable in the visitor demo.');
    const requestId=crypto.randomUUID();
    return new Promise((resolve,reject)=>{
      const timer=setTimeout(()=>{if(pending?.id===requestId){pending=null;controls();reject(Error('Native operation timed out; inspect state before retrying.'));}},65000);
      pending={id:requestId,path,resolve,reject,timer};
      controls();
      try{send({type:'kagi-admin-request',method,path,body,requestId});}catch(error){clearTimeout(timer);pending=null;controls();reject(error);}
    });
  }
  window.addEventListener('message',event=>{
    const m=event.data;
    if(event.origin!==origin||event.source!==opener||m?.node!==node||ended)return;
    if(m.type==='kagi-admin-state'){
      const next=m.state;
      if(!next){close('Originating session ended. Open a new administration tab.');return;}
      if(next.admin!==true||!Number.isInteger(next.generation)||!Number.isInteger(next.remaining)||next.remaining<0||next.remaining>24||typeof next.busy!=='boolean')return;
      if(state&&next.generation!==state.generation){close('Originating session changed. Reopen a node link.');return;}
      state=next;lastHeard=Date.now();
      const text=next.remaining+' shared commands remaining'+(next.busy?' • operation in progress':'');
      sessionStatus.textContent=text;
      if(!authenticated&&!pending){status.textContent=text;controls();}
      return;
    }
    if(m.type==='kagi-admin-result'&&pending&&m.requestId===pending.id){
      const p=pending;pending=null;clearTimeout(p.timer);controls();
      if(!m.result||m.result.path!==p.path){p.reject(Error('The native request failed or was not admitted.'));return;}
      decode(m.result).then(p.resolve,p.reject);
    }
  });
  document.querySelector('#demo-login-form').addEventListener('submit',async event=>{
    event.preventDefault();if(!event.isTrusted||button.disabled||!state)return;
    const user=document.querySelector('#demo-user'),password=document.querySelector('#demo-password');
    // Known public demo fixture only. Never relay arbitrary typed credentials
    // into the broker or mailbox. The worker verifies the native admin role.
    const fixture='admin';
    const correct=user.value===fixture&&password.value===fixture;
    password.value='';
    if(!correct){status.textContent='Use the isolated demo username and password shown above.';return;}
    status.textContent='Verifying native Kagi administrator…';
    try{
      const response=await rpc('GET','/ui');
      if(!response.ok||(await response.json()).authenticated!==true)throw Error('Native administrator authentication failed.');
      if(ended)throw Error('Session ended.');
      authenticated=true;login.hidden=true;heading.hidden=main.hidden=banner.hidden=false;
      document.dispatchEvent(new Event('kagi-admin-authenticated'));
    }catch(e){status.textContent=e.message;controls();}
  });
  async function request(path,options={},read=r=>r.json()){
    const method=String(options.method||'GET').toUpperCase();
    if(!authenticated)throw Error('Sign in to the isolated native administrator console.');
    let data=new Uint8Array();
    if(options.body instanceof Blob){if(options.body.size>2048)throw Error('Visitor files are limited to 2 KiB.');data=new Uint8Array(await options.body.arrayBuffer());}
    else if(typeof options.body==='string')data=new TextEncoder().encode(options.body);
    else if(options.body!=null)throw Error('Unsupported request body.');
    if(data.length>2048)throw Error('Visitor input exceeds 2 KiB.');
    const response=await rpc(method,path,btoa(String.fromCharCode(...data)));
    if(!response.ok)throw Error('Native Kagi returned HTTP '+response.status+'. Inspect state before retrying an operation.');
    return read(response);
  }
  function singleFlight(work){
    let pendingRead;return (...args)=>{if(!pendingRead)pendingRead=Promise.resolve().then(()=>work(...args)).finally(()=>{pendingRead=undefined;});return pendingRead;};
  }
  if(!node||!opener||opener.closed)close('Open a node administration link from the active Kagi terminal.');
  else{
    document.querySelector('#demo-node').textContent=node;document.title=node+' · Kagi administration';
    send({type:'kagi-admin-ready'});
    const timer=setInterval(()=>{
      if(ended){clearInterval(timer);return;}
      if(opener.closed||(lastHeard&&Date.now()-lastHeard>60000)){close('The originating Kagi session is unavailable.');clearInterval(timer);return;}
      if(!state)try{send({type:'kagi-admin-ready'});}catch(_){close('The originating Kagi terminal closed.');}
    },2000);
  }
  return {request,singleFlight};
})();
