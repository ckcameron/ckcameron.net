#!/usr/bin/env python3
"""Verify approved public resume files locally and optionally on the production origin."""
import argparse,hashlib,json,re,urllib.request
from pathlib import Path,PurePosixPath
ROOT=Path(__file__).resolve().parents[1]
def verify(live=False):
    rows=json.loads((ROOT/'data/resumes.json').read_text())
    if len(rows)!=4:raise ValueError('Expected four approved resumes')
    seen=set()
    for row in rows:
        path=row['path'];p=PurePosixPath(path)
        if p.parts[:2]!=('assets','resumes') or len(p.parts)!=3 or not re.fullmatch(r'CK_Cameron_[A-Za-z_]+\.pdf',p.name) or path in seen:
            raise ValueError('Unexpected resume path: '+path)
        seen.add(path)
        data=(ROOT/'site'/path).read_bytes()
        if len(data)!=row['size_bytes'] or hashlib.sha256(data).hexdigest()!=row['sha256'] or not data.startswith(b'%PDF-'):
            raise ValueError('Local resume mismatch: '+path)
        if live:
            url='https://www.ckcameron.net/'+path
            with urllib.request.urlopen(url,timeout=25) as response:
                if response.url!=url or response.headers.get_content_type()!='application/pdf':
                    raise ValueError('Published resume URL or media type mismatch: '+path)
                public=response.read(row['size_bytes']+1)
                if public!=data:raise ValueError('Published resume bytes differ: '+path)
    print('Verified four approved public PDF resumes'+(' via production HTTPS and local hashes' if live else ' against local hashes'))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--live',action='store_true');verify(p.parse_args().live)
