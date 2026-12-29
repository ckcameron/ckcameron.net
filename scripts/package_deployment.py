#!/usr/bin/env python3
"""Package only the source and runtime files deliberately intended for visitors."""
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
ROOT=Path(__file__).resolve().parents[1]
output=ROOT/"site/downloads/portfolio-deployment.zip"
output.parent.mkdir(parents=True,exist_ok=True)
# Only deliberate public source and static media types enter this package.
# Corresponding-source TAR, binary boot assets and operator-owned media are
# handled as separate release objects; never recursively archive downloads.
folders=["data","scripts","infrastructure","site","tests","docs",".github"]
allow={".json",".py",".sh",".yaml",".yml",".tf",".md",".html",".css",".js",".mjs",".cjs",".svg",".png",".jpg",".jpeg",".txt",".dockerignore",".asc",".lock",".otf",".ttf"}
def add(z,path):
    # A stable ZIP timestamp and path make release content reproducible.
    rel=path.relative_to(ROOT)
    info=ZipInfo("portfolio/"+rel.as_posix(),(2020,1,1,0,0,0))
    info.compress_type=ZIP_DEFLATED
    info.create_system=3
    info.external_attr=(path.stat().st_mode & 0xffff)<<16
    z.writestr(info,path.read_bytes())
with ZipFile(output,"w",ZIP_DEFLATED) as z:
    for name in ["README.md","LICENSE"]:
        add(z,ROOT/name)
    for folder in folders:
        for path in sorted((ROOT/folder).rglob("*")):
            rel=path.relative_to(ROOT)
            if path.is_symlink() or not path.is_file() or any((part.startswith(".") and part not in {".github",".dockerignore"}) or part in {"__pycache__","downloads","node_modules","dist","build"} for part in rel.parts):
                continue
            if rel.as_posix()=="site/assets/zsh/v86.js" or rel.parts[:3] in {("site","assets","media"),("site","assets","cats")}:continue
            if path.suffix.lower() in allow or (path.suffix.lower()==".pdf" and rel.parts[:3]==("site","assets","resumes")) or path.name in {"Dockerfile"} or rel.parts[:2]==("scripts","zsh"):
                add(z,path)
with ZipFile(output) as z:
    assert z.testzip() is None
print(f"Packaged {output.stat().st_size:,} bytes")
