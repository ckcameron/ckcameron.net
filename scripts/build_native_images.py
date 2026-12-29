"""Generate self-contained, approved portfolio illustrations for the native guest.

Only owner-approved generic portfolio and interest illustrations are shipped.
Repository diagrams stay with their upstream Git repositories; never copy them
into the portfolio image path. Personal photos remain operator-provided.
"""
from pathlib import Path
import hashlib,json,re,xml.etree.ElementTree as ET
from guest_site_content import dirname

ROOT=Path(__file__).resolve().parents[1]
CONFIG=ROOT/'scripts/zsh'
OUTPUT=ROOT/'site/assets/native-images'
BUNDLED=CONFIG/'public-images'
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

def generate(cache):
    profile=json.loads((ROOT/'data/profile.json').read_text())
    OUTPUT.mkdir(parents=True,exist_ok=True);BUNDLED.mkdir(parents=True,exist_ok=True)
    records=[]
    for directory in (OUTPUT,BUNDLED):
        for file in directory.glob('*.svg'):
            if file.name.startswith(('flow-','system-','kagi-')):file.unlink()
    def add(id,path,data,caption,auto=True,*,symlink=False):
        if not re.fullmatch(r'[a-z0-9-]+',id):raise ValueError('Unexpected image ID')
        data=check_svg(data);(OUTPUT/(id+'.svg')).write_bytes(data)
        if not symlink:(BUNDLED/(id+'.svg')).write_bytes(data)
        records.append({'id':id,'path':path,'asset':'native-images/'+id+'.svg','caption':caption,'auto':auto,'sha256':hashlib.sha256(data).hexdigest(),'symlink':symlink})
    for id,dirname_,asset,caption in [
        ('visual-development','Development','distributed','Distributed systems'),
        ('visual-career','Career','engineering','Engineering leadership and architecture'),
        ('visual-activism','Activism','community','Community and mutual aid')]:
        add(id,dirname_+'/illustration.svg',(ROOT/'site/assets/visuals'/f'{asset}.svg').read_bytes(),caption,True)
    for key,label in profile['interests']:
        if key=='cats':continue
        if not re.fullmatch(r'[a-z-]+',key):raise ValueError('Unexpected interest image')
        add('interest-'+key,'Personal/Interests and Hobbies/'+dirname(label)+'/illustration.svg',(ROOT/'site/assets/interests'/f'{key}.svg').read_bytes(),label,True)
    # Use previously published, operator-supplied public photographs without
    # adding their bytes to the repository, source bundle or guest filesystem.
    for name,label in [('ayka-1','Ayka'),('cattywampas-1','The Cattywampas'),('together','Ayka & The Cattywampas')]:
        records.append({'id':'cat-'+name,'path':'Personal/Cats & Photographs/'+name+'.jpg.url','asset':'cats/'+name+'.jpg','caption':label,'auto':True,'reference':True})
    (CONFIG/'public-images.json').write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n')
    print('Prepared',len(records),'fixed approved native images')

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--cache',type=Path,required=True);generate(p.parse_args().cache)
