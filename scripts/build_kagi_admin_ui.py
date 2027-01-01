#!/usr/bin/env python3
"""Vendor the immutable native Kagi WebUI, with a bounded visitor transport.

Input is the five exact upstream files from the worker's pinned revision.
The native HTML, styling and UI logic are unchanged except for the explicitly
documented static extraction, login, resource bounds and unavailable controls.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

REVISION="b8fb4f80b402bfe36dc30b27957579fb7c04dc17"
FILES=("webui.rs","webui.css","webui_cluster.html","webui_cluster.js","webui_client.js")
ROOT=Path(__file__).resolve().parents[1]
ASSETS=ROOT/"site/assets"
NOTICE="Derived from Kagi Object Store "+REVISION+"; (c) 2026 CK Cameron, CC BY-NC-SA-4.0. Visitor transport adaptation; see docs/kagi-admin-demo.md.\n"


def replace_once(source,old,new):
    if source.count(old)!=1:
        raise ValueError("Pinned template changed: "+old[:80])
    return source.replace(old,new,1)


def generate(source):
    files={name:(source/name).read_text() for name in FILES}
    pins={name:hashlib.sha256((source/name).read_bytes()).hexdigest() for name in FILES}
    native=files["webui.rs"].split("pub const INDEX_HTML: &str = concat!(",1)[1].split("\n);",1)[0]
    fragments=re.findall(r'r###"(.*?)"###|include_str!\("(.*?)"\)',native,re.S)
    page="".join(raw if not include else files[include] for raw,include in fragments)
    if not page.startswith("<!doctype html>") or not page.endswith("</html>"):
        raise ValueError("Unexpected native template")
    css=re.search(r"<style>\n(.*?)\n</style>",page,re.S).group(1)
    js=re.search(r"<script>\n(.*?)\n</script>",page,re.S).group(1)
    page=re.sub(r"<style>\n.*?\n</style>",'<link rel="stylesheet" href="kagi-admin-native.css">',page,count=1,flags=re.S)
    page=re.sub(r"<script>\n.*?\n</script>",'<script src="kagi-admin-bridge.js" defer></script>\n<script src="kagi-admin-native.js" defer></script>',page,count=1,flags=re.S)
    login='''<section id="demo-login" class="card demo-login">
    <h1>Kagi node administration</h1><p id="demo-node">Waiting for originating terminal…</p>
    <p>Temporary visitor cluster. Login: <code>admin / admin</code>. Keep the originating terminal open.</p><p><a href="kagi-admin-LICENSE.txt">Native Kagi interface license</a> · <a href="https://github.com/ckcameron/kagi-object-store/tree/b8fb4f80b402bfe36dc30b27957579fb7c04dc17/src">Pinned upstream source</a></p>
    <form id="demo-login-form"><label>Username <input id="demo-user" type="text" autocomplete="off" required></label>
    <label>Password <input id="demo-password" type="password" autocomplete="off" required></label>
    <button id="demo-login-button" disabled type="submit">Sign in</button></form>
    <p id="demo-login-status" role="status">No active session yet.</p></section>
    <section id="demo-session-banner" class="card demo-login" hidden><p id="demo-session-status" role="status"></p>
    <p>Native Kagi admin UI · each read/write consumes one shared command. Manual refresh only. Use demo or demo-* buckets, 2 KiB object limit; no device tuning, external node admission, topology expansion, raw logs or security streams.</p></section>'''
    page=replace_once(page,"<body>","<body>\n"+login)
    page=replace_once(page,'<div class="console-header">','<div class="console-header" hidden>')
    page=replace_once(page,"<main>","<main hidden>")
    page=replace_once(page,'<section data-page="overview" class="active">','<section data-page="overview" class="active">\n<button id="demo-refresh-overview" type="button">Refresh overview</button>')
    page=replace_once(page,"Transfers are limited to 16 MiB in the browser; use the native client for larger objects.","Visitor transfers are limited to 2 KiB.")
    css+="\n[hidden]{display:none!important}.demo-login{max-width:900px;margin:1rem auto;padding:1rem}.demo-login label{display:inline-flex;gap:.5rem;align-items:center;margin:.3rem}.demo-login form{display:flex;flex-wrap:wrap;gap:.5rem;align-items:center}#operationStatus{white-space:pre-wrap}\n"
    js=replace_once(js,files["webui_client.js"],"/* Native transport replaced by session-scoped visitor mailbox bridge. */")
    js=replace_once(js,"    startEventStream();","    // Unbounded monitoring streams are not available in the disposable demo.")
    js=replace_once(js,"file.size>16*1024*1024","file.size>2048")
    js=replace_once(js,"Choose a file of 16 MiB or less, or use the native client.","Choose a file of 2 KiB or less.")
    js=replace_once(js,"overview();setInterval(overview,2000);setInterval(()=>{if(document.querySelector('[data-page=\"performance\"]')?.classList.contains('active'))refreshPerformance();if(document.querySelector('[data-page=\"logs\"]')?.classList.contains('active'))logs()},2000);",
        "document.addEventListener('kagi-admin-authenticated',overview);q('#demo-refresh-overview').addEventListener('click',overview);")
    js=replace_once(js,"    setInterval(()=>{if(active('cluster')||active('tasks'))refresh();},2500);","    // Explicit refresh only: all console operations share the visitor budget.")
    # Remove code that could request unbounded or sensitive native data. Keep
    # the tabs/layout and give honest, visible explanations instead.
    a=js.index("const logs=KagiConsoleTransport.singleFlight")
    b=js.index("document.querySelectorAll('.tab').forEach",a)
    js=js[:a]+"""const logs=()=>{q('#logs').textContent='Raw node logs are not exported by the public visitor service.'};
async function securityAudit(){q('#auditFindings').textContent='Security audit data is not exported by the public visitor service.';q('#eventsConnection').textContent='Streaming unavailable in this bounded demonstration.'}
q('#refreshAudit').addEventListener('click',securityAudit);
q('#refreshPerf').addEventListener('click',refreshPerformance);
q('#perfGroup').addEventListener('change',refreshPerformance);
q('#perfWindow').addEventListener('change',refreshPerformance);
"""+js[b:]
    outputs={"kagi-admin.html":"<!-- "+NOTICE.strip()+" -->\n"+page+"\n",
             "kagi-admin-native.css":"/* "+NOTICE.strip()+" */\n"+css,
             "kagi-admin-native.js":"/* "+NOTICE.strip()+" */\n"+js,
             "kagi-admin-provenance.json":json.dumps({"revision":REVISION,"upstream":pins,"license":"CC-BY-NC-SA-4.0"},indent=2)+"\n"}
    for name,content in outputs.items():
        (ASSETS/name).write_text(content)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("source",type=Path)
    generate(parser.parse_args().source)
