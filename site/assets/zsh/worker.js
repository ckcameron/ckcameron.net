/* Dedicated disposable guest worker. Fixed local assets, no NIC, no host disk
 * or filesystem, no credentials. Only bounded serial bytes and fixed boot
 * status/counter messages cross the boundary. */
import {V86} from './v86.js';
import {TERMINAL_KEYS,validTerminalText,visitorClockSettings,inflateRamdisk,BOOT_PROGRESS_INTERVAL,BOOT_CAP} from './client.js';
const BASE=new URL('./',self.location.href),encoder=new TextEncoder();
const MAX_INPUT=512,MAX_OUTPUT=512*1024;
const pending=[];let vm=null,dead=false,count=0,timer=null;
let initialized=false,paused=false,allowNative=false,runQueue=Promise.resolve(),bootSampler=null,sampleLimit=null;
function stopSampling(){clearInterval(bootSampler);clearTimeout(sampleLimit);bootSampler=sampleLimit=null;}
function syncRunState(){
 // Pause requests can arrive before assets download and before v86 exists.
 // Serialize stop/run so a quick visibility change cannot leave the VM paused.
 runQueue=runQueue.then(async()=>{
  if(dead||!initialized)return;
  if(paused){if(vm.is_running())await vm.stop();}
  else if(!vm.is_running())await vm.run();
 }).catch(e=>fatal('Guest emulator failed: '+String(e?.message||e)));
}
function sampleBoot(){
 let last=0;
 bootSampler=setInterval(()=>{
  if(dead||paused||!vm.is_running())return;
  const counter=vm.get_instruction_counter();
  if(counter!==last){last=counter;self.postMessage({type:'boot-progress',counter});}
 },BOOT_PROGRESS_INTERVAL);
 // A cached earlier client might never send boot-complete. This retires
 // only the sampler, never the running guest.
 sampleLimit=setTimeout(stopSampling,BOOT_CAP);
}
function flush(){
 clearTimeout(timer);timer=null;if(dead||!pending.length)return;
 const bytes=Uint8Array.from(pending.splice(0));self.postMessage({type:'serial',bytes},[bytes.buffer]);
}
function fatal(message){
 if(dead)return;flush();dead=true;stopSampling();self.postMessage({type:'error',message});
 try{vm?.stop();}catch(_){}self.close();
}
async function asset(name){
 const r=await fetch(new URL(name,BASE),{credentials:'omit',redirect:'error'});
 if(!r.ok)throw Error('Guest asset unavailable: '+name+' ('+r.status+')');
 return {buffer:await r.arrayBuffer()};
}
async function sha256(data){
 const digest=await crypto.subtle.digest('SHA-256',data);
 return [...new Uint8Array(digest)].map(b=>b.toString(16).padStart(2,'0')).join('');
}
async function ramdisk(){
 const manifestResponse=await fetch(new URL('ramdisk-parts.json',BASE),{credentials:'omit',redirect:'error'});
 if(!manifestResponse.ok)throw Error('Missing guest ramdisk manifest');
 const manifest=await manifestResponse.json();
 const validSHA=s=>typeof s==='string'&&/^[a-f0-9]{64}$/.test(s);
 if(manifest.version!==1||!Number.isInteger(manifest.size_bytes)||manifest.size_bytes<1||manifest.size_bytes>32*1024*1024||!validSHA(manifest.sha256)||!Array.isArray(manifest.parts)||manifest.parts.length<1||manifest.parts.length>32)throw Error('Invalid guest ramdisk manifest');
 let size=0;
 const checked=await Promise.all(manifest.parts.map(async (part,index)=>{
  if(!validSHA(part.sha256)||part.name!==('ramdisk-'+String(index).padStart(3,'0')+'-'+part.sha256.slice(0,16)+'.bin')||!Number.isInteger(part.size_bytes)||part.size_bytes<1||part.size_bytes>1536*1024)throw Error('Invalid guest ramdisk part');
  const {buffer}=await asset(part.name);
  if(buffer.byteLength!==part.size_bytes||await sha256(buffer)!==part.sha256)throw Error('Guest ramdisk part integrity failure');
  size+=buffer.byteLength;return new Uint8Array(buffer);
 }));
 if(size!==manifest.size_bytes)throw Error('Guest ramdisk size mismatch');
 const joined=new Uint8Array(size);let offset=0;
 for(const part of checked){joined.set(part,offset);offset+=part.length;}
 if(await sha256(joined)!==manifest.sha256)throw Error('Guest ramdisk integrity failure');
 // The compressed SHA is verified before any native decompression. Older
 // manifests lacking expanded metadata retain the verified compressed path.
 self.postMessage({type:'boot-phase',phase:'initializing'});
 return allowNative?inflateRamdisk(joined.buffer,manifest):{buffer:joined.buffer};
}
async function start(){
 const [bios,vga,kernel,guestRamdisk]=await Promise.all([...['seabios.bin','vgabios.bin','kernel.bin'].map(asset),ramdisk()]);
 if(dead)return;
 let zone;try{zone=Intl.DateTimeFormat().resolvedOptions().timeZone;}catch(_){}
 const clock=visitorClockSettings(zone,new Date().getTimezoneOffset());
 const requested=new URL(self.location.href).searchParams.get('lang');const language=['en','de','ja','es'].includes(requested)?requested:'en';
 vm=new V86({wasm_path:new URL('v86.wasm',BASE).href,memory_size:256*1024*1024,vga_memory_size:2*1024*1024,autostart:false,fastboot:true,
   disable_keyboard:true,disable_mouse:true,disable_speaker:true,
   // Pinned v86 instantiates a NIC only for ne2k and virtio; verified loopback-only.
   net_device:{type:'none'},uart1:true,bios,vga_bios:vga,bzimage:kernel,initrd:guestRamdisk,
   // v86 has one emulated CPU and a legacy timer. Use periodic kernel
   // timers to avoid high-resolution timer overruns under browser scheduling.
   // Keep the kernel lockup detectors and boot watchdog enabled.
   cmdline:'console=ttyS0,115200n8 loglevel=3 rdinit=/init panic=1 highres=off portfolio.tz='+clock.zone+' portfolio.tzoffset='+clock.offset+' portfolio.language='+language});
 vm.add_listener('serial0-output-byte',byte=>{
   if(dead)return;if(++count>MAX_OUTPUT)return fatal('Guest output quota exhausted; session discarded.');
   pending.push(byte);if(pending.length>=4096)flush();else if(!timer)timer=setTimeout(flush,35);
 });
 // The additional UART carries bounded request/response frames, not a NIC.
 // Count all bytes, including malformed frames, against a finite guest budget.
 let curlFrame='',curlOverflow=false,curlBytes=0;
 vm.add_listener('serial1-output-byte',byte=>{
   if(dead)return;
   if(++curlBytes>160*1024)return fatal('Guest HTTP bridge quota exhausted.');
   if(byte===10){
     if(!curlOverflow)self.postMessage({type:'curl-request',frame:curlFrame});
     curlFrame='';curlOverflow=false;return;
   }
   if(curlFrame.length<4096&&byte>=32&&byte<=126)curlFrame+=String.fromCharCode(byte);
   else curlOverflow=true;
 });
 // The pinned v86 sends emulator-loaded after all initialization is done.
 // This message changes status only; CPU samples begin once it really runs.
 vm.add_listener('emulator-loaded',()=>{
  if(dead)return;initialized=true;
  self.postMessage({type:'boot-phase',phase:'loaded'});
  sampleBoot();syncRunState();
 });
}
self.addEventListener('message',({data})=>{
 if(dead||!data||typeof data!=='object')return;
 if(data.type==='memory-policy'){if(typeof data.allowNative==='boolean')allowNative=data.allowNative;return;}
 if(data.type==='boot-complete'){stopSampling();return;}
 if(data.type==='pause'||data.type==='resume'){paused=data.type==='pause';syncRunState();return;}
 if(!initialized)return;
 if(data.type==='curl-reply'){
   if(typeof data.frame==='string'&&data.frame.length<=4096&&/^[ -~]+\n$/.test(data.frame))
     vm.serial_send_bytes(1,encoder.encode(data.frame));
 }else if(data.type==='line'){
   if(typeof data.line!=='string'||data.line.length>MAX_INPUT||/[\x00-\x1f\x7f]/.test(data.line)||encoder.encode(data.line).length>MAX_INPUT)return;
   vm.serial_send_bytes(0,encoder.encode(data.line+'\r'));
 }else if(data.type==='directory-probe'){
   // Fixed private ZLE widget key: never accept a caller-supplied escape.
   vm.serial_send_bytes(0,encoder.encode('\x1b[777~'));
 }else if(data.type==='text'){
   if(validTerminalText(data.value))vm.serial_send_bytes(0,encoder.encode(data.value));
 }else if(data.type==='paste'){
   // The only paste escape framing is fixed and printable content is bounded.
   if(validTerminalText(data.value))vm.serial_send_bytes(0,encoder.encode('\x1b[200~'+data.value+'\x1b[201~'));
 }else if(data.type==='key'){
   if(Object.hasOwn(TERMINAL_KEYS,data.name))vm.serial_send_bytes(0,encoder.encode(TERMINAL_KEYS[data.name]));
 }else if(data.type==='interrupt')vm.serial_send_bytes(0,Uint8Array.of(3));

});
start().catch(e=>fatal('Could not boot guest: '+String(e?.message||e)));
