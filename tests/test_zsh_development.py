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
from zsh_development import add_development, link_existing, PROJECT_REPOS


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

    def test_real_link_directories_and_manual_tools(self):
        fs, data = self.fixture()
        add_development(fs)
        from guest_site_content import dirname
        for project in data["development_projects"]:
            label=dirname(project["name"])
            directory="home/ckguest/Development/"+label
            self.assertTrue(stat.S_ISDIR(fs.entries[directory][0]))
            readme=fs.entries[directory+"/README.txt"][3]
            self.assertIn(project["url"].encode(),readme)
            self.assertFalse(any(key.startswith(directory+"/") and stat.S_ISDIR(entry[0]) for key,entry in fs.entries.items()))
        self.assertTrue(stat.S_ISLNK(fs.entries["usr/share/man/man1/kagi-test-0.1"][0]))
        self.assertIn(b"temporary remote Kagi", fs.entries["usr/share/man/man1/kagi-demo.1"][3])
        self.assertEqual(fs.entries["usr/bin/kagi-demo"][3], b"/opt/kagi/bin/kagi-demo")
        self.assertTrue(fs.entries["opt/kagi/bin/kagi-demo"][0] & 0o111)
        self.assertTrue(stat.S_ISLNK(fs.entries["opt/kagi/source"][0]))
        for path in ("home/ckguest/Development/Repositories","home/ckguest/Development/Diagrams","home/ckguest/Development/Templates","opt/kagi/diagrams","opt/kagi/templates"):
            self.assertNotIn(path,fs.entries)
        # Original repo file remains a genuine source worktree entry, not a
        # separate duplicated portfolio presentation asset.
        self.assertIn("home/ckguest/repos/kagi-object-store/docs/visual/architecture.svg",fs.entries)
        self.assertNotIn("home/ckguest/repos/kagi-object-store/.portfolio-preview.txt", fs.entries)

    def test_resource_links_only_to_existing_files(self):
        fs = Ramdisk()
        self.assertFalse(link_existing(fs, "target", "missing"))
        fs.file("source", "source")
        self.assertTrue(link_existing(fs, "target", "source"))
        with self.assertRaisesRegex(ValueError, "collision"):
            link_existing(fs, "target", "source")
        with self.assertRaisesRegex(ValueError,"Pinned Kagi manual"):
            add_development(Ramdisk())

    def test_reject_unknown_projects(self):
        from unittest.mock import patch
        fs, data=self.fixture()
        data["development_projects"][0]["id"]="unknown"
        with patch("zsh_development.json.loads",return_value=data):
            with self.assertRaisesRegex(ValueError,"Unexpected Development project"):
                add_development(fs)
