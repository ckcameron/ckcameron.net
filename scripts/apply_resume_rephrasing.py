"""Apply the owner-provided January 1 wording to the existing PDF vector layout.

Reflow only affected paragraphs at the original type size; carry the line-height
delta through subsequent text, link underlines and annotations. Do not change
the header, image, footer, fonts, page dimensions or PDF/XMP metadata.
Run against the four résumé PDFs from commit 6abd832.
"""
import argparse
import re
import json
import hashlib
from pathlib import Path
import fitz

PROFILE = ("Engineering leader and enterprise architect with 12 years of engineering leadership and 24 years in software development. "
           "Builds engineering organizations, develops leaders, and guides cross-functional infrastructure and product delivery, "
           "drawing on experience establishing engineering practices and leading distributed teams.")
CORE = "Technical Roadmapping, Resource Planning, Architecture Governance"
GRAY = ("Built corporate IT, hybrid AWS infrastructure, and internal engineering and release systems. Established engineering "
        "structure, SCRUM practices, processes, quality controls, and Kubernetes/Jenkins CI/CD.")
AWS1 = ("Led architect teams serving Fortune 500 customers across the US, managing practice responsibilities, mentoring architects, "
        "and coordinating migrations, modernization, and greenfield delivery. Completed customer infrastructure migrations, "
        "improving organizational agility and reliability, reducing technical debt, and enabling cost savings.")
AWS2 = ("Designed, architected, and led Amazon.com's global transportation risk and compliance, driver supervision, and last-mile "
        "delivery telematics systems, and coordinated legal, HR, vendor, AWS engineering, and compliance teams. Brought the "
        "last-mile telematics system online in 2019; by 2021, it had become the standard system across Amazon's global enterprise "
        "and was used to unify driver compliance frameworks and performance analysis tools.")
CLOUD = ("Led Operations, Production Engineering, Quality Assurance, and Support through border-network router and switch "
         "replacement. Evaluated vendor hardware against network traffic, selected virtualized appliances, set cutover timing, "
         "and assigned Operations responsibilities. Standardized infrastructure change automation using Git, Puppet, Ruby, and "
         "Python across virtualization and production release/CI/CD, improving maintenance reliability and reducing overall systems "
         "downtime by half.")
AWS1_SHORT = ("Led architect teams serving Fortune 500 customers across the US; delivered migrations, modernization, and greenfield infrastructure, "
              "improving agility and reliability, reducing technical debt, and enabling cost savings.")
AWS2_SHORT = ("Architected Amazon.com's global transportation risk and compliance, driver supervision, and last-mile delivery telematics. "
              "Launched in 2019; became Amazon's global standard by 2021, unifying driver compliance and performance analysis.")
CLOUD_SHORT = ("Led Operations, Production Engineering, QA, and Support through border-network router and switch replacement; evaluated vendor "
               "hardware, selected virtualized appliances, planned cutovers, and assigned responsibilities. Improved maintenance reliability, reducing overall systems downtime by half.")
CLOUD_AUTOMATION = ("Standardized infrastructure change automation using Git, Puppet, Ruby, and Python across virtualization and production release/CI/CD")
# Richer role-specific summaries preserve existing claims while applying the corrected common facts.
CHANGES = {
    "Engineering_Leadership": [
      {"Engineering leader and enterprise architect combining":PROFILE,
       "project management, employee development":lambda t:t+", "+CORE,
       "Built corporate IT, hybrid AWS infrastructure":GRAY,
       "Led teams of architects serving":AWS1,
       "Designed, architected and led":AWS2,
       "Co-developed CloudFormation-to-Terraform": "Co-developed CloudFormation-to-Terraform migration patterns with functional parity and represented enterprise customer needs to AWS S3 and Redshift product engineering."},
      {"Directed border-network hardware replacement":CLOUD,
       "Supported AWS cloud migration and distributed storage":"Supported AWS cloud migration and distributed storage design by integrating heterogeneous storage systems, including GlusterFS, HDFS, Lustre, ZFS, NetApp, and SAN fabrics.",
       "English (native);": "English (native); Japanese (professional and literate); German (conversational); Spanish (conversational)."}],
    "Systems_Architecture": [
      {"Distributed systems architecture":lambda t:t.rstrip(".")+", "+CORE+".",
       "Led large Fortune 500 migrations":AWS1_SHORT,
       "Architected and built Amazon.com":AWS2_SHORT,
       "Co-developed infrastructure-as-code migration": "Co-developed CloudFormation-to-Terraform migration patterns with functional parity and represented enterprise customer needs to AWS S3 and Redshift product engineering."},
      {"Designed distributed storage and SAN fabrics":"Integrated heterogeneous storage systems, including GlusterFS, HDFS, Lustre, ZFS, NetApp, and SAN fabrics for messaging security, processing 1.5 million email signatures per second, 365 days a year.",
       "Automated data-center infrastructure":CLOUD_AUTOMATION+"; contributed to SQS, EC2, and RDS migration.",
       "Designed centralized monitoring; directed": "Designed centralized monitoring. "+CLOUD_SHORT,
       "English (native);": "English (native); Japanese (professional and literate); German (conversational); Spanish (conversational)."}],
    "SRE": [
      {"Reliability engineering, incident response":lambda t:t.rstrip(".")+", "+CORE+".",
       "Built hybrid AWS and internal":"Built hybrid AWS and internal engineering/release systems; established engineering structure, SCRUM practices, processes, quality controls, and Jenkins/Kubernetes CI/CD.",
       "Led nationwide enterprise migrations":AWS1_SHORT,
       "Designed and delivered unified operational telemetry":AWS2_SHORT,
       "Standardized repeatable CloudFormation":"Co-developed repeatable CloudFormation-to-Terraform migration patterns with functional parity, mentored architects, and represented field reliability requirements to S3 and Redshift product teams."},
      {"Designed centralized monitoring and alerting":"Designed centralized monitoring and alerting. "+CLOUD_AUTOMATION+".",
       "Directed border-network hardware replacement":CLOUD_SHORT,
       "Operated distributed filesystems":"Operated heterogeneous storage systems, including GlusterFS, HDFS, Lustre, ZFS, NetApp, and SAN fabrics; assisted AWS SQS, EC2, and RDS adoption.",
       "English (native);": "English (native); Japanese (professional and literate); German (conversational); Spanish (conversational)."}],
    "Storage_Engineering": [
      {"Object storage and S3 semantics":lambda t:t.rstrip(".")+", "+CORE+".",
       "Established engineering structure":"Established engineering structure, SCRUM practices, processes, and Kubernetes/Jenkins CI/CD; developed product APIs and customer-facing interfaces and led cross-functional teams.",
       "Led Fortune 500 infrastructure migrations":AWS1_SHORT,
       "Built global telemetry and compliance":AWS2_SHORT,
       "Co-developed CloudFormation-to-Terraform":"Co-developed CloudFormation-to-Terraform migration patterns with functional parity and translated enterprise storage and data-platform requirements into feedback for AWS S3 and Redshift."},
      {"Designed distributed storage with GlusterFS":"Integrated heterogeneous storage systems, including GlusterFS, HDFS, Lustre, ZFS, NetApp, and SAN fabrics for messaging security, processing 1.5 million email signatures per second, 365 days a year.",
       "Built monitoring and automated infrastructure":"Built monitoring; led Operations, Production Engineering, QA, and Support through router and switch replacement; evaluated vendor hardware, selected virtualized appliances, planned cutovers, and assigned responsibilities. Standardized Git, Puppet, Ruby, and Python automation across virtualization and CI/CD, reducing overall systems downtime by half.",
       "English (native);": "English (native); Japanese (professional and literate); German (conversational); Spanish (conversational)."}]
}
# PDF subset maps curly apostrophe to code 4; preserve original font encoding.
def encode(s):
    return s.replace("’","'").encode("ascii")
def op(s):
    return b"("+encode(s).replace(b"\\",b"\\\\").replace(b"(",b"\\(").replace(b")",b"\\)")+b")"
def decode(s):
    return s.replace(b"\\004",b"'").replace(b"\\(",b"(").replace(b"\\)",b")").decode("ascii")
STRING = rb'\(((?:\\.|[^()\\])*)\) Tj T\*'
BT = re.compile(rb'BT\b.*?\bET',re.S)
MATRIX = re.compile(rb'(1 0 0 1 [-.0-9]+ )([-.0-9]+)( Tm)')
UNDERLINE = re.compile(rb'(n [-.0-9]+ )([-.0-9]+)( m [-.0-9]+ )([-.0-9]+)( l S)')
def wrap(text,widths,size,max_width):
    lines=[""]
    for word in text.split():
        line=(lines[-1]+" "+word).strip()
        w=lambda s:sum(widths[c] for c in encode(s))*size/1000
        if w(line)>max_width:lines.append(word)
        else:lines[-1]=line
    assert all(w(s)<=max_width for s in lines)
    return lines

def apply(data, role):
    doc=fitz.open(stream=data,filetype="pdf")
    oldmeta=doc.metadata.copy();oldxmp=doc.get_xml_metadata()
    for n,page in enumerate(doc):
        raw=page.read_contents()
        styles=CHANGES[role][n]
        font=next(f[0] for f in page.get_fonts() if f[4]=="F3+0")
        widths=list(map(float,doc.xref_get_key(font,"Widths")[1].strip("[]").split()))
        footer=raw.index(b".796078 .854902 .870588 RG\n.6 w\nn 44 76 m 568 76 l S")
        # Layout position in the original document used for link shifts; all linked
        # body blocks are after the employment paragraphs.
        offset=0; pos=0; chunks=[]; seen=set(); link_shift=0
        for m in BT.finditer(raw[:footer]):
            segment=raw[pos:m.start()]
            if offset:
                segment=UNDERLINE.sub(lambda s:s[1]+f"{float(s[2])+offset:.6f}".encode()+s[3]+f"{float(s[4])+offset:.6f}".encode()+s[5],segment)
            chunks.append(segment)
            body=m.group(); old=body
            strings=re.findall(STRING,body)
            if strings:
                try:t=" ".join(decode(x) for x in strings)
                except UnicodeError:t=""
                key=next((k for k in styles if t.startswith(k)),None)
                if key:
                    assert key not in seen
                    seen.add(key)
                    v=styles[key]; new=v(t) if callable(v) else v
                    metric=re.search(rb'/F3\+0 ([.0-9]+) Tf ([.0-9]+) TL',body);assert metric
                    size,leading=map(float,metric.groups())
                    max_width=524 if key.startswith(("Engineering leader","project management","Distributed systems","Reliability engineering","Object storage","English")) else 510
                    lines=wrap(new,widths,size,max_width)
                    first=body.index(b"("+strings[0]+b") Tj T*")
                    last=body.rindex(b" Tj T*")+len(b" Tj T*")
                    body=body[:first]+b" ".join(op(x)+b" Tj T*" for x in lines)+body[last:]
                    delta=(len(strings)-len(lines))*leading
                else:delta=0
            else:delta=0
            body=body.replace(b"Cuda",b"CUDA")
            if offset:
                body=MATRIX.sub(lambda s:s[1]+f"{float(s[2])+offset:.6f}".encode()+s[3],body,count=1)
            chunks.append(body)
            if b"Free demo cluster" in old:link_shift=offset
            offset+=delta;pos=m.end()
        assert seen==set(styles),(role,n,set(styles)-seen)
        chunks.append(raw[pos:])
        # Underlines and link rectangles share the Kagi/community cumulative
        # offset. No heading/footer links are altered.
        if n==1:
            for link in page.get_links():
                if link.get("uri") not in ("https://github.com/ckcameron/kagi-object-store","https://ckcameron.net/software-kagi-demo.html","https://commonwealthcollective.org/"):continue
                move=offset if link.get("uri")=="https://commonwealthcollective.org/" else link_shift
                link["from"]=fitz.Rect(link["from"])+fitz.Rect(0,-move,0,-move)
                page.update_link(link)
        doc.update_stream(page.get_contents()[0],b"".join(chunks),compress=True)
    out=doc.tobytes(garbage=4,deflate=True,no_new_id=True)
    result=fitz.open(stream=out,filetype="pdf")
    assert result.metadata==oldmeta and result.get_xml_metadata()==oldxmp
    for p in result:
        assert p.rect==fitz.Rect(0,0,612,792)
        lines=[l for b in p.get_text("dict")["blocks"] if b["type"]==0 for l in b["lines"]]
        for l in lines:
            if l['bbox'][1]<716:
                assert l['bbox'][2]<=569 and l['bbox'][3]<716, (role,p.number,l['bbox'],''.join(s['text'] for s in l['spans']))
    return out

def main():
    p=argparse.ArgumentParser();p.add_argument("--input",type=Path,required=True);p.add_argument("--output",type=Path,required=True);p.add_argument("--manifest",type=Path,required=True);a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=True);rows=json.loads(a.manifest.read_text())
    for row in rows:
        name=Path(row["path"]).name;role=name.removeprefix("CK_Cameron_").removesuffix(".pdf")
        out=apply((a.input/name).read_bytes(),role)
        (a.output/name).write_bytes(out);row.update(sha256=hashlib.sha256(out).hexdigest(),size_bytes=len(out))
    (a.output/"resumes.json").write_text(json.dumps(rows,indent=2)+"\n")
if __name__=="__main__":main()
