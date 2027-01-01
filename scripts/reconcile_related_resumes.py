"""Reconcile the other role-specific CVs with the approved leadership facts.

Vector-text edits preserve original fonts, artwork, dates and role emphasis.
The common demo and standards wording, contact link, community titles and
second-page layout follow the leadership résumé. No new employment is added.
"""
import re
import fitz

DEMO = "https://ckcameron.net/software-kagi-demo.html"
STANDARDS = "Standards: SOC 2, FedRAMP, PCI, SEC, FINRA, HIPAA, GDPR."
DEMO_LINES = [
    "Kagi demo tooling: Docker/Podman, QEMU/KVM, Kubernetes CSI; CloudFormation/Terraform.",
    "AWS: CloudFront, WAF, API Gateway, Lambda, DynamoDB, ECS/Fargate, ECR, S3, VPC.",
    "Seven-node cluster: browser Zsh requests an isolated Fargate task; API Gateway/Lambda and DynamoDB",
    "broker requests; per-node console via same-origin capability routes; no inbound ports; lease teardown.",
    "CI/CD: GitHub Actions, Cargo tests, Python/JS coverage, Chromium/WebKit, OIDC deployments.",
    "Release: CodeBuild, ECR scans, digest-pinned images, S3 artifacts, CloudFront delivery.",
    "Security: ML-DSA, XChaCha20-Poly1305, WORM, TLS 1.2/1.3, encrypted storage, scoped IAM.",
]
SIZE=10.2335
LEADING=13.2405
HEADER_SHIFT=44

def width(doc,page,text,size=SIZE):
    ref=next(f[0] for f in page.get_fonts() if f[4]=='F3+0')
    widths=list(map(float,doc.xref_get_key(ref,'Widths')[1].strip('[]').split()))
    return sum(widths[b] for b in text.encode('ascii'))*size/1000

def op(text):
    return b'('+text.encode('ascii').replace(b'\\',b'\\\\').replace(b'(',b'\\(').replace(b')',b'\\)')+b')'

def once(raw,old,new):
    assert raw.count(old)==1, old
    return raw.replace(old,new)

def lines_for(doc,page,text,max_width=510):
    result=['']
    for word in text.split():
        candidate=(result[-1]+' '+word).strip()
        if width(doc,page,candidate)>max_width:
            result.append(word)
        else:
            result[-1]=candidate
    assert all(width(doc,page,x)<=max_width for x in result), result
    return result

def swap(doc,page,raw,old,new,max_width=510):
    """Reflow within the same count of already allocated lines."""
    newlines=lines_for(doc,page,new,max_width)
    assert len(newlines)<=len(old),(old,newlines)
    # A shorter paragraph may leave breathing room; don't move other rows.
    oldops=b' Tj T* '.join(op(x) for x in old)+b' Tj T*'
    newops=b' Tj T* '.join(op(x) for x in newlines)+b' Tj T*'
    return once(raw,oldops,newops)

ROLE_CHANGES={
    "Systems": {
      0:[
       (["Designed machine-learning-driven robot vision and manufacturing systems and developed product APIs","and customer-facing interfaces, integrating operational workflows with engineering delivery."],
        "Architected machine learning and manufacturing systems, computer vision and Cuda tooling, and customer-facing interfaces; integrated operational workflows with engineering delivery."),
       (["Led cross-functional engineering teams while partnering with the CTO to build the engineering","department from the ground up."],
        "Led cross-functional engineering teams and partnered with the CTO to build the engineering department from the ground up to nearly 200 people."),
      ],
      1:[
       (["Architected distributed exabyte-scale object systems for national space agencies, research institutions,","enterprise and public-sector customers, balancing integrity, availability, recovery and capacity."],
        "Architected distributed exabyte-scale object storage for space agencies, academic bodies, vast archives, and enterprises of every size."),
       (["Designed metadata management and supervisory control for Scality RING on GCP and AWS, establishing","hybrid infrastructure for the product."],
        "Designed metadata and supervisory control for Scality RING across AWS and GCP, introducing hybrid architectures to company product offerings."),
       (["Created infrastructure replication frameworks with VMware vSphere, SaltStack, Python and Puppet,","reducing support issue resolution time by 65%."],
        "Built systems replication using VMware vSphere, SaltStack, Python and Puppet, reducing support issue resolution time by 65%, driving revenue from deepened relationships with existing customers."),
       (["Developed C/C++, Python and shell tooling for systems analysis, integrity validation, recovery and","performance; led eight global systems-support and customer-solutions engineering groups."],
        "Developed C/C++, Python and shell integrity, recovery and performance tooling; led eight global engineering groups, overseeing a 20% increase in surveyed customer satisfaction."),
       (["Designed and operated distributed storage and SAN fabrics using GlusterFS, HDFS, Lustre, ZFS and","NetApp for global messaging-security infrastructure."],
        "Designed distributed storage and SAN fabrics using GlusterFS, HDFS, Lustre, ZFS and NetApp for messaging security, processing 1.5 million email signatures per second, 365 days a year."),
       (["Automated data-center and virtual infrastructure with Puppet and custom Ruby/Python testing in","Git-driven pipelines; contributed to SQS, EC2 and RDS migration."],
        "Automated data-center infrastructure with original Git-driven Puppet, Ruby and Python tooling; contributed to SQS, EC2 and RDS migration."),
       (["Designed centralized monitoring and alerting platforms and coordinated zero-downtime border-network","replacements."],
        "Designed centralized monitoring; directed border-network hardware replacement and improved maintenance reliability, reducing overall systems downtime by half."),
      ]},
    "SRE": {
      0:[
       (["Built hybrid AWS, corporate IT, internal engineering and release infrastructure; established repeatable","deployments, quality controls and Jenkins/Kubernetes CI/CD across robotics engineering."],
        "Built hybrid AWS and internal engineering/release systems; established engineering structure, SCRUM and agile methodologies, quality controls and Jenkins/Kubernetes CI/CD."),
       (["Designed ML-driven manufacturing systems and customer-facing APIs; connected service requirements,","negotiated SLAs and customer feedback to engineering delivery."],
        "Architected ML/manufacturing systems, computer vision, Cuda tooling and customer-facing interfaces; negotiated SLAs and aligned product stakeholders with engineering."),
       (["Partnered with the CTO to build the engineering department; hired infrastructure and software/ML teams","and developed operational support frameworks."],
        "Partnered with the CTO to build the engineering department to nearly 200 people; hired infrastructure and software/ML teams, and developed operational support frameworks."),
      ],
      1:[
       (["Built infrastructure replication and operational automation with VMware, SaltStack, Puppet and Python,","reducing support issue resolution time by 65%."],
        "Built systems replication with VMware, SaltStack, Puppet and Python, reducing support issue resolution time by 65%, driving revenue from deepened relationships with existing customers."),
       (["Architected reliable distributed exabyte-scale object storage; designed metadata and supervisory control","across GCP and AWS; directed identity, security and disaster recovery."],
        "Architected reliable exabyte-scale object storage; designed metadata and supervisory control for Scality RING across AWS and GCP; directed identity, security and disaster recovery."),
       (["Led eight global systems-support and customer-solutions engineering groups, improving surveyed","customer satisfaction by 20%."],
        "Led eight global systems-support and customer-solutions engineering groups, overseeing a 20% increase in surveyed customer satisfaction."),
       (["Maintained and optimized global telecom and ISP spam-filtering infrastructure, supporting","high-throughput production workloads and service reliability."],
        "Operated the infrastructure behind the world's largest spam-filtering service for telecoms and ISPs, processing 1.5 million email signatures per second, 365 days a year."),
       (["Designed centralized monitoring and alerting systems; automated data-center and virtual infrastructure","through Puppet, Ruby, Python and Git-driven testing."],
        "Designed centralized monitoring and alerting; automated data-center and virtual infrastructure with original Git-driven Puppet, Ruby and Python testing."),
       (["Directed border-network hardware replacements with zero downtime and streamlined maintenance to","reduce interruptions."],
        "Directed border-network hardware replacement and improved maintenance reliability, reducing overall systems downtime by half."),
      ]},
    "Storage": {
      0:[
       (["Architected corporate and hybrid AWS infrastructure, engineering and release platforms, and","ML/manufacturing systems, integrating scalable services and automated deployments."],
        "Architected corporate and hybrid AWS infrastructure, engineering and release platforms, and machine learning and manufacturing systems, computer vision and Cuda tooling."),
       (["Established engineering quality and release processes using Kubernetes and Jenkins; developed product","APIs and customer-facing interfaces, and led cross-functional teams."],
        "Established engineering structure, SCRUM and agile methodologies, and Kubernetes/Jenkins CI/CD; developed product APIs and customer-facing interfaces and led cross-functional teams."),
      ],
      1:[
       (["Led the design and build of distributed, multi-exabyte object storage and long-term archival systems","across scientific, government and enterprise workloads."],
        "Led multi-exabyte distributed object storage and long-term archival system design and build for space agencies, academic bodies, vast archives, and enterprises of every size."),
       (["Designed metadata-management and supervisory-control systems for Scality RING on AWS and GCP,","enabling hybrid cloud deployment."],
        "Designed metadata and supervisory control for Scality RING across AWS and GCP, introducing hybrid architectures to company product offerings."),
       (["Engineered infrastructure replication and remote operational automation with VMware vSphere,","SaltStack, Puppet and Python; reduced support issue resolution time by 65%."],
        "Built systems replication using VMware vSphere, SaltStack, Puppet and Python; reduced support issue resolution time by 65%, driving revenue from deepened relationships with existing customers."),
       (["Led eight global systems-support and customer-solutions engineering groups, increasing surveyed","customer satisfaction by 20%."],
        "Led eight global systems-support and customer-solutions engineering groups, overseeing a 20% increase in surveyed customer satisfaction."),
       (["Designed and maintained distributed storage with GlusterFS, HDFS, Lustre, ZFS, NetApp and SAN fabrics","supporting global messaging-security workloads."],
        "Designed distributed storage with GlusterFS, HDFS, Lustre, ZFS, NetApp and SAN fabrics for messaging security, processing 1.5 million email signatures per second, 365 days a year."),
       (["Automated infrastructure with Git, Puppet, Ruby and Python; built monitoring and alerting systems,","improved maintenance and directed zero-downtime network replacement."],
        "Built monitoring and automated infrastructure with original Git-driven Puppet, Ruby and Python; directed border-network replacement and improved maintenance, reducing overall systems downtime by half."),
      ]},
}

TECH={
 "Systems": [
   "AWS (S3, EC2, EKS, ECS, RDS, Redshift, Lambda), GCP, Azure, Kubernetes, Terraform, CloudFormation,",
   "Linux, KVM/QEMU, Python, Rust, C/C++, Ruby, TypeScript, shell, CUDA, OpenCL"],
 "SRE": [
   "Linux, AWS, GCP, Azure, Kubernetes, Terraform/CloudFormation, Puppet, SaltStack, Jenkins, Prometheus,",
   "Grafana, Icinga, CloudWatch, Logstash, Elasticsearch, Python, Rust, C/C++, Ruby, shell, CUDA, OpenCL"],
 "Storage": [
   "Rust, C/C++, Python, shell, S3, EBS, Linux, NVMe, SAS/SATA, FC, SAN, ZFS, Ceph, GlusterFS, HDFS,",
   "Lustre, AWS, GCP, Azure, Kubernetes, VMware, Terraform, Puppet, SaltStack, CUDA, OpenCL"],
}
def reconcile(data, role):
    d=fitz.open(stream=data,filetype='pdf')
    for n,p in enumerate(d):
        raw=p.read_contents()
        for old,new in ROLE_CHANGES[role][n]:
            raw=swap(d,p,raw,old,new)
        if n==0:
            raw=once(raw,b'(CommonWealth Collective) Tj T* ET',b'(commonwealthcollective.org) Tj T* ET')
            delta=width(d,p,'commonwealthcollective.org',9.5)-width(d,p,'CommonWealth Collective',9.5)
            raw=once(raw,b'n 0 1.3125 m 119.0098 1.3125 l S',f'n 0 1.3125 m {119.0098+delta:.5f} 1.3125 l S'.encode())
            link=next(l for l in p.get_links() if l.get('uri')=='https://commonwealthcollective.org/')
            rect=fitz.Rect(link['from']);rect.x1+=delta
            link['from']=rect;p.update_link(link)
            d.update_stream(p.get_contents()[0],raw,compress=True)
            continue
        header=re.search(rb'0 .415686 .45098 rg\nn 44 755 34 4 re f\*.*?n 44 717 m 568 717 l S\n',raw,re.S)
        assert header and b'(CK Cameron)' in header.group()
        raw=raw[:header.start()]+b'q\n1 0 0 1 0 44 cm\n.8 w\n'+raw[header.end():]
        raw=once(raw,b'(SELECTED TECHNICAL PORTFOLIO)',b'(CODE AND INFRASTRUCTURE SAMPLE)')
        raw=once(raw,b'(COMMUNITY AND INDEPENDENT LEADERSHIP)',b'(COMMUNITY AND VOLUNTEERING)')
        oldprefix="Founder and interim Executive Director, "
        newprefix="Founder and Executive Director, "
        delta=width(d,p,oldprefix)-width(d,p,newprefix)
        raw=once(raw,op(oldprefix),op(newprefix))
        match=re.search(rb'(?P<old>n 194\.9012 14\.96831 m 323\.0998 14\.96831 l S)',raw)
        assert match
        raw=once(raw,match.group(),f'n {194.9012-delta:.5f} 14.96831 m {323.0998-delta:.5f} 14.96831 l S'.encode())
        oldtail=re.search(rb'\(CommonWealth Collective\) Tj .082353 .152941 .184314 rg (\(.*?\) Tj T\* \(.*?\) Tj T\* ET)',raw)
        assert oldtail
        newtail=op(' | Teacher, Free Geek |')+b' Tj T* '+op('Member, NoiseBridge | Court-Appointed Mediator, Resolutions Northwest.')+b' Tj T* ET'
        raw=once(raw,oldtail.group(1),newtail)
        # Keep the role-specific original Kagi summary; append identical live demo context.
        repo=next(l for l in p.get_links() if l.get('uri')=='https://github.com/ckcameron/kagi-object-store')
        demo_start=repo['from'].x1-44+width(d,p,'. | ')
        demo_end=demo_start+width(d,p,'Free demo cluster')
        assert demo_end<=524
        underline=re.search(rb'n ([0-9.]+) 1\.727813 m ([0-9.]+) 1\.727813 l S',raw)
        assert underline
        raw=once(raw,underline.group(),underline.group()+f'\nn {demo_start:.5f} 1.727813 m {demo_end:.5f} 1.727813 l S'.encode())
        demoops=[]
        for text in DEMO_LINES:
            demoops.extend(lines_for(d,p,text,524))
        shift=len(demoops)*LEADING
        ops=b' '.join(op(x)+b' Tj T*' for x in demoops)
        raw=once(raw,b'(github.com/ckcameron/kagi-object-store) Tj .082353 .152941 .184314 rg (.) Tj T* ET',
                 b'(github.com/ckcameron/kagi-object-store) Tj .082353 .152941 .184314 rg (. | ) Tj 0 .368627 .439216 rg (Free demo cluster) Tj .082353 .152941 .184314 rg T* '+ops+b' ET')
        foundation=re.search(rb'0 .415686 .45098 rg\nBT 1 0 0 1 44 [0-9.]+ Tm /F2\+0 10.185 Tf 12.222 TL \(TECHNICAL FOUNDATION\)',raw)
        assert foundation
        raw=once(raw,foundation.group(),f'q\n1 0 0 1 0 -{shift:.6f} cm\n'.encode()+foundation.group())
        techblock=re.search(rb'BT 1 0 0 1 0 29\.488 Tm (?:-[0-9.]+ Tw )?/F3\+0 10\.2335 Tf 13\.2405 TL \((?:AWS|Linux;|Rust,).*? Tj T\* ET',raw,re.S)
        assert techblock
        tech=TECH[role]
        assert all(width(d,p,x)<=524 for x in tech), (role, tech, [width(d,p,x) for x in tech])
        newtech=b'BT 1 0 0 1 0 29.488 Tm /F3+0 10.2335 Tf 13.2405 TL '+b' '.join(op(x)+b' Tj T*' for x in tech+[STANDARDS])+b' ET'
        raw=once(raw,techblock.group(),newtech)
        raw=once(raw,b'.796078 .854902 .870588 RG\n.6 w\nn 44 76 m 568 76 l S',
                 b'Q\nQ\n.796078 .854902 .870588 RG\n.6 w\nn 44 76 m 568 76 l S')
        for link in p.get_links():
            rect=fitz.Rect(link['from'])
            if link.get('uri')==DEMO:continue
            if link.get('uri')=='https://commonwealthcollective.org/':
                rect.x0-=delta;rect.x1-=delta
                rect.y0+=shift-HEADER_SHIFT;rect.y1+=shift-HEADER_SHIFT
                link['from']=rect;p.update_link(link)
            elif link.get('uri')=='https://github.com/ckcameron/kagi-object-store':
                rect.y0-=HEADER_SHIFT;rect.y1-=HEADER_SHIFT
                link['from']=rect;p.update_link(link)
        p.insert_link({'kind':fitz.LINK_URI,'from':fitz.Rect(44+demo_start,repo['from'].y0-HEADER_SHIFT,44+demo_end,repo['from'].y1-HEADER_SHIFT),'uri':DEMO})
        d.update_stream(p.get_contents()[0],raw,compress=True)
    out=d.tobytes(garbage=4,deflate=True,no_new_id=True)
    result=fitz.open(stream=out,filetype='pdf')
    assert result[1].get_text().startswith('PROFESSIONAL EXPERIENCE · CONTINUED')
    for page in result:
        for block in page.get_text('dict')['blocks']:
            if block['type']==0:
                for line in block['lines']:
                    assert line['bbox'][2]<=569.0,(role,line['bbox'],''.join(s['text'] for s in line['spans']))
                    if line['bbox'][1]<716:
                        assert line['bbox'][3]<716,(role,line['bbox'],''.join(s['text'] for s in line['spans']))
    for p in result:
        assert not ('zero-downtime' in p.get_text() or 'with zero downtime' in p.get_text() or 'Founder and interim' in p.get_text())
    return out
