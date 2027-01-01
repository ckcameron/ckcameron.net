"""Validate owner-approved career, leadership and branding updates."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"


class CareerProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profile = json.loads((ROOT / "data/profile.json").read_text())

    def test_career_navigation_matches_native_directories(self):
        from html.parser import HTMLParser
        class Nav(HTMLParser):
            def __init__(self):super().__init__();self.active=False;self.targets=[]
            def handle_starttag(self,tag,attrs):
                a=dict(attrs)
                if tag=='div' and a.get('id')=='nav-menu-career':self.active=True
                if self.active and tag=='a':self.targets.append(a['href'])
            def handle_endtag(self,tag):
                if tag=='div' and self.active:self.active=False
        nav=Nav();nav.feed((SITE/'career.html').read_text())
        expected=['career-graymatter.html','career-aws.html','career-scality.html','career-cloudmark.html','achievements.html','career.html#resume-downloads']
        self.assertEqual(nav.targets,expected)
        tree=json.loads((SITE/'assets/guest-tree.json').read_text())
        self.assertEqual([tree['routes'][key].split('/')[-1] for key in expected],['GrayMatter Robotics','Amazon Web Services','Scality','Cloudmark','Leadership and Accomplishments','Tailored resumes'])

    def test_removed_role_not_public(self):
        self.assertNotIn("rackspace", [row["id"] for row in self.profile["career"]])
        self.assertFalse((SITE / "career-rackspace.html").exists())
        self.assertFalse((SITE / "assets/brands/rackspace.svg").exists())
        for page in SITE.glob("*.html"):
            self.assertNotIn("rackspace", page.read_text().lower(), page.name)

    def test_scality_engagements_connected_to_role(self):
        cases = {row["id"]: row for row in self.profile["case_studies"]}
        employer = (SITE / "career-scality.html").read_text()
        for slug in ("national-labs", "vatican", "nasa"):
            case = cases[slug]
            self.assertEqual(case["related"], "scality")
            self.assertIn("Scality", case["intro"])
            self.assertIn(f'achievements.html#case-{slug}', employer)
            page = (SITE / "achievements.html").read_text()
            self.assertIn("While working at Scality", page)
            self.assertIn('career-scality.html', page)
        for org in ("Oak Ridge National Laboratory", "Lawrence Livermore National Laboratory",
                    "Los Alamos National Laboratory", "University of Alaska Fairbanks"):
            self.assertIn(org, employer)

    def test_additional_customers_are_not_career_roles(self):
        expected = {
            "Duke Energy", "U.S. Army", "Seagate", "GE Aerospace",
            "GE Medical Imaging", "Howard Hughes Medical Institute",
            "American Family Insurance", "Salesforce", "Autodesk", "Nike",
            "Puppet", "Smarsh", "New Relic", "Technicolor", "NTT", "Proofpoint",
        }
        customers = {row["name"] for row in self.profile["clients"] if row.get("additional_customer")}
        self.assertEqual(customers, expected)
        self.assertTrue(customers.isdisjoint({row["company"] for row in self.profile["career"]}))
        page = (SITE / "achievements.html").read_text()
        self.assertIn("Other customers I’ve worked with", page)
        self.assertIn("not a list of direct employers", page)
        for name in expected:
            self.assertIn(name, page)

    def test_additional_partner_roster_is_not_employment(self):
        expected={"Paramount Studios","Smithsonian Institution","Intel","Daimler Truck North America","Disney","Washington Department of Public Health","Cox Communications","Time Warner","Hewlett Packard Enterprise","Epic Systems","Apple","Google"}
        partners={row["name"] for row in self.profile["clients"] if row.get("additional_partner")}
        self.assertEqual(partners,expected)
        self.assertTrue(partners.isdisjoint({row["company"] for row in self.profile["career"]}))
        for f in ("achievements.html",):
            page=(SITE/f).read_text()
            for name in expected:self.assertIn(name,page)

    def test_engineering_accomplishments_are_visible(self):
        names={"Built the engineering department at GrayMatter Robotics","Architected and delivered Amazon.com’s global last-mile telematics, compliance and monitoring systems","Novel infrastructure automation & change testing systems","Remote systems replication frameworks","Legacy systems adapted to containerized architectures"}
        self.assertEqual({row["title"] for row in self.profile["technical_accomplishments"]},names)
        for f in ("achievements.html",):
            page=(SITE/f).read_text()
            for name in names:self.assertIn(name.replace("&","&amp;"),page)
            self.assertIn("Selected major accomplishments",page)
            self.assertIn("fastest-growing robotics company on Earth",page)
            self.assertIn("now standard across its global enterprise",page)
            self.assertLess(page.index("Built the engineering department at GrayMatter Robotics"),page.index("Novel infrastructure automation"))
            self.assertLess(page.index("Architected and delivered Amazon.com’s global last-mile telematics"),page.index("Novel infrastructure automation"))
    def test_career_education_is_concise(self):
        html=(SITE/"career.html").read_text()
        self.assertIn("Bachelor of Arts, Sociology",html)
        self.assertIn("2003–2007 · Portland, Oregon",html)
        self.assertNotIn(self.profile["education_perspective"],html)
        self.assertNotIn("Sociology taught me to understand",html)
        guest=json.loads((ROOT/"scripts/zsh/site-content.json").read_text())
        self.assertNotIn(self.profile["education_perspective"],json.dumps(guest,ensure_ascii=False))
    def test_mentorship_is_reciprocal_and_practical(self):
        text=self.profile["learning_philosophy"]
        self.assertIn("Practicality and endless curiosity",text)
        self.assertIn("encourage people in their strengths",text)
        self.assertIn("colleagues as friends and teachers",text)
        for f in ("achievements.html",):
            self.assertIn(text,(SITE/f).read_text())
    def test_management_philosophy_empowers_stakeholders(self):
        text=self.profile["management_philosophy"]
        for phrase in ("space and authority","make that the biggest component of their role","flat organizational structure","freely voice their ideas and concerns","organization invests in them"):
            self.assertIn(phrase,text)
        for f in ("achievements.html",):
            self.assertIn(text,(SITE/f).read_text())
    def test_roster_marks_are_local_and_names_visible(self):
        import hashlib
        sources={row["file"]:row for row in json.loads((ROOT/"data/brands.json").read_text())}
        page=(SITE/"achievements.html").read_text()
        for row in self.profile["clients"]:
            self.assertIn(row["name"].replace("&","&amp;"),page)
            if row.get("logo"):
                path=SITE/"assets/brands"/row["logo"]
                self.assertTrue(path.is_file(),row["name"])
                self.assertIn(row["logo"],sources)
                self.assertIn(f'src="assets/brands/{row["logo"]}"',page)
                info=sources[row["logo"]]
                if "sha256" in info:self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),info["sha256"])
    def test_manager_scope_and_philosophy(self):
        leadership = self.profile["leadership"]
        self.assertEqual(leadership["team_scope"], "3")
        self.assertEqual(leadership["department_scale"], "Nearly 200")
        self.assertEqual(dict(self.profile["experience_years"]),{"Engineering":"18","Software development":"24","Project management & consulting":"15","Engineering leadership & management":"12"})
        self.assertNotIn("direct_manager_reports", leadership)
        homepage = (SITE / "index.html").read_text()
        leadership_page = (SITE / "achievements.html").read_text()
        for page in (leadership_page,):
            self.assertIn("nearly 200", page.lower())
            self.assertNotIn("3–5", page)
            self.assertNotIn("including three to five engineering managers reporting directly to me", page)
        self.assertIn("with the CTO, built and scaled an engineering department from the ground up to nearly 200 people", leadership_page)
        for value in ("18 years","24 years","15 years","12 years"):
            self.assertIn(value,(SITE/"career.html").read_text())
        self.assertIn("facilitative role", leadership_page)
        self.assertIn("volatile organizational power dynamics", leadership_page)
        self.assertIn("complex and long-term initiatives", leadership_page)

    def test_owner_provided_logo(self):
        logo = SITE / "assets/brands" / self.profile["media_logo"]
        self.assertTrue(logo.is_file())
        self.assertEqual(logo.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")
        for filename in ("index.html", "profile.html"):
            page = (SITE / filename).read_text()
            if filename == "profile.html":
                self.assertIn("Owner @ CK Cameron Media, LLC | Founder &amp; Executive Director @ CommonWealth Collective LA", page)
            self.assertIn("assets/brands/ck-cameron-media-horizontal-outline.png", page)
            self.assertIn('alt="CK Cameron Media, LLC" class="company-logo"', page)


if __name__ == "__main__":
    unittest.main()
