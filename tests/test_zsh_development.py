"""Development tree uses actual pinned files and real local man pages."""
import json
import stat
import sys
import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_zsh_guest import Ramdisk
from zsh_site_navigation import add_site_navigation
from zsh_development import add_development, build_project_resources, link_existing, PROJECT_REPOS


class DevelopmentTests(unittest.TestCase):
    def fixture(self):
        fs = Ramdisk()
        add_site_navigation(fs)
        data = json.loads((ROOT / "scripts/zsh/site-content.json").read_text())
        for project in data["development_projects"]:
            repo = PROJECT_REPOS.get(project["id"])
            if repo:
                fs.directory("home/ckguest/repos/" + repo)
                for _, path in project["resources"]:
                    path = path.split("#")[0].rstrip("/")
                    fs.file("home/ckguest/repos/" + repo + "/" + path, "source")
        for i in range(12):
            fs.file(f"home/ckguest/repos/kagi-object-store/docs/man/kagi-test-{i}.1", ".TH TEST 1\n")
        fs.file("home/ckguest/repos/kagi-object-store/docs/visual/architecture.svg", "<svg/>")
        return fs, data

    def test_real_aliases_and_manual_tools(self):
        fs, _ = self.fixture()
        add_development(fs)
        for repo in PROJECT_REPOS.values():
            entry = fs.entries["home/ckguest/Development/Repositories/" + repo]
            self.assertTrue(stat.S_ISLNK(entry[0]))
            self.assertEqual(entry[3], ("/home/ckguest/repos/" + repo).encode())
        self.assertIn(b"not a personal Git checkout", fs.entries["home/ckguest/Development/Repositories/CommonWealth Collective/README.txt"][3])
        self.assertTrue(stat.S_ISLNK(fs.entries["usr/share/man/man1/kagi-test-0.1"][0]))
        self.assertIn(b"temporary remote Kagi", fs.entries["usr/share/man/man1/kagi-demo.1"][3])
        self.assertEqual(fs.entries["usr/bin/kagi-demo"][3], b"/opt/kagi/bin/kagi-demo")
        self.assertTrue(fs.entries["opt/kagi/bin/kagi-demo"][0] & 0o111)
        self.assertTrue(stat.S_ISLNK(fs.entries["home/ckguest/Development/Diagrams/Kagi Object Store/architecture.svg"][0]))
        self.assertIn(b"local pinned checkout", fs.entries["home/ckguest/Development/Templates/ckcameron.net/RESOURCES.txt"][3])
        self.assertIn(b"external source (not shipped)", fs.entries["home/ckguest/Development/Templates/CommonWealth Collective/RESOURCES.txt"][3])
        self.assertNotIn("home/ckguest/repos/kagi-object-store/.portfolio-preview.txt", fs.entries)

    def test_resource_links_only_to_existing_files(self):
        fs = Ramdisk()
        self.assertFalse(link_existing(fs, "target", "missing"))
        fs.file("source", "source")
        self.assertTrue(link_existing(fs, "target", "source"))
        with self.assertRaisesRegex(ValueError, "collision"):
            link_existing(fs, "target", "source")
        fs, data = self.fixture()
        p = next(x for x in data["development_projects"] if x["id"] == "commonwealth")
        p["resources"] = [["unapproved", "../outside"]]
        with self.assertRaisesRegex(ValueError, "Unsafe"):
            build_project_resources(fs, p)

    def test_reject_unknown_projects(self):
        fs, data = self.fixture()
        p = dict(data["development_projects"][0], id="unknown")
        with self.assertRaisesRegex(ValueError, "Unknown"):
            build_project_resources(fs, p)
