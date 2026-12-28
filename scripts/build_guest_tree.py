"""Describe only actual files in the shipped, immutable public guest image."""
import gzip,hashlib,json,stat
from pathlib import Path,PurePosixPath
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parents[1]
ASSETS=ROOT/'site/assets/zsh'
SNAPSHOT=ROOT/'scripts/zsh/site-content.json'
OUT=ROOT/'site/assets/guest-tree.json'
def tree():
    plan=json.loads((ASSETS/'ramdisk-parts.json').read_text())
    compressed=b''.join((ASSETS/p['name']).read_bytes() for p in plan['parts'])
    if hashlib.sha256(compressed).hexdigest()!=plan['sha256']:raise ValueError('Unexpected guest image')
    raw=gzip.decompress(compressed);i=0;actual={}
    while i<len(raw):
        if raw[i:i+6]!=b'070701':raise ValueError('Unexpected newc format')
        f=[int(raw[i+6+j*8:i+14+j*8],16) for j in range(13)];i+=110
        name=raw[i:i+f[11]-1].decode();i=(i+f[11]+3)&~3
        if name=='TRAILER!!!':break
        actual[name]=f[1];i=(i+f[6]+3)&~3
    snapshot=json.loads(SNAPSHOT.read_text())['directories']
    home='home/guest/'
    roots={k for k in snapshot if '/' not in k}|{'repos','projects','readme.txt','skills.txt'}|{r['name'] for r in json.loads((ROOT/'scripts/zsh/repositories.json').read_text())['repositories']}
    nodes={'/srv':[],'/home/guest':[],'/bin':[],'/usr/bin':[]}
    def enter(path,kind,url=None):
        parent=str(PurePosixPath(path).parent)
        item={'name':PurePosixPath(path).name,'path':path,'kind':kind}
        if url:item['url']=url
        nodes.setdefault(parent,[]).append(item)
        if kind=='directory':nodes.setdefault(path,[])
    def page(directory):
        if directory=='CK Cameron':return 'index.html'
        if directory not in snapshot:return None
        line=next((s for s in snapshot[directory]['preview'].splitlines() if s.startswith('Public site: ')),None)
        if not line:return None
        value=line.removeprefix('Public site: ');u=urlsplit(value)
        profile=json.loads((ROOT/'data/profile.json').read_text())
        if value in {profile.get('github'),profile.get('linkedin'),profile.get('substack'),profile.get('patreon'),'https://commonwealthcollective.website/'}:return value
        if u.scheme=='https' and u.netloc=='www.ckcameron.net' and u.path.endswith('.html') and '/' not in u.path.lstrip('/'):return u.path.lstrip('/')+('#'+u.fragment if u.fragment else '')
        return None
    for name,mode in sorted(actual.items()):
        if name.startswith('srv/'):
            rel=name.removeprefix('srv/');parts=PurePosixPath(rel).parts
            if '.git' in parts or any(x.startswith('.portfolio-') for x in parts):continue
            if stat.S_ISDIR(mode):kind='directory'
            elif stat.S_ISLNK(mode):kind='symlink'
            elif stat.S_ISREG(mode):kind='file'
            else:continue
            enter('/'+name,kind,page(rel) if kind=='directory' else None)
        elif name.startswith(home):
            rel=name[len(home):]; parts=PurePosixPath(rel).parts
            if not parts or parts[0] not in roots or '.git' in parts or any(x.startswith('.portfolio-') for x in parts):continue
            if stat.S_ISDIR(mode):kind='directory'
            elif stat.S_ISLNK(mode):kind='symlink'
            elif stat.S_ISREG(mode):kind='file'
            else:continue
            enter('/'+name,kind,page(rel) if kind=='directory' else None)
        elif name=='opt/kagi' or name.startswith('opt/kagi/'):
            if stat.S_ISDIR(mode):kind='directory'
            elif stat.S_ISLNK(mode):kind='symlink'
            elif stat.S_ISREG(mode):kind='program' if mode & 0o111 else 'file'
            else:continue
            enter('/'+name,kind)
        elif name in {'bin/zsh','bin/ls','bin/cat','bin/grep','bin/printf','bin/clear','bin/sha256sum','bin/awk','bin/find','bin/head','bin/tail','bin/sed','bin/cp','bin/mv','bin/mkdir','usr/bin/git','usr/bin/python3','usr/bin/thefuck','usr/bin/man','usr/bin/mandoc','usr/bin/kagi-demo'}:
            if stat.S_ISREG(mode) or stat.S_ISLNK(mode):enter('/'+name,'program')
    if sum(map(len,nodes.values()))>20000:raise ValueError('Unexpected guest tree size')
    for children in nodes.values():children.sort(key=lambda item:(item['kind']!='directory',item['name'].casefold()))
    chronology=[row['company'] for row in json.loads((ROOT/'data/profile.json').read_text())['career']]
    career=nodes.get('/srv/Career/Professional experience',[])
    career.sort(key=lambda item:(item['kind']!='directory',chronology.index(item['name']) if item['name'] in chronology else len(chronology),item['name'].casefold()))
    return {'version':1,'ramdisk_sha256':plan['sha256'],'roots':['/srv','/home/guest','/bin','/usr/bin','/opt'],'nodes':nodes}
if __name__=='__main__':OUT.write_text(json.dumps(tree(),ensure_ascii=False,separators=(',',':'))+'\n')
