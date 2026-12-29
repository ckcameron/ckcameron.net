"""Install real Development worktree aliases, verified resources and native manuals."""
import json
import re
import stat
from pathlib import Path, PurePosixPath
from guest_site_content import dirname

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


def build_project_resources(fs, project):
    pid = project["id"]
    label = dirname(project["name"])
    repo = PROJECT_REPOS.get(pid)
    if not repo and pid != "commonwealth":
        raise ValueError("Unknown public development project")
    alias = DEVELOPMENT + "/Repositories/" + (repo or "CommonWealth Collective")
    guide = DEVELOPMENT + "/Repositories/Project guides/" + label
    diagrams = DEVELOPMENT + "/Diagrams/" + label
    templates = DEVELOPMENT + "/Templates/" + label
    if repo:
        worktree = "home/ckguest/repos/" + repo
        if not link_existing(fs, alias, worktree):
            raise ValueError("Expected public worktree missing")
        if not link_existing(fs, DEVELOPMENT + "/Repositories/.portfolio-repo-previews/" + repo + ".txt",
                             guide + "/.portfolio-preview.txt"):
            raise ValueError("Expected repository guide missing")
        for lang in ('de','ja','es'):
            if not link_existing(fs, DEVELOPMENT + "/Repositories/.portfolio-repo-previews/" + repo + "." + lang + ".txt",
                                 guide + "/.portfolio-preview." + lang + ".txt"):
                raise ValueError("Expected localized repository guide missing")
        link_existing(fs, guide + "/source", worktree)
    else:
        fs.directory(alias, uid=1000, gid=1000)
        body = ("CommonWealth Collective is a public organization repository, not a personal Git checkout.\n"
                "Browse its source and architecture at " + project["url"] + "\n"
                "Use ../Project guides/CommonWealth Collective for the offline project summary.\n")
        for name in ("README.txt", "HELP.txt", ".portfolio-preview.txt"):
            fs.file(alias + "/" + name, body, uid=1000, gid=1000)
    flow = project["flow"]
    if not flow or any(not isinstance(x, str) or len(x) > 100 for x in flow):
        raise ValueError("Invalid project diagram")
    diagram = ("Logical architecture of " + project["name"] + "\nNot a live topology or deployment claim.\n\n"
               + "\n    |\n    v\n".join("[" + item + "]" for item in flow)
               + "\n\n" + project["architecture"] + "\nSource: " + project["url"] + "\n")
    fs.file(diagrams + "/architecture.txt", diagram, uid=1000, gid=1000)
    if pid == "kagi":
        prefix = "home/ckguest/repos/kagi-object-store/docs/visual/"
        for target in sorted(fs.entries):
            if target.startswith(prefix) and target.endswith(".svg") and "/" not in target[len(prefix):]:
                link_existing(fs, diagrams + "/" + target[len(prefix):], target)
        link_existing(fs, diagrams + "/ARCHITECTURE.md", "home/ckguest/repos/kagi-object-store/docs/ARCHITECTURE.md")
    elif repo:
        # A checked-in design document can be more useful than an invented chart.
        for title, rel in project["resources"]:
            if ("architecture" in title.lower() or "design" in title.lower() or "map" in title.lower()):
                path = PurePosixPath(rel.split("#", 1)[0].rstrip("/"))
                if not path.is_absolute() and ".." not in path.parts:
                    link_existing(fs, diagrams + "/" + path.name, "home/ckguest/repos/" + repo + "/" + str(path))
    index = ["Reproduction guide: " + project["name"], project["architecture"], "",
             "These are source-backed resources, not a claim that a cloud footprint is live.",
             "Review the license, upstream README, prerequisites, privileges, security and service costs before running anything.",
             "This offline guest cannot deploy or fetch missing sparse files.", ""]
    for title, rel in project["resources"]:
        path = PurePosixPath(rel.split("#", 1)[0].rstrip("/"))
        if path.is_absolute() or ".." in path.parts or not path.name:
            raise ValueError("Unsafe development resource path")
        url = project["url"] + ("/tree/main/" if rel.endswith("/") else "/blob/main/") + rel.rstrip("/")
        local = False
        if repo:
            # Prefix numbering preserves distinct resources with identical basenames.
            name = str(len(index)).zfill(2) + "-" + path.name
            local = link_existing(fs, templates + "/" + name, "home/ckguest/repos/" + repo + "/" + str(path))
        index.append(title + ": " + (name + " (local pinned checkout)" if local else "external source (not shipped)") + "\n  " + url)
    fs.file(templates + "/RESOURCES.txt", "\n".join(index) + "\n", uid=1000, gid=1000)


def add_development(fs):
    snapshot = json.loads((CONFIG / "site-content.json").read_text())
    projects = snapshot["development_projects"]
    if len(projects) != 6 or {p["id"] for p in projects} != set(PROJECT_REPOS) | {"commonwealth"}:
        raise ValueError("Unexpected Development project set")
    for project in projects:
        build_project_resources(fs, project)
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
    fs.symlink("opt/kagi/diagrams", "/home/ckguest/Development/Diagrams/Kagi Object Store")
    fs.symlink("opt/kagi/templates", "/home/ckguest/Development/Templates/Kagi Object Store")
    fs.file("opt/kagi/README.txt", (
        "Kagi visitor demo toolkit. Native Zsh runs in this offline, disposable browser VM.\n"
        "kagi-demo up (or kagi demo) asks the browser to launch a separately hosted, isolated real cluster.\n"
        "No cluster daemon or remote credentials reside in this guest; the browser mediates approved actions.\n"
        "kagi-demo status checks the admitted session; kagi-demo down requests teardown.\n"
        "Read man kagi, man kagi-demo and the upstream source manuals; inspect source/, diagrams/, templates/.\n"
        "When the remote service is unavailable, kagi sim start is a labelled simulation, not a real cluster.\n"))
