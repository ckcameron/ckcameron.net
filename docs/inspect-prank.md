# Visitor-invoked browser privacy and terminal media

Type **inspect** in either terminal. In the real offline Zsh guest, the existing
browser-action confirmation remains required: guest serial output cannot
silently trigger an IP request. The simulation command/label explicitly invokes
it. One credentialless, no-store, same-origin GET to **/api/inspect** reports
only the public-facing connection address that CloudFront observed. An HTTP
proxy, VPN, NAT or other shared egress can be the address reported; it does not
identify a person, device or local network address. IPv4 and IPv6 are accepted.

## Boundaries

- The CloudFront viewer-request function returns only its trusted viewer.ip
  field, never any forwarded header, query value, cookie, browser diagnostic
  property or arbitrary request text. An exact path, GET-only method and empty
  query string are required. CloudFront's minimum allowed-method behavior includes
  HEAD, which the function explicitly rejects without revealing the IP.
- The function produces a generated JSON response before origin/cache processing;
  the cache behavior uses AWS managed CachingDisabled, while the response
  explicitly has private, no-store cache control. There is no origin lookup,
  third-party lookup, CORS, application telemetry or new log/storage resource.
  Ordinary site access/security/WAF processing and applicable logs still apply.
- The terminal sends no cookies, body, arbitrary diagnostics, referrer or query
  parameters. The report is not persisted by the terminal. It renders only a
  validated literal IP, has a small response size bound and a four-second request
  deadline. If unavailable, it says so; there is no external-IP fallback.
- Browser and operating-system family labels are approximate and self-reported.
  The browser's configured timezone is not a geolocation fix. Secure-context
  status and WebCrypto/SubtleCrypto and WebAuthn API availability are capability
  observations, not an audit. The command does not query WebAuthn credentials,
  authenticator availability, patches, port states, firewall rules or negotiated
  TLS cipher/version/post-quantum group. It never requests location unless the
  separate **inspect location** command is used and the user grants the browser's
  permission prompt. That distinct action rounds location to whole degrees and
  displays the result locally. **ports** remains a fictional example, not a scan.

The Terraform wrapper provisions the same CloudFormation site.yaml, so both
deployment paths include the edge-only endpoint. Do not add a separate Terraform
CloudFront distribution or an origin route.

## Immediate local sudo roll

**sudo** immediately opens the in-terminal overlay and attempts to play
the operator-supplied MP4 from `assets/media/sudo-prank.mp4` (same origin).
No confirmation, remote embed, external link, or privilege escalation.
Audio autoplay depends on browser policy: if blocked, playback retries muted
and offers an inline Unmute control. If playback itself requires a click, the
inline Play video control is offered. If the media is missing/unsupported, the
original silent "YOU GOT ROLLED" CSS/pixel overlay remains visible. The global
Motion control and preferred reduced motion disable fallback animation.

Close, Escape, or a tap outside stops playback, resets its position, releases
the video source, and restores terminal input focus. A delayed guest bridge or
playback promise cannot restart a dismissed clip. Page navigation also stops
playback. No visitor tracking or external media request is added.

The public source ZIP deliberately omits `site/assets/media/`. Operators must
independently provide a clip they are authorized to use, encode as browser
compatible MP4 (H.264/AAC), and place it at `site/assets/media/sudo-prank.mp4`
before deploying static assets with MIME type `video/mp4`. Do not commit the
operator-supplied clip to source control. An installation without this asset
automatically uses the original silent fallback. The site CSP allows media
only from its own origin; the guest worker's stricter policy stays unchanged.

## Test and release gates

Run the local Python/Node test suites first. The Node suite evaluates the exact
CloudFormation inline function code with synthetic edge IPs, verifies spoofed
header rejection, method/path/query checks, response isolation/no-store headers,
and verifies the local capability report and one bounded network call.
Browser tests cover simulation inspect request and independent location, plus
sudo overlay auto-open and dismissal; the native Zsh smoke verifies the same
bridge behavior while the actual browser VM stays offline.

After the owner-approved release, test both apex and www over HTTPS using
your own connection: GET /api/inspect should return a small JSON IP object
with private,no-store headers, while HEAD/non-GET and query strings reveal no
address. A forwarded-IP test header must not change the response. Inspect the
distribution change set before executing; the existing WAF, TLS policy, S3
origins, native Zsh runtime policy, and Kagi demo route remain unchanged.

AWS primary docs:
- https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/functions-event-structure.html
- https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-cloudfront-function.html
- https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-properties-cloudfront-distribution-functionassociation.html
