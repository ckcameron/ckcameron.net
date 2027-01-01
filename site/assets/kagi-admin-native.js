/* Derived from Kagi Object Store b8fb4f80b402bfe36dc30b27957579fb7c04dc17; (c) 2026 CK Cameron, CC BY-NC-SA-4.0. Visitor transport adaptation; see docs/kagi-admin-demo.md. */
/* Native transport replaced by session-scoped visitor mailbox bridge. */
const q=s=>document.querySelector(s);
const fmt=n=>new Intl.NumberFormat().format(n||0);
const bytes=n=>{let x=Number(n||0),u=['B','KiB','MiB','GiB','TiB','PiB'],i=0;while(x>=1024&&i<u.length-1){x/=1024;i++}return x.toFixed(i?1:0)+' '+u[i]};
const rate=n=>bytes(n)+'/s';
async function api(p,o){return KagiConsoleTransport.request(p,o,async r=>{let t=await r.text();return t?JSON.parse(t):null})}

let displayedProtectionWarnings;
function showProtectionWarnings(protection){
  const warnings=protection?.warnings||[], next=JSON.stringify(warnings);
  if(next===displayedProtectionWarnings)return;
  displayedProtectionWarnings=next;
  const banner=q('#protectionWarning');
  banner.hidden=warnings.length===0;
  banner.classList.toggle('critical',warnings.some(w=>w.severity==='critical'));
  banner.replaceChildren(...warnings.map(w=>{
    const row=document.createElement('p');
    row.textContent=(w.severity==='critical'?'DANGER · ':'WARNING · ')+w.message;
    return row;
  }));
}

const overview=KagiConsoleTransport.singleFlight(async function(){
  try{
    let d=await api('/ui/api/summary'),t=d.local.telemetry||{};
    q('#node').textContent=d.local.node_id+' · '+d.local.role+' · '+d.local.site+'/'+d.local.rack;
    showProtectionWarnings(d.protection);
    q('#status').textContent='online';q('#status').dataset.state='online';
    q('#connectionDetail').textContent='';
    // Unbounded monitoring streams are not available in the disposable demo.
    q('#kpis').replaceChildren(...[
      ['Objects',fmt(d.cluster.objects),'teal'],['Logical data',bytes(d.cluster.logical_bytes),'blue'],
      ['Physical data',bytes(d.cluster.physical_bytes),'violet'],['Capacity',bytes(d.cluster.capacity_bytes),'blue'],
      ['Fragments',fmt(d.cluster.fragments),'violet'],['Healthy resources',fmt(d.cluster.healthy_resources),'green'],
      ['Read',rate(t.total_read_bytes_per_second),'teal'],['Write',rate(t.total_write_bytes_per_second),'blue']
    ].map(([name,value,tone])=>{
      const tile=document.createElement('div'),label=document.createElement('div'),metric=document.createElement('div');
      tile.className='card metric-card tone-'+tone;label.className='muted';label.textContent=name;
      metric.className='kpi';metric.textContent=value;tile.append(label,metric);return tile;
    }));
    const table=document.createElement('table'),head=document.createElement('tr');
    for(const key of ['Node','Role','Site / rack','Read','Write','IOPS','Load']){
      const th=document.createElement('th');th.textContent=key;head.append(th);
    }
    table.append(head);
    for(const n of d.nodes){
      const x=n.telemetry||{},tr=document.createElement('tr');
      for(const value of [n.node_id,n.role,(n.site||'-')+' / '+(n.rack||'-'),
        rate(x.total_read_bytes_per_second),rate(x.total_write_bytes_per_second),
        fmt((x.total_read_iops||0)+(x.total_write_iops||0)),Number(n.system?.load1||0).toFixed(2)]){
        const td=document.createElement('td');td.textContent=String(value);tr.append(td);
      }
      table.append(tr);
    }
    q('#nodes').replaceChildren(table);
  }catch(e){q('#status').textContent='offline / stale';q('#status').dataset.state='offline';q('#connectionDetail').textContent=e.message}
});

function latestSamples(data){
  return data.nodes.map(node=>({node:node.node,samples:node.samples||[],sample:(node.samples||[]).at(-1)})).filter(x=>x.sample);
}

function metricRow(key,samples){
  let disks=samples.flatMap(s=>s.disks||[]),nets=samples.flatMap(s=>s.networks||[]);
  return {
    key,
    read:samples.reduce((a,s)=>a+(s.total_read_bytes_per_second||0),0),
    write:samples.reduce((a,s)=>a+(s.total_write_bytes_per_second||0),0),
    iops:samples.reduce((a,s)=>a+(s.total_read_iops||0)+(s.total_write_iops||0),0),
    queue:disks.reduce((a,d)=>a+(d.queue_depth||0),0),
    latency:disks.length?disks.reduce((a,d)=>a+(d.average_read_latency_ms||0)+(d.average_write_latency_ms||0),0)/(disks.length*2):0,
    rx:nets.reduce((a,n)=>a+(n.rx_bytes_per_second||0),0),
    tx:nets.reduce((a,n)=>a+(n.tx_bytes_per_second||0),0)
  };
}

function groupedRows(latest,group){
  if(group==='disk'){
    return latest.flatMap(x=>(x.sample.disks||[]).map(d=>({
      key:x.node+'/'+d.disk,read:d.read_bytes_per_second||0,write:d.write_bytes_per_second||0,
      iops:(d.read_iops||0)+(d.write_iops||0),queue:d.queue_depth||0,
      latency:((d.average_read_latency_ms||0)+(d.average_write_latency_ms||0))/2,
      rx:0,tx:0,disk:d,node:x.node
    })));
  }
  let groups=new Map();
  for(const x of latest){
    let key=group==='keyspace'?'keyspace':group==='site'?(x.sample.site||'unassigned'):group==='rack'?((x.sample.site||'unassigned')+'/'+(x.sample.rack||'unassigned')):x.node;
    if(!groups.has(key))groups.set(key,[]);
    groups.get(key).push(x.sample);
  }
  return [...groups.entries()].map(([key,samples])=>metricRow(key,samples));
}

function drawPerf(data){
  const canvas=q('#perfChart'),ctx=canvas.getContext('2d');
  ctx.clearRect(0,0,canvas.width,canvas.height);
  let buckets=new Map();
  for(const node of data.nodes){
    for(const s of node.samples||[]){
      let b=Math.floor(Number(s.unix_ms)/5000)*5000;
      let v=buckets.get(b)||[0,0];v[0]+=s.total_read_bytes_per_second||0;v[1]+=s.total_write_bytes_per_second||0;buckets.set(b,v);
    }
  }
  let points=[...buckets.entries()].sort((a,b)=>a[0]-b[0]);
  if(points.length<2)return;
  let max=Math.max(1,...points.flatMap(p=>p[1]));
  const line=(idx,stroke)=>{ctx.beginPath();ctx.strokeStyle=stroke;ctx.lineWidth=2;points.forEach((p,i)=>{let x=i/(points.length-1)*(canvas.width-20)+10,y=canvas.height-10-p[1][idx]/max*(canvas.height-20);i?ctx.lineTo(x,y):ctx.moveTo(x,y)});ctx.stroke()};
  line(0,'#19d3e6');line(1,'#3388ff');
}

async function tuneDisk(node,disk,body){
  if(node!==q('#node').textContent.split(' · ')[0]){alert('Disk controls are available on the node that owns the disk.');return}
  try{await api('/ui/api/disk/'+encodeURIComponent(disk)+'/tune',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(body)});refreshPerformance()}catch(e){alert(e.message)}
}

const refreshPerformance=KagiConsoleTransport.singleFlight(async function(){
  let windowMs=Number(q('#perfWindow').value),after=Date.now()-windowMs;
  try{
    let d=await api('/ui/api/telemetry?after_ms='+after),rows=groupedRows(latestSamples(d),q('#perfGroup').value);
    const tableRows=rows.map(r=>{
      const controls=document.createElement('div');controls.className='row';
      if(r.disk){
        const select=document.createElement('select');
        select.setAttribute('aria-label','Scheduler for '+r.key);
        for(const scheduler of r.disk.available_schedulers||[]){
          const option=document.createElement('option');option.value=scheduler;
          option.textContent=scheduler;option.selected=scheduler===r.disk.scheduler;select.append(option);
        }
        select.addEventListener('change',()=>tuneDisk(r.node,r.disk.disk,{scheduler:select.value}));
        const write=document.createElement('button');write.textContent='write cache';
        write.addEventListener('click',()=>tuneDisk(r.node,r.disk.disk,{write_cache_enabled:!(r.disk.write_cache||'').includes('write back')}));
        const read=document.createElement('button');read.textContent='read cache';
        read.addEventListener('click',()=>tuneDisk(r.node,r.disk.disk,{read_cache_enabled:!(Number(r.disk.read_ahead_kb||0)>0)}));
        controls.append(select,write,read);
      }else controls.textContent='-';
      return [r.key,rate(r.read),rate(r.write),fmt(r.iops.toFixed(0)),fmt(r.queue),r.latency.toFixed(2)+' ms',rate(r.rx)+' / '+rate(r.tx),controls];
    });
    q('#perfTable').replaceChildren(consoleTable(['Scope','Read','Write','IOPS','Queue','Latency','Network RX/TX','Disk controls'],tableRows));
    drawPerf(d);
  }catch(e){q('#perfTable').textContent=e.message}
});

// The explorer uses textContent and DOM nodes for attacker-controlled object keys and bucket names.
function consoleTable(columns,rows){
  const table=document.createElement('table'),header=table.insertRow();
  columns.forEach(name=>{const th=document.createElement('th');th.textContent=name;header.append(th)});
  for(const cells of rows){
    const row=table.insertRow();
    for(const value of cells){
      const cell=row.insertCell();
      if(value instanceof Node)cell.append(value);
      else cell.textContent=String(value??'');
    }
  }
  return table;
}
function objectPath(key,metadata=false){
  if(!key||['.','..','/'].includes(key)||/[\x00-\x1f\x7f]/.test(key)||new TextEncoder().encode(key).length>4096)
    throw new Error('Enter a valid object key (max 4096 UTF-8 bytes).');
  // Encode the whole key, including slashes, to preserve exact object identity
  // without letting the browser normalize path components.
  return (metadata?'/ui/api/object/':'/ui/api/object-data/')+encodeURIComponent(key);
}
async function objects(){
  try{
    const d=await api('/ui/api/objects?prefix='+encodeURIComponent(q('#prefix').value));
    q('#objects').replaceChildren(consoleTable(['Key','Bytes','Version','EC'],d.map(o=>{
      const button=document.createElement('button');button.textContent=o.key;
      button.addEventListener('click',()=>{
        q('#operationKey').value=o.key;
        detail(o.key).catch(e=>q('#objectDetail').textContent=e.message);
      });
      return [button,bytes(o.bytes),o.version,o.erasure_scheme+' '+o.data_shards+'+'+o.parity_shards];
    })));
  }catch(e){q('#objects').textContent=e.message}
}
async function detail(k){
  const d=await api(objectPath(k,true));
  const title=document.createElement('h3'),info=document.createElement('pre');
  title.textContent=d.manifest.key+' · '+d.manifest.erasure_scheme+' · '+bytes(d.manifest.bytes);
  if(d.key_position_hex)d.manifest.key_position=d.key_position_hex;
  if(d.manifest.planned_placement){
    d.manifest.planned_placement.position=d.key_position_hex;
    for(const locations of d.manifest.planned_placement.locations)
      for(const location of locations)location.position=location.position_hex;
  }
  for(const fragment of d.manifest.fragments||[])
    if(fragment.position_hex)fragment.position=fragment.position_hex;
  info.textContent=JSON.stringify(d,null,2);
  q('#objectDetail').replaceChildren(title,info);
}
async function objectOperation(method){
  const status=q('#operationStatus'),key=q('#operationKey').value;
  const controls=['#putObject','#getObject','#deleteObject'].map(q);
  try{
    const path=objectPath(key),file=q('#uploadFile').files[0];
    if(method==='PUT'){
      if(!file)throw new Error('Choose a file to upload.');
      if(file.size>2048)throw new Error('Choose a file of 2 KiB or less.');
      if(!confirm('PUT file '+file.name+' to key '+key+'? This creates a new version if the key exists.'))return;
    }
    if(method==='DELETE'&&!confirm('Logically DELETE '+key+'? This creates a delete marker; historical versions and WORM data remain.'))return;
    controls.forEach(button=>button.disabled=true);
    status.textContent=method+' '+key+'…';
    // Do not follow redirects with cached HTTP authentication or submit caller-controlled identity headers.
    const opts={method,credentials:'same-origin',redirect:'error',cache:'no-store'};
    if(method==='PUT'){opts.headers={'content-type':'application/octet-stream'};opts.body=file}
    const data=await KagiConsoleTransport.request(path,{...opts,timeoutMs:60000},response=>method==='GET'?response.blob():response.text());
    if(method==='GET'){
      const blob=data,url=URL.createObjectURL(blob),link=document.createElement('a');
      link.href=url;link.download=key.split('/').filter(Boolean).at(-1)||'object.bin';
      document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
      status.textContent='GET '+key+': '+bytes(blob.size)+' downloaded.';
    }else{
      status.textContent=method+' '+key+' succeeded'+(method==='DELETE'?' (logical marker).':'.');
      if(method==='PUT')await detail(key).catch(e=>q('#objectDetail').textContent=e.message);
      else q('#objectDetail').textContent='Object logically deleted; historical versions remain.';
      await objects();
    }
  }catch(e){status.textContent=e.message}
  finally{controls.forEach(button=>button.disabled=false)}
}

// Positive whole units; UTC calendar months/years clamp Jan 31, leap days, etc.
// Pure function separated for direct regression tests.
function retentionDeadline(amount,unit,now=Date.now()){
  if(!Number.isSafeInteger(amount)||amount<=0)throw new Error('Enter a positive whole retention period.');
  let target;
  if(unit==='minutes'||unit==='hours'||unit==='days'){
    target=now+amount*({minutes:60000,hours:3600000,days:86400000}[unit]);
  }else if(unit==='months'||unit==='years'){
    const date=new Date(now),day=date.getUTCDate();
    const months=amount*(unit==='years'?12:1);
    if(!Number.isSafeInteger(months))throw new Error('Retention period is too large.');
    date.setUTCDate(1);
    date.setUTCMonth(date.getUTCMonth()+months);
    const last=new Date(date.getTime());
    last.setUTCMonth(last.getUTCMonth()+1,0);
    date.setUTCDate(Math.min(day,last.getUTCDate()));
    target=date.getTime();
  }else throw new Error('Choose a valid retention unit.');
  if(!Number.isSafeInteger(target)||target<=now||!Number.isFinite(new Date(target).getTime())||
      new Date(target).getUTCFullYear()>9999)throw new Error('Retention deadline exceeds supported date range.');
  return target;
}
let editingBucket=null;
function editBucket(bucket){
  editingBucket=bucket;q('#bucketName').value=bucket.name;
  q('#wormMode').value=bucket.default_worm.mode;q('#retainAmount').value='';
  q('#legalHold').checked=!!bucket.default_worm.legal_hold;
  q('#versioning').checked=!!bucket.versioning;
  updateRetentionPreview();
}
function resetBucket(){
  editingBucket=null;q('#bucketName').value='';q('#wormMode').value='none';
  q('#retainAmount').value='';q('#retainUnit').value='days';q('#legalHold').checked=false;
  q('#versioning').checked=true;q('#bucketStatus').textContent='';updateRetentionPreview();
}
function selectedRetention(){
  const mode=q('#wormMode').value;
  if(mode==='none')return null;
  if(q('#retainAmount').value===''){
    const until=editingBucket?.default_worm?.retain_until_unix_ms;
    if(editingBucket?.name===q('#bucketName').value&&editingBucket.default_worm.mode===mode&&Number(until)>Date.now())
      return Number(until);
    throw new Error('Enter a future retention period.');
  }
  return retentionDeadline(Number(q('#retainAmount').value),q('#retainUnit').value);
}
function updateRetentionPreview(){
  const none=q('#wormMode').value==='none';
  q('#retainAmount').disabled=none;q('#retainUnit').disabled=none;
  try{const until=selectedRetention();q('#retainPreview').textContent=until===null?'No time-based retention.':'Retain until '+new Date(until).toISOString()}
  catch(e){q('#retainPreview').textContent=e.message}
}
async function buckets(){
  try{
    const d=await api('/ui/api/buckets');
    q('#buckets').replaceChildren(consoleTable(['Name','Mode','Retain until UTC','Legal hold','Versioning','Action'],Object.values(d).map(b=>{
      const edit=document.createElement('button');edit.textContent='Edit';edit.addEventListener('click',()=>editBucket(b));
      const until=b.default_worm.retain_until_unix_ms;
      const date=until==null?'-':new Date(Number(until));
      return [b.name,b.default_worm.mode,date==='-'?date:(Number.isFinite(date.getTime())?date.toISOString():'Outside browser date range'),
        b.default_worm.legal_hold?'yes':'no',b.versioning?'yes':'no',edit];
    })));
  }catch(e){q('#buckets').textContent=e.message}
}
async function saveBucket(){
  const status=q('#bucketStatus'),button=q('#saveBucket');
  try{
    const name=q('#bucketName').value,existing=editingBucket?.name===name?editingBucket:null;
    if(!name.trim()||name.includes('/'))throw new Error('Bucket name must be one path segment.');
    const until=selectedRetention();
    if(!confirm('Save bucket defaults for '+name+'? This applies to subsequent writes, not existing object versions.'))return;
    button.disabled=true;
    const body={name,created_at_unix_ms:existing?.created_at_unix_ms||0,
      default_worm:{mode:q('#wormMode').value,retain_until_unix_ms:until,legal_hold:q('#legalHold').checked},
      versioning:q('#versioning').checked,tags:existing?.tags||{}};
    const saved=await api('/ui/api/buckets',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(body)});
    status.textContent='Bucket policy saved.';editBucket(saved);await buckets();
  }catch(e){status.textContent=e.message}
  finally{button.disabled=false}
}
const logs=()=>{q('#logs').textContent='Raw node logs are not exported by the public visitor service.'};
async function securityAudit(){q('#auditFindings').textContent='Security audit data is not exported by the public visitor service.';q('#eventsConnection').textContent='Streaming unavailable in this bounded demonstration.'}
q('#refreshAudit').addEventListener('click',securityAudit);
q('#refreshPerf').addEventListener('click',refreshPerformance);
q('#perfGroup').addEventListener('change',refreshPerformance);
q('#perfWindow').addEventListener('change',refreshPerformance);
document.querySelectorAll('.tab').forEach(b=>b.addEventListener('click',()=>{document.querySelectorAll('.tab').forEach(x=>{x.classList.remove('active');x.setAttribute('aria-pressed','false')});document.querySelectorAll('section[data-page]').forEach(x=>x.classList.remove('active'));b.classList.add('active');b.setAttribute('aria-pressed','true');document.querySelector('[data-page="'+b.dataset.tab+'"]').classList.add('active');if(b.dataset.tab==='performance')refreshPerformance();if(b.dataset.tab==='objects')objects();if(b.dataset.tab==='buckets')buckets();if(b.dataset.tab==='logs')logs();if(b.dataset.tab==='security')securityAudit()}));
q('#search').addEventListener('click',objects);
q('#putObject').addEventListener('click',()=>objectOperation('PUT'));
q('#getObject').addEventListener('click',()=>objectOperation('GET'));
q('#deleteObject').addEventListener('click',()=>objectOperation('DELETE'));
q('#saveBucket').addEventListener('click',saveBucket);
q('#resetBucket').addEventListener('click',resetBucket);
['#wormMode','#retainAmount','#retainUnit','#bucketName'].forEach(selector=>q(selector).addEventListener('input',updateRetentionPreview));q('#refreshLogs').addEventListener('click',logs);
document.addEventListener('kagi-admin-authenticated',overview);q('#demo-refresh-overview').addEventListener('click',overview);
// SPDX-License-Identifier: CC-BY-NC-SA-4.0
// Local console-only client: never send credentials to peer origins, and render
// server-supplied labels/errors as text (not markup).
const KagiClusterConsole = (() => {
  const units = {B: 1, MiB: 1024 ** 2, GiB: 1024 ** 3, TiB: 1024 ** 4};
  const byId = id => document.getElementById(id);
  const asArray = value => Array.isArray(value) ? value : [];
  const nodeId = node => node?.node_id ?? node?.id;
  const label = value => value == null || value === '' ? '—' : String(value);
  const fmtNumber = value => value == null ? '—' : new Intl.NumberFormat().format(value);
  const getRole = snapshot => String(snapshot?.raft?.role ?? '').toLowerCase();
  const voterIds = snapshot => {
    const fromMembership = snapshot?.membership?.voters;
    return fromMembership && typeof fromMembership === 'object' && !Array.isArray(fromMembership)
      ? Object.keys(fromMembership) : asArray(snapshot?.raft?.voters);
  };
  const mayMutate = snapshot => snapshot?.can_admin === true &&
    Boolean(snapshot.raft?.leader) && (getRole(snapshot) === 'follower' ||
    (getRole(snapshot) === 'leader' && snapshot.raft?.leader === snapshot.raft?.node_id)) &&
    snapshot.raft?.joint !== true;
  const capacityBytes = (value, unit) => {
    const amount = Number(value);
    if (!Object.hasOwn(units, unit) || !Number.isSafeInteger(amount) || amount <= 0)
      throw new Error('Capacity must be a positive whole number.');
    const size = amount * units[unit];
    if (!Number.isSafeInteger(size)) throw new Error('Capacity exceeds the safely representable byte range.');
    return size;
  };
  const progressInfo = task => {
    if (!task || task.completed_units == null) return {text: 'Not instrumented', percent: null};
    const done = Number(task.completed_units);
    const total = task.total_units == null ? null : Number(task.total_units);
    if (!Number.isFinite(done) || done < 0) return {text:'Not instrumented',percent:null};
    const unit = task.unit ? ' ' + task.unit : ' units';
    if (total == null || !Number.isFinite(total) || total <= 0)
      return {text: fmtNumber(done) + unit + ' · total unknown', percent:null};
    const percent = Math.min(100, Math.max(0, done / total * 100));
    return {text:fmtNumber(done) + ' / ' + fmtNumber(total) + unit,percent};
  };
  const rosterIds = snapshot => Array.from(new Set([
    ...asArray(snapshot?.nodes).map(nodeId),
    ...asArray(snapshot?.storage_hosts).map(nodeId),
    ...voterIds(snapshot)
  ].filter(x => typeof x === 'string' && x))).sort();
  const localNode = snapshot => snapshot?.raft?.node_id;
  const lookupNode = (snapshot, id) => asArray(snapshot?.nodes).find(n => nodeId(n) === id);
  const isReachable = node => Boolean(node) && node.reachable !== false;
  const create = (tag, value, className) => {
    const el = document.createElement(tag);
    if (value !== undefined) el.textContent = label(value);
    if (className) el.className = className;
    return el;
  };
  const setText = (id, value) => { byId(id).textContent = value; };
  const card = (name, value, tone = 'teal') => {
    const el = create('div', undefined, 'card metric-card tone-' + tone);
    el.append(create('div', name, 'muted'), create('div', value, 'kpi'));
    return el;
  };
  // Color is supplementary: the full textual role/state always remains visible.
  const stateLabel = (value, tone) => {
    const el = create('span', value, 'state-label');
    el.dataset.tone = tone;
    return el;
  };
  const table = (headings, rows) => {
    const t = create('table');
    const thead = create('thead'), header = create('tr');
    headings.forEach(h => {const th = create('th', h); th.scope = 'col'; header.append(th);});
    thead.append(header); t.append(thead);
    const tbody = create('tbody');
    for (const row of rows) {
      const tr = create('tr');
      for (const value of row) {
        const td = create('td');
        if (value instanceof Node) td.append(value); else td.textContent = label(value);
        tr.append(td);
      }
      tbody.append(tr);
    }
    t.append(tbody);
    return t;
  };
  const replaceOptions = (select, values, preferred = null) => {
    // Do not reset a user's selection or an open dropdown on each polling tick.
    const prior = select.value || preferred;
    if (select.options.length === values.length &&
        Array.from(select.options).every((o,i) => o.value === values[i])) return;
    select.replaceChildren(...values.map(v => {
      const option = create('option', v); option.value = v; return option;
    }));
    if (values.includes(prior)) select.value = prior;
  };
  const relativeTime = value => {
    if (value == null) return '—';
    const d = new Date(Number(value));
    return Number.isFinite(d.getTime()) ? d.toLocaleString() : '—';
  };
  const active = page => document.querySelector('[data-page="' + page + '"]')?.classList.contains('active');
  async function request(path, body) {
    const options = {credentials:'same-origin', redirect:'error', cache:'no-store'};
    if (body !== undefined) {
      options.method = 'POST';
      options.headers = {'content-type':'application/json'};
      options.body = JSON.stringify(body);
    }
    return KagiConsoleTransport.request(path,options,async response=>{
      const raw=await response.text();
      if(!raw)return null;
      try{return JSON.parse(raw)}catch{return raw}
    });
  }
  let snapshot = null, loading = false, busy = false, stale = true;
  function disabledReason() {
    if (stale || !snapshot) return 'Cluster status unavailable. Refresh before changing anything.';
    if (snapshot.can_admin !== true) return 'Administrator login required. This console account is read-only.';
    if (snapshot.raft?.joint === true) return 'A joint-consensus membership transition is active. Wait for it to finish.';
    if (!mayMutate(snapshot)) return 'Wait for an elected Raft leader before submitting mutations.';
    if (busy) return 'Wait for the current request to finish.';
    return '';
  }
  function renderControls() {
    const reason = disabledReason();
    const ids = voterIds(snapshot), voters = new Set(ids);
    const candidates = byId('membershipAction').value === 'remove'
      ? ids.filter(id => id !== snapshot?.raft?.leader).sort()
      : asArray(snapshot?.storage_hosts).map(nodeId).filter(id => id && !voters.has(id)).sort();
    replaceOptions(byId('membershipNode'), candidates);
    replaceOptions(byId('capacityHost'), asArray(snapshot?.storage_hosts).map(nodeId).filter(Boolean).sort());
    byId('membershipSubmit').disabled = !!reason || !candidates.length;
    byId('membershipSubmit').dataset.destructive = String(byId('membershipAction').value === 'remove');
    setText('membershipHint', reason || (candidates.length ? 'The server validates current membership, failure budget and quorum before committing.' : 'No eligible nodes for this action.'));
    const layout = snapshot?.layout;
    const canAdd = layout?.can_add_directory_disk === true;
    byId('capacitySubmit').disabled = !!reason || !canAdd || !byId('capacityHost').value;
    setText('layoutConstraint', layout?.constraint || 'Placement information unavailable.');
    byId('repairSubmit').disabled = !!reason;
    byId('scrubSubmit').disabled = !!reason;
    const canRebalance = layout?.can_rebalance === true;
    byId('rebalanceSubmit').disabled = !!reason || !canRebalance;
    setText('maintenanceHint', reason || (canRebalance ? 'Rebalance is available for the legacy placement layout.' : 'Online layout replacement is unavailable for this validated placement plan.'));
  }
  function renderLayoutInventory(data) {
    const hosts = asArray(data?.storage_hosts);
    replaceOptions(byId('layoutInspectHost'), hosts.map(nodeId).filter(Boolean).sort(), localNode(data));
    const host = hosts.find(h => nodeId(h) === byId('layoutInspectHost').value);
    if (!host || !Array.isArray(host.disks)) {
      byId('clusterDisks').replaceChildren(create('p','Disk inventory unavailable.','muted'));
      return;
    }
    byId('clusterDisks').replaceChildren(table(['Disk ID','Backend','Declared capacity (bytes)','Placement weight'],
      host.disks.map(d => [d.id,d.storage_kind,fmtNumber(d.capacity_bytes),d.weight])));
  }
  function renderCluster(data) {
    const raft = data.raft || {}, voters = voterIds(data), reachable = voters.filter(id => isReachable(lookupNode(data,id))).length;
    const summary = [
      ['Leader', label(raft.leader), raft.leader ? 'teal' : 'amber'],
      ['Local node / role', label(raft.node_id) + ' / ' + label(raft.role), 'blue'],
      ['Reachable voter summaries', reachable + ' / ' + voters.length, reachable === voters.length && voters.length ? 'green' : 'amber'],
      ['Votes required', fmtNumber(raft.quorum), 'blue'],
      ['Raft term', fmtNumber(raft.term), 'violet'],
      ['Commit index', fmtNumber(raft.commit_index), 'violet'],
      ['Placement epoch', fmtNumber(data.layout?.placement_epoch), 'teal'],
      ['Membership transition', raft.joint === true ? 'Joint' : 'Stable', raft.joint === true ? 'amber' : 'blue']
    ];
    byId('clusterQuorum').replaceChildren(...summary.map(x => card(...x)));
    const protection = data.protection ?? raft.protection;
    const budget = protection?.metadata_budget_validated;
    const desc = budget === true ? 'Modeled concurrent failure budget: metadata quorum validated.'
      : budget === false ? 'Modeled concurrent failure budget: metadata quorum NOT validated.'
      : 'Modeled concurrent failure budget: not available for this layout.';
    const proof = create('p', desc, budget === false ? 'alert' : 'muted');
    const warnings = asArray(protection?.warnings).filter(w => String(w.resource ?? w.message ?? '').includes('metadata') || String(w.message ?? '').toLowerCase().includes('quorum'));
    byId('clusterProtection').replaceChildren(proof, ...warnings.map(w=>create('p',w.message,'alert')));
    const voteSet = new Set(voters);
    const rows = rosterIds(data).map(id => {
      const n = lookupNode(data,id), host = asArray(data.storage_hosts).find(h => nodeId(h) === id);
      const tasks = create('button','View tasks');
      tasks.type = 'button';
      tasks.addEventListener('click', () => { openNode(id); });
      const reachable = isReachable(n);
      const role = label(n?.role);
      return [id, voteSet.has(id) ? 'Voter' : 'Not a voter',
        stateLabel(reachable ? 'Reachable' : 'Unavailable', reachable ? 'good' : 'bad'),
        stateLabel(role, role === 'leader' ? 'good' : role === 'follower' ? 'info' : 'warn'),
        label(host?.site ?? n?.site) + ' / ' + label(host?.rack ?? n?.rack),
        host ? asArray(host.disks).length : null, tasks];
    });
    byId('clusterRoster').replaceChildren(table(['Node','Metadata','Reachability','Role','Site / rack','Disks','Tasks'],rows));
    renderLayoutInventory(data);
    setText('clusterLiveStatus','Live snapshot · ' + new Date().toLocaleTimeString() + ' · ' +
      (data.can_admin === true ? 'Administrator' : 'Viewer'));
    renderControls();
  }
  function renderTaskRows(id, tasks, empty) {
    const root = byId(id);
    if (!Array.isArray(tasks)) {root.replaceChildren(create('p','Task instrumentation unavailable.','muted')); return;}
    if (!tasks.length) {root.replaceChildren(create('p',empty,'muted')); return;}
    const rows = tasks.map(task => {
      const info = progressInfo(task), progress = create('div');
      progress.append(create('div',info.text));
      if (info.percent != null) {
        const bar = create('progress');
        bar.max = 100; bar.value = info.percent;
        bar.setAttribute('aria-label',info.text);
        progress.append(bar);
      }
      const tone = task.state === 'completed' ? 'good' : task.state === 'failed' ? 'bad' :
        task.state === 'running' ? 'info' : 'warn';
      return [task.kind, stateLabel(task.state, tone), task.source, task.target, progress, relativeTime(task.queued_at_unix_ms ?? task.started_at_unix_ms),
        relativeTime(task.finished_at_unix_ms), task.message ?? task.id];
    });
    root.replaceChildren(table(['Operation','State','Source','Target','Progress','Queued / started','Finished','Detail / task ID'], rows));
  }
  function showUnavailable(message) {
    setText('tasksConnection',message);
    byId('tasksSummary').replaceChildren();
    byId('tasksPolicies').replaceChildren();
    for(const id of ['tasksRunning','tasksQueued','tasksRecent'])
      byId(id).replaceChildren(create('p','Task state unavailable.','muted'));
  }
  function renderTasks(data, selected = null) {
    replaceOptions(byId('tasksNode'), rosterIds(data), selected || localNode(data));
    if (selected && rosterIds(data).includes(selected)) byId('tasksNode').value = selected;
    const id = byId('tasksNode').value, n = lookupNode(data,id);
    if (!isReachable(n)) {showUnavailable(label(id) + ' · node unavailable; queue state unknown. ' + (n?.task_reason||''));return;}
    if (!n.tasks) {showUnavailable(id + ' · task instrumentation not available.');return;}
    const t = n.tasks, m = n.maintenance || {};
    setText('tasksConnection', id + ' · ' + label(n.role) + ' · refreshed ' + new Date().toLocaleTimeString());
    byId('tasksSummary').replaceChildren(
      card('Queued', Array.isArray(t.queued) ? t.queued.length : 'Unknown', 'amber'),
      card('Running', Array.isArray(t.running) ? t.running.length : 'Unknown', 'blue'),
      card('Foreground requests', fmtNumber(m.foreground_active), 'teal'),
      card('Active maintenance permits', fmtNumber(m.maintenance_active), 'violet')
    );
    const policies=Object.entries(m.operations||{});
    byId('tasksPolicies').replaceChildren(policies.length ?
      table(['Maintenance policy','Allowed now (window / policy)'],policies.map(([kind,allowed])=>[kind,allowed===true?'Allowed':allowed===false?'Not allowed now':'Unknown'])) :
      create('p','Maintenance-window state unavailable.','muted'));
    renderTaskRows('tasksRunning', t.running, 'No tracked tasks running.');
    renderTaskRows('tasksQueued', t.queued, 'No tracked tasks queued.');
    renderTaskRows('tasksRecent', t.recent, 'No recorded completed or failed tasks.');
  }
  function openNode(id) {
    // Preserve the target through refresh and switch to the dedicated node view.
    document.querySelector('[data-tab="tasks"]').click();
    if (snapshot) renderTasks(snapshot,id);
  }
  async function refresh() {
    if (loading) return;
    loading = true;
    try {
      const data = await request('/ui/api/cluster');
      snapshot = data;
      stale = false;
      if (active('cluster')) renderCluster(data);
      if (active('tasks')) renderTasks(data);
    } catch(e) {
      stale = true;
      if (active('cluster')) {
        setText('clusterLiveStatus', 'Cluster status unavailable: ' + e.message);
        if (snapshot && !byId('clusterProtection').querySelector('.ops-stale'))
          byId('clusterProtection').prepend(create('p','Displayed status is stale. Actions are disabled.','alert ops-stale'));
        renderControls();
      }
      if (active('tasks')) showUnavailable('Could not refresh node tasks: ' + e.message);
    } finally {loading = false;}
  }
  async function mutate(path, body, question) {
    const reason = disabledReason();
    if (reason) {setText('clusterResult',reason);return;}
    if (!window.confirm(question)) return;
    busy = true; renderControls();
    setText('clusterResult','Submitting operation…');
    try {
      const result = await request('/ui/api/cluster/' + path,body);
      setText('clusterResult',result == null ? 'Operation acknowledged.' : JSON.stringify(result,null,2));
    } catch(e) {setText('clusterResult',e.message);}
    finally {busy=false;renderControls();await refresh();}
  }
  function mount() {
    byId('clusterRefresh').addEventListener('click',refresh);
    byId('tasksRefresh').addEventListener('click',refresh);
    byId('tasksNode').addEventListener('change',()=>{if(snapshot && !stale)renderTasks(snapshot);});
    byId('membershipAction').addEventListener('change',renderControls);
    byId('layoutInspectHost').addEventListener('change',()=>{if(snapshot && !stale)renderLayoutInventory(snapshot);});
    byId('membershipForm').addEventListener('submit',event=>{
      event.preventDefault(); const action=byId('membershipAction').value, id=byId('membershipNode').value;
      if(!id || !['add','remove'].includes(action)) return;
      mutate('membership',{action,id}, action==='remove'?
        'Remove metadata voter ' + id + '? This changes Raft membership, not physical storage.':
        'Add already configured node ' + id + ' as a metadata voter?');
    });
    byId('capacityForm').addEventListener('submit',event=>{
      event.preventDefault();
      try {
        const host=byId('capacityHost').value,id=byId('capacityDisk').value.trim(),weight=Number(byId('capacityWeight').value);
        if(!host || !/^[A-Za-z0-9._-]{1,128}$/.test(id) || id==='.' || id==='..' || !Number.isFinite(weight)||weight<=0)
          throw new Error('Enter a single safe disk ID and positive weight.');
        const capacity_bytes=capacityBytes(byId('capacityValue').value,byId('capacityUnit').value);
        mutate('capacity',{host,disk:{id,capacity_bytes,weight,storage_kind:'directory'}},
          'Add directory-backed disk ' + id + ' on ' + host + ' (' + fmtNumber(capacity_bytes) + ' bytes) and schedule rebalance?');
      } catch(e) {setText('clusterResult',e.message);}
    });
    byId('maintenanceForm').addEventListener('submit',event=>{
      event.preventDefault();
      const kind=event.submitter?.value,key=byId('maintenanceKey').value;
      if(!key || !['repair','scrub'].includes(kind)) return;
      mutate(kind,{key},'Start ' + kind + ' for object ' + key + '?');
    });
    byId('rebalanceSubmit').addEventListener('click',()=>mutate('rebalance',{},'Schedule a background rebalance across the existing legacy storage layout?'));
    document.querySelectorAll('[data-tab="cluster"],[data-tab="tasks"]').forEach(tab=>tab.addEventListener('click',()=>{
      if(!stale && snapshot){if(active('cluster'))renderCluster(snapshot);if(active('tasks'))renderTasks(snapshot);}
      refresh();
    }));
    // Explicit refresh only: all console operations share the visitor budget.
  }
  return {mount, capacityBytes, progressInfo, voterIds, mayMutate, rosterIds, isReachable};
})();
if (typeof module !== 'undefined' && module.exports) module.exports = KagiClusterConsole;
else KagiClusterConsole.mount();
