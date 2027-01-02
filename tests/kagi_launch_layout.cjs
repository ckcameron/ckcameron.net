const assert=require('node:assert/strict');

// Measure layout in terminal-local coordinates. The cube can temporarily be
// projected in 3-D, so screen-aligned rectangles can overlap in Y.
async function assertKagiLaunchLayout(launchButton,origin){
  const row=launchButton.locator('..');
  const local=row.getByRole('link',{name:'Download local Kagi cluster launcher ↓',exact:true});
  await local.waitFor();
  assert.equal(await local.getAttribute('href'),origin+'/assets/kagi-local-demo.sh');
  assert.equal(await local.getAttribute('download'),'kagi-local-demo.sh');
  const layout=await launchButton.evaluate(button=>{
    const row=button.parentElement,option=row.querySelector('.pt-kagi-local-option');
    const note=option.querySelector('p'),link=option.querySelector('a');
    return {
      note:note.textContent,
      sharedOffsetParent:button.offsetParent===option.offsetParent&&option.offsetParent===link.offsetParent,
      gap:option.offsetTop-button.offsetTop-button.offsetHeight,
      em:parseFloat(getComputedStyle(option).fontSize),
      noteBeforeLink:!!(note.compareDocumentPosition(link)&Node.DOCUMENT_POSITION_FOLLOWING),
      linkFits:link.offsetWidth<=option.clientWidth&&link.scrollWidth<=link.clientWidth+1
    };
  });
  assert.match(layout.note,/runs on your own computer, separate from the hosted browser demo/);
  assert.match(layout.note,/Docker Compose or Podman/);
  assert.match(layout.note,/sh kagi-local-demo\.sh up/);
  assert.ok(layout.sharedOffsetParent&&layout.gap>=1.8*layout.em,JSON.stringify(layout));
  assert.ok(layout.noteBeforeLink&&layout.linkFits,JSON.stringify(layout));
  return local;
}

module.exports={assertKagiLaunchLayout};
