/* Six real navigation faces in an original CSS 3D cube. No canvas picking,
 * autoplay, remote code or terminal execution. Normal links work without JS.
 */
(() => {
  'use strict';
  const hub=document.querySelector('.cube-hub');
  if (!hub) return;
  const cube=hub.querySelector('#portfolio-cube');
  const scene=hub.querySelector('.cube-scene');
  const controls=Array.from(hub.querySelectorAll('.cube-select'));
  const faces=Array.from(cube.querySelectorAll('.cube-face'));
  const status=hub.querySelector('#cube-status');
  const keys=controls.map(button=>button.dataset.faceTarget);
  function select(key,focus=false) {
    const index=keys.indexOf(key);
    if(index<0) return;
    cube.dataset.activeFace=key;
    for(const face of faces) {
      const active=face.dataset.face===key;
      face.inert=!active;
      if(active) face.removeAttribute('aria-hidden');
      else face.setAttribute('aria-hidden','true');
    }
    for(const button of controls) {
      button.setAttribute('aria-pressed',String(button.dataset.faceTarget===key));
    }
    status.textContent='Face '+String(index+1).padStart(2,'0')+' / '+String(keys.length).padStart(2,'0')+' · '+controls[index].textContent;
    if(focus) controls[index].focus();
  }
  // All controls remain in the tab order. Arrow keys, Home and End are
  // shortcuts in this group only, never captured from the guest console.
  const current=()=>keys.indexOf(cube.dataset.activeFace);
  const step=(delta,focus=false)=>select(keys[(current()+delta+keys.length)%keys.length],focus);
  for(const button of controls) button.addEventListener('click',()=>select(button.dataset.faceTarget));
  hub.querySelector('.cube-controls').addEventListener('keydown',event=>{
    let action;
    if(event.key==='ArrowRight'||event.key==='ArrowDown') action=()=>step(1,true);
    else if(event.key==='ArrowLeft'||event.key==='ArrowUp') action=()=>step(-1,true);
    else if(event.key==='Home') action=()=>select(keys[0],true);
    else if(event.key==='End') action=()=>select(keys[keys.length-1],true);
    if(action) {event.preventDefault();action();}
  });
  for(const control of document.querySelectorAll('button[data-cube-preview]')) {
    control.addEventListener('click',()=>select(control.dataset.cubePreview));
  }
  let gesture=null;
  scene.addEventListener('pointerdown',event=>{
    if(event.button!==0||event.target.closest('a,button'))return;
    gesture={id:event.pointerId,x:event.clientX,y:event.clientY};
    scene.setPointerCapture?.(event.pointerId);
  });
  scene.addEventListener('pointerup',event=>{
    if(gesture?.id!==event.pointerId)return;
    const dx=event.clientX-gesture.x,dy=event.clientY-gesture.y;
    gesture=null;
    if(Math.abs(dx)>35&&Math.abs(dx)>Math.abs(dy)*1.2)step(dx<0?1:-1);
  });
  scene.addEventListener('pointercancel',()=>{gesture=null;});
  hub.classList.add('cube-ready');
  select(cube.dataset.activeFace);
})();
