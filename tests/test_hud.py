"""Static assertions for cube accessibility, route integrity and early mount."""
from html.parser import HTMLParser
from pathlib import Path
import unittest
ROOT=Path(__file__).resolve().parents[1]
SITE=ROOT/"site"
class Elements(HTMLParser):
    def __init__(self):
        super().__init__()
        self.faces={};self.controls={};self.ids=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if a.get("id"):self.ids.append(a["id"])
        if "cube-face" in a.get("class","").split():self.faces[a["data-face"]]=a
        if "cube-select" in a.get("class","").split():self.controls[a["data-face-target"]]=a
class TestHUD(unittest.TestCase):
    def test_cube_face_semantics(self):
        home=(SITE/"index.html").read_text()
        p=Elements();p.feed(home)
        self.assertEqual(set(p.faces),{"intro","career","software","advocacy","expertise","about"})
        self.assertEqual(len(set(a["data-position"] for a in p.faces.values())),6)
        self.assertEqual(set(p.faces),set(p.controls))
        self.assertEqual(p.ids.count("portfolio-terminal"),1)
        self.assertLess(home.index('id="portfolio-terminal"'),home.index('class="metrics"'))
        self.assertIn('aria-label="Main navigation"',home)
        for key,face in p.faces.items():
            self.assertEqual(p.controls[key]["aria-controls"],face["id"])
            self.assertEqual(p.controls[key]["aria-pressed"],str(key=="intro").lower())
            self.assertEqual("inert" in face,key!="intro")
            self.assertEqual(face.get("aria-hidden")=="true",key!="intro")
        if (SITE/"assets/brands/ck-cameron-media.png").exists():
            self.assertIn('class="cube-logo"',home)
    def test_cube_assets(self):
        for name in ("hud.css","hud-frame.svg","cube.css","cube.js"):
            self.assertTrue((SITE/"assets"/name).is_file())
        css=(SITE/"assets/cube.css").read_text()
        self.assertIn("transform-style:preserve-3d",css)
        self.assertIn("prefers-reduced-motion",css)
        self.assertIn(".motion-off",css)
if __name__=="__main__":unittest.main()
