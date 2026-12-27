#!/usr/bin/env python3
"""Fail release if any guest runtime or complete accompanying source differs."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];SITE=ROOT/"site";ASSETS=SITE/"assets/zsh"
m=json.loads((ASSETS/"source-archive.json").read_text())
if m["path"]!="downloads/portfolio-zsh-corresponding-source.tar":raise SystemExit("Unexpected source path")
p=SITE/m["path"]
if not p.is_file() or p.stat().st_size!=m["size_bytes"]:raise SystemExit("Missing source archive")
with p.open("rb") as f:
 if hashlib.file_digest(f,"sha256").hexdigest()!=m["sha256"]:raise SystemExit("Source hash mismatch")
for n,v in json.loads((ASSETS/"runtime-assets.json").read_text()).items():
 if Path(n).name!=n or n.startswith("."):raise SystemExit("Invalid runtime path")
 p=ASSETS/n
 if not p.is_file() or p.stat().st_size!=v["size_bytes"] or hashlib.sha256(p.read_bytes()).hexdigest()!=v["sha256"]:raise SystemExit("Runtime mismatch "+n)
print("Verified guest runtime and complete corresponding-source release")
