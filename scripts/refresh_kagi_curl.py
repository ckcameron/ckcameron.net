#!/usr/bin/env python3
"""Deterministically install native curl in an already verified visitor guest.

Reuses prior exact upstream sources and immutable guest runtime; only the
reviewed curl dependency set, the local facade and related docs change.
Use build_zsh_guest.py for a clean build from all pinned inputs.
"""
import argparse
import gzip
import hashlib
import json
import shutil
import stat
import tarfile
from pathlib import Path
from build_zsh_guest import CONFIG, OUTPUT, ROOT, MANIFEST, Ramdisk, write_ramdisk
from zsh_completion_cache import read_verified_guest, inventory, DUMP_PATH
from build_zsh_sources import add, inputs, verify
from refresh_zsh_runtime_manifest import refresh

PACKAGES = {"curl", "libcurl", "nghttp2-libs", "libpsl", "libidn2", "brotli-libs",
            "zstd-libs", "libunistring", "c-ares", "ca-certificates-bundle"}
ORIGINS = {"curl", "nghttp2", "libpsl", "libidn2", "brotli", "zstd",
           "libunistring", "c-ares", "ca-certificates"}
SOURCES = {
    "init": "init.sh",
    "home/ckguest/.zshrc": "zshrc",
    "opt/kagi/bin/kagi-tool": "kagi-tool.sh",
    "opt/kagi/bin/kagi-demo":"kagi-demo.sh",
    "usr/share/man/man1/kagi-tools.1": "kagi-tools.1",
}
def digest(data):
    return hashlib.sha256(data).hexdigest()

def update_guest(cache):
    fs = read_verified_guest(OUTPUT)
    previous = dict(fs.entries)
    pin_path = CONFIG / "completion-cache.json"
    pin = json.loads(pin_path.read_text())
    assert inventory(fs,pin["fpath"]) == pin["inventory_sha256"]
    selected = [n for n in MANIFEST if n.endswith(".apk") and n.rsplit("-",2)[0] in PACKAGES]
    assert len(selected) == len(PACKAGES), selected
    for n in sorted(selected):
        file = cache / n
        verify(file,"sha256",MANIFEST[n]["sha256"])
        fs.apk(file)
    for key in previous.keys() & fs.entries.keys():
        if fs.entries[key] != previous[key]:
            raise ValueError("Existing guest entry overwritten by new APK: "+key)
    # No new completion functions; the previously generated Zsh dump remains
    # byte-for-byte valid. Re-pin its input inventory after init/rc changes.
    paths = pin["fpath"]
    assert inventory(fs,paths) == pin["inventory_sha256"], "new package changed completion inputs"
    for name, rel in SOURCES.items():
        mode,uid,gid,_,major,minor=fs.entries[name]
        fs.entries[name]=(mode,uid,gid,(CONFIG/rel).read_bytes(),major,minor)
    fs.file("opt/kagi/curl-bridge.py",(CONFIG/"kagi-curl-bridge.py").read_bytes())
    fs.file("opt/kagi/bin/kagi-curl-start",(CONFIG/"kagi-curl-start.sh").read_bytes(),0o755)
    fs.file("usr/share/man/man1/kagi-curl.1",(CONFIG/"kagi-curl.1").read_bytes())
    # Keep the convenience text synchronized with the clean builder.
    for name,old,new in (
        ("opt/kagi/SAMPLES.txt","After READY: kagi-sample put sample-1024.txt\n","After READY: kagi-sample put sample-1024.txt\nOr use native curl --unix-socket $KAGI_SOCKET (man kagi-curl).\n"),
        ("opt/kagi/README.txt","Sample files: kagi-sample list; kagi-sample put sample-1024.txt.\n","Sample files: kagi-sample list; kagi-sample put sample-1024.txt.\nNative curl: curl --unix-socket $KAGI_SOCKET $KAGI_URL/v1/raft/status; man kagi-curl.\n"),
    ):
        mode,uid,gid,data,major,minor=fs.entries[name]
        assert data.decode().count(old)==1
        fs.entries[name]=(mode,uid,gid,data.replace(old.encode(),new.encode()),major,minor)
    pin["inventory_sha256"]=inventory(fs,paths)
    pin_path.write_text(json.dumps(pin,indent=2)+"\n")
    assert digest(fs.entries[DUMP_PATH][3])==pin["sha256"]
    plan=write_ramdisk(gzip.compress(fs.newc(),mtime=0),OUTPUT)
    shutil.copyfile(CONFIG/"manifest.json",OUTPUT/"upstream.json")
    print("Curl installed; new guest size:",plan["raw_size_bytes"],"expanded bytes")
    refresh()
    from build_guest_tree import tree, OUT
    OUT.write_text(json.dumps(tree(),ensure_ascii=False,separators=(",",":"))+"\n")

def update_source(old, new, source_cache):
    m=json.loads((OUTPUT/"source-archive.json").read_text())
    verify(old,"sha256",m["sha256"])
    assert old.stat().st_size==m["size_bytes"]
    additions={}
    for target,_,algo,checksum in inputs(source_cache):
        if target.parent.name not in ORIGINS: continue
        verify(target,algo,checksum)
        additions["guest-sources/upstream/"+target.relative_to(source_cache).as_posix()]=target
    base="guest-sources/build/"
    for path in CONFIG.rglob("*"):
        if path.is_file() and "__pycache__" not in path.parts and path.suffix not in (".pyc",".pyo"):
            additions[base+path.relative_to(CONFIG).as_posix()]=path
    for path in ("build_zsh_guest.py","build_zsh_sources.py","zsh_development.py","refresh_kagi_curl.py"):
        additions[base+path]=ROOT/"scripts"/path
    additions[base+"README.md"]=ROOT/"docs/browser-zsh.md"
    additions[base+"licenses/CURL-RUNTIME-LICENSES.txt"]=OUTPUT/"CURL-RUNTIME-LICENSES.txt"
    with tarfile.open(old,"r:") as source,tarfile.open(new,"w") as output:
        seen=set()
        for member in source:
            if not member.isfile() or member.name in seen:raise ValueError("Invalid prior source member")
            seen.add(member.name)
            if member.name in additions:add(output,additions.pop(member.name),member.name)
            else:output.addfile(member,source.extractfile(member))
        for name,path in sorted(additions.items()):add(output,path,name)
    with new.open("rb") as file: sha=hashlib.file_digest(file,"sha256").hexdigest()
    manifest={"path":f"downloads/portfolio-zsh-corresponding-source-{sha[:16]}.tar","size_bytes":new.stat().st_size,"sha256":sha}
    (OUTPUT/"source-archive.json").write_text(json.dumps(manifest,indent=2)+"\n")
    notice=OUTPUT/"SOURCES.html"
    text=notice.read_text()
    text=text.replace(m["path"],manifest["path"]).replace(m["sha256"],sha).replace(f"Archive size: {m['size_bytes']:,} bytes",f"Archive size: {manifest['size_bytes']:,} bytes")
    notice.write_text(text)
    refresh()
    print(json.dumps(manifest))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--apk-cache",type=Path,required=True)
    p.add_argument("--source-cache",type=Path,required=True)
    p.add_argument("--previous-source",type=Path,required=True)
    p.add_argument("--output-source",type=Path,required=True)
    a=p.parse_args();update_guest(a.apk_cache);update_source(a.previous_source,a.output_source,a.source_cache)
