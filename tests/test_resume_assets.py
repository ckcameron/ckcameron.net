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
                self.assertNotIn('Jul 2017 – Nov 2020',text)
                self.assertNotIn('Rackspace',text)
                self.assertTrue(any((link.get('uri') or '').rstrip('/') in {'https://www.ckcameron.net','https://ckcameron.net'} for page in pdf for link in page.get_links()))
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
