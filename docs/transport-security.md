# Viewer HTTPS, TLS and staged HSTS preload

The owned custom-domain CloudFront distribution uses SNI-only custom
certificate support, `TLSv1.2_2025`, HTTP/2 and HTTP/3. This allows TLS 1.2
compatibility with modern CloudFront cipher suites and TLS 1.3 including
hybrid ML-KEM groups for compatible clients. TLS 1.2 is not post-quantum.
The origin TLS policy and certificate remain unchanged. HTTP on the default
site behavior redirects to HTTPS; sensitive demo/inspect and worker paths
are HTTPS-only. SNI-only requires the TLS client to identify the custom
certificate hostname; a client without SNI may receive a CloudFront default
certificate or fail its handshake. It does not mean every IP-level connection
or independent HTTP Host is rejected; CloudFront has its own routing and
domain-fronting protection. Do not add blanket Host filters that break aliases.

## Preload readiness is deliberately staged

The existing production header is `max-age=31536000` for each HTTPS host.
Apex DNS currently awaits the registrar cutover; the production entry point
is www. Preload cannot be safely enabled while the apex does not have valid
HTTPS, or while legacy/internal subdomain names remain unaudited. Public DNS
records alone are not proof that every internal or nested hostname has valid
HTTPS. Current migration inventory includes cv, dc1, dc2, ha, kerberos2, uchi
and service validation records; distinguish HTTPS websites from email/service
names and test any browser-accessible endpoints. Inventory private split-horizon
DNS and verify owner approval before proceeding.

`HstsMode` in CloudFormation, `hsts_mode` in Terraform, and
`PORTFOLIO_HSTS_MODE` in the manual deployment script default to
`host-only`. After apex and all subdomains pass the audit, advance only with
operator approval: `subdomains-5m`, then `subdomains-1w`, then
`subdomains-1m`, then `preload-ready`. Wait the full stage max-age and
resolve any failures before advancing. Both CloudFront header policies and
the inspect function's own header use this single stage. The final stage
emits `max-age=31536000; includeSubDomains; preload`. It does **not**
submit the domain to browser preload lists. Check the current
[hstspreload.org requirements](https://hstspreload.org/) and separately
authorize long-lived submission only after confirming the domain qualifies.
Preload removal can take months; do not assume instant rollback.

## TLS features owned by AWS

CloudFront's documented managed session resumption covers TLS 1.3 and
older TLS versions. The distribution exposes no per-distribution session
ticket key rotation/lifetime switch. It supports OCSP stapling automatically
where a cached OCSP response can be stapled; this is not the X.509 TLS Feature
`status_request` (Must-Staple) certificate extension. ACM RequestCertificate
does not expose a Must-Staple request option; do not replace certificates
or claim Must-Staple based on OCSP support. HTTP/3 uses QUIC and a TLS 1.3
handshake. TLS 1.3 resumption and QUIC support do not imply replayable 0-RTT
early-data acceptance. CloudFront's public distribution API exposes no
0-RTT switch; do not assert it is enabled. AWS FAQ describes one-round-trip
HTTP/3 connection establishment. Never turn on replayable early data for
state-changing operations without an independent replay-safety design.

Run `infrastructure/verify-tls.sh www.ckcameron.net` from a direct
Internet-connected OpenSSL 3.5+ and QUIC-capable curl client after deployment.
It checks TLS 1.2, actual forced hybrid TLS 1.3, rejection of TLS 1.0/1.1,
the SNI-only custom certificate and HSTS/redirect, then reports observed
OCSP, Must-Staple, tickets, resumption and advertised TLS early-data limit.
The ticket never leaves a private temporary directory. Actual HTTP/3 is
tested only if curl supports it; otherwise OpenSSL QUIC is attempted when
available and may verify an h3 ALPN/TLS handshake, not HTTP/3 request success.
An Alt-Svc header alone is not proof.
Probe apex only after cutover; use SSL Labs independently for a grade.

Primary documentation:
- [CloudFront viewer protocols, cipher policies and hybrid exchange](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/secure-connections-supported-viewer-protocols-ciphers.html)
- [CloudFront alternate names and SNI/domain-fronting limits](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/CNAMEs.html)
- [CloudFront viewer certificate / SNI](https://docs.aws.amazon.com/cloudfront/latest/APIReference/API_ViewerCertificate.html)
- [TLS 1.3 session resumption](https://aws.amazon.com/about-aws/whats-new/2022/06/amazon-cloudfront-supports-tls-1-3-session-resumption-viewer-connections/)
- [CloudFront OCSP stapling](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/RequestAndResponseBehaviorS3Origin.html)
- [ACM certificate request fields](https://docs.aws.amazon.com/acm/latest/APIReference/API_RequestCertificate.html)
- [CloudFront distribution fields](https://docs.aws.amazon.com/cloudfront/latest/APIReference/API_DistributionConfig.html)
- [CloudFront FAQ: HTTP/3](https://aws.amazon.com/cloudfront/faqs/)


## Renegotiation, stateful session caching and ALPN/NPN

CloudFront explicitly does **not** support TLS renegotiation for viewer or
origin requests to prevent renegotiation attacks. TLS 1.3 removed
renegotiation; HTTP/2 over TLS 1.2 prohibits it independently. RFC 5746
secure-renegotiation signaling in a TLS 1.2 handshake does not prove that
client-initiated renegotiation is allowed. The verifier never initiates
renegotiation, and no CloudFront configuration switch exists.

Session tickets and stateful session-ID caching are distinct resumption
mechanisms. CloudFront documents managed ticket-based resumption; a successful
TLS 1.3 ticket reconnect does not prove that TLS 1.2 stateful session caching
is available. The direct verifier now disables TLS tickets for one TLS 1.2
handshake, checks for a nonempty session ID without exposing its value, and
makes at most one ticket-disabled reconnect. Positive reuse establishes
stateful resumption in the sampled edge; a fresh session or missing ID does
not establish global absence (a different edge can miss a cache). No
customer-controlled CloudFront session-cache or ticket-lifetime switch is
exposed.

ALPN is the standardized negotiation mechanism (RFC 7301), required for
HTTP/2 over TLS. The verifier offers h2 and http/1.1 separately under TLS 1.2
and verifies the selected protocol and hostname certificate. It optionally
offers legacy Next Protocol Negotiation (NPN) **without** ALPN once, under
TLS 1.2 only, to report observed negotiation rather than infer support.
No protocol minimum is lowered, no legacy cipher is enabled, and NPN
is never required for successful modern HTTPS. These are handshake tests;
they do not send HTTP/2 requests on the ALPN-only connection.

References:
- [CloudFront policy on renegotiation](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/using-https.html)
- [AWS managed session tickets](https://aws.amazon.com/about-aws/whats-new/2014/08/20/amazon-cloudfront-adds-support-for-advanced-ssl-features/)
- [RFC 7301 ALPN](https://www.rfc-editor.org/rfc/rfc7301.html)
- [RFC 9113 HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html)
- [RFC 9325 TLS recommendations](https://www.rfc-editor.org/rfc/rfc9325.html)
