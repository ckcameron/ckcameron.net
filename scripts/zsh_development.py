"""Install upstream Kagi manuals and the fixed-action visitor launcher."""
import json
import re
from pathlib import Path

CONFIG = Path(__file__).resolve().parent / "zsh"
PROJECT_REPOS = {
    "kagi": "kagi-object-store", "xnubsd": "XNUBSD",
    "blocklists": "python-blocklists", "spamalot": "spamalot", "portfolio": "ckcameron.net",
}
DEVELOPMENT = "home/ckguest/Development"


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
    for name in ("kagi.1", "kagi-demo.1", "portfolio.1"):
        fs.file("usr/share/man/man1/" + name, (CONFIG / name).read_bytes())
    fs.file("opt/kagi/bin/kagi-demo", (CONFIG / "kagi-demo.sh").read_bytes(), 0o755)
    fs.symlink("usr/bin/kagi-demo", "/opt/kagi/bin/kagi-demo")
    fs.symlink("opt/kagi/source", "/home/ckguest/repos/kagi-object-store")
    fs.symlink("opt/kagi/man", "/usr/share/man/man1")
    fs.file("opt/kagi/README.txt", (
        "Kagi visitor demo toolkit. Native Zsh runs in this offline, disposable browser VM.\n"
        "kagi-demo up (or kagi demo) asks the browser to launch a separately hosted, isolated real cluster.\n"
        "No cluster daemon or remote credentials reside in this guest; the browser mediates approved actions.\n"
        "kagi-demo status checks the admitted session; kagi-demo down requests teardown.\n"
        "Read man kagi, man kagi-demo and the upstream source manuals; inspect source/ for upstream documentation, diagrams and templates.\n"
        "When the remote service is unavailable, kagi sim start is a labelled simulation, not a real cluster.\n"))
