/* Export Zsh's normal completion dump from a fresh, public, NIC-less guest.
 * No package scripts run on the host; the only executed shell lives in v86.
 * Run after build_zsh_guest.py --without-completion-cache. The Python cache
 * packer independently validates the dump metadata and immutable fpath.
 */
import fs from 'node:fs';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {gunzipSync} from 'node:zlib';
import {pathToFileURL,fileURLToPath} from 'node:url';

const output=process.argv[2];
if(!output)throw Error('Usage: node scripts/zsh/capture_completion_cache.mjs NEW_OUTPUT_DIRECTORY [ASSET_DIRECTORY]');
if(fs.existsSync(output))throw Error('Output directory must not already exist');
const assets=process.argv[3]||fileURLToPath(new URL('../../site/assets/zsh/',import.meta.url));
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const read=name=>{
 if(path.basename(name)!==name)throw Error('Invalid runtime asset path');
 return fs.readFileSync(path.join(assets,name));
};
const runtime=JSON.parse(read('runtime-assets.json'));
const checked=name=>{
 const bytes=read(name),pin=runtime[name];
 if(!pin||bytes.length!==pin.size_bytes||sha(bytes)!==pin.sha256)throw Error('Runtime mismatch '+name);
 return bytes;
};
const plan=JSON.parse(checked('ramdisk-parts.json'));
if(plan.version!==1||!Array.isArray(plan.parts)||plan.parts.length<1||plan.parts.length>32)throw Error('Invalid part plan');
const packed=Buffer.concat(plan.parts.map((part,index)=>{
 const bytes=checked(part.name);
 if(part.name!==('ramdisk-'+String(index).padStart(3,'0')+'-'+part.sha256.slice(0,16)+'.bin')
     ||bytes.length!==part.size_bytes||bytes.length>1536*1024||sha(bytes)!==part.sha256)throw Error('Bad ramdisk part');
 return bytes;
}));
if(packed.length!==plan.size_bytes||packed.length>32*1024*1024||sha(packed)!==plan.sha256)throw Error('Compressed initrd mismatch');
const raw=gunzipSync(packed,{maxOutputLength:64*1024*1024});
if(raw.length!==plan.raw_size_bytes||sha(raw)!==plan.raw_sha256)throw Error('Expanded initrd mismatch');
// Refuse to export a cached image's old dump. The disposable guest must
// create it by running the real, audited completion initialization.
let secureCompfix=false;
for(let pos=0;pos+110<=raw.length;){
 if(raw.toString('ascii',pos,pos+6)!=='070701')throw Error('Invalid CPIO');
 const count=parseInt(raw.toString('ascii',pos+94,pos+102),16);
 const size=parseInt(raw.toString('ascii',pos+54,pos+62),16);
 const name=raw.toString('utf8',pos+110,pos+110+count-1);
 if(name==='TRAILER!!!')break;
 if(name==='home/ckguest/.cache/oh-my-zsh/.zcompdump-portfolio-5.9')throw Error('Build without the completion cache first');
 const dataStart=(pos+110+count+3)&~3;
 if(name==='home/ckguest/.zshrc')secureCompfix=raw.toString('utf8',dataStart,dataStart+size).includes('ZSH_DISABLE_COMPFIX=false');
 pos=dataStart+size;
 pos=(pos+3)&~3;
}
if(!secureCompfix)throw Error('Cache capture requires secure compfix');
for(const name of ['v86.js','v86.wasm','v86-fallback.wasm','seabios.bin','vgabios.bin','kernel.bin'])checked(name);
const {V86}=await import(pathToFileURL(path.resolve(assets,'v86.js')));
const buffer=bytes=>({buffer:bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength)});
const vm=new V86({
 wasm_path:path.resolve(assets,'v86.wasm'),memory_size:256*1024*1024,vga_memory_size:2*1024*1024,
 autostart:false,disable_keyboard:true,disable_mouse:true,disable_speaker:true,net_device:{type:'none'},
 bios:buffer(checked('seabios.bin')),vga_bios:buffer(checked('vgabios.bin')),
 bzimage:buffer(checked('kernel.bin')),initrd:buffer(raw),
 cmdline:'console=ttyS0,115200n8 loglevel=3 rdinit=/init panic=1 portfolio.tz=Etc/UTC portfolio.tzoffset=0 portfolio.language=en'
});
const started=performance.now();
let serial='',shellReady=false,requested=false;
const command="printf '\\nCACHE_BEGIN\\n'; /bin/busybox base64 \"$ZSH_COMPDUMP\"; printf '\\nCACHE_END\\nFPATH_BEGIN\\n'; print -rl -- ${fpath[@]}; printf 'FPATH_END\\n'";
vm.add_listener('emulator-loaded',()=>void vm.run());
vm.add_listener('serial0-output-byte',byte=>{
 serial+=String.fromCharCode(byte);
 if(serial.length>512*1024)throw Error('Completion capture exceeded output quota');
 if(byte!==10)return;
 if(/(?:^|\n)PORTFOLIO_ZSH_READY\r?\n$/.test(serial))shellReady=true;
 if(shellReady&&!requested&&/(?:^|\n)PORTFOLIO_PROMPT_READY\r?\n$/.test(serial)){
  if(/insecure completion|compinit:|function file not found|permission denied/i.test(serial))throw Error("Guest startup warning; refusing completion capture");
  requested=true;
  console.log('Native prompt ready in',((performance.now()-started)/1000).toFixed(3),'seconds; counter',vm.get_instruction_counter());
  setTimeout(()=>vm.serial_send_bytes(0,new TextEncoder().encode(command+'\r')),1000);
 }
 if(!requested||!serial.endsWith('FPATH_END\r\n'))return;
 const cache=serial.match(/\nCACHE_BEGIN\r?\n([A-Za-z0-9+/=\r\n]+)CACHE_END\r?\n/);
 const found=serial.match(/\nFPATH_BEGIN\r?\n([\s\S]+?)FPATH_END\r?\n/);
 if(!cache||!found)throw Error('Missing generated cache or fpath');
 const dump=Buffer.from(cache[1].replace(/\s/g,''),'base64');
 const paths=found[1].trim().split(/\r?\n/);
 if(dump.length<1000||dump.length>200000)throw Error('Invalid completion dump size');
 fs.mkdirSync(output);
 fs.writeFileSync(path.join(output,'completion.zcompdump'),dump,{flag:'wx'});
 fs.writeFileSync(path.join(output,'fpath.json'),JSON.stringify(paths,null,2)+'\n',{flag:'wx'});
 console.log('Captured',dump.length,'bytes from',paths.length,'native fpath entries',sha(dump));
 process.exit(0);
});
setTimeout(()=>{console.error('Completion capture timed out; no cache released');process.exit(2)},480000);
