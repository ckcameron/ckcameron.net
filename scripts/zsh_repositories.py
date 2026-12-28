"""Install only pinned public shallow or sparse Git worktrees and local Git.

The guest is RAM-only, has no NIC, and cannot use remote protocols. Preserve
real Git objects/index/HEAD, without hooks, reflogs, credentials or host configs.
"""
import hashlib,json,re,stat,tarfile
from pathlib import Path,PurePosixPath
CONFIG=Path(__file__).resolve().parent/'zsh'
REPOSITORIES=json.loads((CONFIG/'repositories.json').read_text())
NAMES={row['name'] for row in REPOSITORIES['repositories']}
def verify_repository_archive(cache):
    a=REPOSITORIES['archive']
    if a['name']!='guest-repositories.tar.gz':raise ValueError('Unexpected repository archive path')
    p=cache/a['name']
    if not p.is_file() or p.stat().st_size!=a['size_bytes'] or hashlib.sha256(p.read_bytes()).hexdigest()!=a['sha256']:
        raise ValueError('Missing or mismatched pinned public repository bundle')
    return p
def add_offline_git(fs,files):
    # Git executable only: no curl/ssh transport helpers, daemon or credential tooling.
    allowed={'git-2.49.1-r0.apk':{'usr/bin/git'},'pcre2-10.46-r1.apk':{'usr/lib/libpcre2-8.so.0','usr/lib/libpcre2-8.so.0.14.0'}}
    for name,paths in allowed.items():
        seen=set()
        with tarfile.open(files[name],'r:gz',ignore_zeros=True) as t:
            for item in t:
                if item.name not in paths:continue
                seen.add(item.name)
                if item.issym():fs.symlink(item.name,item.linkname)
                elif item.isfile():fs.file(item.name,t.extractfile(item).read(),item.mode)
                else:raise ValueError('Unexpected Git runtime entry')
        if seen!=paths:raise ValueError('Missing Git executable or PCRE2 runtime')
    fs.file('etc/gitconfig','[protocol]\n\tallow = never\n[core]\n\thooksPath = /dev/null\n\tfsmonitor = false\n[credential]\n\thelper =\n[advice]\n\tsparseIndexExpanded = false\n')
def add_repositories(fs,cache):
    archive=verify_repository_archive(cache)
    # newc parent creation defaults to root ownership. Set every worktree
    # root explicitly before adding committed files so native Git sees the
    # same guest owner; never weaken safe.directory checks.
    fs.directory('srv/repos',uid=1000,gid=1000)
    for name in NAMES:fs.directory('srv/repos/'+name,uid=1000,gid=1000)
    total=0
    with tarfile.open(archive,'r:gz') as t:
        for item in t:
            p=PurePosixPath(item.name)
            if p.is_absolute() or '..' in p.parts or p.parts[0] not in NAMES:raise ValueError('Unexpected repository bundle path')
            if any(x in p.parts for x in ('hooks','logs')) and '.git' in p.parts:raise ValueError('Unexpected Git metadata')
            dest='srv/repos/'+p.as_posix()
            if item.isdir():fs.directory(dest,0o755,uid=1000,gid=1000)
            elif item.isfile():
                total+=item.size
                if total>40*1024*1024:raise ValueError('Repository bundle unpacked resource limit')
                fs.file(dest,t.extractfile(item).read(),0o755 if item.mode & 0o111 else 0o644,uid=1000,gid=1000)
            elif item.issym():
                target=PurePosixPath(item.linkname)
                if target.is_absolute() or '..' in target.parts:raise ValueError('Unexpected repository symlink')
                fs.add(dest,stat.S_IFLNK|0o777,item.linkname.encode(),uid=1000,gid=1000)
            else:raise ValueError('Unsupported repository archive type')
    fs.directory('srv/repos',uid=1000,gid=1000)
    fs.add('home/guest/repos',stat.S_IFLNK|0o777,b'/srv/repos',uid=1000,gid=1000)
    for row in REPOSITORIES['repositories']:
        name=row['name']
        fs.add('home/guest/'+name,stat.S_IFLNK|0o777,('repos/'+name).encode(),uid=1000,gid=1000)
    lines=['Canonical repository directory: /srv/repos (~/repos is a shortcut).','Pinned public Git checkouts (shallow history; no guest networking, no lazy fetch).','Each worktree is editable for this session only. Git status/log/diff work locally.','Full source and history remain available from the public origin URLs on a normal machine.','']
    for row in REPOSITORIES['repositories']:
        lines.extend([row['name']+(' [SPARSE / partial]' if row['sparse'] else ' [full tracked shallow]'),row['revision'],row['remote'],*('  '+p for p in row['patterns']),''])
    fs.file('srv/repos/README.txt','\n'.join(lines),uid=1000,gid=1000)
    fs.file('srv/repos/HELP.txt','These are real public Git worktrees, not page summaries.\nls lists checkouts; cd kagi-object-store enters one. git status, git --no-pager log -1 and git ls-files --sparse are available offline.\nThe worktrees match pinned revisions documented in README.txt; large ones are sparse.\ncd /srv returns to the public site navigation tree.\n',uid=1000,gid=1000)
