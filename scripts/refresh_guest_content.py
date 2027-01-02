#!/usr/bin/env python3
"""Refresh public text in the exact verified guest without rebuilding binaries.

The previous corresponding-source archive is hash-checked and its upstream
source members are copied byte-for-byte. Only generated public navigation and
the matching source data/recipe are replaced. This does not edit the guest's
programs, pinned repositories, kernel, credentials, or boot configuration.
"""
import argparse,gzip,hashlib,io,json,stat,tarfile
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
            # One owner-approved public-only certificate; no other new files.
            if name!='home/ckguest/CK Cameron/ck-cameron-pq-public.asc' or not stat.S_ISREG(entry[0]) or entry[1:3]!=(1000,1000):
                raise ValueError('Unexpected structural change: '+name)
            fs.entries[name]=entry
    # Only remove retired generated case-study subdirectories and their
    # known navigation text records. Refuse any unexpected payload or mode.
    prefix='home/ckguest/Career/Leadership and Accomplishments/'
    allowed={'HELP.txt','README.txt','.portfolio-preview.txt'} | {base+'.'+lang+'.txt' for base in ('README','.portfolio-preview') for lang in ('de','ja','es')}
    removed=set()
    for name in original.keys()-new.entries.keys():
        if not name.startswith(prefix):continue
        relative=name[len(prefix):].split('/')
        entry=original[name]
        assert entry[1:3]==(1000,1000),name
        assert ((len(relative)==1 and stat.S_ISDIR(entry[0])) or
                (len(relative)==2 and relative[1] in allowed and stat.S_ISREG(entry[0]))),name
        del fs.entries[name]
        removed.add(name)
    diff={k for k in fs.entries if original.get(k)!=fs.entries[k]}
    assert diff or removed
    print('Updated',len(diff),'public text files; removed',len(removed),'retired public case-study entries')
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
    for rel in ('site-content.json','public-key.asc','public-key-pq.asc'):
        replacements[base+rel]=ROOT/'scripts/zsh'/rel
    for rel in ('profile.json','resumes.json'):
        replacements[base+'data/'+rel]=ROOT/'data'/rel
    for rel in ('build_site.py','guest_site_content.py','build_guest_tree.py','refresh_guest_content.py','build_locales.py','zsh_site_navigation.py'):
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
    text=text.replace(m['path'],new['path']).replace(m['sha256'],new['sha256']).replace(f"Archive size: {m['size_bytes']:,} bytes",f"Archive size: {new['size_bytes']:,} bytes")
    notice.write_text(text)
    refresh()
    print(json.dumps(new))

def main():
    pa=argparse.ArgumentParser()
    pa.add_argument('--previous-source',type=Path,required=True);pa.add_argument('--output-source',type=Path,required=True)
    a=pa.parse_args();refresh_text();refresh_source(a.previous_source,a.output_source)
if __name__=='__main__':main()
