# ckcameron.net · CK Cameron's portfolio

[![Portfolio validation and delivery](https://github.com/ckcameron/ckcameron.net/actions/workflows/check.yml/badge.svg)](https://github.com/ckcameron/ckcameron.net/actions/workflows/check.yml) [![CodeQL](https://github.com/ckcameron/ckcameron.net/actions/workflows/codeql.yml/badge.svg)](https://github.com/ckcameron/ckcameron.net/actions/workflows/codeql.yml)

**[Open the portfolio](https://ckcameron.net/)** · **[Documentation index](docs/README.md)** · **[Public source and licenses](https://ckcameron.net/assets/zsh/SOURCES.html)**

An accessible six-face 3D portfolio: default CK Cameron profile, Development, Career, Activism and volunteering, Personal, and Services Offered. The CK Cameron face auto-starts the genuine local Zsh; CommonWealth Collective is within Activism. Content includes career and individual job panels, independent software, open-source and community advocacy, accomplishments, leadership, PSU education, skills and languages, personal values, illustrated interests, and public activity/calendar. Ten detailed, linked case studies describe CK’s personally led scientific storage, global transportation, enterprise migration and robotics work; organization names and marks are for identification, not endorsement.

## Contents

- [Repository map](#repository-map)
- [Local development](#local-development)
- [AWS architecture](#aws-architecture)
- [Interactive terminal and visual architecture](#interactive-terminal-and-visual-architecture)
- [Terminal privacy and local media](#terminal-privacy-and-local-media)
- [Transport security and quantum readiness](#transport-security-and-quantum-readiness)
- [Localized portfolio](#localized-portfolio)
- [Real browser-local Zsh](#real-browser-local-zsh)
- [Copyright and third-party licenses](#copyright-and-third-party-licenses)
- [Continuous validation and delivery](#continuous-validation-and-delivery)
- [Development in the local browser guest](#development-in-the-local-browser-guest)
- [Public shortcuts](#public-shortcuts)

## Repository map

| Area | Source of truth | Published entry |
|---|---|---|
| Portfolio identity and careers | [profile.json](data/profile.json), [resume manifest](data/resumes.json) | [Home](https://ckcameron.net/), [Career](https://ckcameron.net/career.html), [résumés](https://ckcameron.net/resume) |
| Development and repositories | [profile data](data/profile.json), [pinned guest repository list](scripts/zsh/repositories.json) | [Development](https://ckcameron.net/software.html), [Kagi demo](https://ckcameron.net/software-kagi-demo.html) |
| Public pages and native directory tree | [site builder](scripts/build_site.py), [guest content builder](scripts/guest_site_content.py) | [Activism](https://ckcameron.net/advocacy.html), [Personal](https://ckcameron.net/about.html), [Services](https://ckcameron.net/services.html) |
| Runtime and shell | [browser assets](site/assets/zsh/), [native assembly](scripts/build_zsh_guest.py) | [Browser guest](docs/browser-zsh.md), [source notices](https://ckcameron.net/assets/zsh/SOURCES.html) |
| Infrastructure | [CloudFormation](infrastructure/site.yaml), [Terraform](infrastructure/terraform/), [demo templates](infrastructure/demo/) | [Deployment architecture](docs/ha-deployment.md), [remote demo](docs/demo-backend.md) |
| Validation and releases | [workflow](.github/workflows/check.yml), [tests](tests/) | [CI/CD and coverage](docs/ci-cd.md) |

## Local development

Requires Python 3.12 or newer for the build and feed collector. The static builder and public feed collector have no application framework, database, browser tokens or analytics dependency. The full regression suite additionally uses the pinned Python PDF verifier, coverage tools, Node and Playwright described in [CI/CD](docs/ci-cd.md).

```sh
python3 scripts/refresh_activity.py  # public endpoints only; retains stale status on failure
python3 scripts/make_interest_art.py
python3 scripts/build_site.py
python3 -m pip install PyMuPDF==1.26.6
python3 scripts/package_deployment.py
python3 -m unittest discover -s tests -v
python3 tests/ci_browser_server.py --port 8080
```

Edit `data/profile.json` for biography and projects and `data/public-sources.json` for explicitly public feed/calendar sources. The CK Cameron overview links to the personal public calendar and Blog, which includes site announcements and verified public Substack posts. The Substack connector reads RSS/Atom. Personal calendar entries require a curated, deliberately public export; no private calendar or authenticated social feed is scraped. Status labels show when a source cannot be reached or is unconfigured. Patreon is the exact public URL self-linked on CK’s GitHub profile; Discord is the owner-supplied handle ckcameron, not an invented invite URL. No full public event details or third-party scripts are embedded. Four owner-approved public role-focused resume PDFs are linked on the Career face; the delivery pipeline verifies their exact hashes, MIME type and published HTTPS bytes.

The main-only validation and delivery workflow refreshes these public feeds every six hours and on manual dispatch. It checks the tracked snapshot deterministically before refreshing, rebuilds and validates the refreshed pages, and passes them through the existing scoped OIDC, immutable guest-source, replication and live publication checks. Failed ordinary feeds retain the checked-in last public snapshot and display an unavailable status; unverified or unavailable personal calendar feeds do not publish stale events. Calendar requires explicit public URLs, not private feed credentials.

The generated `site/` directory is the only deployable artifact. All logo sources are recorded in `data/brands.json` and credited on the site. Organization names always accompany marks; where a verified suitable mark is unavailable or usage is explicitly restricted, the name remains text-only. Selected unchanged Simple Icons artwork is from release 16.42.0 and uses its CC0 notice; no trademark rights are granted. The profile portrait is the existing public GitHub avatar; interest illustrations are original SVG assets. Logo use is nominative only, not a claim of endorsement.

## AWS architecture

![Architecture diagram: browser-local Zsh and the separately authenticated regional Kagi demo, with CloudFront and replicated S3 origins](docs/portfolio-architecture.svg)

[Read the architectural boundaries and delivery sequence](docs/architecture-overview.md).

The dedicated Control Tower workload account for ckcameron.net is the only authorized deployment target; do not deploy in the AWS Organizations management account or CommonWealth accounts. The default architecture is a private, encrypted, versioned S3 Standard primary in us-west-2 with a cross-region replica in us-east-2; CloudFront global edge caching and automatic scaling, Shield Standard, WAF, OAC, security headers and HTTPS. CloudFront read-only origin failover is explicit; the static tier requires no database, NAT gateway, EC2 or always-running service. An initial CloudFront preview can use its default HTTPS domain, without altering public DNS. ACM in us-east-1 must cover owned apex and WWW before custom aliases are activated.

`infrastructure/site.yaml` is the proposed global edge CloudFormation template; `infrastructure/storage.yaml` and `storage-policy.yaml` provision regional primary/backup buckets with restricted policies. `infrastructure/publish.sh` refuses the management account and any account not explicitly matching `PORTFOLIO_ACCOUNT_ID`. Deploy only after validating the template, confirming the dedicated account ID and current DNS domain control, reviewing the site and change set. For source-driven refreshes the scheduled Actions workflow builds a fresh, test-validated static artifact; activate a narrowly scoped GitHub-to-AWS OIDC deployment role in the dedicated account only after that account and public deployment are approved. No static AWS access keys in GitHub.

Public profile fields are self-reported and based on CK’s current CV and supplied biography; only explicitly approved public contact information and descriptions are included, not private contact records or operational activism details. No client names are invented. The site and gated demo are deployed in the dedicated account.

## Interactive terminal and visual architecture

The entire portfolio uses six rotating content-bearing cube faces, led by the real Zsh home face, with Development, Career, Activism, Personal and Services Offered as the other five faces; the public personal calendar is a CK Cameron subfolder. See [HUD layout and browser checks](docs/hud-redesign.md).

The redesigned black-glass cyberpunk UI uses an original WebGL ASCII glyph shader (procedural wave, ring and noise fields), electric-blue framing, chartreuse/lime status accents, hot pink and neon purple. It respects reduced-motion settings, pauses rendering while hidden; the content works without WebGL. The visual reference is [AzamSEC's cyberpunk 3D portfolio](https://ko-fi.com/s/6da7b7d78a); this implementation is original.

The console is a real, browser-local Zsh guest with allowlisted browser helpers, navigable site shortcuts, native shell utilities and undisclosed easter eggs. It has no pseudo-terminal mode or fallback. `architecture` opens this repository architecture section; `deploy` opens deployment downloads. No visitor input is evaluated as arbitrary JavaScript or a server shell. The explicit Kagi simulation command runs a labeled browser-only cluster model inside the real Zsh session; it is not a simulated shell. The live Kagi session uses separately verified demo infrastructure and reuses an immutable source-built image. Startup shows actual observed milestone counts, elapsed seconds and pinned source/image identity. See [native visitor backend](docs/demo-backend.md). The real shell can use `kagi import demo/key https://public-host/path` and `kagi download demo/key` against the bounded visitor demo, with 2,048-byte objects, 10-second public HTTPS import deadlines, DNS pinning, TLS hostname validation, no redirects or credentials, and explicit binary saves. The simulation cannot import remote content. The CloudFront demo route is optional, uncached, and forwards bearer auth only to the broker; no user command is executed by the portfolio itself.

**Deployment and DNS:** [High-availability, failover, and manual DNS handoff](docs/ha-deployment.md) documents both regions, failure boundaries and live release gates. The scripts request a domain certificate and print validation records; once validated and deployed, `dns-records.sh` emits the authoritative endpoint and optional pre-approved Anycast IPs. Registrar delegation, paid static IP allocation and Shield Advanced subscription are never automatic. The optional [Route 53 DNSSEC migration stack](docs/route53-migration.md) stages apex and www aliases, encrypted DNS query logs, and a domain-local signing key; import and verify all existing records before manual NS/DS cutover. Static source bytes and replicated versions must be verified before cache invalidation. The demo API is regional and bounded, not a globally replicated stateful cluster.

For the public source bundle run `python3 scripts/package_deployment.py` after the build. It includes public site source, documentation, templates, scripts, and Terraform wrappers, and excludes local/cloud credentials, private state, Git metadata and recursive downloads. Preview locally using `python3 -m http.server --directory site 8080`. Deploy the static site with `infrastructure/deploy-site.sh` or `infrastructure/terraform/` (choose one ownership mechanism), followed by `infrastructure/publish.sh`. Supply the isolated workload account as well as the distinct management account ID; use `standalone` only for an actually standalone account. For demo activation, supply the broker's regional API hostname and the us-east-1 replica ARN of the shared regional Secrets Manager token. The broker retains its us-west-2 primary ARN; see [regional replica setup](docs/demo-backend.md). Do not expose or commit the token.

The original GitHub avatar is byte-for-byte the public portrait published by CK's GitHub account. The native profile output links the newer public OpenPGP key, displaying its verified primary GnuPG keygrip abbreviation; the accessible profile includes the full keygrip and fingerprint (fingerprint `3C5F BE3E 7F15 33A2 7CB1 7F57 41D8 C56C 1253 C7CB`), exported from the account's public key listing and labeled with its expiration; no private keys are used.

## Terminal privacy and local media

Browser helpers invoke network requests only after explicit visitor action. See the site's privacy notice for details of optional, non-tracking browser actions; no port probing, covert location request or automatic diagnostic collection occurs.

`sudo` is an automatic in-terminal playback of the operator-supplied local clip, not a privileged command or confirmation dialog. If autoplay audio is blocked, playback retries muted and offers Unmute; if the clip is unavailable, the original silent CRT/pixel gag appears. Dismiss it with Close, Escape or a tap outside to stop and reset playback. The source archive intentionally excludes the clip; provide your own authorized MP4 under site/assets/media/sudo-prank.mp4. The system’s reduced-motion preference disables the fallback animation. See the local media handling documentation.

## Transport security and quantum readiness

The custom-domain deployment uses CloudFront `TLSv1.2_2025` (TLS 1.2 and 1.3), an ACM certificate with the exact apex and WWW names, HTTPS-only demo routing, and a full year of HSTS. CloudFront supports the hybrid `X25519MLKEM768` and `SecP256r1MLKEM768` key exchanges on compatible viewers. TLS 1.2 clients use classical key exchange; classical TLS 1.3 clients may also negotiate a classical key exchange, and CloudFront/ACM public certificates are not asserted to be post-quantum signatures. AWS's default CloudFront certificate forces an older minimum policy, so it is only a static preview option: the template will reject production or any enabled demo without an owned-domain certificate. The S3 OAC path uses HTTPS and SigV4, encrypted AES-256 at rest. The CloudFront custom-origin API is HTTPS-only with TLS 1.2 as its highest accepted configurable minimum. The regional API supports TLS 1.2 and TLS 1.3 under its named FIPS/PFS/PQ policy. AWS managed service link-level hybrid negotiation must be independently verified wherever available. The Kagi loopback TLS path and public OpenPGP key have their own algorithms; no end-to-end PQ claim is made without handshake evidence. AES-256 at rest is not the same thing as a post-quantum public-key exchange.

After deployment, use `infrastructure/verify-tls.sh your-owned-domain` from a machine with OpenSSL hybrid group support to require a successful, certificate-validated TLS 1.3 ML-KEM hybrid handshake, require TLS 1.2 compatibility, reject TLS 1.0 and 1.1, and check HSTS/security headers. Then independently run [Qualys SSL Labs](https://www.ssllabs.com/ssltest/) against both owned public hostnames and inspect the result. The goal is grade A+; no grade can be claimed until scanning the actual deployed host. HSTS preload and `includeSubDomains` remain off by default until the apex delegation and all public/internal subdomains have been audited. See [transport security and staged preload](docs/transport-security.md) for SNI, HTTP/3, managed resumption, OCSP and early-data limits.

References: [CloudFront security policies and quantum-safe key exchanges](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/secure-connections-supported-viewer-protocols-ciphers.html), [CloudFront origin encryption](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/RequestAndResponseBehaviorCustomOrigin.html), [AWS PQ confidentiality status](https://aws.amazon.com/security/post-quantum-cryptography/aws-pq-readiness-confidentiality/), [SSL Labs rating guide](https://github.com/ssllabs/research/wiki/SSL-Server-Rating-Guide).

The demo stack's regional REST API selects the documented `SecurityPolicy_TLS13_1_2_FIPS_PFS_PQ_2025_09`, with CloudFront-to-API HTTPS-only and its highest accepted configured minimum TLS 1.2. This is not an end-to-end PQ assertion. AWS does not currently expose a regional policy that both mandates TLS 1.3 and selects the named PQ/PFS configuration; the underlying managed endpoint still has its documented TLS 1.2 compatibility fallback. The independent published test must confirm actual hybrid key establishment where observable. Do not upload confidential material to an experimental visitor session.

Validation CI runs the Python site checks, Node terminal tests, CloudFormation lints, and isolated backend tests (Moto DynamoDB and a fake ECS service plus real pinned upstream configuration generation). The manually triggered `real Kagi visitor container smoke` workflow is a separate real-image build and seven-process loopback quorum/object round trip; it must pass before cloud enablement. Neither a mocked test nor a terminal display alone proves that the OCI image works.

### Localized portfolio

Language links in the footer offer English, German, Japanese and Spanish public copies. Automatic translations are precomputed locally; no visitor text or requests go to a translation provider. The native Zsh guest reads localized portfolio prose with the original commands, paths, URLs and identities unchanged. See [the browser guest documentation](docs/browser-zsh.md) for exact pinned translation models and regeneration.

### Real browser-local Zsh

The console automatically boots genuine Zsh 5.9 with Oh My Zsh, Powerlevel10k, fast-syntax-highlighting, autosuggestions and history substring search in an offline ephemeral Alpine Linux VM. [Guest architecture, tests and corresponding-source release](docs/browser-zsh.md). No visitor shell runs on AWS.

The `cats` helper shows Ayka and The Cattywampas; legacy hidden SVG aliases remain compatible in the native guest. The five operator-supplied sanitized JPEGs are deployed separately, excluded from the public code archive; see [browser Zsh](docs/browser-zsh.md).

## Copyright and third-party licenses

Copyright © 2026 CK Cameron / CK Cameron Media, LLC. All rights reserved for
the original portfolio code, documentation, design and original contents.
See [LICENSE](LICENSE). Independently licensed components retain their existing
licenses and notices; this reservation does not restrict their license rights.
The browser guest's [complete corresponding source](https://ckcameron.net/assets/zsh/SOURCES.html)
is hosted separately; its expected SHA-256 and size are recorded in
[the source archive manifest](site/assets/zsh/source-archive.json).
Operator-supplied video and cat photographs are deliberately not committed.

## Continuous validation and delivery

[CI/CD and coverage](docs/ci-cd.md) describes coverage gates, reports, browser
regression tests, and the restricted OIDC static deployment. Delivery requires the operator-provisioned exact role and passing main checks;
set repository variable PORTFOLIO_DEPLOY_ENABLED=false to pause delivery. Personal media and corresponding-source archive are preserved.

The native terminal takes desktop keyboard focus when the CK Cameron face boots and no other page control has focus. Click or tap terminal output or the **Type** key to activate the actual serial keyboard; a highlighted terminal indicates active focus. On touch devices use Type to bring up the on-screen keyboard. Shift+Esc releases focus; native Tab and arrows remain Zsh editing commands.

The local browser shell includes five genuine, revision-pinned public Git worktrees under `/home/ckguest/repos` (`~/repos`, with individual home symlink shortcuts); large projects are explicitly sparse. See [browser guest details](docs/browser-zsh.md#pinned-public-source-checkouts). No remote network is exposed.

The CK Cameron landing face is now the genuine Zsh terminal. Native startup output presents the public profile and dated snapshot; `clear` / Ctrl-L redraw the current site directory without restarting the VM. The native non-root user is `ckguest` with home `/home/ckguest`. Six actual home folders match the six visible navigation tabs. Enter `cd ~` for an overview, then use cat HELP.txt or cat README.txt in a page directory. CommonWealth Collective remains within Activism. See the [native site navigation](docs/browser-zsh.md#native-site-navigation) instructions.

### Development in the local browser guest

`cd /home/ckguest/Development` prints engineering interests, languages, owner-reported cloud provider skills and GitHub; the Kagi demo subdirectory contains the featured Kagi overview and launch instructions. Each selected public project is a direct child containing its authoritative GitHub link. Actual pinned source worktrees remain under `~/repos` and home shortcuts; repository architecture, diagrams, templates and project media stay in their own repositories. The `architecture` command links directly to this GitHub README and `deploy` links to the public portfolio source/IaC bundle. The native mandoc tool displays actual upstream Kagi manuals using `man kagi-config`, `man kagi-run` and the portfolio's `man kagi` and `man kagi-demo`. `kagi-demo up`, `kagi-demo status`, and `kagi-demo down` are a fixed-action launcher under `/opt/kagi`; the browser mediates separately hosted remote operations and requires confirmation. It does not run a storage daemon or expose credentials in the offline guest.

Safari/WebKit worker startup policy and the real WebKit regression are documented in [WebKit compatibility](docs/webkit-compatibility.md).

The Career page publishes four role-focused PDF résumés. Their exact checksum manifest, deterministic vector-preserving correction and verification procedure are documented in [public résumé assets](docs/resume-assets.md).

## Public shortcuts

Fixed HTTPS shortcuts `/github`, `/linkedin`, `/resume`, `/pubkey`, `/patreon`, and `/<public-repository-name>` (with an optional trailing slash) redirect at CloudFront to the verified [GitHub](https://github.com/ckcameron), [LinkedIn](https://www.linkedin.com/in/ckcameron) and public repository URLs; `/resume` opens the native Career / Tailored resumes page, `/pubkey` downloads the hosted public OpenPGP key, and `/patreon` redirects to the verified Patreon profile. The explicit allowlist reflects the owner’s public GitHub listing; it does not disclose private repositories, concatenate viewer input, or forward query parameters. The Terraform wrapper deploys the same CloudFormation template.

### Native Kagi visitor administration

The seven per-session native Kagi administration tabs use the public demo-only
`admin/admin` fixture behind the existing visitor authentication and lease.
See [native administration usage, limits and release gates](docs/kagi-admin-demo.md).
