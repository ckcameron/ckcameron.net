#!/usr/bin/env python3
"""Apply owner-approved searchable metadata without modifying page contents.

The PDF Info Keywords field is intentionally bounded; the complete inventory
is in the standard XMP Dublin Core subject bag. The scope note distinguishes
search vocabulary (including vendor catalogs) from employment claims.
"""
import argparse
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import fitz

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/resume-keywords.json"
DC = "http://purl.org/dc/elements/1.1/"
RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
PDF = "http://ns.adobe.com/pdf/1.3/"
X = "adobe:ns:meta/"
XML = "http://www.w3.org/XML/1998/namespace"
for prefix, uri in (("x", X), ("rdf", RDF), ("dc", DC), ("pdf", PDF)):
    ET.register_namespace(prefix, uri)

def q(uri, local):
    return f"{{{uri}}}{local}"

def apply_keywords(data, inventory=None):
    """Return a deterministic PDF with the exact approved keyword vocabulary."""
    inventory = json.loads(DATA.read_text()) if inventory is None else inventory
    keywords, core = inventory["keywords"], inventory["core_keywords"]
    assert len(keywords) == len({s.casefold() for s in keywords})
    assert set(core) <= set(keywords)
    info_keywords = "; ".join(core)
    assert len(info_keywords.encode("utf-8")) < 32000  # bounded conventional Info field
    before = fitz.open(stream=data, filetype="pdf")
    doc = fitz.open(stream=data, filetype="pdf")
    assert len(doc) == 2 and doc.metadata["author"] == "CK Cameron"
    # Preserve all existing document-information fields other than Keywords.
    info = {k: v for k, v in doc.metadata.items() if k not in {"format", "encryption"}}
    info["keywords"] = info_keywords
    doc.set_metadata(info)
    root = ET.Element(q(X, "xmpmeta"))
    rdf = ET.SubElement(root, q(RDF, "RDF"))
    desc = ET.SubElement(rdf, q(RDF, "Description"), {q(RDF, "about"): ""})
    for field, value in (("title", info["title"]), ("description", info["subject"] + ". " + inventory["scope"])):
        alt = ET.SubElement(ET.SubElement(desc, q(DC, field)), q(RDF, "Alt"))
        ET.SubElement(alt, q(RDF, "li"), {q(XML, "lang"): "x-default"}).text = value
    creator = ET.SubElement(ET.SubElement(desc, q(DC, "creator")), q(RDF, "Seq"))
    ET.SubElement(creator, q(RDF, "li")).text = info["author"]
    ET.SubElement(desc, q(DC, "format")).text = "application/pdf"
    ET.SubElement(desc, q(PDF, "Keywords")).text = info_keywords
    bag = ET.SubElement(ET.SubElement(desc, q(DC, "subject")), q(RDF, "Bag"))
    for keyword in keywords:
        ET.SubElement(bag, q(RDF, "li")).text = keyword
    xmp = '<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>\n' + ET.tostring(root, encoding="unicode") + '\n<?xpacket end="w"?>'
    doc.set_xml_metadata(xmp)
    result = doc.tobytes(garbage=4, deflate=True, no_new_id=True)
    after = fitz.open(stream=result, filetype="pdf")
    assert after.metadata["keywords"] == info_keywords
    parsed = ET.fromstring(after.get_xml_metadata())
    assert [n.text for n in parsed.findall(f".//{q(DC,'subject')}/{q(RDF,'Bag')}/{q(RDF,'li')}")] == keywords
    assert len(after) == len(before)
    for a, b in zip(before, after):
        assert a.get_text() == b.get_text()
        assert a.rect == b.rect
        assert a.get_pixmap(matrix=fitz.Matrix(2, 2)).samples == b.get_pixmap(matrix=fitz.Matrix(2, 2)).samples
        # Object numbers can change during PDF serialization. Geometry and destinations may not.
        assert [(l["kind"], l.get("uri"), tuple(l["from"])) for l in a.get_links()] == [(l["kind"], l.get("uri"), tuple(l["from"])) for l in b.get_links()]
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = apply_keywords(args.input.read_bytes())
    args.output.write_bytes(result)
    print(len(result), hashlib.sha256(result).hexdigest())

if __name__ == "__main__":
    main()
