#!/usr/bin/env python3
"""Bundle exact reviewed Git worktrees for the offline browser guest.

Use six public shallow clones at the revisions and sparse patterns in
scripts/zsh/repositories.json. A new bundle must be reviewed and SHA-pinned.
No private clone, Git hooks, reflog, arbitrary config or untracked files.
"""
import gzip,hashlib,json,os,subprocess,tarfile
from pathlib import Path
import argparse
parser=argparse.ArgumentParser(description="Package reviewed, already checked-out public repositories; not a network downloader.")
parser.add_argument("--repos",type=Path,required=True)
parser.add_argument("--output",type=Path,required=True)
parser.add_argument("--manifest",type=Path,required=True)
a=parser.parse_args();repos=a.repos;bounded=repos
rows=[]
out=a.output
with out.open('wb') as fh,gzip.GzipFile(filename='',fileobj=fh,mode='wb',mtime=0) as gf,tarfile.open(fileobj=gf,mode='w') as tf:
 for name in ('python-blocklists','spamalot','XNUBSD','freebsd-src','kagi-object-store','ckcameron.net'):
  p=(bounded if name in ('kagi-object-store','ckcameron.net') else repos)/name
  def git(*args):return subprocess.check_output(['git','-C',str(p),*args]).decode().strip()
  sha=git('rev-parse','HEAD')
  assert not git('status','--porcelain')
  assert git('remote','get-url','origin')==f'https://github.com/ckcameron/{name}.git'
  sparse=(p/'.git/info/sparse-checkout')
  pats=sparse.read_text().splitlines() if sparse.exists() else []
  row={'name':name,'remote':f'https://github.com/ckcameron/{name}.git','revision':sha,'sparse':bool(pats),'patterns':pats}
  rows.append(row)
  known=set()
  for path in subprocess.check_output(['git','-C',str(p),'ls-files','-z']).decode().split('\0'):
   if not path:continue
   obj=Path(path)
   known.add(obj);known.update(obj.parents)
  for path in sorted(p.rglob('*')):
   rel=path.relative_to(p)
   if rel.parts[0]=='.git':
    if rel.parts[1:2] and rel.parts[1] not in ('HEAD','config','config.worktree','index','shallow','packed-refs','refs','objects','info'):continue
    if rel.parts[1:2]==('info',) and rel.parts[2:] not in ((),('sparse-checkout',)):continue
   elif rel not in known:continue
   if path.is_symlink():
    target=os.readlink(path)
    if Path(target).is_absolute() or '..' in Path(target).parts: raise ValueError('Unsafe symlink: '+str(rel))
   info=tf.gettarinfo(str(path),arcname=name+'/'+str(rel))
   info.uid=info.gid=1000;info.uname=info.gname='guest';info.mtime=0
   if info.isfile():
    if rel.as_posix()=='.git/config':
     fmt=git('config','core.repositoryformatversion')
     alg=git('rev-parse','--show-object-format')
     cfg=f'[core]\n\trepositoryformatversion = {fmt}\n\tfilemode = true\n\tbare = false\n\thooksPath = /dev/null\n'
     if alg=='sha256' or pats:
      cfg+='[extensions]\n'+('\tobjectformat = sha256\n' if alg=='sha256' else '')+('\tworktreeConfig = true\n' if pats else '')
     cfg+=f'[remote "origin"]\n\turl = {row["remote"]}\n\tfetch = +refs/heads/main:refs/remotes/origin/main\n'+('\tpromisor = true\n\tpartialclonefilter = blob:none\n' if pats else '')+'[branch "main"]\n\tremote = origin\n\tmerge = refs/heads/main\n[protocol]\n\tallow = never\n'
     import io
     data=cfg.encode();info.size=len(data);tf.addfile(info,io.BytesIO(data))
    else:
     with path.open('rb') as f:tf.addfile(info,f)
   elif info.isdir() or info.issym():tf.addfile(info)
   else:raise ValueError('Unsupported '+str(rel))
doc={'version':1,'archive':{'name':out.name,'size_bytes':out.stat().st_size,'sha256':hashlib.sha256(out.read_bytes()).hexdigest()},'repositories':rows}
a.manifest.write_text(json.dumps(doc,indent=2)+'\n')
print(json.dumps(doc,indent=2))
