"""Install upstream Kagi manuals and the fixed-action visitor launcher."""
import hashlib
import json
import re
from pathlib import Path

CONFIG = Path(__file__).resolve().parent / "zsh"
PROJECT_REPOS = {
    "kagi": "kagi-object-store", "xnubsd": "XNUBSD",
    "blocklists": "python-blocklists", "spamalot": "spamalot", "portfolio": "ckcameron.net",
}
DEVELOPMENT = "home/ckguest/Development"
VISITOR_TOOLS = ("kagi-tools","kagi-sample","kagi-put","kagi-get","kagi-delete",
                 "kagi-scrub","kagi-repair","kagi-import","kagi-download",
                 "kagi-status","kagi-session","kagi-health","kagi-nodes","kagi-smoke")
SAMPLE_SIZES = (64,256,512,1024,2048)


def link_existing(fs, dest, target):
    """Only link actual pinned release files; never invent resources."""
    if target not in fs.entries:
        return False
    if dest in fs.entries:
        raise ValueError("Development resource name collision")
    fs.symlink(dest, "/" + target)
    return True


def add_development(fs):
    snapshot = json.loads((CONFIG / "site-content.json").read_text())
    projects = snapshot["development_projects"]
    if len(projects) != 6 or {p["id"] for p in projects} != set(PROJECT_REPOS) | {"commonwealth"}:
        raise ValueError("Unexpected Development project set")
    prefix = "home/ckguest/repos/kagi-object-store/docs/man/"
    count = 0
    for path in sorted(fs.entries):
        if path.startswith(prefix):
            basename = path[len(prefix):]
            if re.fullmatch(r"[a-z0-9-]+\.1", basename):
                link_existing(fs, "usr/share/man/man1/" + basename, path)
                count += 1
    if count < 10:
        raise ValueError("Pinned Kagi manual pages missing")
    for name in ("kagi.1", "kagi-demo.1", "kagi-tools.1", "kagi-curl.1", "portfolio.1"):
        fs.file("usr/share/man/man1/" + name, (CONFIG / name).read_bytes())
    fs.file("opt/kagi/curl-bridge.py", (CONFIG / "kagi-curl-bridge.py").read_bytes())
    fs.file("opt/kagi/bin/kagi-curl-start", (CONFIG / "kagi-curl-start.sh").read_bytes(), 0o755)
    fs.file("opt/kagi/bin/kagi-demo", (CONFIG / "kagi-demo.sh").read_bytes(), 0o755)
    fs.symlink("usr/bin/kagi-demo", "/opt/kagi/bin/kagi-demo")
    fs.symlink("opt/kagi/source", "/home/ckguest/repos/kagi-object-store")
    fs.symlink("opt/kagi/man", "/usr/share/man/man1")
    fs.file("opt/kagi/bin/kagi-tool", (CONFIG / "kagi-tool.sh").read_bytes(), 0o755)
    for name in VISITOR_TOOLS:
        fs.symlink("opt/kagi/bin/"+name, "/opt/kagi/bin/kagi-tool")
        fs.symlink("usr/bin/"+name, "/opt/kagi/bin/kagi-tool")
        if name != "kagi-tools":
            fs.symlink("usr/share/man/man1/"+name+".1", "/usr/share/man/man1/kagi-tools.1")
    sizes=[]
    for size in SAMPLE_SIZES:
        name=f"sample-{size}.txt"
        data=(CONFIG/"kagi-samples"/name).read_bytes()
        if len(data)!=size or (CONFIG.parents[1]/"site/assets/kagi-samples"/name).read_bytes()!=data:
            raise ValueError("Kagi sample bytes differ")
        fs.file("opt/kagi/samples/"+name,data)
        sizes.append(f"{name:20} {size:5} bytes   sha256 {hashlib.sha256(data).hexdigest()}")
    fs.symlink(DEVELOPMENT+"/Kagi demo/samples","/opt/kagi/samples")
    fs.file("opt/kagi/SAMPLES.txt","\n".join([
        "Shipped samples in /opt/kagi/samples:",*sizes,
        "After READY: kagi-sample put sample-1024.txt",
        "Or use native curl --unix-socket $KAGI_SOCKET (man kagi-curl).",
        "Imports the identical published copy, not local edits.",
        "Try kagi-get demo/sample-1024.txt or kagi-download demo/sample-1024.txt.",
        "Each remote action shares the existing lease and command budget.",
    ])+"\n")
    repo="home/ckguest/repos/kagi-object-store/"
    entries=[]
    for name,path in (("kagi-config","src/main.rs"),("kagi-lab.py","kagi-lab.py")):
        if repo+path in fs.entries: entries.append((name,"Rust-source" if path.endswith(".rs") else "script-source","/"+repo+path))
    for path in sorted(fs.entries):
        if path.startswith(repo+"src/bin/") and path.endswith(".rs"):
            name=path.removeprefix(repo+"src/bin/").removesuffix(".rs")
            if "/" not in name:entries.append((name,"Rust-source","/"+path))
        elif path.startswith(repo+"scripts/"):
            name=path.removeprefix(repo+"scripts/")
            if "/" not in name and not name.startswith("."):entries.append((name,"script-source","/"+path))
    entries.sort()
    fs.file("opt/kagi/upstream-tools.tsv","".join("\t".join(row)+"\n" for row in entries))
    fs.file("opt/kagi/UPSTREAM-TOOLS.txt","\n".join([
        "Pinned upstream command-line utility sources:",
        "Upstream host/build/admin tools are not compiled in the offline visitor guest.",
        "Use kagi-tools source NAME; man NAME where applicable.", "",
        *[f"{name:32} {kind:14} {path}" for name,kind,path in entries],
    ])+"\n")

    fs.file("opt/kagi/README.txt", (
        "Kagi visitor demo toolkit. Native Zsh runs in this offline, disposable browser VM.\n"
        "kagi-demo up (or kagi demo) asks the browser to launch a separately hosted, isolated real cluster.\n"
        "No cluster daemon or remote credentials reside in this guest; the browser mediates approved actions.\n"
        "kagi-demo status checks the admitted session; kagi-demo down requests teardown.\n"
        "Use kagi-tools and kagi-tools upstream for the executable visitor suite and upstream source inventory.\n"
        "Sample files: kagi-sample list; kagi-sample put sample-1024.txt.\n"
        "Native curl: curl --unix-socket $KAGI_SOCKET $KAGI_URL/v1/raft/status; man kagi-curl.\n"
        "Once READY, kagi-nodes offers inline and new-tab node views.\n"
        "Read man kagi, man kagi-demo and the upstream source manuals; inspect source/ for upstream documentation, diagrams and templates.\n"
        "When the remote service is unavailable, kagi sim start is a labelled simulation, not a real cluster.\n"))
