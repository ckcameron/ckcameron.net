# Portfolio CI and static delivery

Every main push and pull request runs deterministic page/artwork generation,
public source package creation, Python unit tests and branch-aware coverage,
JavaScript terminal/bridge unit coverage, pinned Kagi backend tests and
branch-aware coverage, CloudFormation lint, shell syntax checks, and Chromium
smoke tests. Native Zsh boots in a local offline VM with the production
path-specific CSP. Desktop/mobile HUD, command handling, cat-gallery fallback,
inspect and sudo playback lifecycle are checked without live Kagi calls.

Coverage thresholds initially reflect measured offline baselines: site Python
65% combined statement/branch (measured 68%), backend 70% combined
statement/branch (measured 71%), JS terminal and bridge 65% lines, 70% branches,
80% functions (measured 67.33%, 71.92%, 81.05%). These scoped baselines are not
whole-infrastructure or guest kernel coverage. Reports include HTML and
Cobertura XML for Python, LCOV for JS, and browser-executed source-character
counts per viewport; the latter are coverage observations, not line coverage.
Artifacts on the Actions run include test reports, screenshots and validated
static content. Increase gates when additional coverage is added.

## Deployment bootstrap (operator only; no credentials in repository)

The deployment job requires all validation jobs to succeed and is restricted
to the exact repository and main branch, with an emergency stop: set repository Actions variable
`PORTFOLIO_DEPLOY_ENABLED=false` to disable publishing. PR jobs have no OIDC permission. Main releases
are serialized and no in-progress publish is canceled. The job assumes the
dedicated role `ckcameron-portfolio-github-deploy` in account 995122970269,
using short-lived GitHub OIDC credentials; no AWS key is stored.

The reviewed bootstrap template is [github-ci-role.yaml](../infrastructure/github-ci-role.yaml); only the operator deploys this stack. Do not create a second provider if one already exists.

Trust: provider `token.actions.githubusercontent.com`, audience
`sts.amazonaws.com`, exact immutable repository subject
`repo:ckcameron@25638002/ckcameron.net@1513667218:ref:refs/heads/main`.
Restrict the trust to this exact subject, not a repository wildcard; configure
maximum session duration of 3600 seconds. See GitHub's [OIDC subject reference](https://docs.github.com/en/actions/reference/security/oidc#immutable-subject-claims).
If token subject configuration differs, verify it before changing trust.
Never print or persist the token.

Role permissions: `s3:ListBucket` on both the versioned primary bucket
`ckcameron-portfolio-995122970269-us-west-2` and its replica
`ckcameron-portfolio-995122970269-us-east-2`; `s3:GetObject` on objects in both;
`s3:PutObject` only on primary root HTML, assets and
`downloads/portfolio-deployment.zip`. Explicitly deny writes to
`assets/cats/*`, `assets/media/*` and
`downloads/portfolio-zsh-corresponding-source.tar`. No deletes, IAM,
CloudFormation or backend deployment permissions. Grant
`cloudfront:CreateInvalidation` and `cloudfront:GetInvalidation` only on
distribution E31FG4P414IUMA. Do not grant access to other workload accounts.
The existing infrastructure and guest-runtime quota are managed outside CI.

Before publication the script validates account identity, downloads the existing
corresponding-source archive once, verifies pinned runtime and source SHA-256,
and verifies replication metadata. It removes the local archive before upload.
The artifact is restricted to static files; symlinks, unexpected files, owner
photos and media fail closed. S3 sync never deletes and never uploads the
protected archive or personal media. Versioned replication is verified before
CloudFront invalidation. The read-back gate compares each release object’s
local MD5 with single-part SSE-S3 ETags, lengths and replication state in both
buckets. The job waits for invalidation then checks SHA-256 of the actual HTTPS
homepage and terminal files on production www. Apex is advisory during the DNSSEC
registrar hold; it is reported as matching only when its HTTPS bytes match. Existing custom-domain, security,
source-archive, and visitor-demo resources are not modified.

If a guest-runtime update changes its source archive, publish and verify the
complete corresponding source separately before enabling the matching site
release. If deployment fails, examine reports and versioned objects before
retrying; never use a destructive sync or publish from an unvalidated PR.

The release manifest identifies the immutable corresponding-source TAR key containing the first 16 hexadecimal characters of its full SHA-256; CI reads and verifies this exact full archive in both regions, never writes it, and ignores any source TAR under downloads. Older archive paths remain hosted for the earlier guest release. IAM policy does not grant PutObject on any corresponding-source TAR.
