/* Bounded first-party serial terminal renderer for ZLE. Native cursor and edit
 * operations mutate only text cells. No markup, hyperlinks, host commands or OSC. */
import {columnWidth} from "./width.js";
const MAX_COLUMNS=160, MAX_ROWS=300;
const clamp=(n,lo,hi)=>Math.min(hi,Math.max(lo,n));
const blank=()=>({text:' ',classes:[]});
export class TerminalScreen{
 constructor({columns=160,rows=MAX_ROWS,viewportRows=40,render=()=>{},remove=()=>{},clear=()=>{}}={}){
  this.columns=clamp(columns,20,MAX_COLUMNS);this.maxRows=clamp(rows,24,MAX_ROWS);this.viewportRows=clamp(viewportRows,1,this.maxRows);
  Object.assign(this,{render,remove,clear});this.reset();
 }
 reset(){
  this.clear();this.lines=[];this.nextId=0;this.row=0;this.col=0;this.fg=null;this.bg=null;this.bold=false;this.reverse=false;
  this.cursorVisible=true;this.bracketedPaste=false;this.escape='';this.kind='';this.saved=null;this.ensure(0);
 }
 ensure(index){
  while(this.lines.length<=index)this.lines.push({id:this.nextId++,cells:[],dirty:true});
  while(this.lines.length>this.maxRows){const line=this.lines.shift();this.remove(line.id);this.row=Math.max(0,this.row-1);index--;}
  return this.lines[clamp(index,0,this.lines.length-1)];
 }
 current(){return this.ensure(this.row);}
 mark(){this.current().dirty=true;}
 classes(){
  const fg=this.reverse?this.bg:this.fg,bg=this.reverse?this.fg:this.bg;
  return [fg===null?'':'pt-fg-'+fg,bg===null?'':'pt-bg-'+bg,this.bold?'pt-ansi-bold':'',this.reverse?'pt-ansi-reverse':''].filter(Boolean);
 }
 moveRow(n){this.mark();this.row=clamp(n,0,this.maxRows-1);this.ensure(this.row);this.mark();}
 newline(){
  this.mark();
  if(this.row===this.maxRows-1){this.remove(this.lines.shift().id);this.lines.push({id:this.nextId++,cells:[],dirty:true});}
  else {this.row++;this.ensure(this.row);}
  this.mark();
 }
 text(ch){
  const width=columnWidth(ch);
  if(width===0&&this.col>0){
   const line=this.current();let i=this.col-1;
   while(i>0&&line.cells[i]?.continuation)i--;
   if(line.cells[i]){line.cells[i].text+=ch;line.dirty=true;return;}
  }
  if(this.col+Math.max(1,width)>this.columns){this.col=0;this.newline();}
  const line=this.current();while(line.cells.length<this.col)line.cells.push(blank());
  if(line.cells[this.col]?.continuation&&this.col>0)line.cells[this.col-1]=blank();
  if(line.cells[this.col]?.wide)line.cells[this.col+1]=blank();
  const classes=this.classes();line.cells[this.col++]={text:ch,classes,wide:width===2};
  if(width===2)line.cells[this.col++]={text:'',classes,continuation:true};
  line.dirty=true;
 }
 sgr(params){
  for(let i=0;i<params.length;i++){
   const n=params[i];if(n===0){this.fg=this.bg=null;this.bold=this.reverse=false;}
   else if(n===1)this.bold=true;else if(n===22)this.bold=false;else if(n===7)this.reverse=true;else if(n===27)this.reverse=false;
   else if(n===39)this.fg=null;else if(n===49)this.bg=null;
   else if(n>=30&&n<=37)this.fg=n-30;else if(n>=90&&n<=97)this.fg=n-82;
   else if(n>=40&&n<=47)this.bg=n-40;else if(n>=100&&n<=107)this.bg=n-92;
   else if((n===38||n===48)&&params[i+1]===5&&Number.isInteger(params[i+2])){const v=clamp(params[i+2],0,255);if(n===38)this.fg=v;else this.bg=v;i+=2;}
   else if((n===38||n===48)&&params[i+1]===2)i+=4; // ignore unbounded true-color styling
  }
 }
 csi(seq){
  const m=/^([?]?)([0-9;]*)([ -/]*)([@-~])$/.exec(seq);if(!m||m[3])return;
  const params=m[2].split(';').map(v=>clamp(Number(v||0),0,9999)),n=params[0]||1,op=m[4];
  if(m[1]==='?'){if(['h','l'].includes(op)){if(params[0]===25){this.cursorVisible=op==='h';this.mark();}else if(params[0]===2004)this.bracketedPaste=op==='h';}return;}
  this.mark();const cells=this.current().cells;
  switch(op){
   case 'm':this.sgr(params);break;
   case 'A':this.moveRow(this.row-n);break;
   case 'B':this.moveRow(this.row+n);break;
   case 'C':this.col=clamp(this.col+n,0,this.columns);break;
   case 'D':this.col=clamp(this.col-n,0,this.columns);break;
   case 'E':this.moveRow(this.row+n);this.col=0;break;
   case 'F':this.moveRow(this.row-n);this.col=0;break;
   case 'G':case '`':this.col=clamp(n-1,0,this.columns);break;
   case 'H':case 'f':this.moveRow(Math.max(0,this.lines.length-this.viewportRows)+n-1);this.col=clamp((params[1]||1)-1,0,this.columns);break;
   case 'd':this.moveRow(Math.max(0,this.lines.length-this.viewportRows)+n-1);break;
   case 'K':
    if(params[0]===2)cells.length=0;
    else if(params[0]===1){for(let i=0;i<=Math.min(this.col,cells.length-1);i++)cells[i]=blank();}
    else cells.length=Math.min(cells.length,this.col);
    break;
   case 'J':
    if(params[0]===2||params[0]===3){this.reset();break;}
    if(params[0]===0){
     cells.length=Math.min(cells.length,this.col);
     for(let i=this.row+1;i<this.lines.length;i++){this.lines[i].cells=[];this.lines[i].dirty=true;}
    }else if(params[0]===1){for(let i=0;i<this.row;i++){this.lines[i].cells=[];this.lines[i].dirty=true;}for(let i=0;i<=Math.min(this.col,cells.length-1);i++)cells[i]=blank();}
    break;
   case '@':cells.splice(this.col,0,...Array.from({length:Math.min(n,this.columns)},blank));cells.length=Math.min(cells.length,this.columns);break;
   case 'P':cells.splice(this.col,n);break;
   case 'X':for(let i=this.col;i<Math.min(cells.length,this.col+n);i++)cells[i]=blank();break;
   case 's':this.saved=[this.row,this.col];break;
   case 'u':if(this.saved){this.moveRow(this.saved[0]);this.col=this.saved[1];}break;
  }
 }
 write(raw){
  for(const ch of raw){
   if(this.kind==='string'){if(ch==='\x07'){this.kind='';}else if(ch==='\x1b'){this.kind='string-end';}continue;}
   if(this.kind==='string-end'){this.kind=ch==='\\'?'':'string';continue;}
   if(this.kind==='escape'){
    this.kind='';if(ch==='['){this.kind='csi';this.escape='';}
    else if(']P_^'.includes(ch)){this.kind='string';}
    else if(ch==='7'){this.saved=[this.row,this.col];}
    else if(ch==='8'&&this.saved){this.moveRow(this.saved[0]);this.col=this.saved[1];}
    else if(ch==='D'){this.newline();}
    else if(ch==='E'){this.newline();this.col=0;}
    else if(ch==='M'){this.moveRow(this.row-1);}
    else if(ch==='('||ch===')'){this.kind='charset';}
    continue;
   }
   if(this.kind==='charset'){this.kind='';continue;}
   if(this.kind==='csi'){
    if(/[@-~]/.test(ch)){this.csi(this.escape+ch);this.kind='';this.escape='';}
    else if(this.escape.length<48)this.escape+=ch;
    else{this.escape='';this.kind='';}
    continue;
   }
   if(ch==='\x1b'){this.kind='escape';continue;}
   if(ch==='\r'){this.mark();this.col=0;continue;}
   if(ch==='\n'){this.newline();this.col=0;continue;}
   if(ch==='\b'){this.mark();this.col=Math.max(0,this.col-1);continue;}
   if(ch==='\t'){this.mark();this.col=Math.min(this.columns,(Math.floor(this.col/8)+1)*8);continue;}
   if(ch>=' '&&ch!=='\x7f')this.text(ch);
  }
  this.mark();this.flush();
 }
 flush(){
  for(let i=0;i<this.lines.length;i++){
   const line=this.lines[i];if(!line.dirty)continue;line.dirty=false;
   this.render(line.id,line.cells,i===this.row&&this.cursorVisible?this.col:null);
  }
 }
}
