"""Pinned native Zsh completion dump from the exact disposable guest.

The regular Oh My Zsh compinit -i path still runs its security checks and
validates count, version and fpath. This is only the normal initial cache,
not an override of compinit, compaudit, completion definitions or plugins.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import gzip
import io
import json
import re
import stat
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "scripts/zsh"
CACHE_DIR = "home/ckguest/.cache/oh-my-zsh"
COMPLETIONS_DIR = CACHE_DIR + "/completions"
DUMP_PATH = CACHE_DIR + "/.zcompdump-portfolio-5.9"
MAX_DUMP = 200_000
REQUIRED_INPUTS = (
    "bin/zsh", "bin/zsh-5.9", "etc/zsh/zshenv", "init",
    "home/ckguest/.zshrc", "home/ckguest/.p10k.zsh",
    "opt/oh-my-zsh/oh-my-zsh.sh",
)
BUILD_CACHE_DIRS = (CACHE_DIR, COMPLETIONS_DIR)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def validated_paths(paths: list[str]) -> list[str]:
    """Accept only canonical immutable public completion trees and empty user cache."""
    if (not isinstance(paths, list) or not 1 <= len(paths) <= 64
            or not all(isinstance(item,str) for item in paths) or len(paths) != len(set(paths))):
        raise ValueError("Invalid completion search path")
    if "/" + COMPLETIONS_DIR not in paths:
        raise ValueError("Missing expected local completion directory")
    for path in paths:
        if not isinstance(path, str) or not re.fullmatch(r"/[A-Za-z0-9_./-]+", path):
            raise ValueError("Invalid completion path")
        if str(PurePosixPath(path)) != path or ".." in PurePosixPath(path).parts:
            raise ValueError("Noncanonical completion path")
        if not (
            path == "/" + COMPLETIONS_DIR
            or path.startswith(("/opt/oh-my-zsh/", "/usr/share/zsh/", "/usr/local/share/zsh/"))
        ):
            raise ValueError("Unexpected mutable completion path")
    return paths


def read_dump(data: bytes) -> list[str]:
    """Validate metadata emitted by Zsh 5.9 and the pinned OMZ cache wrapper."""
    if not 1000 <= len(data) <= MAX_DUMP:
        raise ValueError("Completion dump size is outside bound")
    text = data.decode("ascii")
    if re.search(r"[^\x20-\x7e\t\n]", text):
        raise ValueError("Invalid completion dump characters")
    if not re.match(r"^#files: [0-9]+\tversion: 5\.9\n", text) or not re.search(r"^_comps=\(", text, re.M):
        raise ValueError("Unexpected completion dump format")
    meta = re.findall(r"^#omz fpath: (.+)$", text, re.M)
    if len(meta) != 1 or "#omz revision: \n" not in text:
        raise ValueError("Unexpected immutable Oh My Zsh metadata")
    return validated_paths(meta[0].split())


def inventory(fs, paths: list[str]) -> str:
    """Hash ordered fpath, exact source files and safe ownership/modes.

    Missing root-managed paths are included explicitly. The only mutable
    completion path is the initially empty ckguest cache directory; any
    existing contents there prevent installation of the precomputed dump.
    All source directories remain subject to standard runtime compaudit.
    """
    paths = validated_paths(paths)
    entries = dict(fs.entries)
    for path in BUILD_CACHE_DIRS:
        entries.setdefault(path, (stat.S_IFDIR | 0o755, 1000, 1000, b"", 0, 0))
    if any(name.startswith(COMPLETIONS_DIR + "/") for name in entries):
        raise ValueError("Mutable completion cache must initially be empty")
    names = set(REQUIRED_INPUTS)
    for name in REQUIRED_INPUTS:
        names.update(str(parent) for parent in PurePosixPath(name).parents if str(parent) != ".")
    for path in paths:
        name = path.lstrip("/")
        names.add(name)
        names.update(n for n in entries if n.startswith(name + "/"))
        names.update(str(parent) for parent in PurePosixPath(name).parents if str(parent) != ".")
    for name in REQUIRED_INPUTS:
        if name not in entries:
            raise ValueError("Required completion input missing: " + name)
    rows = []
    for name in sorted(names):
        entry = entries.get(name)
        if entry is None:
            rows.append([name, None])
            continue
        mode, uid, gid, data, major, minor = entry
        user_owned = name == "home/ckguest" or name.startswith("home/ckguest/")
        expected = 1000 if user_owned else 0
        if (
            (uid, gid) != (expected, expected)
            or mode & stat.S_IWOTH
            or (uid != 0 and mode & stat.S_IWGRP)
            or not (stat.S_ISDIR(mode) or stat.S_ISREG(mode))
            or major or minor
        ):
            raise ValueError("Unsafe completion input: " + name)
        # Root-owned, root-group writable upstream files are not writable
        # by the nonprivileged 1000:1000 user. Never skip compaudit at runtime.
        rows.append([name, mode, uid, gid, digest(data)])
    return digest(json.dumps({"paths": paths, "files": rows}, separators=(",", ":")).encode())


def load_pinned_cache(config: Path = CONFIG):
    pin = json.loads((config / "completion-cache.json").read_text())
    if pin.get("version") != 1 or pin.get("zsh_version") != "5.9" or pin.get("guest_path") != DUMP_PATH:
        raise ValueError("Unknown completion cache manifest")
    encoded=(config / "completion-cache.b64").read_text()
    if len(encoded)>MAX_DUMP*2:raise ValueError("Encoded completion dump exceeds bound")
    data = base64.b64decode("".join(encoded.split()), validate=True)
    if len(data) != pin["size_bytes"] or digest(data) != pin["sha256"] or read_dump(data) != pin["fpath"]:
        raise ValueError("Pinned completion cache integrity mismatch")
    return pin, data


def add_completion_cache(fs, config: Path = CONFIG) -> bool:
    """Install only for the exact reviewed guest; otherwise normal compinit."""
    if not (config / "completion-cache.json").is_file():
        return False
    pin, data = load_pinned_cache(config)
    try:
        matching = inventory(fs, pin["fpath"]) == pin["inventory_sha256"]
    except ValueError:
        matching = False
    if not matching or DUMP_PATH in fs.entries:
        print("Completion cache input changed; retaining normal first-run compinit")
        return False
    for name in BUILD_CACHE_DIRS:
        if name not in fs.entries:
            fs.directory(name, 0o755, uid=1000, gid=1000)
    fs.file(DUMP_PATH, data, 0o600, uid=1000, gid=1000)
    return True


def read_verified_guest(assets: Path):
    """Read the existing pinned CPIO as data, never extract or execute it."""
    from build_zsh_guest import Ramdisk
    from zsh_theme import existing_ramdisk
    plan = json.loads((assets / "ramdisk-parts.json").read_text())
    if plan.get("version")!=1 or not 1<=len(plan["parts"])<=32:
        raise ValueError("Invalid ramdisk plan")
    parts = []
    for index,part in enumerate(plan["parts"]):
        name = part["name"]
        if Path(name).name != name or name!=f"ramdisk-{index:03d}-{part['sha256'][:16]}.bin":
            raise ValueError("Invalid ramdisk part")
        data = (assets / name).read_bytes()
        if len(data) != part["size_bytes"] or len(data)>1536*1024 or digest(data) != part["sha256"]:
            raise ValueError("Ramdisk part integrity mismatch")
        parts.append(data)
    packed = b"".join(parts)
    if len(packed) != plan["size_bytes"] or len(packed)>32*1024*1024 or digest(packed) != plan["sha256"]:
        raise ValueError("Ramdisk integrity mismatch")
    with gzip.GzipFile(fileobj=io.BytesIO(packed)) as stream:
        raw = stream.read(64 * 1024 * 1024 + 1)
    if (len(raw) > 64 * 1024 * 1024 or len(raw) != plan["raw_size_bytes"]
            or not raw.startswith(b"070701") or digest(raw) != plan["raw_sha256"]):
        raise ValueError("Expanded ramdisk integrity mismatch")
    fs = existing_ramdisk(Ramdisk(), packed)
    if b"ZSH_DISABLE_COMPFIX=false" not in fs.entries["home/ckguest/.zshrc"][3]:
        raise ValueError("Completion capture requires secure compfix")
    return fs


def main():
    parser = argparse.ArgumentParser(description="Pin a native completion dump exported from a fresh, cache-free VM")
    parser.add_argument("--export", type=Path, required=True)
    args = parser.parse_args()
    fs = read_verified_guest(ROOT / "site/assets/zsh")
    if DUMP_PATH in fs.entries:
        raise ValueError("Build the fresh guest with --without-completion-cache before collecting a dump")
    dump = (args.export / "completion.zcompdump").read_bytes()
    paths = read_dump(dump)
    observed = json.loads((args.export / "fpath.json").read_text())
    if observed[:len(paths)] != paths:
        raise ValueError("Captured native fpath differs from OMZ completion metadata")
    lock = {"version": 1, "zsh_version": "5.9", "guest_path": DUMP_PATH, "size_bytes": len(dump),
            "sha256": digest(dump), "fpath": paths, "inventory_sha256": inventory(fs, paths)}
    (CONFIG / "completion-cache.json").write_text(json.dumps(lock, indent=2) + "\n")
    (CONFIG / "completion-cache.b64").write_text(base64.encodebytes(dump).decode("ascii"))
    print("Pinned completion cache:", lock["size_bytes"], "bytes", lock["sha256"], "inventory", lock["inventory_sha256"])


if __name__ == "__main__":
    main()
