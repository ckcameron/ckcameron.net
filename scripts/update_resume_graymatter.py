#!/usr/bin/env python3
"""Apply the owner-confirmed GrayMatter chronology and leadership résumé edits.

Modify vector text operators in the exact previously released PDFs, preserve
embedded fonts and image assets, and move the Collective link with its label.
"""
import argparse, hashlib, json, re
from pathlib import Path
import fitz

OLD = "Nov 2022 – Jun 2024"
NEW = "Nov 2022 – Present"
TITLE = "Staff Engineer | Engineering and corporate infrastructure leadership"
NEW_TITLE = "Sr. " + TITLE
DEMO_URL = "https://ckcameron.net/software-kagi-demo.html"
DEMO_LABEL = "Free demo cluster"
# Verbatim text approved by the site owner.
PROFILE = (
    "Engineering leader and enterprise architect combining deep technical knowledge, extensive development experience, "
    "organizational strategy, and cultural innovation. I have 12 years’ experience leading engineering teams at start-ups; "
    "mentoring devs and managers, architecting systems, building company culture, and overseeing rapid growth across "
    "multiple engineering disciplines. My successes include stark increases in customer satisfaction and sharp declines "
    "in support resolution time. I have extensive experience in organizational development, having worked alongside a CTO "
    "to build an engineering department from the ground up to nearly 200 people. I believe effective leadership means "
    "cultivating the strengths of individuals, giving them the autonomy to excel, and fostering a culture of curiosity, "
    "collaboration, and mutual accountability."
)

def profile_lines(doc, page, size):
    """Wrap at actual embedded-font widths; preserve words and punctuation."""
    lines = [""]
    for word in PROFILE.split():
        candidate = (lines[-1] + " " + word).strip()
        if width(doc, page, "F3+0", size, candidate.replace("’", chr(4)).encode("ascii")) > 524:
            lines.append(word)
        else:
            lines[-1] = candidate
    assert " ".join(lines) == PROFILE
    return lines


def sha(data):
    return hashlib.sha256(data).hexdigest()

def width(doc, page, font, size, encoded):
    ref = next(f[0] for f in page.get_fonts() if f[4] == font)
    assert doc.xref_get_key(ref, 'FirstChar') == ('int', '0')
    widths = list(map(float, doc.xref_get_key(ref, 'Widths')[1].strip('[]').split()))
    return sum(widths[b] for b in encoded) * size / 1000

def replace_once(raw, old, new):
    if raw.count(old) != 1:
        raise ValueError("Expected one matching text operator")
    return raw.replace(old, new)

def links(page):
    return [(x['kind'], x.get('uri'), tuple(x['from'])) for x in page.get_links()]

def box(page, text):
    result = [fitz.Rect(line['bbox']) for b in page.get_text('dict')['blocks'] if b['type']==0
              for line in b['lines'] if ''.join(x['text'] for x in line['spans'])==text]
    assert len(result)==1, text
    return result[0]

def pix(page):
    return page.get_pixmap(matrix=fitz.Matrix(2,2),alpha=False)

def assert_outside_same(before, after, rectangles):
    a,b=pix(before),pix(after)
    assert a.width==b.width and a.height==b.height
    # Compare complete rows except the small text bands explicitly modified.
    for y in range(a.height):
        if any(r.y0*2-4 <= y <= r.y1*2+4 for r in rectangles):
            continue
        lo=y*a.stride; hi=lo+a.stride
        assert a.samples_mv[lo:hi]==b.samples_mv[lo:hi], f"Unrelated pixel change at row {y}"

def modify(data, lead):
    before=fitz.open(stream=data,filetype='pdf')
    doc=fitz.open(stream=data,filetype='pdf')
    p=doc[0]
    raw=p.read_contents()
    pattern=rb'(BT 1 0 0 1 )([0-9.]+)( [0-9.]+ Tm /F3\+0 ([0-9.]+) Tf [0-9.]+ TL \()Nov 2022 (\\00[23]) Jun 2024(\) Tj T\* ET)'
    matches=list(re.finditer(pattern,raw))
    assert len(matches)==1
    m=matches[0]; code=bytes([int(m.group(5)[1:],8)])
    old=b'Nov 2022 '+code+b' Jun 2024'; new=b'Nov 2022 '+code+b' Present'
    x=float(m.group(2))+width(doc,p,'F3+0',float(m.group(4)),old)-width(doc,p,'F3+0',float(m.group(4)),new)
    raw=raw[:m.start()]+m.group(1)+f'{x:.5f}'.encode()+m.group(3)+b'Nov 2022 '+m.group(5)+b' Present'+m.group(6)+raw[m.end():]
    raw=replace_once(raw,b'('+TITLE.encode()+b')',b'('+NEW_TITLE.encode()+b')')
    if lead:
        raw=replace_once(raw,b'last-mile delivery telematics systems, coordinating',b'last-mile delivery telematics systems; coordinating')
        raw=replace_once(raw,b'(directors and team managers.)',b'(directors and team managers, championing inclusive recruiting and mentoring.)')
        raw=replace_once(raw,b'(Negotiated customer SLAs, directed customer feedback and managed the relationship between customers) Tj T* (and engineering. Championed inclusive recruiting and mentoring.)',b'(Negotiated customer SLAs, directed customer feedback and managed the relationship between) Tj T* (product stakeholders and engineering.)')
        assert width(doc,p,'F3+0',9.917,b'directors and team managers, championing inclusive recruiting and mentoring.')<=510
        vision_old=['Architected machine-learning and manufacturing software, robot vision APIs and customer-facing product', 'interfaces; connected technical work to product priorities.']
        vision_new=['Architected machine learning and manufacturing systems, computer vision and Cuda tooling, and', 'customer-facing interfaces, contributing to rapid company growth.']
        assert all(width(doc,p,'F3+0',9.917,line.encode('ascii'))<=510 for line in vision_new)
        raw=replace_once(raw,b'(Architected machine-learning and manufacturing software, robot vision APIs and customer-facing product) Tj T* (interfaces; connected technical work to product priorities.) Tj T*',b'(Architected machine learning and manufacturing systems, computer vision and Cuda tooling, and) Tj T* (customer-facing interfaces, contributing to rapid company growth.) Tj T*')
        graymatter_old=['Built corporate IT, hybrid AWS infrastructure, internal engineering and release systems. Established', 'engineering structure, processes, quality controls and Kubernetes/Jenkins CI/CD; also served as IT', 'manager.']
        graymatter_new=['Built corporate IT, hybrid AWS infrastructure, internal engineering and release systems. Established', 'engineering structure, implemented SCRUM and agile methodologies, processes, quality controls and', 'Kubernetes/Jenkins CI/CD.']
        assert all(width(doc,p,'F3+0',9.917,line.encode('ascii'))<=510 for line in graymatter_new)
        raw=replace_once(raw,b'(Built corporate IT, hybrid AWS infrastructure, internal engineering and release systems. Established) Tj T* (engineering structure, processes, quality controls and Kubernetes/Jenkins CI/CD; also served as IT) Tj T* (manager.) Tj T*',b'(Built corporate IT, hybrid AWS infrastructure, internal engineering and release systems. Established) Tj T* (engineering structure, implemented SCRUM and agile methodologies, processes, quality controls and) Tj T* (Kubernetes/Jenkins CI/CD.) Tj T*')
        expertise_old=['Engineering management, technical strategy, organizational design, hiring and mentoring, cross-functional', 'delivery, customer SLAs and vendor management, engineering quality, platform reliability, CI/CD, infrastructure', 'as code, security and compliance.']
        expertise_new=['project management, employee development, team building, hiring and mentoring, cross-functional delivery,', 'customer SLA and vendor management, process development, product development, systems design,', 'platform reliability, SRE, CI/CD, infrastructure as code, security and compliance']
        assert all(width(doc,p,"F3+0",9.917,line.encode("ascii"))<=524 for line in expertise_new)
        raw=replace_once(raw, b'(Engineering management, technical strategy, organizational design, hiring and mentoring, cross-functional) Tj T* (delivery, customer SLAs and vendor management, engineering quality, platform reliability, CI/CD, infrastructure) Tj T* (as code, security and compliance.) Tj T*', b'(project management, employee development, team building, hiring and mentoring, cross-functional delivery,) Tj T* (customer SLA and vendor management, process development, product development, systems design,) Tj T* (platform reliability, SRE, CI/CD, infrastructure as code, security and compliance) Tj T*')
        raw=replace_once(raw,b'(Engineering management \\001 Organizational design \\001 Technical strategy)',b'(Team management \\001 Organizational design \\001 Technical strategy)')
        raw=replace_once(raw,b'(CommonWealth Collective) Tj T* ET',b'(commonwealthcollective.org) Tj T* ET')
        header_delta=width(doc,p,'F3+0',9.5,b'commonwealthcollective.org')-width(doc,p,'F3+0',9.5,b'CommonWealth Collective')
        raw=replace_once(raw,b'n 0 1.3125 m 119.0098 1.3125 l S',f'n 0 1.3125 m {119.0098+header_delta:.5f} 1.3125 l S'.encode())
        header_link=next(l for l in p.get_links() if l.get('uri')=='https://commonwealthcollective.org/')
        header_rect=fitz.Rect(header_link['from']);header_rect.x1+=header_delta
        header_link['from']=header_rect;p.update_link(header_link)
        match=re.search(rb'(/F3\+0 ([0-9.]+) Tf [0-9.]+ TL )(\(Engineering leader and enterprise architect.*? Tj T\*.*?) ET',raw,re.S)
        assert match and match.group(3).count(b'Tj T*')==6
        size=float(match.group(2))
        lines=profile_lines(doc,p,size)
        encoded=[line.replace('’','').encode('ascii') for line in lines]
        assert all(width(doc,p,'F3+0',size,line)<=524 for line in encoded)
        operators=b' '.join(b'('+line.replace(b'',b'\\004')+b') Tj T*' for line in encoded)
        raw=raw[:match.start(3)]+operators+raw[match.end(3):]
        # Keep the original font size and line spacing. Translate the entire
        # body following the profile, but leave the header and footer fixed.
        shift=(len(lines)-6)*12.831
        assert shift == 25.662
        raw=replace_once(raw,b"ET\nQ\nQ\nq\n1 0 0 1 0 -25.662000 cm",
            f"ET\nQ\nQ\nq\n1 0 0 1 0 -{shift:.6f} cm\nq\n1 0 0 1 0 -25.662000 cm".encode())
        raw=replace_once(raw,b".796078 .854902 .870588 RG\n.6 w\nn 44 76 m 568 76 l S",
            b"Q\n.796078 .854902 .870588 RG\n.6 w\nn 44 76 m 568 76 l S")
    doc.update_stream(p.get_contents()[0],raw,compress=True)
    if lead:
        p=doc[1]; raw=p.read_contents()
        raw=replace_once(raw,b'(AWS, GCP, Kubernetes, Terraform, CloudFormation, Jenkins, Puppet, SaltStack, Linux, Rust, C/C++, Python,) Tj T* (Ruby, shell, TypeScript; audit oversight across SOC 2, FedRAMP, PCI, SEC and FINRA; GDPR and data) Tj T* (residency.)',b'(AWS, GCP, Azure, Kubernetes, Terraform, CloudFormation, Jenkins, Puppet, SaltStack, Linux, Rust, C/C++,) Tj T* (Python, Ruby, shell, TypeScript, CUDA, OpenCL) Tj T* (Standards: SOC 2, FedRAMP, PCI, SEC, FINRA, HIPAA, GDPR.)')
        # Remove the repeated page-two name, role, decorative bar and rule.
        # Reclaim their vertical space, keeping the footer fixed.
        header_shift=44
        header=re.search(rb'0 .415686 .45098 rg\nn 44 755 34 4 re f\*.*?n 44 717 m 568 717 l S\n',raw,re.S)
        assert header and b'(CK Cameron)' in header.group() and b'(Engineering Leadership)' in header.group()
        raw=raw[:header.start()]+b'q\n1 0 0 1 0 44 cm\n.8 w\n'+raw[header.end():]

        raw=replace_once(raw,b'(Directed zero-downtime border-network hardware replacement and improved maintenance reliability;) Tj T* (standardized infrastructure change automation with Git-driven Puppet, Ruby and Python.) Tj T*',b'(Directed border-network hardware replacement and improved maintenance reliability;) Tj T* (standardized infrastructure change automation with original Git-driven Puppet, Ruby and Python, reducing) Tj T* (overall systems downtime by half.) Tj T*')
        raw=replace_once(raw,b'(Supported AWS cloud migration and distributed storage design, including GlusterFS, HDFS, Lustre, ZFS,) Tj T* (NetApp and SAN fabrics.) Tj T*',b'(Supported AWS cloud migration and distributed storage design by integrating heterogenous storage) Tj T* (systems including GlusterFS, HDFS, Lustre, ZFS, NetApp and SAN fabrics.) Tj T*')
        raw=replace_once(raw,b'Operated infrastructure behind what was then the world',b'Operated infrastructure behind the world')
        raw=replace_once(raw,b'(Operated infrastructure behind the world\\004s largest spam-filtering service, serving global) Tj T* (telecom providers and ISPs.) Tj T*',b'(Operated infrastructure behind the world\\004s largest spam-filtering service, serving global telecom providers) Tj T* (and ISPs, processing 1.5 million email signatures per second, 365 days a year.) Tj T*')
        raw=replace_once(raw,b'(Designed metadata and supervisory control for Scality RING across AWS and GCP; developed performance,) Tj T* (integrity and recovery tools in Python, C/C++ and shell.) Tj T*',b'(Designed metadata and supervisory control for Scality RING across AWS and GCP, introducing hybrid) Tj T* (architectures to company product offerings.) Tj T*')
        raw=replace_once(raw,b'(Built replication and operational automation using VMware, SaltStack, Python and Puppet, reducing support) Tj T* (issue resolution time by 65%; directed identity operations, security and disaster recovery.) Tj T*',b'(Built systems replication and operational automation using VMware, SaltStack, Python and Puppet, reducing) Tj T* (support issue resolution time by 65%, driving revenue from deepened relationships with existing customers.) Tj T*')
        raw=replace_once(raw,b'(organizations, including national laboratory, space-agency and archival workloads.)',b'(organizations, including space agencies, academic bodies, vast archives, and enterprises of every size.)')
        raw=replace_once(raw,b'(increasing surveyed customer satisfaction by 20%.)',b'(overseeing a 20% increase in surveyed customer satisfaction.)')
        raw=replace_once(raw,b'(SELECTED TECHNICAL PORTFOLIO)',b'(CODE AND INFRASTRUCTURE SAMPLE)')
        raw=replace_once(raw,b'(COMMUNITY AND INDEPENDENT LEADERSHIP)',b'(COMMUNITY AND VOLUNTEERING)')
        raw=replace_once(raw,b'(; Owner of CK Cameron Media, LLC;)',b'( | Teacher, Free Geek |)')
        raw=replace_once(raw,b'(co-founder, Free Geek; member/instructor, Noisebridge; court-appointed mediator, Resolutions Northwest.)',b'(Member, NoiseBridge | Court-Appointed Mediator, Resolutions Northwest.)')
        raw=replace_once(raw,b'(Founder and interim Executive Director, )',b'(Founder and Executive Director, )')
        m=re.search(rb'/F3\+0 ([0-9.]+) Tf [0-9.]+ TL \(Founder and Executive Director, \)',raw)
        assert m
        delta=width(doc,p,'F3+0',float(m.group(1)),b'interim ')
        raw=replace_once(raw,b'n 188.8733 14.50537 m 313.107 14.50537 l S',f'n {188.8733-delta:.5f} 14.50537 m {313.107-delta:.5f} 14.50537 l S'.encode())
        kagi_lines=['Kagi deployment tooling: Docker/Podman, QEMU/KVM, Kubernetes CSI; demo IaC: CloudFormation/Terraform.', 'Demo AWS services: CloudFront, WAF, API Gateway, Lambda, DynamoDB, ECS/Fargate, ECR, S3, VPC.', 'Architecture: Browser-hosted Zsh starts a seven-node Kagi cluster in an isolated Fargate task.', 'API Gateway and Lambda broker requests through a DynamoDB mailbox; each node has a native web console', 'via same-origin, capability-scoped routes. No inbound worker ports; leases enforce automatic teardown.', 'CI/CD: GitHub Actions, Cargo tests, Python/JS coverage, Chromium/WebKit smoke tests, OIDC deployments.', 'Release: CodeBuild, ECR vulnerability scans, digest-pinned images, S3 artifacts, CloudFront delivery.', 'Security: ML-DSA node signatures, XChaCha20-Poly1305, WORM, TLS 1.2/1.3, encrypted storage, scoped IAM.']
        assert all(width(doc,p,'F3+0',9.917,line.encode('ascii'))<=524 for line in kagi_lines)
        shift3=len(kagi_lines)*12.831
        ops=b' '.join(b'('+line.encode('ascii')+b') Tj T*' for line in kagi_lines)
        # Keep the demo on the repository line; match the original blue link and underline.
        demo_prefix = b'demonstrations at github.com/ckcameron/kagi-object-store. | '
        demo_x = width(doc,p,'F3+0',9.917,demo_prefix)
        demo_end = demo_x + width(doc,p,'F3+0',9.917,DEMO_LABEL.encode('ascii'))
        assert demo_end <= 524
        raw=replace_once(raw,b'n 87.20471 1.674375 m 281.0559 1.674375 l S',
                         f'n 87.20471 1.674375 m 281.0559 1.674375 l S\nn {demo_x:.5f} 1.674375 m {demo_end:.5f} 1.674375 l S'.encode())
        raw=replace_once(raw,b'(github.com/ckcameron/kagi-object-store) Tj .082353 .152941 .184314 rg (.) Tj T* ET',
            b'(github.com/ckcameron/kagi-object-store) Tj .082353 .152941 .184314 rg (. | ) Tj 0 .368627 .439216 rg ('+DEMO_LABEL.encode('ascii')+b') Tj .082353 .152941 .184314 rg T* '+ops+b' ET')
        raw=replace_once(raw,b'0 .415686 .45098 rg\nBT 1 0 0 1 44 348.293 Tm',
            b'q\n1 0 0 1 0 -102.648 cm\n0 .415686 .45098 rg\nBT 1 0 0 1 44 348.293 Tm')
        # Add one full-height line to the Cloudmark bullet and move the remaining
        # page body and its links down by the same amount; footer remains fixed.
        shift2=12.831
        raw=replace_once(raw,b"0 .415686 .45098 rg\nBT 1 0 0 1 45 442.624 Tm",b"q\n1 0 0 1 0 -12.831 cm\n0 .415686 .45098 rg\nBT 1 0 0 1 45 442.624 Tm")
        raw=replace_once(raw,b".796078 .854902 .870588 RG\n.6 w\nn 44 76 m 568 76 l S",b"Q\nQ\nQ\n.796078 .854902 .870588 RG\n.6 w\nn 44 76 m 568 76 l S")
        for link in p.get_links():
            rect=fitz.Rect(link['from'])
            if 335 < rect.y0 < 716:
                rect.y0+=shift2-header_shift;rect.y1+=shift2-header_shift
                if link.get('uri')=='https://commonwealthcollective.org/':
                    rect.x0-=delta;rect.x1-=delta
                    rect.y0+=shift3;rect.y1+=shift3
                link['from']=rect
                p.update_link(link)
        doc.update_stream(p.get_contents()[0],raw,compress=True)
        repo_link=next(link for link in p.get_links() if link.get('uri')=='https://github.com/ckcameron/kagi-object-store')
        demo_rect=fitz.Rect(44+demo_x,repo_link['from'].y0,44+demo_end,repo_link['from'].y1)
        p.insert_link({'kind':fitz.LINK_URI,'from':demo_rect,'uri':DEMO_URL})
    p=doc[1]
    raw=p.read_contents()
    if not lead:
        tech_end=next(text for text in ('residency.','oversight, GDPR/data residency.','audit oversight and operational compliance.','testing, DR automation.') if ('('+text+')').encode() in raw)
        new_tech_end=tech_end[:-1]+'; CUDA, OpenCL.'
        raw=replace_once(raw,('('+tech_end+')').encode(),('('+new_tech_end+')').encode())
    doc.update_stream(p.get_contents()[0],raw,compress=True)
    result=doc.tobytes(garbage=4,deflate=True,no_new_id=True)
    after=fitz.open(stream=result,filetype='pdf')
    assert len(after)==len(before)==2 and after.metadata==before.metadata
    for i in range(2):
        oldtext=before[i].get_text()
        expected=oldtext.replace(OLD,NEW).replace(TITLE,NEW_TITLE)
        if lead:
            expected=expected.replace('Directed zero-downtime border-network hardware replacement and improved maintenance reliability;\nstandardized infrastructure change automation with Git-driven Puppet, Ruby and Python.','Directed border-network hardware replacement and improved maintenance reliability;\nstandardized infrastructure change automation with original Git-driven Puppet, Ruby and Python, reducing\noverall systems downtime by half.').replace('Operated infrastructure behind what was then the world','Operated infrastructure behind the world').replace('Supported AWS cloud migration and distributed storage design, including GlusterFS, HDFS, Lustre, ZFS,\nNetApp and SAN fabrics.','Supported AWS cloud migration and distributed storage design by integrating heterogenous storage\nsystems including GlusterFS, HDFS, Lustre, ZFS, NetApp and SAN fabrics.').replace('Operated infrastructure behind the world’s largest spam-filtering service, serving global\ntelecom providers and ISPs.','Operated infrastructure behind the world’s largest spam-filtering service, serving global telecom providers\nand ISPs, processing 1.5 million email signatures per second, 365 days a year.').replace('Designed metadata and supervisory control for Scality RING across AWS and GCP; developed performance,\nintegrity and recovery tools in Python, C/C++ and shell.','Designed metadata and supervisory control for Scality RING across AWS and GCP, introducing hybrid\narchitectures to company product offerings.').replace('Built replication and operational automation using VMware, SaltStack, Python and Puppet, reducing support\nissue resolution time by 65%; directed identity operations, security and disaster recovery.','Built systems replication and operational automation using VMware, SaltStack, Python and Puppet, reducing\nsupport issue resolution time by 65%, driving revenue from deepened relationships with existing customers.').replace('organizations, including national laboratory, space-agency and archival workloads.','organizations, including space agencies, academic bodies, vast archives, and enterprises of every size.').replace('increasing surveyed customer satisfaction by 20%.','overseeing a 20% increase in surveyed customer satisfaction.').replace('SELECTED TECHNICAL PORTFOLIO','CODE AND INFRASTRUCTURE SAMPLE').replace('Founder and interim Executive Director','Founder and Executive Director').replace('COMMUNITY AND INDEPENDENT LEADERSHIP','COMMUNITY AND VOLUNTEERING').replace('Collective; Owner of CK Cameron Media, LLC;','Collective | Teacher, Free Geek |').replace('co-founder, Free Geek; member/instructor, Noisebridge; court-appointed mediator, Resolutions Northwest.','Member, NoiseBridge | Court-Appointed Mediator, Resolutions Northwest.')
        if i==0 and lead:
            expected=expected.replace('last-mile delivery telematics systems, coordinating','last-mile delivery telematics systems; coordinating')
            expected=expected.replace('directors and team managers.','directors and team managers, championing inclusive recruiting and mentoring.').replace('Negotiated customer SLAs, directed customer feedback and managed the relationship between customers\nand engineering. Championed inclusive recruiting and mentoring.','Negotiated customer SLAs, directed customer feedback and managed the relationship between\nproduct stakeholders and engineering.')
            expected=expected.replace('\n'.join(expertise_old),'\n'.join(expertise_new)).replace('\n'.join(graymatter_old),'\n'.join(graymatter_new)).replace('\n'.join(vision_old),'\n'.join(vision_new))
            expected=expected.replace('CommonWealth Collective','commonwealthcollective.org').replace('Engineering management · Organizational design · Technical strategy','Team management · Organizational design · Technical strategy')
            first=expected.index('Engineering leader and enterprise architect')
            last=expected.index('24 years software development',first)
            expected=expected[:first]+'\n'.join(lines)+'\n'+expected[last:]
        if i==1 and lead:
            assert expected.startswith('CK Cameron\nEngineering Leadership\n')
            expected=expected.removeprefix('CK Cameron\nEngineering Leadership\n')
            expected=expected.replace('AWS, GCP, Kubernetes, Terraform, CloudFormation, Jenkins, Puppet, SaltStack, Linux, Rust, C/C++, Python,\nRuby, shell, TypeScript; audit oversight across SOC 2, FedRAMP, PCI, SEC and FINRA; GDPR and data\nresidency.','AWS, GCP, Azure, Kubernetes, Terraform, CloudFormation, Jenkins, Puppet, SaltStack, Linux, Rust, C/C++,\nPython, Ruby, shell, TypeScript, CUDA, OpenCL\nStandards: SOC 2, FedRAMP, PCI, SEC, FINRA, HIPAA, GDPR.')
            expected=expected.replace('demonstrations at github.com/ckcameron/kagi-object-store.','demonstrations at github.com/ckcameron/kagi-object-store. | '+DEMO_LABEL+'\n'+'\n'.join(kagi_lines))
        if i==1 and not lead: expected=expected.replace(tech_end,new_tech_end)
        assert after[i].get_text()==expected, f"Unexpected text change on page {i+1}"
        assert after[i].rect==before[i].rect
        assert [(k,u) for k,u,_ in links(before[i])]==[(k,u) for k,u,_ in links(after[i]) if not (lead and i==1 and u==DEMO_URL)]
    assert abs(box(before[0],OLD).x1-box(after[0],NEW).x1)<0.04
    assert box(after[0],NEW_TITLE).x1<568
    bands=[box(before[0],OLD),box(before[0],TITLE)]
    if lead:
        start=box(before[0],'Engineering leader and enterprise architect combining hands-on development with manager-of-managers')
        end=box(before[0],'evidence-based accountability, and skillful navigation of complex institutional dynamics.')
        # All content after the profile moves as a unit; preserve footer.
        last_body=box(before[0],"enterprise customer needs to AWS S3 and Redshift product engineering.")
        assert box(after[0],"enterprise customer needs to AWS S3 and Redshift product engineering.").y1 < 716
        for block in before[0].get_text("dict")["blocks"]:
            if block["type"] != 0:
                continue
            for line in block["lines"]:
                rect=fitz.Rect(line["bbox"])
                text="".join(s["text"] for s in line["spans"])
                if end.y1 < rect.y0 <= last_body.y0 and not text.startswith('last-mile delivery telematics systems, coordinating') and text.removeprefix("• ") not in (OLD,TITLE,*expertise_old,*graymatter_old,*vision_old,'directors and team managers.','Negotiated customer SLAs, directed customer feedback and managed the relationship between customers','and engineering. Championed inclusive recruiting and mentoring.'):
                    moved=box(after[0],text)
                    assert abs(moved.y0-rect.y0-shift)<.03 and abs(moved.x0-rect.x0)<.03, text
        bands.append(fitz.Rect(0,start.y0,612,last_body.y1+shift))
        bands.append(box(before[0],'CommonWealth Collective'))
        bands.append(box(before[0],'Engineering management · Organizational design · Technical strategy'))
    assert_outside_same(before[0],after[0],bands)
    if lead:
        oldlinks=[l for l in links(before[0]) if l[1]!='https://commonwealthcollective.org/']
        newlinks=[l for l in links(after[0]) if l[1]!='https://commonwealthcollective.org/']
        assert oldlinks==newlinks
        link=next(l for l in after[0].get_links() if l.get('uri')=='https://commonwealthcollective.org/')
        assert abs(link['from'].x1-box(after[0],'commonwealthcollective.org').x1)<.15
    else: assert links(before[0])==links(after[0])
    if lead:
        assert_outside_same(before[1],after[1],[fitz.Rect(0,0,612,716)])
        assert 40 < box(after[1],'PROFESSIONAL EXPERIENCE · CONTINUED').y0 < 48
        demo_span=next(s for b in after[1].get_text('dict')['blocks'] if b['type']==0 for l in b['lines'] for s in l['spans'] if s['text']==DEMO_LABEL)
        demo_link=next(l for l in after[1].get_links() if l.get('uri')==DEMO_URL)
        assert abs(demo_link['from'].x0-demo_span['bbox'][0])<.15
        assert abs(demo_link['from'].x1-demo_span['bbox'][2])<.15
        assert demo_link['from'].x1<568
        assert box(after[1],'Member, NoiseBridge | Court-Appointed Mediator, Resolutions Northwest.').x1<568
        spans=[s for b in after[1].get_text('dict')['blocks'] if b['type']==0 for l in b['lines'] for s in l['spans'] if s['text']=='CommonWealth Collective']
        assert len(spans)==1
        new_link=next(l for l in after[1].get_links() if l.get('uri')=='https://commonwealthcollective.org/')
        assert abs(new_link['from'].x0-spans[0]['bbox'][0])<0.15
        assert abs(new_link['from'].x1-spans[0]['bbox'][2])<0.15
        assert abs(new_link['from'].y0-(next(l['from'].y0 for l in before[1].get_links() if l.get('uri')=='https://commonwealthcollective.org/')+shift2+shift3-header_shift))<.05
    else:
        assert links(before[1])==links(after[1])
        assert_outside_same(before[1],after[1],[box(before[1],tech_end)])
    assert box(after[1],'Standards: SOC 2, FedRAMP, PCI, SEC, FINRA, HIPAA, GDPR.' if lead else new_tech_end).x1<568
    return result

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--input',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--manifest',type=Path,required=True)
    args=parser.parse_args()
    rows=json.loads(args.manifest.read_text())
    args.output.mkdir(parents=True,exist_ok=True)
    for row in rows:
        name=Path(row['path']).name
        data=(args.input/name).read_bytes()
        assert sha(data)==row['sha256'], name
        result=modify(data,'Engineering_Leadership' in name)
        if 'Engineering_Leadership' not in name:
            from reconcile_related_resumes import reconcile
            role = 'Systems' if 'Systems_Architecture' in name else 'Storage' if 'Storage_Engineering' in name else 'SRE'
            result=reconcile(result,role)
        from embed_resume_keywords import apply_keywords
        result=apply_keywords(result)
        (args.output/name).write_bytes(result)
        row.update(sha256=sha(result),size_bytes=len(result))
        if 'Engineering_Leadership' in name:
            row['summary'] = 'Organization design, engineering strategy, delivery and engineering leadership.'
        print(name,len(result),sha(result))
    (args.output/'resumes.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n')
if __name__=='__main__':
    main()
