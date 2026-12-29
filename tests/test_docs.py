"""Keep the public documentation map and architecture references usable."""
import re
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class DocumentationTests(unittest.TestCase):
    def test_readme_and_doc_index_local_links_exist(self):
        for path in (ROOT / 'README.md', ROOT / 'docs/README.md',
                     ROOT / 'docs/architecture-overview.md'):
            text = path.read_text()
            for url in re.findall(r'\]\(([^)\s]+)\)', text):
                if url.startswith(('https://', 'http://', '#')):
                    continue
                dest = (path.parent / url.split('#', 1)[0]).resolve()
                self.assertTrue(dest.is_relative_to(ROOT) and dest.exists(),
                                f'{path.name}: missing {url}')

    def test_readme_contents_anchors(self):
        document = (ROOT / 'README.md').read_text()
        headings = {
            re.sub(r'[^a-z0-9 -]', '', heading.lower()).replace(' ', '-')
            for heading in re.findall(r'^#{1,6} ([^\n]+)', document, re.M)
        }
        contents = document.split('## Contents\n', 1)[1].split('## Repository map', 1)[0]
        links = re.findall(r'\]\(#([^)]*)\)', contents)
        self.assertGreaterEqual(len(links), 10)
        self.assertTrue(set(links) <= headings, set(links)-headings)
        self.assertIn('https://ckcameron.net/assets/zsh/SOURCES.html', document)

    def test_architecture_diagram_exposes_accessible_trust_boundaries(self):
        svg = ET.parse(ROOT / 'docs/portfolio-architecture.svg').getroot()
        self.assertEqual(svg.get('role'), 'img')
        self.assertEqual(svg.get('aria-labelledby'), 'title desc')
        text = ' '.join(svg.itertext())
        for token in ('Web Worker / v86 WASM', 'NO NIC', 'us-west-2',
                      'us-east-2', 'OIDC', 'Broker Lambda', '7 Kagi nodes',
                      'No visitor state replicates'):
            self.assertIn(token, text)


if __name__ == '__main__':
    unittest.main()
