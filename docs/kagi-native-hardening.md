# Native visitor runtime: security-gated Bookworm build
The first genuine offline native Kagi smoke passed, but recursive ECR scanning detected critical/high distro findings. Debian's own tracker reports unfixed Trixie Perl, expat, and util-linux findings, with the matching Bookworm LTS expat/util-linux releases fixed. The second build preserves Kagi commit b8fb4f80b402bfe36dc30b27957579fb7c04dc17 and its portable feature set, but adapts BOTH Dockerfile bases to Bookworm, upgrades the runtime from signed Debian repositories, checks minimum patched versions, and physically purges unused Perl packages after setup. All remaining package records stay intact. The runtime does not support in-place package updates; rebuild and rescan it. It must pass the real seven-process offline smoke, Python SDK import, actual PUT/GET/DELETE, image digest and fresh ECR scan before live deployment. 
References:
- https://security-tracker.debian.org/tracker/CVE-2026-151128
- https://security-tracker.debian.org/tracker/CVE-2026-151129
- https://security-tracker.debian.org/tracker/source-package/expat
- https://security-tracker.debian.org/tracker/source-package/util-linux
- https://packages.debian.org/bookworm/libexpat1
- https://packages.debian.org/bookworm/util-linux

## Minimal CPython runtime
Bookworm's distro Python pulls sqlite3 and Kerberos libraries (through libnsl/TIRPC) that the visitor worker does not need. This variant compiles the official signed 3.13.18 source, disables optional SQLite, and excludes NIS (removed in Python 3.13). It uses system expat and OpenSSL with Debian updates. The GnuPG release key fingerprint and official tarball SHA256 are pinned, and SDK wheels are pinned to independently published PyPI SHA256 digests. The image retains real package metadata and Python release/license/wheel provenance, verifies absence of installed libraries and linked dependencies, performs offline SigV4/DynamoDB Stubber tests, and runs the original actual seven-process Raft/PUT/GET/DELETE smoke. OS scanning is only one layer of supply-chain review: review the retained source/wheel provenance and Python package inventory as well. No public deploy is authorized merely by successful smoke.
