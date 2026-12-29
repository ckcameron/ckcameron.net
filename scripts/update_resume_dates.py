#!/usr/bin/env python3
"""One-time lossless-vector correction of the four owner-approved public résumés.

Input: original tracked PDFs at 2be123caa0cd0ce1eb9ba891f8ec6d7c4fd69fc2.
Exact hashes are checked before touching content. PyMuPDF 1.26.6 supplies the
PDF parser; the edit changes original text operators rather than rasterizing
or concealing old text. Other employment, hyperlinks, images, embedded fonts,
page geometry and metadata are preserved and verified.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

import fitz

ORIGINALS = {
    "CK_Cameron_Engineering_Leadership.pdf":"fd450d90afcb4eba706ae4e2a7a34034dd021f3838a538ab49529c2a4aa5e186",
    "CK_Cameron_Systems_Architecture.pdf":"484c2f85c0a44a2fb744480205d67bb2da4c251e866424f4ecf450d2a7d5f5cd",
    "CK_Cameron_SRE.pdf":"9eebc8feb29010c0c821d141c4af8218393e0e7a4fe4b144cd902c418d0b8e81",
    "CK_Cameron_Storage_Engineering.pdf":"ecf14a75e3145a5c3e0af477e1b20ad56e9a938f11bc76b4c09be2107bec181c",
}
OLD_DATE = "Jul 2017 – Nov 2020"
NEW_DATE = "Jul 2017 – Oct 2022"

def sha(data):
    return hashlib.sha256(data).hexdigest()

def links(page):
    return [(x["kind"], tuple(x["from"]), x.get("uri"),x.get("page"),x.get("to"))
            for x in page.get_links()]

def pixels(page, clip=None):
    return page.get_pixmap(matrix=fitz.Matrix(2,2),clip=clip,alpha=False).samples

def line_box(page,text):
    matches=[]
    for block in page.get_text("dict")["blocks"]:
        if block["type"] != 0:
            continue
        for line in block["lines"]:
            if "".join(span["text"] for span in line["spans"]) == text:
                matches.append(fitz.Rect(line["bbox"]))
    if len(matches)!=1:
        raise ValueError(f"Expected one line {text!r}; got {len(matches)}")
    return matches[0]

def correct(source:bytes, name:str):
    if ORIGINALS.get(name)!=sha(source):
        raise ValueError("Original résumé checksum mismatch: "+name)
    before=fitz.open(stream=source,filetype="pdf")
    work=fitz.open(stream=source,filetype="pdf")
    page=work[0]
    if len(work)!=2 or len(page.get_contents())!=1:
        raise ValueError("Unexpected original PDF structure")
    raw=page.read_contents()
    # Original ReportLab text operators. The preceding nonstroking fill color
    # starts each employer block; the footer is separate at the end of page 1.
    start_pattern=rb"\.082353 \.152941 \.184314 rg\nBT 1 0 0 1 44 ([0-9.]+) Tm /F2\+0 [0-9.]+ Tf [0-9.]+ TL \(Rackspace\) Tj T\* ET\n"
    aws_pattern=rb"\.082353 \.152941 \.184314 rg\nBT 1 0 0 1 44 ([0-9.]+) Tm /F2\+0 [0-9.]+ Tf [0-9.]+ TL \(Amazon Web Services \\\(AWS\\\)\) Tj T\* ET\n"
    rack=list(re.finditer(start_pattern,raw)); aws=list(re.finditer(aws_pattern,raw))
    footer=list(re.finditer(rb"\.796078 \.854902 \.870588 RG\n\.6 w\nn 44 76 m 568 76 l S",raw))
    if not len(rack)==len(aws)==len(footer)==1 or not rack[0].start()<aws[0].start()<footer[0].start():
        raise ValueError("Employment block or footer layout changed")
    rack,aws,footer=rack[0],aws[0],footer[0]
    delta=float(rack.group(1))-float(aws.group(1))
    if not 40<=delta<=85:
        raise ValueError("Unexpected omitted section height")
    body=raw[aws.start():footer.start()]
    date_pattern=rb"(BT 1 0 0 1 )([0-9.]+)( [0-9.]+ Tm /F3\+0 ([0-9.]+) Tf [0-9.]+ TL \()Jul 2017 (\\00[23]) Nov 2020(\) Tj T\* ET)"
    matches=list(re.finditer(date_pattern,body))
    if len(matches)!=1:
        raise ValueError("Unique AWS date operator missing")
    m=matches[0]
    old_encoded=b"Jul 2017 "+m.group(5)+b" Nov 2020"
    new_encoded=b"Jul 2017 "+m.group(5)+b" Oct 2022"
    font=[entry for entry in page.get_fonts() if entry[4]=="F3+0"]
    if len(font)!=1:
        raise ValueError("Embedded regular font missing")
    first=work.xref_get_key(font[0][0],"FirstChar")
    widths=work.xref_get_key(font[0][0],"Widths")
    if first!=("int","0") or widths[0]!="array":
        raise ValueError("Unexpected font encoding")
    values=list(map(float,widths[1].strip("[]").split()))
    def width(s):
        encoded=s.replace(m.group(5),bytes([int(m.group(5)[1:],8)]))
        return sum(values[c] for c in encoded)*float(m.group(4))/1000
    x=float(m.group(2))+width(old_encoded)-width(new_encoded)
    body=body[:m.start()]+m.group(1)+f"{x:.5f}".encode()+m.group(3)+new_encoded+m.group(6)+body[m.end():]
    # Remove the actual old employer text and shift only the AWS body upward
    # by the deleted block's exact baseline distance. Footer and watermark
    # remain untouched. No hidden/redacted text or white masking rectangle.
    modified=raw[:rack.start()]+f"q\n1 0 0 1 0 {delta:.5f} cm\n".encode()+body+b"Q\n"+raw[footer.start():]
    if b"Rackspace" in modified or old_encoded in modified:
        raise ValueError("Superseded résumé content survived")
    work.update_stream(page.get_contents()[0],modified,compress=True)
    result=work.tobytes(garbage=4,deflate=True,no_new_id=True)
    after=fitz.open(stream=result,filetype="pdf")
    oldlines=before[0].get_text().splitlines()
    a=oldlines.index("Rackspace"); b=oldlines.index("Amazon Web Services (AWS)")
    expected=oldlines[:a]+oldlines[b:]
    expected=[NEW_DATE if line==OLD_DATE else line for line in expected]
    if after[0].get_text().splitlines()!=expected:
        raise ValueError("Unrelated résumé text changed")
    if after[1].get_text()!=before[1].get_text():
        raise ValueError("Page 2 text changed")
    if before.metadata!=after.metadata or len(after)!=2:
        raise ValueError("PDF metadata or page count changed")
    for index in range(2):
        if before[index].rect!=after[index].rect or links(before[index])!=links(after[index]):
            raise ValueError("Page size or link targets changed")
    if pixels(before[1])!=pixels(after[1]):
        raise ValueError("Page 2 visual content changed")
    rack_box=line_box(before[0],"Rackspace")
    top=fitz.Rect(0,0,before[0].rect.width,rack_box.y0-1)
    bottom=fitz.Rect(0,710,before[0].rect.width,before[0].rect.height)
    if pixels(before[0],top)!=pixels(after[0],top) or pixels(before[0],bottom)!=pixels(after[0],bottom):
        raise ValueError("Profile header or footer/watermark pixels changed")
    new_aws=line_box(after[0],"Amazon Web Services (AWS)")
    new_date=line_box(after[0],NEW_DATE); old_date=line_box(before[0],OLD_DATE)
    if abs(new_aws.y0-rack_box.y0)>0.02 or abs(new_date.x1-old_date.x1)>0.03:
        raise ValueError("Employment heading or right date alignment changed")
    text="".join(p.get_text() for p in after)
    if "Rackspace" in text or OLD_DATE in text or text.count(NEW_DATE)!=1:
        raise ValueError("Superseded content is still present")
    return result

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--input",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--manifest",type=Path,required=True)
    args=parser.parse_args()
    rows=json.loads(args.manifest.read_text())
    args.output.mkdir(parents=True,exist_ok=True)
    pending=[]
    for row in rows:
        name=Path(row["path"]).name
        data=correct((args.input/name).read_bytes(),name)
        row["sha256"]=sha(data);row["size_bytes"]=len(data)
        pending.append((args.output/name,data))
    if {p.name for p,_ in pending}!=set(ORIGINALS):
        raise ValueError("Expected four approved résumé files")
    for path,data in pending:
        path.write_bytes(data); print(path.name,sha(data),len(data))
    args.manifest.write_text(json.dumps(rows,ensure_ascii=False,indent=2)+"\n")

if __name__=="__main__":
    main()
