"""Exercise the offline Git archive installer with synthetic, network-free fixtures."""
import hashlib
import io
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import zsh_repositories as repos


class RepositoryInstallerTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.cache = Path(folder.name)

    def archive(self, name, entries):
        path = self.cache / name
        with tarfile.open(path, "w:gz") as bundle:
            for entry, kind, data in entries:
                info = tarfile.TarInfo(entry)
                info.type = kind
                if kind == tarfile.REGTYPE:
                    info.size = len(data)
                    info.mode = 0o755
                    bundle.addfile(info, io.BytesIO(data))
                else:
                    if kind == tarfile.SYMTYPE:
                        info.linkname = data
                    bundle.addfile(info)
        return path

    def config(self, path):
        return {"archive": {"name": path.name, "size_bytes": path.stat().st_size,
                            "sha256": hashlib.sha256(path.read_bytes()).hexdigest()},
                "repositories": [{"name": "demo", "revision": "a" * 40,
                                  "remote": "https://example.invalid/demo", "sparse": True,
                                  "patterns": ["README.md"]}]}

    def test_pinned_archive_and_real_owned_worktree(self):
        path = self.archive("guest-repositories.tar.gz", [
            ("demo/.git", tarfile.DIRTYPE, b""),
            ("demo/README.md", tarfile.REGTYPE, b"example"),
            ("demo/link", tarfile.SYMTYPE, "README.md"),
        ])
        config = self.config(path)
        fs = Mock()
        with patch.object(repos, "REPOSITORIES", config), patch.object(repos, "NAMES", {"demo"}):
            self.assertEqual(repos.verify_repository_archive(self.cache), path)
            repos.add_repositories(fs, self.cache)
            fs.file.assert_any_call("home/ckguest/repos/demo/README.md", b"example", 0o755, uid=1000, gid=1000)
            fs.directory.assert_any_call("home/ckguest/repos/demo/.git", 0o755, uid=1000, gid=1000)
            self.assertEqual(fs.add.call_count, 2)
            fs.directory.assert_any_call("home/ckguest/repos", uid=1000, gid=1000)
            self.assertTrue(any(call.args[0] == "home/ckguest/demo" and call.args[2] == b"repos/demo" for call in fs.add.call_args_list))
            self.assertTrue(any("README.txt" in call.args[0] for call in fs.file.call_args_list))
            path.write_bytes(b"corrupted")
            with self.assertRaisesRegex(ValueError, "mismatched"):
                repos.verify_repository_archive(self.cache)
            config["archive"]["name"] = "unapproved.tar.gz"
            with self.assertRaisesRegex(ValueError, "Unexpected repository archive path"):
                repos.verify_repository_archive(self.cache)

    def test_unsafe_archive_entries_fail_closed(self):
        for entry, kind, target, error in [
            ("../escape", tarfile.REGTYPE, b"x", "bundle path"),
            ("demo/.git/hooks/run", tarfile.REGTYPE, b"x", "Git metadata"),
            ("demo/link", tarfile.SYMTYPE, "../outside", "symlink"),
            ("demo/fifo", tarfile.FIFOTYPE, b"", "Unsupported"),
        ]:
            with self.subTest(entry=entry):
                path = self.archive("guest-repositories.tar.gz", [(entry, kind, target)])
                with patch.object(repos, "REPOSITORIES", self.config(path)), patch.object(repos, "NAMES", {"demo"}):
                    with self.assertRaisesRegex(ValueError, error):
                        repos.add_repositories(Mock(), self.cache)

    def test_runtime_only_installs_allowlisted_git_and_pcre2(self):
        git = self.archive("git-2.49.1-r0.apk", [
            ("usr/bin/git", tarfile.REGTYPE, b"git"),
            ("usr/bin/git-remote-https", tarfile.REGTYPE, b"not allowed"),
        ])
        pcre = self.archive("pcre2-10.46-r1.apk", [
            ("usr/lib/libpcre2-8.so.0", tarfile.SYMTYPE, "libpcre2-8.so.0.14.0"),
            ("usr/lib/libpcre2-8.so.0.14.0", tarfile.REGTYPE, b"pcre"),
        ])
        fs = Mock()
        repos.add_offline_git(fs, {git.name: git, pcre.name: pcre})
        fs.file.assert_any_call("usr/bin/git", b"git", 0o755)
        fs.symlink.assert_called_once_with("usr/lib/libpcre2-8.so.0", "libpcre2-8.so.0.14.0")
        self.assertFalse(any(call.args[0] == "usr/bin/git-remote-https" for call in fs.file.call_args_list))
        self.assertIn("allow = never", fs.file.call_args.args[1])
        missing = self.archive(git.name, [])
        with self.assertRaisesRegex(ValueError, "Missing Git"):
            repos.add_offline_git(Mock(), {missing.name: missing, pcre.name: pcre})
