# Portfolio architecture and trust boundaries

![Architecture: local browser guest, static replicated origins, reviewed delivery and separately authorized regional Kagi demo](portfolio-architecture.svg)

This diagram describes deployed design boundaries and deliberate limits, not a claim that the visitor shell has its own cloud infrastructure.

## 1. Native browser execution

HTML, CSS, first-party JavaScript, v86, BIOS, kernel and content-addressed ramdisk parts arrive through the public static endpoint. The browser Web Worker verifies pinned runtime segments and boots x86 Alpine Linux into a genuine, nonroot Zsh process. The browser renders serial cells without executing guest HTML, OSC URLs or arbitrary JavaScript.

The guest has no NIC, attached host filesystem or persistent disk. It contains pinned public Git worktrees and the site directory hierarchy under /home/ckguest. The UI has one real terminal, 34 rows × 160 columns, across all six faces. A visitor can stop or exit the local VM; no AWS shell or EC2 instance is created. See [browser Zsh](browser-zsh.md) and [WebKit CSP](webkit-compatibility.md).

## 2. Static delivery and availability

CloudFront terminates viewer HTTPS using ACM, WAF, Shield Standard and response-header policies. The worker alone receives WASM-specific CSP allowances. Exact public shortcut paths are fixed edge redirects; they cannot take a destination from a query parameter. Other paths retain the normal origin route.

Origin Access Control restricts reads from a private S3 primary in Oregon and versioned backup in Ohio. Cross-region replication and a read-only origin failover group provide the static content boundary. No database or persistent compute is necessary to serve the portfolio. This is not synchronous multi-region write availability.

## 3. Separately gated visitor Kagi demo

The native guest may emit a bounded, allowlisted browser action. Live Kagi admission requires an explicit trusted visitor action and the independently deployed backend. The browser holds a short-lived bearer capability in memory, not in the guest.

Same-origin CloudFront routes the uncached request through the regional REST API Gateway to a broker Lambda and DynamoDB lease/mailbox. A single task hosts seven Kagi processes on loopback, modeling 42 disks. These are not seven physically independent machines. The existing admission, per-session command and lifetime limits remain authoritative. No visitor data or mailbox state is replicated to the static S3 backup.

See [remote demo](demo-backend.md), [native node viewer](node-view-boundary.md) and [transport security](transport-security.md).

## 4. Source, build and release sequence

1. Review public data and source, build deterministic generated site content and run the local checks.
2. For a changed native guest, build and hash the matching complete corresponding-source TAR and runtime manifests from pinned inputs.
3. An authorized operator stages the immutable TAR in the dedicated account and verifies both S3 regions and exact anonymous HTTPS bytes.
4. Main-only GitHub Actions validates Python, JavaScript, browser, backend and infrastructure checks, then uses a narrowly scoped OIDC role to publish the tested static bytes. It does not publish owner-supplied media or protected source archives, delete objects, or modify CloudFormation.
5. Verify each primary and replica object before invalidating CloudFront; test the actual HTTPS endpoints and native browser paths.

Infrastructure changes follow separately reviewed change sets in the dedicated workload account. The static CI role cannot approve or deploy them. See [CI/CD](ci-cd.md), [HA deployment](ha-deployment.md) and the [README repository map](../README.md#repository-map).

## Maintainer invariants

- Public website snapshot and native guest have distinct refresh cycles; public feed refresh never silently mutates pinned guest source.
- Canonical generated content comes from reviewed public profile data, never from visitor input or authenticated/private feeds.
- Local native output and browser API actions are different trust boundaries; validation belongs at both the bridge and remote broker.
- Browser display, simulated Kagi practice and real admitted visitor sessions must never be described as interchangeable.
- Guest changes require a matching source archive and exact manifests; old immutable source URLs remain available for prior published binaries.
