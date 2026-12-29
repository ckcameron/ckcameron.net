/* Untrusted guest serial bridge; only bounded, fixed arguments are translated
 * to the existing portfolio interpreter. No eval, arbitrary URLs or HTML. */
// These are independent limits: serial metadata frames, partial metadata,
// one guest command and the bridge-action count. Native interactive output
// is streamed separately; it must never be reclassified as a browser command.
const MAX_FRAME=700,MAX_PARTIAL=4096,MAX_BYTES=512,MAX_BRIDGES=32;
const BOOT_TIMEOUT=180000;
// Exact old guest help line is an undisclosed Easter egg; preserve all other guest output.
const HIDDEN_HELP="inspect (opt-in local diagnostics) / inspect location (browser permission)";
const PREFIX='PORTFOLIO_BRIDGE ',READY='PORTFOLIO_ZSH_READY',EXIT='PORTFOLIO_ZSH_EXIT',PROFILE_PORTRAIT='PORTFOLIO_PROFILE_PORTRAIT';
const PAGES=new Set(['home','about','experience','career','skills','education','leadership','achievements','software','kagi','architecture','arch','deploy','commonwealth','advocacy','privacy','terminal']);
const BRIDGE=new Set(['open','go','arch','architecture','deploy','cat','cats','sudo','inspect','ports','guess','dice','coin','rps','kagi']);
// Only SGR colors and bold are represented as fixed CSS classes. Drop OSC,
// other escape sequences and C0 characters; never interpret terminal URLs,
// cursor movements, HTML, CSS, or arbitrary network commands.
export function ansiSegments(input){
 const out=[];let fg=null,bg=null,bold=false,text='';
 const flush=()=>{if(text){out.push({text,classes:[fg!==null?'pt-fg-'+fg:'',bg!==null?'pt-bg-'+bg:'',bold?'pt-ansi-bold':''].filter(Boolean)});text='';}};
 const content=String(input).replace(/\x1b\][^\x07\x1b]*(?:\x07|\x1b\\|$)/g,'').replace(/\x1b[P^_].*?(?:\x1b\\|$)/g,'');
 for(let i=0;i<content.length;){
  const c=content[i++];
  if(c==='\x1b'){
   const m=/^\[([0-?]*)([ -/]*)([@-~])/.exec(content.slice(i));
   if(!m){if(i<content.length)i++;continue;}
   i+=m[0].length;if(m[3]!=='m'||m[2]||! /^[\d;]*$/.test(m[1]))continue;
   flush();const params=(m[1]||'0').split(';').map(x=>Number(x||0));
   for(let j=0;j<params.length;j++){
    const n=params[j];if(n===0){fg=bg=null;bold=false;}else if(n===1)bold=true;else if(n===22)bold=false;
    else if(n===39)fg=null;else if(n===49)bg=null;
    else if(n>=30&&n<=37)fg=n-30;else if(n>=90&&n<=97)fg=n-82;
    else if(n>=40&&n<=47)bg=n-40;else if(n>=100&&n<=107)bg=n-92;
    else if(n===38||n===48){
     if(params[j+1]===5&&Number.isInteger(params[j+2])&&params[j+2]>=0&&params[j+2]<=255){if(n===38)fg=params[j+2];else bg=params[j+2];j+=2;}
     else if(params[j+1]===2)j+=4;
    }
   }continue;
  }
  if(c==='\t'||c==='\n'||c>=' '&&c!=='\x7f')text+=c;
 }
 flush();return out;
}
const clean=s=>ansiSegments(s).map(segment=>segment.text).join('');
function accepted(args){
 const [action,...rest]=args;if(!BRIDGE.has(action))return false;
 if(action==='open'||action==='go')return rest.length===1&&PAGES.has(rest[0]);
 if(action==='cat')return rest.length===1&&/^\/home\/ck\/\.cats\/(byte|packet)\.svg$/.test(rest[0]);
 if(action==='inspect')return rest.length===0||(rest.length===1&&rest[0]==='location');
 if(['arch','architecture','deploy','cats','sudo','ports','dice','coin'].includes(action))return rest.length===0;
 if(action==='guess')return rest.length===1&&/^(start|[1-9]|1[0-9]|20)$/.test(rest[0]);
 if(action==='rps')return rest.length===1&&/^(rock|paper|scissors)$/.test(rest[0]);
 if(action!=='kagi')return false;
 if(!rest.length||rest[0]==='help')return rest.length<=1;
 const mode=['import','download'].includes(rest[0])?'live':rest[0];
 const op=['import','download'].includes(rest[0])?rest[0]:rest[1],more=rest.slice(['import','download'].includes(rest[0])?1:2);
 if(mode!=='live'&&mode!=='sim')return false;if(!op)return true;
 const plain=mode==='live'?['start','stop','close','health','session','status','nodes','smoke']:['start','stop','status','ls','failover','restore','smoke'];
 if(plain.includes(op))return !more.length;
 if(mode==='live'&&op==='import')return more.length===2&&/^demo\/[A-Za-z0-9][A-Za-z0-9._-]{0,63}$/.test(more[0])&&more[1].length<=400&&/^https:\/\/[^\s?#]+$/.test(more[1]);
 if(mode==='live'&&op==='download')return more.length===1&&/^demo\/[A-Za-z0-9][A-Za-z0-9._-]{0,63}$/.test(more[0]);
 if(!['put','get','delete','scrub','repair'].includes(op))return false;
 if(!/^demo\/[A-Za-z0-9][A-Za-z0-9._-]{0,63}$/.test(more[0]||''))return false;
 return op==='put'?more.length>=2&&more.slice(1).join(' ').length>0:more.length===1;
}
export function decodeBridgeLine(line){
 if(!line.startsWith(PREFIX))return null;const frame=line.slice(PREFIX.length);
 if(!frame||frame.length>MAX_FRAME||! /^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/.test(frame))return false;
 try{
  const bytes=Uint8Array.from(atob(frame),c=>c.charCodeAt(0));if(bytes.byteLength>MAX_BYTES)return false;
  const raw=new TextDecoder('utf-8',{fatal:true}).decode(bytes);if(!raw.endsWith('\0'))return false;
  const args=raw.slice(0,-1).split('\0');if(args.length>32||args.some(a=>/[\x00-\x1f\x7f]/.test(a))||!accepted(args))return false;
  const command=args.map(a=>'"'+a.replace(/[\\"]/g,'\\$&')+'"').join(' ');
  if(command.length>MAX_BYTES)return false;
  return {args,command,confirmation:args[0]==='kagi'||args[0]==='inspect'};
 }catch(_){return false;}
}
// Directory reports are metadata only. They never grant a browser action.
export function decodeCwdLine(line){
 const prefix='PORTFOLIO_CWD ';
 if(!line.startsWith(prefix))return null;
 const frame=line.slice(prefix.length);
 if(!frame||frame.length>MAX_FRAME||! /^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/.test(frame))return false;
 try{
  const bytes=Uint8Array.from(atob(frame),c=>c.charCodeAt(0));
  if(bytes.length>480)return false;
  const path=new TextDecoder('utf-8',{fatal:true}).decode(bytes);
  return (path==='/home/ckguest'||path.startsWith('/home/ckguest/'))&&!/[\x00-\x1f\x7f]/.test(path)&&!path.split('/').some(x=>x==='.'||x==='..')?path:false;
 }catch(_){return false;}
}
// The guest receives only bounded printable text and explicitly named terminal
// keys. The worker enforces the same allowlist before writing to the isolated NIC-less VM.
export const TERMINAL_KEYS=Object.freeze({
 Enter:'\r',Tab:'\t',Backspace:'\x7f',Delete:'\x1b[3~',Escape:'\x1b',
 ArrowUp:'\x1b[A',ArrowDown:'\x1b[B',ArrowLeft:'\x1b[D',ArrowRight:'\x1b[C',
 Home:'\x1b[H',End:'\x1b[F',PageUp:'\x1b[5~',PageDown:'\x1b[6~',
 'Shift+Tab':'\x1b[Z','Ctrl+C':'\x03','Ctrl+D':'\x04','Ctrl+L':'\x0c','Ctrl+R':'\x12',
 'Ctrl+A':'\x01','Ctrl+E':'\x05','Ctrl+U':'\x15','Ctrl+K':'\x0b','Ctrl+W':'\x17',
 'Ctrl+B':'\x02','Ctrl+F':'\x06','Alt+B':'\x1bb','Alt+F':'\x1bf'
});
export function validTerminalText(value){
 return typeof value==='string'&&value.length>0&&!/[\x00-\x1f\x7f-\x9f]/.test(value)&&new TextEncoder().encode(value).length<=MAX_BYTES;
}
export class SerialDecoder{
 constructor({line,partial,terminal}){Object.assign(this,{line,partial,terminal});this.decoder=new TextDecoder();this.buffer='';this.truncated=false;this.emitted=0;this.ordinary=false;}
 privateLine(value){return value.startsWith('PORTFOLIO_')||'PORTFOLIO_'.startsWith(value)||HIDDEN_HELP.startsWith(value);}
 emit(final){
  if(!this.terminal)return;
  const value=clean(this.buffer);
  // Hold prefixes of hidden metadata until classification, including split UTF8/CSI frames.
  if(!this.ordinary){
   if(this.truncated||this.privateLine(value)&&value!==''&&(!final||value.startsWith('PORTFOLIO_')||value===HIDDEN_HELP))return;
   if(value!==''&&!this.privateLine(value))this.ordinary=true;
  }
  const delta=this.buffer.slice(this.emitted);this.emitted=this.buffer.length;
  if(delta||final)this.terminal(delta+(final?'\n':''));
 }
 push(bytes){
  for(const c of this.decoder.decode(bytes,{stream:true})){
   if(c==='\n'){
    this.emit(true);
    this.line(this.truncated?'[guest line exceeded display limit]':this.buffer.replace(/\r/g,''));
    this.buffer='';this.truncated=false;this.emitted=0;this.ordinary=false;
   }else if(!this.truncated||this.ordinary){
    if(this.buffer.length<MAX_PARTIAL)this.buffer+=c;
    else{
     // Real interactive ZLE can redraw the same line thousands of times
     // without a newline. Drain only classified ordinary screen bytes and
     // keep the metadata line bounded. Never extend or revive a truncated
     // private/unknown line as a bridge request.
     this.emit(false);
     this.truncated=true;
     this.buffer=this.ordinary?c:'';
     this.emitted=0;
    }
   }
  }
  this.emit(false);
  const p=clean(this.buffer),hidden=this.truncated||p.startsWith('PORTFOLIO_');this.partial(hidden?'':p,hidden?[]:ansiSegments(this.buffer));
 }
}
// Only a local timezone ID and bounded UTC offset reach the disposable VM.
// Neither value is requested from nor sent to any remote service.
export function visitorClockSettings(zone,offset){
 const safeZone=typeof zone==='string'&&zone.length<=128&&/^[A-Za-z0-9_+\-]+(?:\/[A-Za-z0-9_+\-]+)*$/.test(zone)?zone:'none';
 return {zone:safeZone,offset:Number.isInteger(offset)&&Math.abs(offset)<=840?offset:0};
}
export class BrowserZsh{
 constructor({workerUrl=new URL('worker.js',import.meta.url),createWorker,onOutput=()=>{},onPartial=()=>{},onTerminal=null,onState=()=>{},onBridge=()=>{},onPortrait=()=>{},onImage=()=>{},onLanguage=()=>{},onDirectory=()=>{},onPrompt=()=>{},onClose=()=>{}}={}){
  this.workerUrl=workerUrl;this.createWorker=createWorker||(url=>new Worker(url,{type:'module',name:'portfolio-zsh'}));
  Object.assign(this,{onOutput,onPartial,onTerminal,onState,onBridge,onPortrait,onImage,onLanguage,onDirectory,onPrompt,onClose,state:'idle',worker:null,timers:[],bridges:0});
 }
 start(){
  if(this.worker)return;this.state='booting';this.bridges=0;this.onState(this.state);
  this.decoder=new SerialDecoder({line:l=>this.line(l),terminal:this.onTerminal,partial:(value,segments)=>{if(value&&HIDDEN_HELP.startsWith(value))this.onPartial('',[]);else this.onPartial(value,segments);}});let worker;
  try{worker=this.createWorker(this.workerUrl);}catch(_){this.close('Zsh could not start in this browser. Check WebAssembly support and retry.');return;}
  this.worker=worker;worker.onmessage=({data})=>{
   if(this.worker!==worker||!data)return;
   if(data.type==='serial'&&data.bytes instanceof Uint8Array&&data.bytes.length<=4096)this.decoder.push(data.bytes);
   else if(data.type==='error')this.close(String(data.message||'Guest error').slice(0,200));
  };
  worker.onerror=()=>{if(this.worker===worker)this.close('Guest emulator failed to load. Check asset availability and browser WebAssembly support.');};
  this.timers.push(setTimeout(()=>{if(this.worker===worker&&this.state!=='ready')this.close('Zsh boot timed out; session discarded. Retry Start Zsh.');},BOOT_TIMEOUT));
 }
 line(line){
  if(line===READY&&this.state==='booting'){this.state='ready';this.timers.forEach(clearTimeout);this.timers.length=0;this.onState(this.state);return;}
  // Fixed local portrait signal: no arguments, external URL, general image
  // protocol or remote/browser action quota. Exact line only, in ready state.
  const prompt=({PORTFOLIO_PROMPT_READY:'ready',PORTFOLIO_PROMPT_EMPTY:'empty',PORTFOLIO_PROMPT_DRAFT:'draft'})[line];
  if(['ready','empty','draft'].includes(prompt)){if(this.state==='ready')this.onPrompt(prompt);return;}
  const directory=decodeCwdLine(line);if(directory!==null){if(directory&&this.state==='ready')this.onDirectory(directory);return;}
  if(line===PROFILE_PORTRAIT){if(this.state==='ready')this.onPortrait();return;}
  // The parent renderer independently checks an exact immutable image ID map.
  if(line.startsWith('PORTFOLIO_LANGUAGE ')){const language=line.slice(19);if(this.state==='ready'&&['en','de','ja','es'].includes(language))this.onLanguage(language);return;}
  if(line.startsWith('PORTFOLIO_IMAGE ')){const id=line.slice(16);if(this.state==='ready'&&/^[a-z0-9-]{1,64}$/.test(id))this.onImage(id);return;}
  if(line===EXIT&&this.worker){this.close('Guest exited; RAM session discarded.');return;}
  if(line.startsWith(PREFIX)){
   const request=decodeBridgeLine(line);
   if(request&&this.state==='ready'){if(++this.bridges<=MAX_BRIDGES)this.onBridge(request);else if(this.bridges===MAX_BRIDGES+1)this.onOutput('Browser-action quota exhausted. Native shell is still available.');}
   else this.onOutput('[ignored invalid browser-action request]');return;
  }
  if(clean(line)===HIDDEN_HELP)return;
  if(!this.onTerminal)this.onOutput(clean(line),ansiSegments(line));
 }
 probeDirectory(){
  if(this.state!=='ready'||!this.worker)return false;
  this.worker.postMessage({type:'directory-probe'});return true;
 }
 send(line){
  if(this.state!=='ready'||!this.worker||typeof line!=='string'||/[\x00-\x1f\x7f]/.test(line)||new TextEncoder().encode(line).length>MAX_BYTES)return false;
  this.worker.postMessage({type:'line',line});return true;
 }
 text(value){
  if(this.state!=='ready'||!this.worker||!validTerminalText(value))return false;
  this.worker.postMessage({type:'text',value});return true;
 }
 paste(value){
  if(this.state!=='ready'||!this.worker||!validTerminalText(value))return false;
  this.worker.postMessage({type:'paste',value});return true;
 }
 key(name){
  if(this.state!=='ready'||!this.worker||!Object.hasOwn(TERMINAL_KEYS,name))return false;
  this.worker.postMessage({type:'key',name});return true;
 }
 interrupt(){if(this.state==='ready'&&this.worker){this.worker.postMessage({type:'interrupt'});}}
 pause(hidden){if(this.worker)this.worker.postMessage({type:hidden?'pause':'resume'});}
 close(reason='Guest stopped; RAM session discarded.'){
  const active=Boolean(this.worker||this.state!=='idle');this.worker?.terminate();this.worker=null;
  this.timers.forEach(clearTimeout);this.timers.length=0;
  this.state='idle';this.decoder=null;this.onPartial('');if(active){this.onState('idle');this.onClose(reason);}
 }
}
