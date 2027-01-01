"""Describe only actual files in the shipped, immutable public guest image."""
import gzip,hashlib,json,stat
from pathlib import Path,PurePosixPath
from urllib.parse import urlsplit
from guest_site_content import dirname
from zsh_development import VISITOR_TOOLS
import re,posixpath
from build_locales import localize_native,load_catalogs,wrap_native
ROOT=Path(__file__).resolve().parents[1]
ASSETS=ROOT/'site/assets/zsh'
SNAPSHOT=ROOT/'scripts/zsh/site-content.json'
OUT=ROOT/'site/assets/guest-tree.json'
def tree():
    plan=json.loads((ASSETS/'ramdisk-parts.json').read_text())
    compressed=b''.join((ASSETS/p['name']).read_bytes() for p in plan['parts'])
    if hashlib.sha256(compressed).hexdigest()!=plan['sha256']:raise ValueError('Unexpected guest image')
    # newc CPIO uses 110-byte headers followed by the NUL-terminated path
    # and payload, independently padded to four-byte boundaries. Only inspect
    # the verified packed bytes: never extract a guest path onto the host.
    raw = gzip.decompress(compressed)
    offset = 0
    actual = {}
    symlinks = {}
    while offset < len(raw):
        if raw[offset:offset+6] != b'070701':
            raise ValueError('Unexpected newc format')
        fields = [int(raw[offset+6+j*8:offset+14+j*8], 16) for j in range(13)]
        mode, payload_size, name_size = fields[1], fields[6], fields[11]
        offset += 110
        name = raw[offset:offset+name_size-1].decode()
        offset = (offset+name_size+3) & ~3
        if name == 'TRAILER!!!':
            break
        actual[name] = mode
        if stat.S_ISLNK(mode):
            symlinks[name] = raw[offset:offset+payload_size].decode()
        offset = (offset+payload_size+3) & ~3
    snapshot=json.loads(SNAPSHOT.read_text())['directories']
    home='home/ckguest/'
    roots={k for k in snapshot if '/' not in k}|{'repos','projects','readme.txt','skills.txt','README.txt','HELP.txt'}|{r['name'] for r in json.loads((ROOT/'scripts/zsh/repositories.json').read_text())['repositories']}
    nodes={'/home/ckguest':[],'/bin':[],'/usr/bin':[]}
    def directory_target(path):
        # Resolve only image-local paths, with a strict hop bound for loops.
        candidate=path.lstrip('/')
        for _ in range(8):
            if stat.S_ISDIR(actual.get(candidate,0)):return True
            if candidate not in symlinks:return False
            link=symlinks[candidate]
            candidate=posixpath.normpath(link.lstrip('/') if link.startswith('/') else posixpath.join(posixpath.dirname(candidate),link))
            if candidate.startswith('../'):return False
        return False
    def enter(path,kind,url=None):
        parent=str(PurePosixPath(path).parent)
        item={'name':PurePosixPath(path).name,'path':path,'kind':kind}
        if url:item['url']=url
        if kind=='symlink' and directory_target(path):item['directory_target']=True
        nodes.setdefault(parent,[]).append(item)
        if kind=='directory':nodes.setdefault(path,[])
    def page(directory):
        if directory=='CK Cameron':return 'index.html'
        if directory not in snapshot:return None
        value=snapshot[directory].get('source')
        if not isinstance(value,str):return None
        u=urlsplit(value)
        profile=json.loads((ROOT/'data/profile.json').read_text())
        if value in {profile.get('github'),profile.get('linkedin'),profile.get('substack'),profile.get('patreon'),'https://commonwealthcollective.org/'}:return value
        if u.scheme=='https' and u.netloc=='www.ckcameron.net' and u.path.endswith('.html') and '/' not in u.path.lstrip('/'):return u.path.lstrip('/')+('#'+u.fragment if u.fragment else '')
        return None
    # Scope the public drawer to the advertised page directories, repositories
    # and explicitly exposed programs. This is not a mutable VM inventory.
    for name,mode in sorted(actual.items()):
        if name.startswith(home):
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
        elif name in {'bin/zsh','bin/ls','bin/cat','bin/grep','bin/printf','bin/clear','bin/sha256sum','bin/awk','bin/find','bin/head','bin/tail','bin/sed','bin/cp','bin/mv','bin/mkdir','usr/bin/git','usr/bin/python3','usr/bin/thefuck','usr/bin/man','usr/bin/mandoc','usr/bin/kagi-demo',*('usr/bin/'+name for name in VISITOR_TOOLS)}:
            if stat.S_ISREG(mode) or stat.S_ISLNK(mode):enter('/'+name,'program')
    if sum(map(len,nodes.values()))>20000:raise ValueError('Unexpected guest tree size')
    for children in nodes.values():children.sort(key=lambda item:(item['kind']!='directory' and not item.get('directory_target'),item['name'].casefold()))
    chronology=[row['company'] for row in json.loads((ROOT/'data/profile.json').read_text())['career']]+['Leadership and Accomplishments','Tailored resumes']
    career=nodes.get('/home/ckguest/Career',[])
    career.sort(key=lambda item:(item['kind']!='directory',chronology.index(item['name']) if item['name'] in chronology else len(chronology),item['name'].casefold()))
    prefix='/home/ckguest/'
    # Derive normal routes from the canonical snapshot, then make intentional
    # compatibility aliases explicit. No guest-provided route is executable.
    routes={}
    for directory in sorted(snapshot,key=lambda p:(p.count('/'),p)):
        key=page(directory)
        if key and re.fullmatch(r'[a-z0-9-]+\.html(?:#[a-z0-9-]+)?',key):
            routes.setdefault(key,prefix+directory)
    explicit={
      'index.html':'CK Cameron','terminal.html':'CK Cameron','profile.html':'CK Cameron',
      'profile.html#profile-calendar':'CK Cameron/Calendar',
      'calendar.html':'CK Cameron/Calendar',
      'software.html':'Development','software.html#kagi-demo':'Development/Kagi demo','software-kagi-demo.html':'Development/Kagi demo',
      'career.html':'Career','career.html#professional-experience':'Career','career.html#professional-strengths':'Career/Leadership and Accomplishments','career.html#career-education':'Career','career.html#career-skills':'Career',
      'career.html#resume-downloads':'Career/Tailored resumes','leadership.html':'Career/Leadership and Accomplishments',
      'achievements.html':'Career/Leadership and Accomplishments','education.html':'Career',
      'skills.html':'Career','advocacy.html':'Activism','about.html':'Personal',
      'about.html#interests':'Personal/Interests and Hobbies','about.html#household':'Personal/Cats & Photographs','personal-interests.html':'Personal/Interests and Hobbies','personal-cats.html':'Personal/Cats & Photographs',
      'services.html':'Services Offered',
    }
    profile=json.loads((ROOT/'data/profile.json').read_text())
    for row in profile['career']:explicit['career-'+row['id']+'.html']='Career/'+dirname(row['company'])
    for row in profile['case_studies']:
        for url in ('case-'+row['id']+'.html','achievements.html#case-'+row['id']):
            explicit[url]='Career/Leadership and Accomplishments'
    for row in profile['advocacy']:explicit['advocacy.html#'+row['id']]='Activism/CommonWealth Collective' if row['id']=='commonwealth' else 'Activism'
    for path in snapshot:
        if path.startswith('Services Offered/') and path.count('/')==1:
            slug=re.sub(r'[^a-z0-9]+','-',path.split('/')[-1].lower()).strip('-')
            explicit['services.html#service-'+slug]=path
    for key,path in explicit.items():
        if prefix+path in nodes:routes[key]=prefix+path
    routes['services.html#service-contact']=prefix+'Services Offered/Discuss a project'
    # Linkification matches exact rendered rows, including line breaks introduced
    # by locale-aware word wrapping; it never parses arbitrary terminal output.
    links=[]
    catalogs=load_catalogs()
    for record in snapshot.values():
        all_text=[wrap_native(record['readme']),*[wrap_native(localize_native(record['readme'],catalog)) for catalog in catalogs.values()]]
        for line in '\n'.join(all_text).splitlines():
            match=re.fullmatch(r'(.*?)(https://[^\s]+|mailto:[^\s]+)',line)
            if match and len(line)<=160 and not any(ord(c)<32 for c in line):
                label,url=match.groups()
                if urlsplit(url).scheme in {'https','mailto'}:links.append([label,url,''])
    links=[list(link) for link in sorted({tuple(link) for link in links})]
    return {'version':1,'ramdisk_sha256':plan['sha256'],'roots':['/home/ckguest','/bin','/usr/bin','/opt'],'nodes':nodes,'routes':routes,'links':links}
if __name__=='__main__':OUT.write_text(json.dumps(tree(),ensure_ascii=False,separators=(',',':'))+'\n')
