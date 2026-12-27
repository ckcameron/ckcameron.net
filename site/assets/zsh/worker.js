/* Dedicated disposable guest worker. Fixed local assets, no NIC, no host disk
 * or filesystem, no credentials. Only bounded serial bytes cross the boundary. */
import {V86} from './v86.js';
const BASE=new URL('./',self.location.href),encoder=new TextEncoder();
const MAX_INPUT=512,MAX_OUTPUT=512*1024,MAX_LIFETIME_MS=10*60*1000;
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
async function start(){
 const [bios,vga,kernel,ramdisk]=await Promise.all(['seabios.bin','vgabios.bin','kernel.bin','initrd.cpio.gz'].map(asset));
 if(dead)return;
 vm=new V86({wasm_path:new URL('v86.wasm',BASE).href,memory_size:128*1024*1024,vga_memory_size:2*1024*1024,autostart:true,
   disable_keyboard:true,disable_mouse:true,disable_speaker:true,
   // Pinned v86 instantiates a NIC only for ne2k and virtio; verified loopback-only.
   net_device:{type:'none'},bios,vga_bios:vga,bzimage:kernel,initrd:ramdisk,
   cmdline:'console=ttyS0,115200n8 loglevel=3 rdinit=/init panic=1'});
 vm.add_listener('serial0-output-byte',byte=>{
   if(dead)return;if(++count>MAX_OUTPUT)return fatal('Guest output quota exhausted; session discarded.');
   pending.push(byte);if(pending.length>=4096)flush();else if(!timer)timer=setTimeout(flush,35);
 });
 self.postMessage({type:'booting'});setTimeout(()=>fatal('Guest session time limit reached; session discarded.'),MAX_LIFETIME_MS);
}
self.addEventListener('message',({data})=>{
 if(!vm||dead||!data||typeof data!=='object')return;
 if(data.type==='line'){
   if(typeof data.line!=='string'||data.line.length>MAX_INPUT||/[\x00-\x1f\x7f]/.test(data.line)||encoder.encode(data.line).length>MAX_INPUT)return;
   vm.serial_send_bytes(0,encoder.encode(data.line+'\r'));
 }else if(data.type==='interrupt')vm.serial_send_bytes(0,Uint8Array.of(3));
 else if(data.type==='pause')void vm.stop();else if(data.type==='resume')void vm.run();
});
start().catch(e=>fatal('Could not boot guest: '+String(e?.message||e)));
