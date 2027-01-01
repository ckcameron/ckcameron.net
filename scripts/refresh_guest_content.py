#!/usr/bin/env python3
"""Refresh public text in the exact verified guest without rebuilding binaries.

The previous corresponding-source archive is hash-checked and its upstream
source members are copied byte-for-byte. Only generated public navigation and
the matching source data/recipe are replaced. This does not edit the guest's
programs, pinned repositories, kernel, credentials, or boot configuration.
"""
import argparse,gzip,hashlib,io,json,tarfile
from pathlib import Path
from build_zsh_guest import Ramdisk,write_ramdisk,OUTPUT,ROOT
from zsh_theme import existing_ramdisk
from zsh_site_navigation import add_site_navigation
from refresh_zsh_runtime_manifest import refresh
from build_guest_tree import tree,OUT
from build_zsh_sources import add

def digest(data):
    return hashlib.sha256(data).hexdigest()

def refresh_text():
    plan=json.loads((OUTPUT/'ramdisk-parts.json').read_text())
    packed=b''.join((OUTPUT/p['name']).read_bytes() for p in plan['parts'])
    assert digest(packed)==plan['sha256']
    raw=gzip.decompress(packed)
    assert digest(raw)==plan['raw_sha256'] and len(raw)==plan['raw_size_bytes']
    fs=existing_ramdisk(Ramdisk(),packed)
    new=Ramdisk();add_site_navigation(new)
    original=fs.entries.copy()
    for name,entry in new.entries.items():
        if name in original and original[name]!=entry:
            assert name.startswith('home/ckguest/') and name.endswith('.txt'),name
            assert original[name][:3]==entry[:3] and original[name][4:]==entry[4:], name
            fs.entries[name]=entry
        elif name not in original:
            raise ValueError('Unexpected structural change: '+name)
    diff={k for k in fs.entries if original[k]!=fs.entries[k]}
    assert diff
    print('Updated',len(diff),'public text files only')
    output=write_ramdisk(gzip.compress(fs.newc(),mtime=0),OUTPUT)
    refresh()
    OUT.write_text(json.dumps(tree(),ensure_ascii=False,separators=(',',':'))+'\n')
    return output

def refresh_source(old:Path,out:Path):
    m=json.loads((OUTPUT/'source-archive.json').read_text())
    with old.open('rb') as f: assert hashlib.file_digest(f,'sha256').hexdigest()==m['sha256']
    assert old.stat().st_size==m['size_bytes']
    replacements={}
    base='guest-sources/build/'
    for rel in ('site-content.json','public-key.asc'):
        replacements[base+rel]=ROOT/'scripts/zsh'/rel
    for rel in ('profile.json','resumes.json'):
        replacements[base+'data/'+rel]=ROOT/'data'/rel
    for rel in ('build_site.py','guest_site_content.py','refresh_guest_content.py'):
        replacements[base+rel]=ROOT/'scripts'/rel
    for rel in ('de','ja','es'):
        replacements[base+'site/assets/locales/'+rel+'.json']=ROOT/'site/assets/locales'/(rel+'.json')
    with tarfile.open(old,'r:') as src,tarfile.open(out,'w') as dest:
        seen=set()
        for member in src:
            assert member.isfile() and member.name not in seen
            seen.add(member.name)
            if member.name in replacements:
                add(dest,replacements.pop(member.name),member.name)
            else:
                dest.addfile(member,src.extractfile(member))
        for name,path in sorted(replacements.items()):add(dest,path,name)
    with out.open('rb') as f: sha=hashlib.file_digest(f,'sha256').hexdigest()
    new={'path':f'downloads/portfolio-zsh-corresponding-source-{sha[:16]}.tar','size_bytes':out.stat().st_size,'sha256':sha}
    (OUTPUT/'source-archive.json').write_text(json.dumps(new,indent=2)+'\n')
    notice=OUTPUT/'SOURCES.html'
    text=notice.read_text()
    assert m['path'] in text
    text=text.replace(m['path'],new['path']).replace(m['sha256'],new['sha256'])
    notice.write_text(text)
    refresh()
    print(json.dumps(new))

def main():
    pa=argparse.ArgumentParser()
    pa.add_argument('--previous-source',type=Path,required=True);pa.add_argument('--output-source',type=Path,required=True)
    a=pa.parse_args();refresh_text();refresh_source(a.previous_source,a.output_source)
if __name__=='__main__':main()
