# High-availability deployment and DNS handoff

## Failure boundaries and regions

| Component | Region / failure domain | Recovery and scaling |
|---|---|---|
| Route 53 (optional staged migration) | Global authoritative DNS, us-east-1 signing key | A/AAAA CloudFront aliases; DNSSEC after reviewed manual NS/DS migration. |
| CloudFront | Global edge network, all edge locations | Managed, automatically scaling CDN; no persistent web servers or single-instance load balancer; Shield Standard L3/L4 mitigation. |
| AWS WAF / CloudFront ACM | us-east-1 control plane, worldwide enforcement | AWS IP reputation + known bad inputs, site rate limit 1,500 per IP/300s, demo 120 per IP/60s. Limits are approximate, not hard quota enforcement. |
| S3 primary | us-west-2, Standard storage across at least three AZs | Versioned, private, encrypted, auto-scaled object origin. |
| S3 backup | us-east-2, Standard storage across at least three AZs | Asynchronous same-account cross-region replication of new object versions; versioning and 365-day noncurrent retention. No replication of delete markers. |
| Kagi session API and broker | us-west-2 regional managed services | API/Lambda/DynamoDB scale by load within deliberate quotas; separate expiry control; no public task ingress. |
| Fargate sandbox | Two or three enabled standard AZ subnets in us-west-2 | Each session is an isolated single ephemeral task and can be lost; new sessions can be placed in other AZs. No claim that an individual session spans AZs or survives a task failure. |

The primary and replica buckets both use SSE-S3 encryption, bucket-owner-enforced ownership, versioning, full public-access blocking, and TLS-only policies giving just the specific CloudFront distribution read access. The edge origin group attempts the replica for static GET/HEAD requests on 500, 502, 503 and 504; it does not fail over 403/404 to resurrect removed or unauthorized content. The replica is eventually consistent with the primary and is not a synchronous second writer. Kagi requests are never replayed to the static origin or backed up as visitor content.

This protects against an AZ loss and offers a read-only fallback for regional static-origin failures. It is **not** a promise that every failure is masked. A regional API outage can interrupt Kagi sessions while static pages remain available; network loss must be handled by expiry and sweeping. Cross-region replication is asynchronous, without a fixed recovery point by default; no production recovery-time or recovery-point SLA is claimed without measurement. The replica is not a separate account or immutable air-gapped archive. A high-privilege administrator may still alter the infrastructure. Never post secrets to the demo.

## Provision in the isolated account

Use a short-lived IAM Identity Center or equivalent role in the workload account. The management account must be different. Site scripts do not change DNS. The separate optional [Route 53 migration stack](route53-migration.md) stages DNS records and signing without changing registrar delegation.

```sh
export PORTFOLIO_ACCOUNT_ID=YOUR_WORKLOAD_ID
export PORTFOLIO_MANAGEMENT_ACCOUNT_ID=YOUR_MANAGEMENT_ID
export PORTFOLIO_STACK=ckcameron-portfolio-preview
export PORTFOLIO_DOMAIN=ckcameron.net
infrastructure/deploy-site.sh
infrastructure/publish.sh
```

The order is: East 2 replica bucket, West 2 primary and replication role, edge distribution and WAF in East 1, separate regional OAC bucket-policy stacks, and publish. The backup administrator role is not reused as a site runtime role. For production, request ACM certificate and supply it after manual DNS validation:

```sh
infrastructure/request-certificate.sh
# Publish the printed CNAME validation records at your DNS provider.
# Reuse the exact emitted ARN, rather than requesting another certificate.
export PORTFOLIO_CERT_ARN=<validated-us-east-1-acm-arn>
export PORTFOLIO_ENVIRONMENT=production
infrastructure/deploy-site.sh
infrastructure/publish.sh
infrastructure/dns-records.sh
```

Only cut over after the distribution is Deployed, all primary object versions have replicated and their size and SSE-S3 upload ETag match the local content and replica, and the domain's exact ACM names are issued. The publisher checks each local file (all expected to fit single-part uploads) before invalidating edge caches. A replication timeout is a failed release gate; investigate backlog/permissions and repeat verification. For an existing source with objects created before replication was enabled, perform approved S3 Batch Replication or explicitly re-upload the intended public versions; do not assume S3 automatically copies old objects. All bucket versions are retained on stack deletion, so cleanup is an explicit review step.

The read-only DNS handoff prints a CloudFront hostname for `www` CNAME plus apex ALIAS, ANAME or flattened CNAME. Some DNS providers cannot flatten at the apex because ordinary DNS CNAME records conflict with other records there. **Do not copy a transient A or AAAA answer for a shared CloudFront distribution.** If your provider requires literal IP records, request CloudFront's dedicated, three-Anycast-IP apex list through CloudFront support and review its service terms and additional charges. It requires every edge location (already configured); attach the approved list via `PORTFOLIO_ANYCAST_LIST_ID`, using a dualstack list for the default IPv6 setting. If an IPv4-only list is approved, set `PORTFOLIO_IPV6=false` and do not publish AAAA records. The script then prints actual allocated A/AAAA values. No Anycast list will be requested or purchased without separate approval. Preserve existing NS, MX, TXT, DNSSEC and unrelated records; keep ACM validation CNAMEs for renewal. Never publish the backup bucket endpoint directly. Route 53 provides apex aliases compatible with DNSSEC; follow the [separate migration runbook](route53-migration.md) rather than weakening an existing signed zone.

## Security, capacity, and spend

AWS Shield Standard is automatic on CloudFront; the WAF adds layer-7 rate controls and managed filtering. WAF logs only blocked requests, with authorization/cookie/origin headers and query values redacted; sampled requests are disabled. CloudWatch Logs encrypts at rest; retention is 14 days. Security logs can still include source IP and URI; use least-privilege IAM and do not represent them as anonymous. The CloudWatch WAF alarm is visible in the console; connect an operator SNS destination after selecting the recipient. No client-visible analytics tracking code is introduced. Rate-based WAF rules are approximate; the regional API throttle and application quotas bound sandbox concurrency and starts. The preview must not receive private user payloads.

CloudFront and WAF use pay-as-you-go pricing in this template. As of Dec 2026 AWS lists a $5 monthly ACL fee, $1 per rule per month and $0.60 per million requests, excluding traffic/logs/storage/data replication; the standard AWS WAF pricing model is scheduled to change on Feb 1, 2027. Review current pricing before applying. Shield Advanced is intentionally not subscribed ($3,000/month with a one-year commitment plus usage). Anycast adds separate fees; its exact offer must be reviewed with AWS. S3 cross-region replication incurs requests, storage and regional transfer; no NAT gateway or always-running compute is needed by this design's static tier. The optional bounded Kagi tier adds regional API/WAF/Lambda/DynamoDB/ECS charges, plus logs, public IPv4 and stored image. Budget alerts are recommended; AWS Budgets is not a hard cap.

## Release acceptance checks

1. Verify account ID, Control Tower baseline status, region placement, private bucket public-access blocks, encryption/versioning and exact OAC policies in both regions.
2. Verify current version replication in both buckets with `infrastructure/verify-replica.sh`. Confirm object bytes and version restoration from replica; test a non-production origin outage or controlled origin-group failover without weakening public access.
3. Check deployed CloudFront distribution, WAF association and metrics. Use low-rate, authorized test traffic against your own test site to validate allowed and blocked inputs; do not generate a volumetric attack. Check regional throttling, global per-session quotas, no direct endpoint session creation without server-side origin token, and no disclosure of auth in WAF logs.
4. Test Kagi from two enabled AZ placements, forced worker loss, no-browser-exit event (network disconnect or browser killed), and interrupted task launch. Confirm expiry and server-side cleanup delete session data and stop compute before the slot is reused. Validate only actual operational claims from observed evidence.
5. Verify DNS after CK manually sets records. Run `infrastructure/verify-tls.sh` on apex and www using OpenSSL with ML-KEM support; test TLS 1.3 hybrid and classical fallback, require TLS 1.2 while rejecting TLS 1.0 and 1.1 at CloudFront, and run independent Qualys SSL Labs assessment. A+ and hybrid support remain targets until tested, not an end-to-end PQ certificate claim.
6. Run a small realistic load test using synthetic authorized traffic, review CloudFront/S3/CloudWatch metrics and costs, and check cache behavior; no hard throughput claim without a benchmark.

## Primary references

- [S3 durability and AZ redundancy](https://docs.aws.amazon.com/AmazonS3/latest/userguide/DataDurability.html)
- [S3 cross-region replication requirements](https://docs.aws.amazon.com/AmazonS3/latest/userguide/replication-requirements.html)
- [CloudFront origin failover](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/high_availability_origin_failover.html)
- [CloudFront dedicated Anycast addresses](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/request-static-ips.html)
- [WAF on CloudFront](https://docs.aws.amazon.com/waf/latest/developerguide/cloudfront-features.html)
- [Shield Standard/Advanced pricing](https://aws.amazon.com/shield/pricing/), [WAF pricing](https://aws.amazon.com/waf/pricing/), [2027 pricing change](https://aws.amazon.com/blogs/security/introducing-aws-waf-simplified-pricing/)
