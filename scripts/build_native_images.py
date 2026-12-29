"""Generate self-contained, approved portfolio illustrations for the native guest.

Project flow diagrams derive from reviewed public profile data. Existing user
authored Kagi SVGs are copied byte-for-byte from the hash-pinned public worktree
bundle and retain their SPDX attribution. Personal photos remain separate
operator-provided public site assets, not copied into this source archive.
"""
from pathlib import Path
from html import escape
import hashlib,json,re,tarfile,textwrap,xml.etree.ElementTree as ET
from guest_site_content import dirname
from architecture import views

ROOT=Path(__file__).resolve().parents[1]
CONFIG=ROOT/'scripts/zsh'
OUTPUT=ROOT/'site/assets/native-images'
BUNDLED=CONFIG/'public-images'
KAGI_FILES=('architecture','demo-lifecycle','kagi-banner','operations-progress','planner-flow','quorum')
SVG_TAGS={'svg','title','desc','defs','linearGradient','stop','pattern','marker','path','rect','text','circle','style','line','polyline','polygon','g','ellipse'}

def check_svg(data):
    # Explicitly disallow active SVG and external subresources. Rendering is
    # always in an img element, never inserted as HTML or directly executed.
    if len(data)>50000 or b'<!DOCTYPE' in data.upper() or b'<!ENTITY' in data.upper():raise ValueError('Unsafe SVG size or entity')
    root=ET.fromstring(data)
    for node in root.iter():
        if not node.tag.startswith('{http://www.w3.org/2000/svg}') or node.tag.split('}')[-1] not in SVG_TAGS:raise ValueError('Unexpected SVG element')
        for key,value in node.attrib.items():
            local=key.split('}')[-1].lower()
            if local.startswith('on') or local in {'href','src'}:raise ValueError('Active or external SVG attribute')
            if 'url(' in value.lower() and not re.fullmatch(r'url\(#[A-Za-z0-9_-]+\)',value):raise ValueError('External SVG URL')
        if node.tag.endswith('}style') and re.search(r'@import|url\s*\(|expression\s*\(',node.text or '',re.I):raise ValueError('External or active SVG CSS')
    return data

def flow_svg(project):
    if not 1<=len(project['flow'])<=12:raise ValueError('Invalid project diagram')
    width=700;height=112+len(project['flow'])*64
    title=escape(project['name'])
    out=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{title} architecture">',f'<title>{title} — logical architecture</title>','<rect width="100%" height="100%" fill="#071128" rx="12"/>',f'<text x="350" y="35" text-anchor="middle" font-family="monospace" font-size="22" fill="#75cbff">{title}</text>','<text x="350" y="58" text-anchor="middle" font-family="monospace" font-size="13" fill="#c5ff29">LOGICAL COMPONENT RELATIONSHIPS</text>']
    for i,label in enumerate(project['flow']):
        y=80+i*64
        out.append(f'<rect x="65" y="{y}" width="570" height="44" rx="7" fill="#162b59" stroke="#299dff" stroke-width="2"/>')
        lines=textwrap.wrap(label,width=61)
        if len(lines)>2:raise ValueError('Diagram label too long')
        for j,line in enumerate(lines):out.append(f'<text x="350" y="{y+24+(j-(len(lines)-1)/2)*15}" text-anchor="middle" font-family="monospace" font-size="14" fill="#e5f4ff">{escape(line)}</text>')
        if i<len(project['flow'])-1:out.append(f'<path d="M350 {y+44} V{y+60} m-6 -6 l6 6 6 -6" stroke="#c5ff29" stroke-width="2" fill="none"/>')
    out.append('</svg>\n')
    return check_svg(''.join(out).encode())

def generate(cache):
    profile=json.loads((ROOT/'data/profile.json').read_text())
    OUTPUT.mkdir(parents=True,exist_ok=True);BUNDLED.mkdir(parents=True,exist_ok=True)
    records=[]
    def add(id,path,data,caption,auto=True,*,symlink=False):
        if not re.fullmatch(r'[a-z0-9-]+',id):raise ValueError('Unexpected image ID')
        data=check_svg(data);(OUTPUT/(id+'.svg')).write_bytes(data)
        if not symlink:(BUNDLED/(id+'.svg')).write_bytes(data)
        records.append({'id':id,'path':path,'asset':'native-images/'+id+'.svg','caption':caption,'auto':auto,'sha256':hashlib.sha256(data).hexdigest(),'symlink':symlink})
    for project in profile['projects']:
        add('flow-'+project['id'],'Development/Diagrams/'+dirname(project['name'])+'/logical-flow.svg',flow_svg(project),project['name']+' — logical architecture',project['id']!='kagi')
    # Preserve the actual three architecture views used by the semantic
    # website, with a self-contained static local palette for img rendering.
    palette=('<style>.node{fill:#0b2134;stroke:#36a4ff;stroke-width:1.6}.node-isolated{fill:#152638;stroke:#e77cff;stroke-width:1.6}'
             '.node-safe{fill:#102e2b;stroke:#b9ff2c;stroke-width:1.6}.node-text{fill:#e5ebf5;font:600 14px monospace}'
             '.node-detail{fill:#a5b4ca;font:11px monospace}.frame{fill:#0c1b28;stroke:#31506b;stroke-width:1;stroke-dasharray:5 5}'
             '.frame-text{fill:#78c9ed;font:11px monospace;letter-spacing:1px}.wire{stroke:#36a4ff;stroke-width:2.5;fill:none}'
             '.wire.control{stroke:#ff47ae}.wire.return{stroke:#b9ff2c}</style><rect width="900" height="350" fill="#050d17"/>')
    for id,title,subdir,view in zip(('system-edge','system-kagi','system-aws'),('Global edge with multi-region content','Kagi logical architecture','Ephemeral multi-AZ AWS demo reference architecture'),('01 Portfolio build and delivery','02 Kagi logical storage architecture','03 Isolated visitor sandbox proposed AWS deployment'),views()):
        svg=view[view.index('<svg'):view.index('</svg>')+6]
        head=svg.index('>')+1
        add(id,'Development/Diagrams/System architecture/'+subdir+'/'+id+'.svg',(svg[:head]+palette+svg[head:]+'\n').encode(),title,True)
    for id,dirname_,asset,caption in [
        ('visual-development','Development','distributed','Distributed systems'),
        ('visual-career','Career','engineering','Engineering leadership and architecture'),
        ('visual-activism','Activism','community','Community and mutual aid')]:
        add(id,dirname_+'/illustration.svg',(ROOT/'site/assets/visuals'/f'{asset}.svg').read_bytes(),caption,True)
    for key,label in profile['interests']:
        if key=='cats':continue
        if not re.fullmatch(r'[a-z-]+',key):raise ValueError('Unexpected interest image')
        add('interest-'+key,'Personal/Interests/'+dirname(label)+'/illustration.svg',(ROOT/'site/assets/interests'/f'{key}.svg').read_bytes(),label,True)
    pin=json.loads((CONFIG/'repositories.json').read_text())['archive']
    bundle=cache/pin['name']
    if bundle.stat().st_size!=pin['size_bytes'] or hashlib.sha256(bundle.read_bytes()).hexdigest()!=pin['sha256']:raise ValueError('Public worktree archive mismatch')
    with tarfile.open(bundle) as archive:
        for name in KAGI_FILES:
            member=archive.getmember('kagi-object-store/docs/visual/'+name+'.svg')
            if not member.isfile():raise ValueError('Unexpected Kagi image entry')
            data=archive.extractfile(member).read()
            if b'CC-BY-NC-SA-4.0' not in data:raise ValueError('Missing upstream image license')
            add('kagi-'+name,'Development/Diagrams/Kagi Object Store/'+name+'.svg',data,'Kagi — '+name.replace('-',' ')+' (CC BY-NC-SA 4.0)',name=='architecture',symlink=True)
    # Use previously published, operator-supplied public photographs without
    # adding their bytes to the repository, source bundle or guest filesystem.
    for name,label in [('ayka-1','Ayka'),('cattywampas-1','The Cattywampas'),('together','Ayka & The Cattywampas')]:
        records.append({'id':'cat-'+name,'path':'Personal/Interests/Meet the household/'+name+'.jpg.url','asset':'cats/'+name+'.jpg','caption':label,'auto':True,'reference':True})
    (CONFIG/'public-images.json').write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n')
    print('Prepared',len(records),'fixed approved native images')

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--cache',type=Path,required=True);generate(p.parse_args().cache)
