#!/usr/bin/env python3
"""Migrate only the exact approved CommonWealth hyperlinks in the four PDFs.

The visible link label is already the organization's name, not its hostname.
Change the PDF link annotation URI without reflowing any content or images.
"""
import argparse, hashlib, json
from pathlib import Path
import fitz

OLD = 'https://commonwealthcollective.website/'
NEW = 'https://commonwealthcollective.org/'
ORIGINALS = {
    'CK_Cameron_Engineering_Leadership.pdf': 'd89b8a585641d2dfac3bf3011c9024f0a1187339f94ca226bf3898e07405a18f',
    'CK_Cameron_Systems_Architecture.pdf': 'c4c68a071913395068eb0986edfff47e1ec9ad0ebbfd0b2c2fe176ede2522f1d',
    'CK_Cameron_SRE.pdf': 'e3c9a5ed0b625057fbb13e10a14b0f54ffe6846d59aad5a7656c3abfabac6339',
    'CK_Cameron_Storage_Engineering.pdf': 'f05b21e73c183e66f80b71a6fec256e987e35ef3c48d79cc281957e191eaf009',
}
def sha(data): return hashlib.sha256(data).hexdigest()
def links(page, migrate=False):
    return {(link['kind'], tuple(link['from']), NEW if migrate and link.get('uri') == OLD else link.get('uri')) for link in page.get_links()}
def modify(data,name):
    if sha(data) != ORIGINALS[name]: raise ValueError('Unexpected input PDF')
    before = fitz.open(stream=data,filetype='pdf')
    work = fitz.open(stream=data,filetype='pdf')
    count = 0
    for page in work:
        for link in page.get_links():
            if link.get('uri') == OLD:
                work.xref_set_key(link['xref'], 'A/URI', fitz.get_pdf_str(NEW))
                count += 1
    if count != 2: raise ValueError('Expected exactly two organization hyperlinks')
    result = work.tobytes(garbage=4,deflate=True,no_new_id=True)
    after = fitz.open(stream=result,filetype='pdf')
    if len(after) != 2 or before.metadata != after.metadata: raise ValueError('Unexpected PDF metadata')
    for old,new in zip(before,after):
        if old.rect != new.rect or old.get_text() != new.get_text() or links(old,True) != links(new):
            raise ValueError('Unexpected text, geometry or annotation change')
        if old.get_pixmap(matrix=fitz.Matrix(2,2)).samples != new.get_pixmap(matrix=fitz.Matrix(2,2)).samples:
            raise ValueError('Unexpected rendered pixel change')
    if OLD.encode() in result: raise ValueError('Legacy URI remains')
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for opt in ('input','output','manifest'): parser.add_argument('--'+opt,type=Path,required=True)
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    rows=json.loads(args.manifest.read_text())
    for row in rows:
        name=Path(row['path']).name
        data=modify((args.input/name).read_bytes(),name)
        (args.output/name).write_bytes(data)
        row['sha256']=sha(data); row['size_bytes']=len(data)
        print(name,len(data),sha(data))
    (args.output/'resumes.json').write_text(json.dumps(rows,indent=2,ensure_ascii=False)+'\n')
if __name__=='__main__':main()
