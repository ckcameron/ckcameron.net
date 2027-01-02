"""Add the generated, bounded public navigation tree to the offline initrd."""
import json,unicodedata,hashlib,re,stat
from pathlib import Path,PurePosixPath
from build_locales import localize_native,load_catalogs,wrap_native
CONFIG=Path(__file__).resolve().parent/'zsh'
TABS={'CK Cameron','Development','Career','Activism','Personal','Services Offered'}
def add_site_navigation(fs):
    snapshot=json.loads((CONFIG/'site-content.json').read_text())
    if snapshot['version']!=1:raise ValueError('Unknown site navigation snapshot')
    dirs=snapshot['directories']
    if len(dirs)>600 or set(k for k in dirs if '/' not in k)!=TABS:raise ValueError('Unexpected public navigation roots')
    startup=snapshot['startup']
    if not isinstance(startup,str) or len(startup)>18000 or any(unicodedata.category(c)[0]=='C' and c!='\n' for c in startup):raise ValueError('Unsafe startup profile')
    total=0
    catalogs=load_catalogs()
    for directory,record in sorted(dirs.items()):
        p=PurePosixPath(directory)
        if p.is_absolute() or p.parts[0] not in TABS or len(p.parts)>7 or '..' in p.parts or any(len(n)>100 or n.startswith('.') for n in p.parts):
            raise ValueError('Unsafe public navigation directory')
        path='home/ckguest/'+p.as_posix()
        fs.directory(path,uid=1000,gid=1000)
        purpose=record['readme'].strip().splitlines()[0]
        help_text=(f'{purpose} — public portfolio page directory\n'
                   f'Canonical location: /{path}\n'
                   'This directory contains a public website page or subsection and related files.\n'
                   'ls lists child directories and real text files. Use cd "Subheading" to enter a child.\n'
                   'cat README.txt shows the complete local page text; cat HELP.txt explains navigation.\n'
                   'Use cd .. to go back or cd ~ for the home overview.\n'
                   'clear or Ctrl-L redraws this directory preview without restarting the shell.\n')
        fs.file(path+'/HELP.txt',help_text,uid=1000,gid=1000)
        for field,name,limit in [('readme','README.txt',18000),('preview','.portfolio-preview.txt',1200)]:
            value=record[field]
            if not isinstance(value,str) or len(value)>limit or any(unicodedata.category(c)[0]=='C' and c!='\n' for c in value) or any(s.startswith('PORTFOLIO_BRIDGE') for s in value.splitlines()):
                raise ValueError('Unsafe public navigation text')
            total+=len(value.encode())
            if total>2*1024*1024:raise ValueError('Public navigation budget exhausted')
            fs.file(path+'/'+name,wrap_native(value.rstrip()+'\n'),uid=1000,gid=1000)
            for lang,catalog in catalogs.items():
                localized=wrap_native(localize_native(value,catalog))
                if len(localized.encode())>72000:raise ValueError('Localized page exceeds budget')
                fs.file(path+'/'+name.removesuffix('.txt')+'.'+lang+'.txt',localized,uid=1000,gid=1000)

    fs.directory('home/ckguest',uid=1000,gid=1000)
    overview=('Portfolio website filesystem — /home/ckguest\n'
              'Every public navigation tab has a real directory here. Enter any tab for its preview; ls lists subsections.\n'
              'Use cd "CK Cameron", cd Development, cd Career, cd Activism, cd Personal, cd "Services Offered".\n'
              'Use cat README.txt or cat HELP.txt in a page directory, cd .. to go back, and clear/Ctrl-L to redraw.\n'
              'The repos subdirectory contains genuine public pinned Git checkouts. All six page directories are directly in the ckguest home.\n')
    for n in ('README.txt','HELP.txt','.portfolio-preview.txt'):
        fs.file('home/ckguest/'+n,wrap_native(overview),uid=1000,gid=1000)
        for lang,catalog in catalogs.items():
            fs.file('home/ckguest/'+n.removesuffix('.txt')+'.'+lang+'.txt',wrap_native(localize_native(overview,catalog,heading=False)),uid=1000,gid=1000)
    fs.file('home/ckguest/CK Cameron/STARTUP.txt',wrap_native(startup),uid=1000,gid=1000)
    for lang,catalog in catalogs.items():
        fs.file('home/ckguest/CK Cameron/STARTUP.'+lang+'.txt',wrap_native(localize_native(startup,catalog,heading=False)),uid=1000,gid=1000)
    armored=(CONFIG/'public-key.asc').read_bytes()
    if len(armored)>8192 or not armored.startswith(b'-----BEGIN PGP PUBLIC KEY BLOCK-----') or b'PRIVATE KEY' in armored:raise ValueError('Unexpected public OpenPGP key')
    fs.file('home/ckguest/CK Cameron/ck-cameron-public.asc',armored,uid=1000,gid=1000)
    pq=(CONFIG/'public-key-pq.asc').read_bytes()
    if (len(pq)>65536 or not pq.startswith(b'-----BEGIN PGP PUBLIC KEY BLOCK-----') or
            b'PRIVATE KEY' in pq or hashlib.sha256(pq).hexdigest()!='e589f0f2d317d762ac0193b8a9516bf105a296dc80bba0516f87b4a5a22f7609'):
        raise ValueError('Unexpected post-quantum public OpenPGP key')
    fs.file('home/ckguest/CK Cameron/ck-cameron-pq-public.asc',pq,uid=1000,gid=1000)

def add_public_images(fs):
    """Install real approved SVG files and referenced public photo links.

    Host-rendered IDs are fixed and the guest has no network access. Existing
    repository SVG aliases must resolve to their exact pinned worktree bytes.
    """
    records=json.loads((CONFIG/'public-images.json').read_text())
    if len(records)>64:raise ValueError('Unexpected image inventory')
    seen=set();manifest=[]
    for record in records:
        id=record['id'];rel=PurePosixPath(record['path'])
        if not re.fullmatch(r'[a-z0-9-]{1,64}',id) or id in seen or rel.is_absolute() or '..' in rel.parts or rel.parts[0] not in TABS or not isinstance(record['auto'],bool) or any(c in str(rel) for c in '\t\r\n'):
            raise ValueError('Invalid public image record')
        seen.add(id);path='home/ckguest/'+str(rel)
        if record.get('reference'):
            if record['asset'] not in {'cats/ayka-1.jpg','cats/cattywampas-1.jpg','cats/together.jpg'} or not path.endswith('.jpg.url'):raise ValueError('Unexpected photo reference')
            fs.file(path,'Published photo: https://www.ckcameron.net/assets/'+record['asset']+'\nUse open '+rel.name+' to display the published image inline.\n',uid=1000,gid=1000)
        elif record.get('symlink'):
            entry=fs.entries.get(path)
            if not entry or not stat.S_ISLNK(entry[0]):raise ValueError('Expected pinned image alias missing')
            target=entry[3].decode().lstrip('/')
            blob=fs.entries[target][3]
            if hashlib.sha256(blob).hexdigest()!=record['sha256']:raise ValueError('Pinned image mismatch')
        else:
            blob=(CONFIG/'public-images'/(id+'.svg')).read_bytes()
            if hashlib.sha256(blob).hexdigest()!=record['sha256'] or not path.endswith('.svg'):raise ValueError('Public image mismatch')
            fs.file(path,blob,uid=1000,gid=1000)
        manifest.append('/'+path+'\t'+id+'\t'+('yes' if record['auto'] else 'no'))
    fs.file('opt/portfolio/public-images.tsv','\n'.join(manifest)+'\n')
