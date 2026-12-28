"""Add the generated, bounded public navigation tree to the offline initrd."""
import json,unicodedata,stat
from pathlib import Path,PurePosixPath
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
    for directory,record in sorted(dirs.items()):
        p=PurePosixPath(directory)
        if p.is_absolute() or p.parts[0] not in TABS or len(p.parts)>7 or '..' in p.parts or any(len(n)>100 or n.startswith('.') for n in p.parts):
            raise ValueError('Unsafe public navigation directory')
        path='srv/'+p.as_posix()
        fs.directory(path,uid=1000,gid=1000)
        if len(p.parts)==1:fs.add('home/guest/'+p.parts[0],stat.S_IFLNK|0o777,('/srv/'+p.parts[0]).encode(),uid=1000,gid=1000)
        purpose=record['readme'].split('Public site:',1)[0].strip().splitlines()[0]
        help_text=(f'{purpose} — public portfolio page directory\n'
                   f'Canonical location: /{path}\n'
                   'This directory mirrors a public website page or subsection in the offline release snapshot.\n'
                   'ls lists child directories and real text files. Use cd "Subheading" to enter a child.\n'
                   'cat README.txt shows the complete local page text; cat HELP.txt explains navigation.\n'
                   'Use cd .. to go back, cd /srv for the overview, or cd ~ for the guest home.\n'
                   'clear or Ctrl-L redraws this directory preview without restarting the shell.\n')
        fs.file(path+'/HELP.txt',help_text,uid=1000,gid=1000)
        for field,name,limit in [('readme','README.txt',18000),('preview','.portfolio-preview.txt',1200)]:
            value=record[field]
            if not isinstance(value,str) or len(value)>limit or any(unicodedata.category(c)[0]=='C' and c!='\n' for c in value) or any(s.startswith('PORTFOLIO_BRIDGE') for s in value.splitlines()):
                raise ValueError('Unsafe public navigation text')
            total+=len(value.encode())
            if total>2*1024*1024:raise ValueError('Public navigation budget exhausted')
            fs.file(path+'/'+name,value.rstrip()+'\n',uid=1000,gid=1000)

    fs.directory('srv',uid=0,gid=0)
    overview=('Portfolio website filesystem — /srv\n'
              'Every public navigation tab has a real directory here. Enter any tab for its preview; ls lists subsections.\n'
              'Use cd "CK Cameron", cd Development, cd Career, cd Activism, cd Personal, cd "Services Offered".\n'
              'Use cat README.txt or cat HELP.txt in a page directory, cd .. to go back, and clear/Ctrl-L to redraw.\n'
              'The repos subdirectory contains genuine public pinned Git checkouts. Home aliases are shortcuts to /srv.\n')
    for n in ('README.txt','HELP.txt','.portfolio-preview.txt'):fs.file('srv/'+n,overview,uid=0,gid=0)
    fs.file('srv/CK Cameron/STARTUP.txt',startup,uid=1000,gid=1000)
    pixels=snapshot['portrait_palette']
    if len(pixels)!=18 or any(len(row)!=18 or any(type(c) is not int or not 16<=c<=231 for c in row) for row in pixels):raise ValueError('Invalid portrait palette')
    # A real serial ANSI portrait, not a DOM image impersonating terminal output.
    art=''.join(''.join(f'\x1b[38;5;{fg};48;5;{bg}m▀' for fg,bg in zip(pixels[y],pixels[y+1]))+'\x1b[0m\n' for y in range(0,18,2))
    fs.file('srv/CK Cameron/PORTRAIT.ans',art,uid=1000,gid=1000)


    armored=(CONFIG/'public-key.asc').read_bytes()
    if len(armored)>8192 or not armored.startswith(b'-----BEGIN PGP PUBLIC KEY BLOCK-----') or b'PRIVATE KEY' in armored:raise ValueError('Unexpected public OpenPGP key')
    fs.file('srv/CK Cameron/ck-cameron-public.asc',armored,uid=1000,gid=1000)
