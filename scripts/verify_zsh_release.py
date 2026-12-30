#!/usr/bin/env python3
"""Fail release if any guest runtime or complete accompanying source differs."""
import gzip,hashlib,io,json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];SITE=ROOT/"site";ASSETS=SITE/"assets/zsh"
m=json.loads((ASSETS/"source-archive.json").read_text())
if not re.fullmatch(r"[a-f0-9]{64}",m["sha256"]) or m["path"]!=f"downloads/portfolio-zsh-corresponding-source-{m['sha256'][:16]}.tar":raise SystemExit("Unexpected immutable source path")
p=SITE/m["path"]
if not p.is_file() or p.stat().st_size!=m["size_bytes"]:raise SystemExit("Missing source archive")
with p.open("rb") as f:
 if hashlib.file_digest(f,"sha256").hexdigest()!=m["sha256"]:raise SystemExit("Source hash mismatch")
for n,v in json.loads((ASSETS/"runtime-assets.json").read_text()).items():
 if Path(n).name!=n or n.startswith("."):raise SystemExit("Invalid runtime path")
 p=ASSETS/n
 if not p.is_file() or p.stat().st_size!=v["size_bytes"] or hashlib.sha256(p.read_bytes()).hexdigest()!=v["sha256"]:raise SystemExit("Runtime mismatch "+n)
plan=json.loads((ASSETS/"ramdisk-parts.json").read_text())
if plan["version"]!=1 or not 1<=len(plan["parts"])<=32:raise SystemExit("Invalid ramdisk plan")
full=hashlib.sha256();size=0;packed=bytearray()
for index,part in enumerate(plan["parts"]):
    name=part["name"]
    if name!=f"ramdisk-{index:03d}-{part['sha256'][:16]}.bin" or not 1<=part["size_bytes"]<=1536*1024:
        raise SystemExit("Invalid ramdisk part specification")
    data=(ASSETS/name).read_bytes()
    if len(data)!=part["size_bytes"] or hashlib.sha256(data).hexdigest()!=part["sha256"]:
        raise SystemExit("Ramdisk part mismatch "+name)
    full.update(data);size+=len(data);packed.extend(data)
if size!=plan["size_bytes"] or full.hexdigest()!=plan["sha256"] or size>32*1024*1024:
    raise SystemExit("Combined ramdisk mismatch")
# Bound the expanded image and validate the native-inflation metadata used by
# visitors in addition to the unchanged compressed release.
with gzip.GzipFile(fileobj=io.BytesIO(packed)) as compressed:
    raw=compressed.read(64*1024*1024+1)
if len(raw)>64*1024*1024 or len(raw)!=plan["raw_size_bytes"] or not raw.startswith(b"070701") or hashlib.sha256(raw).hexdigest()!=plan["raw_sha256"]:
    raise SystemExit("Expanded initrd mismatch")
print("Verified guest runtime, compressed and expanded ramdisk hashes, and complete corresponding-source release")
