#!/usr/bin/env python3
"""Assemble deterministic RAM-only guest from exact, SHA-256 pinned upstream inputs."""
import argparse,gzip,hashlib,io,json,re,shutil,stat,tarfile,urllib.request
from pathlib import Path,PurePosixPath
from zsh_theme import add_themes, THEMES
from zsh_python import add_python_apps, APPS
from zsh_repositories import add_repositories, add_offline_git
from zsh_site_navigation import add_site_navigation, add_public_images
from zsh_development import add_development
from zsh_completion_cache import add_completion_cache
ROOT=Path(__file__).resolve().parents[1]
CONFIG=ROOT/"scripts/zsh";OUTPUT=ROOT/"site/assets/zsh"
MANIFEST=json.loads((CONFIG/"manifest.json").read_text())["files"]
MANIFEST.update(THEMES)
MANIFEST.update(APPS)
def download(cache,name):
    """Materialize an exact pinned byte stream; cache hits are verified too."""
    info=MANIFEST[name];p=cache/name
    if not p.is_file():
        q=urllib.request.Request(info["url"],headers={"User-Agent":"ckcameron-guest-builder/1"})
        with urllib.request.urlopen(q,timeout=120) as source,p.with_name(p.name+".download").open("wb") as dest:shutil.copyfileobj(source,dest)
        p.with_name(p.name+".download").replace(p)
    if hashlib.sha256(p.read_bytes()).hexdigest()!=info["sha256"]:raise ValueError("Hash mismatch "+name)
    return p
class Ramdisk:
    """In-memory newc inventory, isolated from host paths and package scripts."""
    def __init__(self):self.entries={}
    def add(self,path,mode,data=b"",uid=0,gid=0,major=0,minor=0):
        p=PurePosixPath(path)
        if p.is_absolute() or ".." in p.parts:raise ValueError("Invalid path")
        for parent in reversed(list(p.parents)):
            if str(parent)!=".":self.entries.setdefault(str(parent),(stat.S_IFDIR|0o755,0,0,b"",0,0))
        self.entries[str(p)]=(mode,uid,gid,data,major,minor)
    def file(self,path,data,mode=0o644,uid=0,gid=0):self.add(path,stat.S_IFREG|(mode&0o777),data.encode() if isinstance(data,str) else data,uid,gid)
    def symlink(self,path,target):self.add(path,stat.S_IFLNK|0o777,target.encode())
    def directory(self,path,mode=0o755,uid=0,gid=0):self.add(path,stat.S_IFDIR|mode,uid=uid,gid=gid)
    def apk(self,archive):
        # Signed APKs are concatenated tar streams; treat as data, run no scripts.
        with tarfile.open(archive,"r:gz",ignore_zeros=True) as source:
            for item in source:
                path=item.name
                if not(path in ("bin","lib","usr","usr/lib","usr/share","etc","etc/terminfo") or path.startswith(("bin/","lib/","usr/lib/","usr/bin/","usr/share/zsh/","etc/terminfo/","etc/ssl/","etc/ssl1.1/"))):continue
                if item.isdir():self.directory(path,item.mode&0o777)
                elif item.issym():self.symlink(path,item.linkname)
                elif item.isfile() or item.islnk():self.file(path,source.extractfile(item).read(),item.mode)
                else:raise ValueError("Unexpected APK entry "+path)
    def newc(self):
        out=io.BytesIO()
        def align():out.write(b"\0"*((-out.tell())%4))
        for n,(name,(mode,uid,gid,data,major,minor)) in enumerate([*sorted(self.entries.items()),("TRAILER!!!",(0,0,0,b"",0,0))],1):
            path=name.encode()+b"\0"
            fields=(n,mode,uid,gid,2 if stat.S_ISDIR(mode) else 1,0,len(data),0,0,major,minor,len(path),0)
            out.write(("070701"+"".join(f"{x:08x}" for x in fields)).encode()+path);align();out.write(data);align()
        return out.getvalue()
RAMDISK_PART_BYTES=1536*1024
def write_ramdisk(data,output):
    """Fixed deterministic content-addressed pieces smaller than CI MD5 limit."""
    # Validate before changing the immutable part inventory. Bound even the
    # build-side decompression, so stale or malformed data cannot allocate
    # arbitrary memory or produce a partially updated release.
    with gzip.GzipFile(fileobj=io.BytesIO(data)) as expanded:
        raw=expanded.read(64*1024*1024+1)
    if len(raw)>64*1024*1024 or not raw.startswith(b"070701"):raise ValueError("Expanded initrd exceeds bound or is not newc")
    output.mkdir(parents=True,exist_ok=True)
    for path in output.glob("ramdisk-*.bin"):path.unlink()
    parts=[]
    for index,start in enumerate(range(0,len(data),RAMDISK_PART_BYTES)):
        part=data[start:start+RAMDISK_PART_BYTES]; sha=hashlib.sha256(part).hexdigest()
        name=f"ramdisk-{index:03d}-{sha[:16]}.bin"
        (output/name).write_bytes(part)
        parts.append({"name":name,"size_bytes":len(part),"sha256":sha})
    plan={"version":1,"size_bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),
          "raw_size_bytes":len(raw),"raw_sha256":hashlib.sha256(raw).hexdigest(),"parts":parts}
    (output/"ramdisk-parts.json").write_text(json.dumps(plan,indent=2)+"\n")
    (output/"initrd.cpio.gz").unlink(missing_ok=True)
    return plan
def add_calendar(fs):
    """Install the exact Pacific TZif and a narrow public personal snapshot."""
    zone_data=CONFIG/"tzdata"
    pin=json.loads((zone_data/"PIN.json").read_text())
    tzif=(zone_data/"America/Los_Angeles").read_bytes()
    archive=zone_data/"tzdata2026c.tar.gz"
    if (pin["version"]!="2026c" or pin["zone"]!="America/Los_Angeles"
            or hashlib.sha256(tzif).hexdigest()!=pin["tzif_sha256"]
            or hashlib.sha256(archive.read_bytes()).hexdigest()!=pin["source_sha256"]
            or not tzif.startswith(b"TZif")):raise ValueError("Pacific timezone data mismatch")
    bundle=zone_data/"zoneinfo.tar.gz"
    if bundle.stat().st_size!=pin["zoneinfo_size_bytes"] or hashlib.sha256(bundle.read_bytes()).hexdigest()!=pin["zoneinfo_sha256"]:
        raise ValueError("Visitor timezone bundle mismatch")
    count=total=0;seen=set()
    with tarfile.open(bundle,"r:gz") as zones:
        for item in zones:
            if (not item.isfile() or item.name in seen or
                    not re.fullmatch(r"[A-Za-z0-9_+\-]+(?:/[A-Za-z0-9_+\-]+)*",item.name)):
                raise ValueError("Invalid timezone bundle entry")
            count+=1;total+=item.size;seen.add(item.name)
            if count>900 or total>2*1024*1024 or not 1<=item.size<=32*1024:
                raise ValueError("Timezone bundle exceeds resource limits")
            data=zones.extractfile(item).read()
            if not data.startswith(b"TZif"):raise ValueError("Invalid timezone data")
            fs.file("usr/share/zoneinfo/"+item.name,data)
    if count!=pin["zoneinfo_files"] or total!=pin["zoneinfo_unpacked_bytes"] or fs.entries["usr/share/zoneinfo/America/Los_Angeles"][3]!=tzif:
        raise ValueError("Timezone bundle inventory mismatch")
    # The calendar is native Zsh over a build-time filtered public-only snapshot.
    import importlib.util
    spec=importlib.util.spec_from_file_location("portfolio_native_calendar",CONFIG/"calendar.py")
    calendar=importlib.util.module_from_spec(spec);spec.loader.exec_module(calendar)
    snapshot=calendar.public_snapshot(json.loads((ROOT/"data/activity.json").read_text()))
    fs.file("opt/portfolio/calendar.zsh",(CONFIG/"calendar.zsh").read_bytes())
    fs.file("opt/portfolio/public-calendar.tsv",calendar.snapshot_tsv(snapshot,require_pinned=True))
def build(cache,with_completion_cache=True):
    files={name:download(cache,name) for name in MANIFEST};fs=Ramdisk()
    for name,p in files.items():
        if name.endswith(".apk") and not name.startswith(("git-","pcre2-")):fs.apk(p)
    for command in """ash sh cat ls echo whoami id head tail wc grep sort cut tr find xargs cp mv rm touch mkdir rmdir pwd uname date uptime printf base64 sha256sum hexdump sed awk env less more sleep kill ps clear chmod ln basename dirname readlink stat du df yes true false seq tee uniq stty groups xxd""".split():
        if "bin/"+command not in fs.entries: fs.symlink("bin/"+command,"busybox")
    for folder in ("dev","proc","sys","run","tmp","root","home","home/ckguest","home/ckguest/projects","home/ckguest/.cats","etc","etc/zsh"):
        uid=1000 if folder.startswith("home/ckguest") else 0;fs.directory(folder,0o1777 if folder=="tmp" else 0o755,uid=uid,gid=uid)
    fs.add("dev/console",stat.S_IFCHR|0o600,major=5,minor=1);fs.add("dev/null",stat.S_IFCHR|0o666,major=1,minor=3)
    fs.file("etc/passwd","root:x:0:0:root:/root:/bin/sh\nckguest:x:1000:1000:Portfolio visitor:/home/ckguest:/bin/zsh\n")
    fs.file("etc/group","root:x:0:\nckguest:x:1000:\n");fs.file("etc/hostname","portfolio\n");fs.file("etc/motd","Be excellent to each other.\n")
    fs.file("etc/zsh/zshenv","export PATH=/bin:/usr/bin\nif [[ -r /run/portfolio-timezone ]]; then IFS= read -r TZ < /run/portfolio-timezone; export TZ; fi\n")
    fs.file("init",(CONFIG/"init.sh").read_bytes(),0o755);fs.file("home/ckguest/.zshrc",(CONFIG/"zshrc").read_bytes(),uid=1000,gid=1000)
    for n,body in {"readme.txt":"CK Cameron | operations engineering, architecture and distributed systems.\nReal offline Zsh guest. Type help.\n","skills.txt":"Rust · Python · shell · cloud architecture · observability · SRE · distributed storage\n","projects/kagi.txt":"Kagi is an open-source distributed object store. Try kagi help or open kagi.\nThe in-page simulation is explicitly not a real storage cluster.\n","projects/commonwealth.txt":"CommonWealth Collective — community engagement and volunteer coordination. Open commonwealth for details.\n",".cats/readme.txt":"Cat directory found! Try cat ~/.cats/byte.svg or cat ~/.cats/packet.svg.\n"}.items():fs.file("home/ckguest/"+n,body,uid=1000,gid=1000)
    for n in ("byte.svg","packet.svg"):fs.file("home/ckguest/.cats/"+n,(ROOT/"site/assets/terminal"/n).read_bytes(),uid=1000,gid=1000)
    add_themes(fs,files)
    fs.file("home/ckguest/.p10k.zsh",(CONFIG/"p10k.zsh").read_bytes(),uid=1000,gid=1000)
    add_python_apps(fs,files)
    add_offline_git(fs,files)
    add_repositories(fs,cache)
    add_site_navigation(fs)
    add_development(fs)
    add_public_images(fs)
    add_calendar(fs)
    if with_completion_cache:add_completion_cache(fs)
    write_ramdisk(gzip.compress(fs.newc(),mtime=0),OUTPUT)
    for n in ("vmlinuz-lts","seabios.bin","vgabios.bin"):shutil.copyfile(files[n],OUTPUT/("kernel.bin" if n=="vmlinuz-lts" else n))
    with tarfile.open(files["v86-0.5.530.tgz"],"r:gz") as v86:
        for name,dest in (("build/libv86.mjs","v86.js"),("build/v86.wasm","v86.wasm"),("build/v86-fallback.wasm","v86-fallback.wasm"),("LICENSE","V86-LICENSE.txt")):(OUTPUT/dest).write_bytes(v86.extractfile("package/"+name).read())
    shutil.copyfile(CONFIG/"manifest.json",OUTPUT/"upstream.json")
    print("Guest runtime assembled")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--cache",type=Path,required=True);p.add_argument("--without-completion-cache",action="store_true");a=p.parse_args();a.cache.mkdir(parents=True,exist_ok=True);build(a.cache,not a.without_completion_cache)
