#!/usr/bin/env python3
"""Refine owner-confirmed résumé metrics and Engineering Leadership profile.
Uses exact original embedded PDF font metrics, reflows only page one profile and
metrics, and shifts remaining original body by the precise added leading.
"""
from pathlib import Path
import argparse,hashlib,json,re
import fitz
ORIGINALS={'CK_Cameron_Engineering_Leadership.pdf':'7c14e1ab4a0b9a608e236ebb2a881b0b3c187b487171f4a3b938c2209a8ccb00','CK_Cameron_Systems_Architecture.pdf':'431aec7b724003623fd1a4250961b27792aa1507863683ca60b1650bac4ad8a9','CK_Cameron_SRE.pdf':'92b74b4ee83383b5003855d7b24cb5914d297f8be874c653c4ba36070f61251d','CK_Cameron_Storage_Engineering.pdf':'7af76a47231d38ff2ec04bd27bafbf80431cbcc378e84a52975edae8ab8d3cc5'}
METRICS='24 years software development · 18 years engineering · 15 years project management & consulting · 12 years engineering leadership & management'
LEADERSHIP='Engineering leader and enterprise architect combining hands-on development with manager-of-managers leadership. Built organizations and delivery systems across robotics, cloud transformation and exabyte-scale storage; led individual contributors and teams, with three to five engineering managers reporting directly. I give professionals space and authority to work in their strengths, coach and mentor them, and align teams with organizational goals. I favor flat structures, open stakeholder voice, investment in people, evidence-based accountability, and skillful navigation of complex institutional dynamics.'
def sha(b):return hashlib.sha256(b).hexdigest()
def pix(page,clip=None):return page.get_pixmap(matrix=fitz.Matrix(2,2),clip=clip,alpha=False).samples
def links(p):return {(x['kind'],tuple(x['from']),x.get('uri')) for x in p.get_links()}
def encoded(s):return s.encode('ascii','strict') if '·' not in s else s.replace('·','\x01').encode('ascii')
def literal(s):return encoded(s).replace(b'\\',b'\\\\').replace(b'(',b'\\(').replace(b')',b'\\)').replace(b'\x01',b'\\001')
def wrap(doc,page,text,font_name,size,max_width=514):
 font=[x for x in page.get_fonts() if x[4]==font_name][0];w=list(map(float,doc.xref_get_key(font[0],'Widths')[1].strip('[]').split()))
 def width(s):return sum(w[n] for n in encoded(s))*size/1000
 rows=[];line=''
 for word in text.split():
  candidate=(line+' '+word).strip()
  if width(candidate)>max_width and line:rows.append(line);line=word
  else:line=candidate
 if line:rows.append(line)
 if any(width(v)>max_width for v in rows):raise ValueError('Line overflow')
 return rows

def op(lines):return b' '.join(b'('+literal(s)+b') Tj T*' for s in lines)
def shift(raw,dy):return f'q\n1 0 0 1 0 {-dy:.6f} cm\n'.encode()+raw+b'Q\n' if dy else raw

def modify(data,name):
 if sha(data)!=ORIGINALS[name]:raise ValueError('Input PDF hash mismatch')
 before=fitz.open(stream=data,filetype='pdf');work=fitz.open(stream=data,filetype='pdf');page=work[0];raw=page.read_contents();lead='Engineering_Leadership' in name
 mp=rb'q\n1 0 0 1 44 [0-9.]+ cm\nq\n\.262745 \.352941 \.396078 rg\nBT 1 0 0 1 0 [0-9.]+ Tm /F2\+0 ([0-9.]+) Tf ([0-9.]+) TL (\(18 years engineering .*? Tj T\*.*?) ET\nQ\nQ\n';ms=list(re.finditer(mp,raw,re.S))
 if len(ms)!=1:raise ValueError('Unique experience block missing')
 m=ms[0];old_metric=m.group(3).count(b'Tj T*');new_metric=[METRICS.split(' · 15 years',1)[0],'15 years'+METRICS.split(' · 15 years',1)[1]]; assert all(wrap(work,page,line,'F2+0',float(m.group(1)))==[line] for line in new_metric);new_m=m.group(0).replace(m.group(3),op(new_metric));delta_m=(len(new_metric)-old_metric)*float(m.group(2))
 header=raw[:m.start()];delta_p=0;new_profile=None
 if lead:
  pp=rb'(/F3\+0 ([0-9.]+) Tf ([0-9.]+) TL )(\(Engineering leader and enterprise architect.*? Tj T\*.*?) ET';ps=list(re.finditer(pp,header,re.S))
  if len(ps)!=1:raise ValueError('Unique leadership paragraph missing')
  p=ps[0];new_profile=wrap(work,page,LEADERSHIP,'F3+0',float(p.group(2)));delta_p=(len(new_profile)-p.group(4).count(b'Tj T*'))*float(p.group(3));header=header[:p.start(4)]+op(new_profile)+header[p.end(4):]
 footer=list(re.finditer(rb'\.796078 \.854902 \.870588 RG\n\.6 w\nn 44 76 m 568 76 l S',raw))
 if len(footer)!=1:raise ValueError('Unique footer missing')
 modified=header+shift(new_m,delta_p)+shift(raw[m.end():footer[0].start()],delta_p+delta_m)+raw[footer[0].start():]
 work.update_stream(page.get_contents()[0],modified,compress=True);result=work.tobytes(garbage=4,deflate=True,no_new_id=True);after=fitz.open(stream=result,filetype='pdf')
 old=before[0].get_text().splitlines();now=after[0].get_text().splitlines();a=old.index('PROFESSIONAL PROFILE');b=old.index('CORE EXPERTISE');old_mid=old[a+1:b];metric_pos=next(i for i,t in enumerate(old_mid) if t.startswith('18 years engineering'));expected=old[:a+1]+(new_profile if lead else old_mid[:metric_pos])+new_metric+old[b:]
 if now!=expected:raise ValueError('Unrelated text changed')
 if len(after)!=2 or after.metadata!=before.metadata or any(before[i].rect!=after[i].rect or links(before[i])!=links(after[i]) for i in range(2)):raise ValueError('Metadata, dimensions, or links changed')
 for clip in (fitz.Rect(0,0,612,177),fitz.Rect(0,716,612,792)):
  if pix(before[0],clip)!=pix(after[0],clip):raise ValueError('Header, portrait or footer changed')
 if pix(before[1])!=pix(after[1]) or before[1].get_text()!=after[1].get_text():raise ValueError('Page two changed')
 body=[line['bbox'] for block in after[0].get_text('dict')['blocks'] if block['type']==0 for line in block['lines'] if 177<line['bbox'][1]<716]
 if max(x[3] for x in body)>704 or any(x[0]<43 or x[2]>569 for x in body):raise ValueError('Body layout collision or overflow')
 print(name,'profile lines',len(new_profile) if lead else 'unchanged','metrics lines',len(new_metric),'last body pixel',max(x[3] for x in body),'added points',delta_p+delta_m)
 return result

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--input',type=Path,required=True);ap.add_argument('--output',type=Path,required=True);ap.add_argument('--manifest',type=Path,required=True);a=ap.parse_args();a.output.mkdir(exist_ok=True,parents=True);rows=json.loads(a.manifest.read_text())
 for r in rows:
  name=Path(r['path']).name;b=modify((a.input/name).read_bytes(),name);(a.output/name).write_bytes(b);r['sha256']=sha(b);r['size_bytes']=len(b);print(name,len(b),sha(b))
 (a.output/'resumes.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n')
if __name__=='__main__':main()
