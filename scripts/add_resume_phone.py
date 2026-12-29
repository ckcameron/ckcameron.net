#!/usr/bin/env python3
"""Append the owner-authorized phone to the exact existing public résumé header.
Preserve existing vector typography, pages, hyperlinks, images and metadata.
"""
from pathlib import Path
import argparse, hashlib, json, re
import fitz
PHONE='+1 (213) 875-1186'
TEL='tel:+12138751186'
ORIGINALS={'CK_Cameron_Engineering_Leadership.pdf':'b800b2237b98956819e7c29d022b2ff028675bb2c392d592da9ec5169692c3fd','CK_Cameron_Systems_Architecture.pdf':'9257a6c7299849e2beefa2ceebec06a1fd81c5d4ae49432d0a3793c8b2e363fe','CK_Cameron_SRE.pdf':'be68a769204568148222a42065ba0c7fef8012ee736ea7d0339065a5c239a294','CK_Cameron_Storage_Engineering.pdf':'6c569d41f279a8ca7dcbc7ec10d100fb6a15f9b0836cbdb5404bbafe5b455dec'}

def sha(b):return hashlib.sha256(b).hexdigest()
def link_keys(page):return {(x['kind'],tuple(x['from']),x.get('uri')) for x in page.get_links()}
def pix(page,clip=None):return page.get_pixmap(matrix=fitz.Matrix(2,2),clip=clip,alpha=False).samples

def modify(data,name):
 if sha(data)!=ORIGINALS[name]:raise ValueError('Input PDF hash mismatch')
 before=fitz.open(stream=data,filetype='pdf'); work=fitz.open(stream=data,filetype='pdf'); page=work[0]
 if len(work)!=2 or len(page.get_contents())!=1:raise ValueError('Unexpected PDF structure')
 raw=page.read_contents(); pattern=rb'(\(www\.ckcameron\.net\) Tj)( T\* ET\nQ\nQ)'; matches=list(re.finditer(pattern,raw));
 if len(matches)!=1:raise ValueError('Unique header web address missing')
 m=matches[0]; raw=raw[:m.start()]+m.group(1)+b' .262745 .352941 .396078 rg ( \\001 ) Tj 0 .368627 .439216 rg (+1 \\(213\\) 875-1186) Tj'+m.group(2)+raw[m.end():]
 font=[entry for entry in page.get_fonts() if entry[4]=='F3+0'][0]; widths=list(map(float,work.xref_get_key(font[0],'Widths')[1].strip('[]').split()))
 def width(s):return sum(widths[i] for i in s)*9.5/1000
 site=next(x['from'] for x in page.get_links() if x.get('uri')=='https://www.ckcameron.net/' and x['from'].y0<200)
 start=site.x1+width(b' \x01 '); end=start+width(PHONE.encode()); photo=[x['bbox'] for x in page.get_text('dict')['blocks'] if x['type']==1][0]
 if end>photo[0]-15:raise ValueError('Header would collide with portrait')
 work.update_stream(page.get_contents()[0],raw,compress=True)
 page.insert_link({'kind':fitz.LINK_URI,'from':fitz.Rect(start,site.y0,end,site.y1),'uri':TEL})
 result=work.tobytes(garbage=4,deflate=True,no_new_id=True); after=fitz.open(stream=result,filetype='pdf')
 old=before[0].get_text();new=after[0].get_text();expected=old.replace('www.ckcameron.net\n','www.ckcameron.net · '+PHONE+'\n',1)
 if new!=expected or after[1].get_text()!=before[1].get_text():raise ValueError('Unexpected content changes')
 if after.metadata!=before.metadata or len(after)!=2 or any(after[i].rect!=before[i].rect for i in range(2)):raise ValueError('Unexpected PDF metadata/layout changes')
 prev=link_keys(before[0]);now=link_keys(after[0]); added=now-prev
 if not prev.issubset(now) or len(added)!=1 or next(iter(added))[2]!=TEL or link_keys(before[1])!=link_keys(after[1]):raise ValueError('Link targets changed')
 if pix(before[1])!=pix(after[1]):raise ValueError('Page 2 changed')
 # Only the new phone's header region may change. Existing portrait, title,
 # all other text, logo/watermark and footer remain raster-identical.
 for clip in (fitz.Rect(0,0,site.x1-0.1,792),fitz.Rect(end+1,0,612,792),fitz.Rect(0,0,612,site.y0-1),fitz.Rect(0,site.y1+3,612,792)):
  if pix(before[0],clip)!=pix(after[0],clip):raise ValueError('Unrelated pixels changed')
 return result

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--input',type=Path,required=True);ap.add_argument('--output',type=Path,required=True);ap.add_argument('--manifest',type=Path,required=True);a=ap.parse_args();a.output.mkdir(exist_ok=True,parents=True);rows=json.loads(a.manifest.read_text());
 for r in rows:
  name=Path(r['path']).name;b=modify((a.input/name).read_bytes(),name);(a.output/name).write_bytes(b);r['sha256']=sha(b);r['size_bytes']=len(b);print(name,len(b),sha(b))
 (a.output/'resumes.json').write_text(json.dumps(rows,indent=2,ensure_ascii=False)+'\n')
if __name__=='__main__':main()
