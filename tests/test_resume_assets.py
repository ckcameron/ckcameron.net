"""Integrity and public-download regression checks for owner-approved resumes."""
import hashlib
import fitz
import importlib.util
import json
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('resume_verifier',ROOT/'scripts/verify_resume_assets.py')
verify=importlib.util.module_from_spec(spec);spec.loader.exec_module(verify)
class Response(BytesIO):
    def __init__(self,url,data,kind='application/pdf'):
        super().__init__(data);self.url=url
        from email.message import Message
        self.headers=Message();self.headers['Content-Type']=kind
class ResumeTests(unittest.TestCase):
    def test_all_resume_metadata_has_exact_approved_keywords(self):
        import xml.etree.ElementTree as ET
        inventory=json.loads((ROOT/'data/resume-keywords.json').read_text())
        rows=json.loads((ROOT/'data/resumes.json').read_text())
        ns={'dc':'http://purl.org/dc/elements/1.1/','rdf':'http://www.w3.org/1999/02/22-rdf-syntax-ns#','pdf':'http://ns.adobe.com/pdf/1.3/'}
        for row in rows:
            with self.subTest(path=row['path']),fitz.open(ROOT/'site'/row['path']) as pdf:
                root=ET.fromstring(pdf.get_xml_metadata())
                terms=[e.text for e in root.findall('.//dc:subject/rdf:Bag/rdf:li',ns)]
                self.assertEqual(terms,inventory['keywords'])
                self.assertEqual(len(terms),3527)
                self.assertTrue({"Technical Roadmapping", "Architecture Governance", "driver supervision", "CloudFormation-to-Terraform migration", "heterogeneous storage systems", "ECR vulnerability scans", "OIDC deployments"} <= set(terms))
                self.assertEqual(len(terms),len({t.casefold() for t in terms}))
                core='; '.join(inventory['core_keywords'])
                self.assertEqual(pdf.metadata['keywords'],core)
                self.assertEqual(root.find('.//pdf:Keywords',ns).text,core)
                self.assertIn(inventory['scope'],root.find('.//dc:description/rdf:Alt/rdf:li',ns).text)
                self.assertNotIn('vendor catalogs', ''.join(page.get_text() for page in pdf))
                self.assertEqual(len(pdf),2)
                text=' '.join(''.join(page.get_text() for page in pdf).split())
                for phrase in ('Founder and Executive Director, CommonWealth Collective | Teacher, Free Geek |','Member, NoiseBridge | Court-Appointed Mediator, Resolutions Northwest.','Standards: SOC 2, FedRAMP, PCI, SEC, FINRA, HIPAA, GDPR.','CODE AND INFRASTRUCTURE SAMPLE','Free demo cluster','1.5 million email signatures per second, 365 days a year.','reducing overall systems downtime by half.','20% increase in surveyed customer satisfaction.','deepened relationships with existing customers.','Git, Puppet, Ruby, and Python','Azure','CUDA, OpenCL'):
                    self.assertIn(phrase,text)
                for phrase in ('Founder and interim Executive Director','Owner of CK Cameron Media, LLC','zero-downtime','with zero downtime','SELECTED TECHNICAL PORTFOLIO','audit oversight across'):
                    self.assertNotIn(phrase,text)
                self.assertTrue(pdf[1].get_text().startswith('PROFESSIONAL EXPERIENCE · CONTINUED'))
                self.assertTrue(any(link.get('uri')=='https://ckcameron.net/software-kagi-demo.html' for link in pdf[1].get_links()))
    def test_approved_public_pdfs_are_exact(self):
        verify.verify()
        rows=json.loads((ROOT/'data/resumes.json').read_text())
        career=(ROOT/'site/career.html').read_text()
        with ZipFile(ROOT/'site/downloads/portfolio-deployment.zip') as archive:
            for r in rows:
                path=ROOT/'site'/r['path'];data=path.read_bytes()
                self.assertIn('href="'+r['path']+'" download type="application/pdf"',career)
                self.assertEqual(hashlib.sha256(data).hexdigest(),r['sha256'])
                self.assertEqual(archive.read('portfolio/site/'+r['path']),data)
    def test_employment_chronology_in_every_actual_pdf(self):
        rows=json.loads((ROOT/'data/resumes.json').read_text())
        for row in rows:
            with self.subTest(path=row['path']), fitz.open(ROOT/'site'/row['path']) as pdf:
                self.assertEqual(len(pdf),2)
                text=''.join(page.get_text() for page in pdf)
                employers=['GrayMatter Robotics','Amazon Web Services (AWS)','Scality','Cloudmark']
                positions=[text.index(employer) for employer in employers]
                self.assertEqual(positions,sorted(positions))
                self.assertEqual(text.count('Jul 2017 – Oct 2022'),1)
                self.assertEqual(text.count('Nov 2022 – Present'),1)
                self.assertIn('Sr. Staff Engineer | Engineering and corporate infrastructure leadership',text)
                self.assertNotIn('Nov 2022 – Jun 2024',text)
                self.assertIn('CUDA, OpenCL',text)
                if 'Engineering_Leadership' in row['path']:
                    self.assertIn('project management, employee development, team building, hiring and mentoring, cross-functional delivery, customer SLA and vendor management, process development, product development, systems design, platform reliability, SRE, CI/CD, infrastructure as code, security and compliance',' '.join(text.split()))
                    self.assertIn('Established engineering structure, SCRUM practices, processes, quality controls, and Kubernetes/Jenkins CI/CD.',' '.join(text.split()))
                    self.assertNotIn('also served as IT manager',text)
                    self.assertTrue(pdf[1].get_text().startswith('PROFESSIONAL EXPERIENCE · CONTINUED'))
                    self.assertNotIn('CK Cameron\nEngineering Leadership\n',pdf[1].get_text())
                    self.assertIn('relationship between product stakeholders and engineering.', ' '.join(text.split()))
                    self.assertNotIn('relationship between customers and engineering.', ' '.join(text.split()))
                    self.assertIn('Architected machine learning and manufacturing systems, computer vision and CUDA tooling, and customer-facing interfaces, contributing to rapid company growth.',' '.join(text.split()))
                    self.assertIn('directors and team managers, championing inclusive recruiting and mentoring.',text)
                    self.assertNotIn('Championed inclusive recruiting and mentoring.',text)
                    self.assertIn('last-mile delivery telematics systems, and coordinated', ' '.join(text.split()))
                    self.assertIn('overseeing a 20% increase in surveyed customer satisfaction.',text)
                    self.assertIn('space agencies, academic bodies, vast archives, and enterprises of every size.',text)
                    self.assertIn('Built systems replication and operational automation using VMware, SaltStack, Python and Puppet',text)
                    self.assertIn('Designed metadata and supervisory control for Scality RING across AWS and GCP, introducing hybrid architectures to company product offerings.',' '.join(text.split()))
                    self.assertIn('support issue resolution time by 65%, driving revenue from deepened relationships with existing customers.',text)
                    self.assertIn('Operated infrastructure behind the world’s largest spam-filtering service',text)
                    self.assertNotIn('what was then the world’s largest',text)
                    self.assertIn('processing 1.5 million email signatures per second, 365 days a year.',text)
                    self.assertIn('Supported AWS cloud migration and distributed storage design by integrating heterogeneous storage systems, including GlusterFS, HDFS, Lustre, ZFS, NetApp, and SAN fabrics.',' '.join(text.split()))
                    self.assertIn('using Git, Puppet, Ruby, and Python across virtualization and production release/CI/CD', ' '.join(text.split()))
                    self.assertIn('Led Operations, Production Engineering, Quality Assurance, and Support through border-network router and switch replacement.', ' '.join(text.split()))
                    self.assertNotIn('Directed zero-downtime border-network',text)
                    self.assertIn('Team management · Organizational design · Technical strategy',text)
                    self.assertNotIn('Engineering management · Organizational design · Technical strategy',text)
                    self.assertIn('CODE AND INFRASTRUCTURE SAMPLE',text)
                    self.assertIn('TECHNICAL FOUNDATION AWS, GCP, Azure, Kubernetes', ' '.join(text.split()))
                    self.assertIn('Python, Ruby, shell, TypeScript, CUDA, OpenCL\nStandards: SOC 2, FedRAMP, PCI, SEC, FINRA, HIPAA, GDPR.',text)
                    self.assertNotIn('audit oversight across',text)
                    self.assertIn('github.com/ckcameron/kagi-object-store. | Free demo cluster',text)
                    self.assertTrue(any(link.get('uri')=='https://ckcameron.net/software-kagi-demo.html' for link in pdf[1].get_links()))
                    self.assertIn('Kagi deployment tooling: Docker/Podman, QEMU/KVM, Kubernetes CSI; demo IaC: CloudFormation/Terraform.',text)
                    self.assertIn('Demo AWS services: CloudFront, WAF, API Gateway, Lambda, DynamoDB, ECS/Fargate, ECR, S3, VPC.',text)
                    self.assertIn('No inbound worker ports; leases enforce automatic teardown.',text)
                    self.assertIn('CI/CD: GitHub Actions, Cargo tests, Python/JS coverage, Chromium/WebKit smoke tests, OIDC deployments.',text)
                    self.assertIn('Release: CodeBuild, ECR vulnerability scans, digest-pinned images, S3 artifacts, CloudFront delivery.',text)
                    self.assertIn('Security: ML-DSA node signatures, XChaCha20-Poly1305, WORM, TLS 1.2/1.3, encrypted storage, scoped IAM.',text)
                    self.assertNotIn('SELECTED TECHNICAL PORTFOLIO',text)
                    self.assertIn('Founder and Executive Director, CommonWealth Collective',text)
                    self.assertNotIn('interim Executive Director',text)
                    self.assertIn('with 12 years of engineering leadership and 24 years in software development.', ' '.join(text.split()))
                    self.assertNotIn('manager-of-managers',text.lower())
                    self.assertIn('COMMUNITY AND VOLUNTEERING',text)
                    self.assertIn('Collective | Teacher, Free Geek |',text)
                    self.assertNotIn('Owner of CK Cameron Media, LLC',pdf[1].get_text())
                    self.assertIn('Member, NoiseBridge | Court-Appointed Mediator, Resolutions Northwest.',text)
                self.assertNotIn('Jul 2017 – Nov 2020',text)
                self.assertNotIn('Rackspace',text)
                normalized=' '.join(text.split())
                for phrase in ('Technical Roadmapping, Resource Planning, Architecture Governance', 'reducing technical debt, and enabling cost savings', '2019', '2021', 'driver compliance', 'Git, Puppet, Ruby, and Python', 'German (conversational); Spanish (conversational)'):
                    self.assertIn(phrase, normalized)
                self.assertNotIn('Cuda tooling',text)
                self.assertNotIn('heterogenous', text)
                self.assertTrue(any((link.get('uri') or '').rstrip('/') in {'https://www.ckcameron.net','https://ckcameron.net'} for page in pdf for link in page.get_links()))
    def test_every_resume_has_full_clickable_contact_header(self):
        rows=json.loads((ROOT/'data/resumes.json').read_text())
        for row in rows:
            with self.subTest(path=row['path']), fitz.open(ROOT/'site'/row['path']) as pdf:
                text=pdf[0].get_text()
                for token in ('Los Angeles, CA','+1 (213) 875-1186','chase@ckcameron.net','www.ckcameron.net','github.com/ckcameron','linkedin.com/in/ckcameron','commonwealthcollective.org'):
                    self.assertIn(token,text)
                keys={link.get('uri') for link in pdf[0].get_links() if link['from'].y0<200}
                self.assertTrue({'mailto:chase@ckcameron.net','https://www.ckcameron.net/','https://github.com/ckcameron','https://www.linkedin.com/in/ckcameron','https://commonwealthcollective.org/','tel:+12138751186'} <= keys)
                collective=[link.get('uri') for page in pdf for link in page.get_links() if 'commonwealthcollective' in (link.get('uri') or '')]
                self.assertEqual(collective,['https://commonwealthcollective.org/','https://commonwealthcollective.org/'])
                for metric in ('24 years software development','18 years engineering','15 years project management & consulting','12 years engineering leadership & management'):
                    self.assertIn(metric,text)
                if 'Engineering_Leadership' in row['path']:
                    approved=("Engineering leader and enterprise architect with 12 years of engineering leadership and "
                              "24 years in software development. Builds engineering organizations, develops leaders, and guides "
                              "cross-functional infrastructure and product delivery, drawing on experience establishing "
                              "engineering practices and leading distributed teams.")
                    self.assertIn(approved,' '.join(text.split()))

    def test_live_verifies_bytes_and_mime(self):
        def response(url,timeout):
            return Response(url,(ROOT/'site'/url.split('www.ckcameron.net/',1)[1]).read_bytes())
        with patch.object(verify.urllib.request,'urlopen',side_effect=response) as fn:
            verify.verify(live=True);self.assertEqual(fn.call_count,4)
        with patch.object(verify.urllib.request,'urlopen',side_effect=lambda url,timeout:Response(url,b'not pdf','text/html')):
            with self.assertRaisesRegex(ValueError,'media type mismatch'):verify.verify(live=True)
        with patch.object(verify.urllib.request,'urlopen',side_effect=lambda url,timeout:Response(url,b'wrong bytes')):
            with self.assertRaisesRegex(ValueError,'bytes differ'):verify.verify(live=True)
if __name__=='__main__':unittest.main()
