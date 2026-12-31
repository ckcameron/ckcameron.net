#!/usr/bin/env python3
"""Assemble complete corresponding guest source; all upstream inputs hash-verified.
Never execute downloaded programs or extract files to the host.
"""
import argparse,base64,concurrent.futures,hashlib,json,re,shutil,tarfile,time,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
CONFIG=ROOT/"scripts/zsh"
from zsh_theme import THEMES
from zsh_python import APPS
from zsh_repositories import REPOSITORIES, verify_repository_archive
PINS=json.loads((CONFIG/"source-inputs.json").read_text())
def verify(path,algorithm,checksum):
    with path.open("rb") as f:
        if hashlib.file_digest(f,algorithm).hexdigest()!=checksum: raise ValueError("Hash mismatch "+path.name)
def fetch(target,urls,algorithm,checksum):
    if target.is_file():verify(target,algorithm,checksum);return target
    target.parent.mkdir(parents=True,exist_ok=True)
    temp=target.with_name(target.name+".download")
    failures=[]
    for _ in range(3):
        for url in urls:
            try:
                req=urllib.request.Request(url,headers={"User-Agent":"ckcameron-source-builder/1"})
                with urllib.request.urlopen(req,timeout=120) as source,temp.open("wb") as dest:
                    if url.startswith("https://api.github.com/repos/"):
                        result=json.load(source)
                        if result.get("encoding")!="base64":raise ValueError("Unexpected source representation")
                        dest.write(base64.b64decode(result["content"]))
                    else:shutil.copyfileobj(source,dest)
                verify(temp,algorithm,checksum);temp.replace(target)
                print("Verified",target.parent.name+"/"+target.name,flush=True);return target
            except Exception as e:
                temp.unlink(missing_ok=True);failures.append(f"{url}: {e}")
        time.sleep(1)
    raise RuntimeError("Failed "+target.name+": "+"; ".join(failures[-len(urls):]))
def inputs(cache):
    for pkg,info in PINS["aports"].items():
        text=(CONFIG/"aports"/(pkg+".APKBUILD")).read_text()
        entries=re.findall(r"^([a-f0-9]{128})\s+(\S+)\s*$",text,re.M)
        if not entries:raise RuntimeError("Missing APKBUILD hashes "+pkg)
        for checksum,filename in entries:
            if Path(filename).name!=filename or filename.startswith("."):raise ValueError("Invalid source name")
            repo=info.get("repo","main")
            urls=["https://distfiles.alpinelinux.org/distfiles/v3.22/"+filename]
            if filename in info["upstream"]:urls.append(info["upstream"][filename])
            urls.extend([f"https://raw.githubusercontent.com/alpinelinux/aports/{info['commit']}/{repo}/{pkg}/{filename}",f"https://api.github.com/repos/alpinelinux/aports/contents/{repo}/{pkg}/{filename}?ref={info['commit']}",f"https://gitlab.alpinelinux.org/alpine/aports/-/raw/{info['commit']}/{repo}/{pkg}/{filename}"])
            yield cache/pkg/filename,urls,"sha512",checksum
    for name,info in THEMES.items():yield cache/"themes"/name,[info["url"]],"sha256",info["sha256"]
    for name,info in APPS.items():yield cache/"python-apps"/name,[info["url"]],"sha256",info["sha256"]
    b=PINS["seabios"];yield cache/"seabios"/"seabios-1.16.2.tar.gz",[b["url"]],"sha256",b["sha256"]
def add(archive,path,filename):
    # Normalize ownership, timestamps and modes so identical inputs yield
    # an identical public source TAR, independent of the builder workstation.
    info=archive.gettarinfo(str(path),filename)
    if not info.isfile():raise ValueError("Source must be a regular file")
    info.uid=info.gid=info.mtime=0;info.mode=0o644;info.uname=info.gname=""
    with path.open("rb") as f:archive.addfile(info,f)
def main():
    p=argparse.ArgumentParser();p.add_argument("--cache",type=Path,required=True);p.add_argument("--output",type=Path,required=True);args=p.parse_args()
    targets=list(inputs(args.cache))
    # The repository bundle is part of the guest inputs, not a later clone
    # from a mutable branch. Retain the same revision and exact checked bytes.
    repositories=verify_repository_archive(args.cache)
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
        futures=[pool.submit(fetch,*target) for target in targets];errors=[]
        for f in concurrent.futures.as_completed(futures):
            try:f.result()
            except Exception as e:errors.append(str(e))
        if errors:raise RuntimeError("\n".join(errors))
    args.output.parent.mkdir(parents=True,exist_ok=True);temp=args.output.with_name(args.output.name+".tmp")
    with tarfile.open(temp,"w") as a:
        for target,*_ in sorted(targets):add(a,target,"guest-sources/upstream/"+target.relative_to(args.cache).as_posix())
        add(a,repositories,"guest-sources/upstream/"+repositories.name)
        for path in sorted(CONFIG.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts and path.suffix not in {".pyc",".pyo"}:add(a,path,"guest-sources/build/"+path.relative_to(CONFIG).as_posix())
        for name in ("build_zsh_sources.py","build_zsh_guest.py","zsh_theme.py","zsh_python.py","zsh_repositories.py","bundle_guest_repositories.py","zsh_site_navigation.py","zsh_development.py","zsh_completion_cache.py","refresh_zsh_runtime_manifest.py","guest_site_content.py","build_site.py","build_guest_tree.py","build_native_images.py","architecture.py","build_locales.py"):
            add(a,ROOT/"scripts"/name,"guest-sources/build/"+name)
        for notice in sorted((ROOT/"site/assets/zsh").glob("*LICENSE*.txt")):
            add(a,notice,"guest-sources/build/licenses/"+notice.name)
        add(a,ROOT/"site/assets/zsh/PYTHON-RUNTIME-NOTICES.txt","guest-sources/build/licenses/PYTHON-RUNTIME-NOTICES.txt")
        add(a,ROOT/"docs/browser-zsh.md","guest-sources/build/README.md")
        add(a,ROOT/"site/assets/brands/ck.jpg","guest-sources/build/site/assets/brands/ck.jpg")
        for name in ("profile.json","activity.json","brands.json","resumes.json","blog.json","translation-models.json"):
            add(a,ROOT/"data"/name,"guest-sources/build/data/"+name)
        for sample in sorted((ROOT/"site/assets/kagi-samples").glob("*.txt")):
            add(a,sample,"guest-sources/build/site/assets/kagi-samples/"+sample.name)
        for locale in sorted((ROOT/"site/assets/locales").glob("*.json")):
            add(a,locale,"guest-sources/build/site/assets/locales/"+locale.name)
    temp.replace(args.output)
    print("Source archive ready",args.output,args.output.stat().st_size,"verified inputs",len(targets))
if __name__=="__main__":main()
