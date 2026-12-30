#!/usr/bin/env python3
"""Refresh the exact immutable runtime asset pin after a guest rebuild."""
import hashlib
import json
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[1] / "site/assets/zsh"

def refresh(assets: Path = ASSETS):
    manifest = assets / "runtime-assets.json"
    # Keep the established static inventory; only the content-addressed initrd
    # segment names change on a guest rebuild. Never silently include extras.
    previous = json.loads(manifest.read_text())
    plan = json.loads((assets / "ramdisk-parts.json").read_text())
    names = {name for name in previous if not name.startswith("ramdisk-") or name == "ramdisk-parts.json"}
    names.discard("source-archive.json")
    names.update(part["name"] for part in plan["parts"])
    updated = {}
    for name in sorted(names):
        if Path(name).name != name or name.startswith("."):
            raise ValueError("Invalid runtime asset name")
        path = assets / name
        updated[name] = {"sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "size_bytes": path.stat().st_size}
    manifest.write_text(json.dumps(updated, indent=2) + "\n")
    return updated

if __name__ == "__main__":
    print("Pinned", len(refresh()), "runtime assets")
