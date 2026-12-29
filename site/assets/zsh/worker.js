/* Dedicated disposable guest worker. Fixed local assets, no NIC, no host disk
 * or filesystem, no credentials. Only bounded serial bytes cross the boundary. */
import {V86} from './v86.js';
import {TERMINAL_KEYS,validTerminalText,visitorClockSettings} from './client.js';
const BASE=new URL('./',self.location.href),encoder=new TextEncoder();
const MAX_INPUT=512,MAX_OUTPUT=512*1024;
const pending=[];let vm=null,dead=false,count=0,timer=null;
function flush(){
 clearTimeout(timer);timer=null;if(dead||!pending.length)return;
 const bytes=Uint8Array.from(pending.splice(0));self.postMessage({type:'serial',bytes},[bytes.buffer]);
}
function fatal(message){
 if(dead)return;flush();dead=true;self.postMessage({type:'error',message});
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
 return {buffer:joined.buffer};
}
async function start(){
 const [bios,vga,kernel,guestRamdisk]=await Promise.all([...['seabios.bin','vgabios.bin','kernel.bin'].map(asset),ramdisk()]);
 if(dead)return;
 let zone;try{zone=Intl.DateTimeFormat().resolvedOptions().timeZone;}catch(_){}
 const clock=visitorClockSettings(zone,new Date().getTimezoneOffset());
 const requested=new URL(self.location.href).searchParams.get('lang');const language=['en','de','ja','es'].includes(requested)?requested:'en';
 vm=new V86({wasm_path:new URL('v86.wasm',BASE).href,memory_size:256*1024*1024,vga_memory_size:2*1024*1024,autostart:true,
   disable_keyboard:true,disable_mouse:true,disable_speaker:true,
   // Pinned v86 instantiates a NIC only for ne2k and virtio; verified loopback-only.
   net_device:{type:'none'},bios,vga_bios:vga,bzimage:kernel,initrd:guestRamdisk,
   cmdline:'console=ttyS0,115200n8 loglevel=3 rdinit=/init panic=1 portfolio.tz='+clock.zone+' portfolio.tzoffset='+clock.offset+' portfolio.language='+language});
 vm.add_listener('serial0-output-byte',byte=>{
   if(dead)return;if(++count>MAX_OUTPUT)return fatal('Guest output quota exhausted; session discarded.');
   pending.push(byte);if(pending.length>=4096)flush();else if(!timer)timer=setTimeout(flush,35);
 });
 self.postMessage({type:'booting'});
}
self.addEventListener('message',({data})=>{
 if(!vm||dead||!data||typeof data!=='object')return;
 if(data.type==='line'){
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
 else if(data.type==='pause')void vm.stop();else if(data.type==='resume')void vm.run();
});
start().catch(e=>fatal('Could not boot guest: '+String(e?.message||e)));
