# Disposable live Kagi visitor lab

**Live as of 27 December 2026**, after native build, security scan, TLS and end-to-end browser verification. This is the real remote-demo backend,
separate from the static portfolio. It is not a simulator or prerecorded
terminal transcript. Do not turn on the portfolio's live API until a real
container smoke, isolated-account deployment, TLS verification and cleanup
test have passed. The browser's optional practice mode remains explicitly
local and simulated.

## Architecture and isolation

```text
Browser (same origin; bearer capability in memory)
   │  HTTPS
CloudFront global edge + viewer WAF
   │  HTTPS; origin path /visitor; no caching; X-Demo-Origin header
Oregon (us-west-2), dedicated governed workload account
   │
Regional WAF ── Regional REST API Gateway (stage/route throttles)
   │
Broker Lambda (on-demand, 8 reserved concurrency)
   │  conditional regional DynamoDB mailbox + budget counters
   │  on demand, max 100 read / 50 write request units per second*
   └── ECS RunTask slots 0–3 ── Fargate selects an eligible AZ subnet
                              ├─ AZ A (required, /26)
                              ├─ AZ B (required, /26)
                              └─ AZ C (preferred, optional /26)
                              Each task: 7 loopback Kagi processes,
                              42 directory disks, no inbound ports
EventBridge (minute) → separate sweeper Lambda (reserved concurrency 1)
                         → ECS StopTask / STOPPED verification
*Best-effort throughputs and rate limits, not a total AWS spending cap.
```

Each task has 2 vCPU, 4 GiB memory, fresh ephemeral filesystem and NEW random
admission, metadata, per-node ML-DSA and TLS material. The image contains a
real planner-generated, validated 7-host × 6-disk CPU policy, not credentials.
The worker uses the pinned upstream
[Kagi commit](https://github.com/ckcameron/kagi-object-store/commit/b8fb4f80b402bfe36dc30b27957579fb7c04dc17)
configuration generator and disposable bootstrap. All seven APIs listen on
separate **loopback-only** ports inside the same task. It requires seven
agreeing voters, quorum four, the upstream modeled metadata-budget check,
and a real committed PUT/readback/delete/404 before marking ready. Startup
output reports actual stages, never configurations, passwords or keys.
The nine observed completion milestones are stored in exact order with
elapsed seconds, and retained across skipped polls. An accessible spinner
means that another observation is awaited. The meter counts verified
milestones, not percentage of time. Closing/expired sessions cannot publish
late stages. Reduced-motion disables spinner animation. The source SHA and
configured ECR digest provide immutable release provenance without exposing
credentials or claiming that the visitor is compiling the image.

### Source-to-container release

Operators run `infrastructure/demo/build.sh /new/output/directory`.
The script fetches and verifies the exact Kagi source revision, actually
builds the portable CPU-only release and visitor wrapper, runs a native
offline smoke, and packages the broker. Interactive output has five
color-annotated stages and a quiet-operation spinner; BuildKit's native
progress remains visible. Noninteractive or NO_COLOR operation is plain.
The generated local-provenance.json contains the real source SHA,
local image ID, broker checksum, UTC build completion and successful smoke.
A local image ID is not an ECR registry digest. The separate deployment
gate must verify the registry digest's scan before publication.
Visitors use the immutable reviewed release, not a new compilation.
Fargate deliberately has no privileged Docker runtime and browser Zsh
has no NIC. No visitor repository, build arguments or shell input reach
the release builder.

For upgrades, build a private child image from the verified digest with
only changed trusted worker/protocol/runtime source; run native smoke and
fresh ECR scan, package the compatible broker, and deploy the exact digest
and code key to the existing dedicated stack after approval. Old/new
worker/broker transitions retain the reservation/lease guards and legacy
text output. Publish the terminal changes only after server checks and
verify an actual one-session public round trip and teardown.

Sites/racks/disks are modeled; one task does **not** provide seven independent
physical fault domains. Regional API Gateway, Lambda, DynamoDB and the ECS
control plane are managed regional services; two or three distinct standard
AZ subnets give Fargate alternative placement for new sessions without
provisioning idle capacity. No guarantee of even spread or cross-AZ
replication: each visitor session is one Fargate task in a single AZ. If the
underlying task or AZ is lost, that session's data is lost. There is no
ECS-service desired count, automatic replacement or replay. On observed
STOPPED the sweeper closes the session and eventually releases the slot; a
visitor may explicitly start a new session subject to the existing quotas.
The portfolio's static/release artifact backup in us-east-2 is deliberately
separate; the live demo mailbox, credentials, user inputs, and temporary
objects are not copied to the backup region. There is no raw browser access to the native Kagi admin, S3, cluster membership mutation, filesystem, block or internal RPC interfaces.

Tasks have nonroot UID 10001, no added Linux capabilities, no SSH, no container
runtime socket, no mount of the website bucket, no load balancer or public
application listener. Task security group has **zero inbound rules**, but
outbound TCP/443 to the Internet is permitted for image pull, AWS APIs and
logging and public HTTPS object imports; it is not a destination-restricted firewall.
Only the bounded import command accepts a visitor URL. The worker rejects
non-public IPv4 DNS answers, credentials, query strings, fragments, explicit ports
and redirects, pins the public IP while verifying the original TLS hostname,
uses GET with fixed headers, and never returns remote response headers. All
DNS, TLS, header and response-body work is limited by a 10-second subprocess
deadline. No arbitrary shell argument, HTTP header or program is accepted;
trusted worker code is the application boundary. For stronger network isolation, private subnets
with ECR API/DKR, S3, DynamoDB and CloudWatch VPC endpoints (and tightly
restricted egress) are an alternative with recurring endpoint charges.
Each worker IAM role is restricted to `GetItem`/`UpdateItem` on its own fixed
mailbox key; the broker reserves slots and launches tasks in the dedicated
cluster. A separate, least-privileged sweeper releases expired or closed
slots after STOPPED, with no launch permission or origin credential. A task
has no AWS website/admin/data access. No task receives the browser token or CloudFront origin secret.

## Lifetime, limits and abuse handling

- Four concurrent reserved session slots; reuse only after an observed ECS
  STOPPED result, followed by a 30-second tombstone.
- 1,800 seconds (30 minutes) absolute wall-clock lease from reservation, 90-second inactivity
  lease, browser heartbeat every ~20 seconds; heartbeats never extend the
  absolute limit.
- Twenty-four launches per UTC day, counted before launch even if it fails.
  Twenty-four commands per session; at most one queued/running command.
- Keys match `demo/[A-Za-z0-9][A-Za-z0-9._-]{0,63}`; input value at most 512
  UTF-8 bytes, control characters rejected except line feed/tab. API body
  4 KiB maximum, output sanitized and bounded. Imports and downloads accept
  at most 2,048 raw bytes each and consume one of the 24 commands. A download
  offers an explicit Save button for opaque binary data. No arbitrary terminal strings.
- Closing/tab exit sends a best-effort authenticated close beacon. The worker
  has an **independent** two-second lease watchdog (fails closed on prolonged
  mailbox read failure) and essential container exit destroys the task's
  processes and disposable storage. A minute-scheduled independent sweeper
  also stops expired or closing ECS tasks, including pending launches, and
  observes STOPPED before slot reuse. Its reserved concurrency is isolated
  from the broker's eight concurrent invocations; a transient failure in one
  slot does not skip the others, and the first checked slot rotates. A stale
  expiry observation cannot close a lease renewed before the conditional
  close write. DynamoDB's eventual TTL is used **only**
  for old daily-budget counters, never as a resource cleanup mechanism.
- Ambiguous ECS launch is never automatically retried. The slot stays locked
  while the collector searches the exact unique `startedBy` value; if no
  definitive task or rejection can be established it stays quarantined until
  manual reconciliation. Never manually release one until checking the
  dedicated cluster for that session's task and confirming it is stopped.
- The Regional REST API stage throttles to 5 requests/second (burst 12),
  with 0.2 starts/second (burst 2) separately (four active sessions poll at roughly 1.6 requests/second; heartbeat adds 0.2). Lambda scales on demand up to
  eight broker invocations and one independent sweeper invocation; no paid
  provisioned concurrency. DynamoDB on-demand has configured maximum 100
  read and 50 write request units/second (best effort; quota/throughput is
  not a hard spending cap). This is deliberately bounded horizontal scaling
  appropriate for four visitor slots, not an unrestricted public hosting tier.
- The separate **regional WAF** on `/visitor` blocks missing or malformed
  `X-Demo-Origin` (32–128 URL-safe characters), request bodies over 4096 bytes
  and excessive source-IP traffic (1,800 requests per 300 seconds). It uses
  the actual source IP, not a spoofable forwarded header. This generous outer
  source limit accommodates shared CloudFront egress; stricter per-viewer
  limits at CloudFront remain separate. The regional rule checks only shape,
  never the actual secret. The broker still validates the real origin secret
  in constant time before using the mailbox; correctly shaped wrong secrets
  get 403. WAF request sampling and payload logging are disabled; metrics
  contain counts, not headers or request bodies. These are defense in depth,
  not a guarantee against arbitrary DDoS or billing abuse. An anonymous
  visitor can still exhaust the daily demo budget; the hard conditional
  launches/slots constrain admitted workloads, not every billable AWS request.
  See AWS [Regional WAF association](https://docs.aws.amazon.com/waf/latest/developerguide/waf-chapter.html),
  [rate-based rules](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based.html),
  [API Gateway throttling](https://docs.aws.amazon.com/apigateway/latest/developerguide/api-gateway-request-throttling.html)
  and [DynamoDB on-demand maximum throughput](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/on-demand-capacity-mode-max-throughput.html).
- Visitor text is transient: command payload cleared on completion, and output
  cleared on closure/expiry; no payloads or credentials in application logs,
  no persistent Kagi volume. Do not enter personal, confidential or valuable
  content. Under service outages cleanup can be delayed; no guarantee of
  instantaneous destruction upon tab close or zero residual service backups.
- Nominal maximum compute at 24 × 30 minutes is 12 task-hours/day (24 vCPU-hours,
  48 GiB-hours of RAM); image pull, termination latency and service failure
  can add time. Public IPv4, API, Lambda, DDB, ECR, CloudFront, logs, secrets,
  governance and other services can incur charges, including the regional
  WAF's recurring ACL/rule charges and per-request fees. The stack avoids a NAT
  gateway, ALB, idle ECS service, database server or fixed worker capacity.
  Review [Fargate pricing](https://aws.amazon.com/fargate/pricing/) and
  [API Gateway pricing](https://aws.amazon.com/api-gateway/pricing/),
  [WAF pricing](https://aws.amazon.com/waf/pricing/) and
  [DynamoDB pricing](https://aws.amazon.com/dynamodb/pricing/) in the chosen
  region before enabling. Configure spending alarms in the dedicated account.

## API contract

Same-origin `/api/demo` from the portfolio, never directly from browser to
execute-api. CloudFront injects the origin secret independently of user
values. Requests/responses use `application/json`, no-store; bearer tokens
are random 256-bit capabilities, stored only as hashes in the control plane.
Browser should keep the bearer in memory; no query strings, cookies or
localStorage. Do not retry an ambiguous launch or mutation automatically.

| Method / path | Body | Result |
| --- | --- | --- |
| GET /api/demo/health | — | 200: enabled, maxSeconds, idleSeconds, maxCommands, maxConcurrent |
| POST /api/demo/sessions | {} | 202: sessionId, token, state, expiresAt (Unix seconds), remainingCommands |
| GET /api/demo/sessions/{id} | Bearer | 200: sessionId, state, expiresAt, output, commandId/commandState when relevant, remainingCommands |
| POST /api/demo/sessions/{id}/commands | Bearer; command object | 202: commandId |
| POST /api/demo/sessions/{id}/heartbeat | Bearer; {} | 200: state, expiresAt |
| POST /api/demo/sessions/{id}/close | Bearer; {} or same-origin JSON {token} for close beacon | 202: state closing |

States are starting, ready, closing, closed, failed; command states are
queued, running, completed, failed. Errors return `{"error":"..."}`. 400
invalid input, 403 invalid origin/capability, 409 starting/in-flight,
410 unavailable/expired, 429 quota, 503 unavailable/uncertain.
Poll GET every 2–3 seconds. Only `ready` allows commands. Render output with
textContent, not HTML; show changed startup output while starting.

Allowlisted command objects:

```json
{"command":"status"}
{"command":"put","key":"demo/hello.txt","value":"Hello Kagi"}
{"command":"get","key":"demo/hello.txt"}
{"command":"import","key":"demo/public.bin","url":"https://public.example.com/file"}
{"command":"download","key":"demo/public.bin"}
{"command":"scrub","key":"demo/hello.txt"}
{"command":"repair","key":"demo/hello.txt"}
{"command":"delete","key":"demo/hello.txt"}
{"command":"smoke"}
```

These use actual native REST operations, not simulated data. Smoke checks
committed/applied progress, exact readback, download envelope and deletion. A repair updates
manifest placement; successful return is not proof of physical redundancy.
A command timeout is not proof a mutation failed. Read status/object state
before deciding to retry.

## TLS and cryptographic boundary

- API is Regional REST with strict endpoint access mode and
  `SecurityPolicy_TLS13_1_2_FIPS_PFS_PQ_2025_09` (official
  [policy matrix](https://docs.aws.amazon.com/apigateway/latest/developerguide/apigateway-security-policies-list.html)).
  This is FIPS/PFS-capable and hybrid-PQ-enabled; it permits TLS 1.2 fallback.
  AWS's TLS1.3-only policies do not carry the explicit PQ designation.
  CloudFront's custom-origin API accepts `TLSv1.2` as its highest configurable
  minimum; retain HTTPS-only and set `OriginSSLProtocols: [TLSv1.2]` (see
  [OriginSslProtocols API](https://docs.aws.amazon.com/cloudfront/latest/APIReference/API_OriginSslProtocols.html)).
  This does not downgrade the public viewer policy `TLSv1.2_2025`; compatible
  viewers can still negotiate TLS 1.3 hybrid PQ groups. Do not assert origin-hop
  hybrid PQ without direct evidence. On a live deployment test actual negotiated
  groups with a compatible client, e.g.
  `openssl s_client -connect HOST:443 -servername HOST -tls1_3 -groups X25519MLKEM768 -verify_return_error -brief`.
  Supported OpenSSL group syntax varies by version. An HTTP 403 without the
  origin secret is expected; the negotiated TLS group, not the HTTP status,
  is the transport observation.
- Kagi daemon config disables TLS1.2. Its pinned
  [TLS implementation](https://github.com/ckcameron/kagi-object-store/blob/b8fb4f80b402bfe36dc30b27957579fb7c04dc17/src/tls.rs)
  uses AWS-LC rustls with prefer-post-quantum and prefers X25519+ML-KEM-768.
  Each loopback request verifies the generated local CA and requires TLS1.3.
  Preference is not a mandatory PQ-only group; the Python/OpenSSL client
  may negotiate classical ECDHE. Demo TLS certificates are ECDSA P-256, not
  ML-DSA certificates; ML-DSA-87 node identities authenticate internal
  request envelopes. No handshake was measured here.
- S3 artifact storage, ECR, DynamoDB and Fargate ephemeral storage have
  symmetric at-rest encryption. The Kagi runtime receives fresh at-rest
  metadata keys; encrypted fragment paths are upstream implementation.
  Managed service link negotiation (SDK calls to DynamoDB and ECR, API
  Gateway/Lambda transport), certificate signatures and every TLS peer's
  support have not been verified PQ-only. Do **not** describe the design as
  fully or exclusively post-quantum. There is no live Qualys grade until an
  authorized deployment and external scan.

## Build locally, then optionally deploy to the dedicated account

Everything below is operator-run. Nothing here runs automatically on site
preview, and nothing should be deployed in the organization management or
Commonwealth account. First enroll the dedicated governed CKCameron.net
workload account; verify account identity and permissions. Do not enable the
public demo until you accept the costs, limitations and cleanup test results.

From repository root (Docker/Compose not required, only local Docker Engine
for this image; Git, Python 3 and internet access needed for build):

```sh
infrastructure/demo/build.sh ./demo-build
```

The script fetches the pinned Kagi revision, builds the real upstream portable
image on digest-pinned Debian Bookworm, builds the minimized signed CPython runtime, precomputes a validated plan, creates the worker image, then runs
its real offline smoke with no AWS credential or host mounts, and packages
`broker.zip` **only after** that smoke succeeds. It does not provision AWS.
For the ordinary full local container demo instead, clone the Kagi repository
and run `python3 scripts/kagi-demo --build-profile portable`; see
[upstream guide](https://github.com/ckcameron/kagi-object-store/tree/main/deploy/demo).

Create a raw-string random origin secret in AWS Secrets Manager, in the new
workload account and deployment region (not a JSON object; 32–128 URL-safe
characters). Share only its ARN, not the secret, with CloudFormation. The
regional broker stack resolves the primary secret in us-west-2. The portfolio
CloudFormation stack runs in us-east-1, and its dynamic reference must resolve a
secret **in us-east-1**; the us-west-2 ARN alone fails the distribution update.
Replicate the primary secret to us-east-1 with Secrets Manager (no overwrite;
regional managed KMS encryption) and wait for `InSync`. The exact same secret
value is replicated; never retrieve or copy its plaintext manually. This adds
one standard regional secret charge (see [Secrets Manager pricing](https://aws.amazon.com/secrets-manager/pricing/)).

```sh
# Explicitly authorized operator action; no force overwrite or plaintext output.
sh infrastructure/demo/replicate-origin-secret.sh DEDICATED_ACCOUNT_ID WEST_ORIGIN_SECRET_ARN
```

The helper emits only the east replica ARN. Use the **west primary ARN** for
`backend.yaml` and the **east replica ARN** for `site.yaml`. Deploy the optional private ECR/artifact and
backend stacks using:

```sh
# AWS CLI and Docker installed/configured for the *dedicated* account.
# This creates billable resources. Review template and use only if approved.
# Default deploy Region: Oregon (us-west-2).
infrastructure/demo/deploy.sh DEDICATED_ACCOUNT_ID \
  ./demo-build/broker.zip ORIGIN_SECRET_ARN
# Optional explicit Region override requires equivalent reviewed account, AZs,
# origin secret and artifacts in that Region. No automatic East2 failover.
```

This script verifies the configured AWS identity, rejects the management
account, uses a secret ARN in the same account/region, queries standard
available AZs (fails before creating a stack if fewer than two), selects up
to three distinct AZ names, uploads an immutable broker object, pushes the
smoke-tested image, pins it by digest, and creates
fresh stacks only. An existing stack name is an error, not permission to
overwrite it. The deployer's IAM must allow the CFN resources and resolve
the selected secret. Alternatively create `artifacts.yaml`, upload the same
broker ZIP and image, and deploy `backend.yaml` directly; or use the
[Terraform wrapper](../infrastructure/demo/terraform/main.tf) for that same
backend CloudFormation stack. Terraform also defaults to us-west-2,
discovers two or three available standard AZs, and fails if only one is
available. Direct CloudFormation deployment requires two distinct standard
AZ names in `AvailabilityZoneA` and `AvailabilityZoneB`, plus an optional
distinct `AvailabilityZoneC` (empty if no third). Verify availability in the
target account using `aws ec2 describe-availability-zones --region us-west-2
--filters Name=state,Values=available Name=zone-type,Values=availability-zone`.
Do not use both Terraform and the deploy script
to own the same stack. Protect Terraform state; it stores configuration/ARNs
rather than the raw token. The artifact stack retains its S3/ECR contents
when deleted; review/remove explicitly when no longer needed.

Backend outputs `DemoApiDomainName` and `DemoApiOriginPath` (always
`/visitor`), `EligibleAvailabilityZones` and `RegionalApiWebAclArn`. Verify
that expected eligible subnets and WAF association exist before activating
the live route. Use the origin domain plus stage origin path and the **us-east-1
replica ARN** as `DemoOriginSecretArn` in the portfolio site stack. The regional
backend parameter continues to use the primary us-west-2 ARN. The distribution
must preserve the viewer Authorization and Content-Type headers, suppress
viewer Host, configure zero cache TTL, and overwrite X-Demo-Origin via its
private custom header. Do not send browser requests directly to execute-api.
Rotate the primary raw origin token, wait for replica synchronization, and
coordinate updates to both stacks; dynamic references do not refresh just
because a Secrets Manager value changes. Do not delete the primary or replica
while either stack still resolves it.

Before enabling: verify API health through CloudFront; reject direct
origin requests with missing, malformed and correctly shaped incorrect
secrets; confirm the WAF permits valid heartbeat and command bodies; start
four sessions, observe a 429 on the
fifth, test token mismatch, real status/PUT/GET/scrub/repair/delete, close
and observe ECS STOPPED, close a tab without beacon and observe idle cleanup,
verify absolute deadline despite continuous heartbeat, inspect slot reuse,
terminate one dedicated visitor task and observe closure (no replacement,
no reuse until STOPPED and 30-second tombstone), verify two or three eligible
AZ subnets and the task's selected AZ, and validate TLS at the public edge
and API origin. Test no user content or
keys in logs. Disable live routing first for teardown, wait for all four possible
demo tasks to stop (inspect only this dedicated cluster), then remove the
demo backend stack; preserve or separately clean retained artifacts.

## Local validation evidence

22 Python tests passed using Moto's in-memory DynamoDB API semantics,
including both Lambda entry points, real conditional update expressions,
slot limits, daily budget, idle/hard expiry, close beacon, stale heartbeat
race, missing/STOPPED task reconciliation with fake ECS, origin and token
validation, worker mailbox claim/finish and fail-closed watchdog, input
restrictions, loopback configuration adapted from the exact pinned Kagi
source, template isolation and WAF structure, and simulated AWS CLI AZ
selection through the real `deploy.sh` entry point. CloudFormation lint
(1.64.0) passed on both templates in us-west-2; both shell scripts pass
`sh -n`. These tests use simulated ECS and worker operations; they are not
proof of a running AWS deployment. The current validation environment does
not have Docker/Podman; the real image build and native offline smoke remain
the **required predeployment gate**. Terraform 1.10.5 format/HCL parsing and
provider initialization (signed AWS provider 6.75.0) passed. Full
`terraform validate` could not start the provider's local Unix RPC socket
in this environment (`operation not permitted`); repeat validation on the
operator's host before deployment. No AWS resource was created; live TLS
validation remains untested.

The terminal includes an explicitly labeled, collapsible educational build walkthrough beside the actual startup journal. Its four explanatory source/compile/validate/publish stages are simulated; no source checkout, compile, image scan or new image is triggered for the visitor. When available the separately displayed source commit and image digest are the actual cached release identity, not simulated values. The walkthrough is informational and neither delays nor advances actual session readiness. Visitors can collapse it and reduced-motion preferences disable the illustration animation.

The [native node-view backend foundation](node-view-boundary.md) defines strict viewer projections and task-private `/opt/kagi-demo` state with `/demo` compatibility symlink. The terminal now has seven session-private inline and new-browser-tab viewer links (normal HTTPS, no public node ports); each reads one of five bounded native views through the existing shared command mailbox. The original full upstream admin UI is not exposed.

## Visitor CLI and sample objects

Run `kagi-tools` for the executable visitor suite and `kagi-tools upstream` or `kagi-tools source kagi-config` for the complete pinned CLI source inventory. The upstream host/build/admin binaries are not compiled in this offline 32-bit guest. After `kagi-demo up` and verified readiness, `kagi-sample list` prints sizes and SHA-256 digests for 64-, 256-, 512-, 1024- and 2048-byte objects in `/opt/kagi/samples` and the demo directory. `kagi-sample put sample-1024.txt` imports the byte-identical public copy, not local edits. Retrieve with `kagi-get demo/sample-1024.txt` or `kagi-download demo/sample-1024.txt`; remove with `kagi-delete demo/sample-1024.txt`. Remote operations remain browser-confirmed, broker-validated and consume the existing budget. Separate node-view tabs receive only generation-scoped read-only data via exact same-origin registered-window messaging. No token, session ID or private node port is exposed; mobile background suspension may require switching to the original terminal.


## Human verification, restart, and local alternatives

The existing CloudFront WAF ACL protects the dedicated top-level verification
document, `/assets/kagi-verify.html`, and every admission request to
`/api/demo/sessions` with a managed CAPTCHA rule. The HTML navigation lets WAF
issue its own same-origin verification cookie; the terminal itself never reads
or copies the token. Admission requests without valid CAPTCHA verification
return HTTP 405 before reaching the broker. The origin secret still prevents
direct bypass of the public distribution. A scoped rule limits the combined
verification/admission route requests to ten per five minutes per IP; existing
regional and broker limits remain in force. CAPTCHA and rate controls mitigate
automated use, not a guarantee against determined human-solving services.

Existing active sessions keep their normal bearer-token command and heartbeat
routes, and the 30-minute maximum, 90-second idle lease, 24-command allowance,
four concurrent sessions and 24 daily launches remain unchanged. Restart first
checks WAF verification without closing the current cluster if the check fails,
then requests closure and performs a single separate admission. It discards
demo objects, never automatically retries ambiguous or rate-limited requests,
and consumes existing capacity/daily budget.

Deploy the updated scoped edge ACL before announcing human verification as live.
This does not require provisioning a new ACL, compute image, or database. In the
dedicated portfolio account, preview the CloudFormation change set for the
existing site stack; only the edge ACL and redacted logging configuration should
change. After deployment, test both custom hostnames using a fresh browser or a
no-cookie HTTP client: GET the verification document (HTML Accept) and POST
an intentionally invalid JSON body to the admission route (the broker would
reject the body even if the edge rule were absent). Both should return CAPTCHA
HTTP 405; health and existing session routes should remain available. Do not
solve a puzzle or launch a paid cluster during an unauthenticated probe.
Through Jan 31, 2027, the published AWS pay-as-you-go list price is $1/month
per extra rule and $0.40 per 1,000 CAPTCHA attempts; CloudFront billing plans
may differ. See https://aws.amazon.com/waf/pricing/ for current fees.

The browser launch output links to `assets/kagi-local-demo.sh` as an alternative
to using the hosted demo. It fetches the v0.0.2 tag's exact commit
`be0a412b4f8c5b033594da42cd8551f1e248b2cc`, builds the upstream portable CPU
profile, and starts the upstream seven-container directory-backed local demo.
Requires Git, Python 3.9+, curl with AWS SigV4 capability, and a local Docker
Compose v2 or Podman engine; no AWS provisioning or remote Docker endpoint.
Run `sh kagi-local-demo.sh up`, then `status`, `smoke`, or `down`. The
first build requires Internet access and adequate disk/memory. If the source
fetch fails, rerun `up`; an incomplete download is not published as the
checkout. Existing source and cluster state are not removed. For an incomplete
checkout left by an earlier launcher, move the source directory aside before
retrying. The upstream launcher binds the console ports to loopback and creates
fresh local credentials.
Production administration should be restricted to private, authenticated
management networks, not exposed as public Internet links.

### Standard native curl in the browser guest

After `kagi-demo up` reaches READY, use the genuine Alpine curl executable:

```sh
curl --unix-socket "$KAGI_SOCKET" "$KAGI_URL/v1/raft/status"
curl --unix-socket "$KAGI_SOCKET" -X PUT --data-binary 'Hello Kagi' "$KAGI_URL/v1/object/demo/hello"
curl --unix-socket "$KAGI_SOCKET" "$KAGI_URL/v1/object/demo/hello"
curl --unix-socket "$KAGI_SOCKET" -T /opt/kagi/samples/sample-1024.txt "$KAGI_URL/v1/object/demo/example"
curl --unix-socket "$KAGI_SOCKET" -o /tmp/example "$KAGI_URL/v1/object/demo/example"
curl --unix-socket "$KAGI_SOCKET" -X DELETE "$KAGI_URL/v1/object/demo/hello"
```

The local Unix socket is a narrow HTTP facade, not a general network proxy.
The second UART transports only bounded, independently validated request and
response frames. Every remote operation requires a trusted browser-button
click and uses the existing session's single-command mailbox, lease and
command budget; the actual native Kagi operation is performed by the existing
worker. No visitor token, private port, NIC, arbitrary destination or
unrestricted request headers enter this guest interface. GET returns exact
object bytes up to 2048 bytes; PUT accepts at most 512 UTF-8 bytes or one of
the five exact published samples (verified by SHA-256 before import). The
facade returns bounded worker results and status codes, not raw node headers.
Timeouts are never automatically retried. See `man kagi-curl`.
