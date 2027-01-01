"""Normalize sentence-style capitalization in the approved résumé skill lists."""
import argparse
import hashlib
import json
import re
from pathlib import Path

import fitz

BLOCK = re.compile(rb'BT\b.*?\bET', re.S)
REPLACEMENTS = (
    (b'(project management,', b'(Project management,'),
    (b'Technical Roadmapping', b'technical roadmapping'),
    (b'Resource Planning', b'resource planning'),
    (b'Resource) Tj T* (Planning', b'resource) Tj T* (planning'),
    (b'Architecture Governance', b'architecture governance'),
    (b'Architecture) Tj T* (Governance', b'architecture) Tj T* (governance'),
)


def normalize(data):
    """Change only the expertise text object, retaining all other page content."""
    doc = fitz.open(stream=data, filetype='pdf')
    before = doc[0].get_text()
    metadata, xmp = doc.metadata.copy(), doc.get_xml_metadata()
    second_page = doc[1].get_pixmap().samples
    original_links = [
        [(link['kind'], link.get('uri'), tuple(link['from'])) for link in p.get_links()]
        for p in doc
    ]
    raw = doc[0].read_contents()
    matches = [m for m in BLOCK.finditer(raw) if b'Technical Roadmapping' in m.group()]
    assert len(matches) == 1
    match = matches[0]
    edited = match.group()
    for old, new in REPLACEMENTS:
        edited = edited.replace(old, new)
    new_raw = raw[:match.start()] + edited + raw[match.end():]
    doc.update_stream(doc[0].get_contents()[0], new_raw, compress=True)
    result = doc.tobytes(garbage=4, deflate=True, no_new_id=True)
    out = fitz.open(stream=result, filetype='pdf')
    start = before.index('CORE EXPERTISE\n') + len('CORE EXPERTISE\n')
    end = min(before.index(heading, start) for heading in ('PROFESSIONAL EXPERIENCE', 'SELECTED STORAGE SYSTEMS') if heading in before[start:])
    expertise = before[start:end]
    for old, new in (
        ('project management, employee development', 'Project management, employee development'),
        ('Technical Roadmapping', 'technical roadmapping'),
        ('Resource Planning', 'resource planning'),
        ('Resource\nPlanning', 'resource\nplanning'),
        ('Architecture Governance', 'architecture governance'),
        ('Architecture\nGovernance', 'architecture\ngovernance'),
    ):
        expertise = expertise.replace(old, new)
    expected = before[:start] + expertise + before[end:]
    # Compare normalized whole text so word wrapping does not affect verification.
    assert ' '.join(out[0].get_text().split()) == ' '.join(expected.split()), (out[0].get_text(), expected)
    assert out.metadata == metadata and out.get_xml_metadata() == xmp
    assert out[1].get_pixmap().samples == second_page
    assert [[(link['kind'], link.get('uri'), tuple(link['from'])) for link in p.get_links()] for p in out] == original_links
    assert out[0].read_contents() == new_raw
    assert len(out) == 2
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    manifest = args.root / 'data/resumes.json'
    rows = json.loads(manifest.read_text())
    revised = []
    for row in rows:
        path = args.root / 'site' / row['path']
        data = normalize(path.read_bytes())
        revised.append((path, data))
        row.update(sha256=hashlib.sha256(data).hexdigest(), size_bytes=len(data))
    # Do not write any output until every document passes all checks.
    for path, data in revised:
        path.write_bytes(data)
    manifest.write_text(json.dumps(rows, indent=2, ensure_ascii=False)+'\n')


if __name__ == '__main__':
    main()
