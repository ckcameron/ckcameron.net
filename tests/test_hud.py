"""Static assertions for cube accessibility, route integrity and early mount."""
from html.parser import HTMLParser
from pathlib import Path
import unittest
ROOT=Path(__file__).resolve().parents[1]
SITE=ROOT/"site"
class Elements(HTMLParser):
    def __init__(self):
        super().__init__()
        self.faces={};self.controls={};self.ids=[];self.streams={};self.stream=None
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if a.get("id"):self.ids.append(a["id"])
        if a.get("data-activity-stream"):
            self.stream=a["data-activity-stream"];self.streams[self.stream]=[]
        if tag=="article" and "feed-row" in a.get("class","").split() and self.stream:self.streams[self.stream].append(a.get("data-source"))
        if "cube-face" in a.get("class","").split():self.faces[a["data-face"]]=a
        if "cube-select" in a.get("class","").split():self.controls[a["data-face-target"]]=a
class TestHUD(unittest.TestCase):
    def test_cube_face_semantics(self):
        home=(SITE/"index.html").read_text()
        p=Elements();p.feed(home)
        self.assertEqual(set(p.faces),{"home","profile","career","software","personal","community"})
        self.assertEqual(len(set(a["data-position"] for a in p.faces.values())),6)
        self.assertEqual(set(p.faces),set(p.controls))
        self.assertEqual(p.ids.count("portfolio-terminal"),1)
        self.assertEqual(len(p.ids),len(set(p.ids)))
        self.assertIn('aria-label="Choose a cube face"',home)
        self.assertIn("<title>CK Cameron Media, LLC</title>",home)
        for key,face in p.faces.items():
            self.assertEqual(p.controls[key]["aria-controls"],face["id"])
            self.assertEqual(p.controls[key]["aria-current"],str(key=="profile").lower())
        self.assertNotIn('home-command-deck',home)
        self.assertNotIn('Collective calendar ↗',home)
        self.assertIn('personal public calendar',(SITE/'profile.html').read_text().lower())
        self.assertIn('class="company-logo"',home)
        self.assertIn('href="services.html" data-face-target="home"',home)
        self.assertNotIn('class="cube-subtabs"',home)
        self.assertIn('class="face-visual"',home)
        self.assertIn('class="terminal-brand-ascii" aria-hidden="true"',home)
        self.assertNotIn('Recent Activity',(SITE/'profile.html').read_text())
        self.assertNotIn('id="development-diagrams"',home)
        self.assertNotIn('id="infrastructure-templates"',home)
        self.assertNotIn('FEATURED: Kagi Object Store',home)
        self.assertNotIn('Run kagi-demo up', (SITE/'software.html').read_text())
        self.assertIn('Cloud provider skills: AWS: 5/5,  GCP: 4/5,  Azure: 3.5/5',(SITE/'software.html').read_text())
        career=(SITE/'career.html').read_text()
        self.assertIn('class="career-spoken"',career)
        self.assertIn('Cloud provider skills: AWS: 5/5,  GCP: 4/5,  Azure: 3.5/5',career)
        self.assertIn('Object and distributed storage',career)
        self.assertNotIn('AWS S3, Redshift, EC2, RDS, EKS, Lambda, Aurora',career)
        self.assertIn('SysML v2',career)
        demo=(SITE/'software-kagi-demo.html').read_text()
        self.assertIn('FEATURED: Kagi Object Store',demo);self.assertIn('Run kagi-demo up',demo)
        self.assertIn('software-kagi-demo.html',home)
        self.assertNotIn('Latest GitHub activity',home)
        self.assertNotIn('github-activity',p.streams)
        self.assertNotIn('software-repositories.html',home)
        self.assertIn('software-kagi.html',home)
        q=Elements();q.feed((SITE/'profile.html').read_text())
        self.assertNotIn('profile-activity',q.streams);self.assertIn('blog-stream',(SITE/'blog.html').read_text())
        self.assertNotIn('Professional strengths',home);self.assertIn('Professional strengths',(SITE/'achievements.html').read_text())
        self.assertNotIn('id="motion-toggle"',home)
        self.assertTrue((SITE/'assets/brands/ck-cameron-media-horizontal-outline.png').is_file())
        # The standalone URL is still a complete cube and selects the proper
        # face with the deep page embedded, rather than a separate dashboard.
        for filename,key in (("terminal.html","profile"),("calendar.html","profile"),("about.html","personal"),("career.html","career"),("software.html","software"),("advocacy.html","community"),("commonwealth.html","community"),("services.html","home")):
            page=(SITE/filename).read_text();q=Elements();q.feed(page)
            self.assertEqual(set(q.faces),set(p.faces),filename)
            self.assertEqual(q.ids.count("portfolio-terminal"),1,filename)
            self.assertIn(f'data-active-face="{key}"',page,filename)
            self.assertEqual(len(q.ids),len(set(q.ids)),filename)
    def test_solid_electric_blue_logo(self):
        from xml.etree import ElementTree
        ns = {"svg": "http://www.w3.org/2000/svg"}
        svg = ElementTree.parse(SITE/"assets/brands/ck-cameron-blue.svg")
        filters = svg.findall(".//svg:filter", ns)
        self.assertEqual(len(filters), 1)
        self.assertEqual(filters[0].get("id"), "electric-blue")
        self.assertEqual(filters[0].find("svg:feFlood", ns).get("flood-color"), "#00A7FF")
        last = list(filters[0])[-1]
        self.assertEqual(last.get("operator"), "atop")
        self.assertEqual(last.get("in2"), "SourceGraphic")
        self.assertIn('ck-cameron-blue.svg#electric-blue', (SITE/"assets/cube.css").read_text())
        self.assertNotIn('ck-cameron-blue.svg#gradient', (SITE/"assets/cube.css").read_text())

    def test_cube_assets(self):
        for name in ("hud.css","hud-frame.svg","cube.css","cube.js"):
            self.assertTrue((SITE/"assets"/name).is_file())
        css=(SITE/"assets/cube.css").read_text()
        self.assertIn("transform-style:preserve-3d",css)
        self.assertIn("prefers-reduced-motion",css)
        self.assertIn(".motion-off",css)
if __name__=="__main__":unittest.main()
