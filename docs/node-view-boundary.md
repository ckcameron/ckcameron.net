# Session-scoped native Kagi node views (backend foundation)

This introduces real **read-only** node projections and an in-document viewer. It does not expose the complete upstream WebUI as a public page. No public TCP ports, reverse proxy,
load balancer, cookie, ingress rule, or new network access is provisioned.

## Physical layout and credentials

Task-private node configs, directory storage and keys live under
`/opt/kagi-demo` (mode 0700). The upstream bootstrap expects `/demo`, now only a
compatibility symbolic link. Browser-local `/opt` is a distinct offline filesystem,
not a copy of remote cluster data or keys. Seven genuine native WebUI TLS
listeners bind loopback ports 17401–17407, one per fixed demo-host-1 through
demo-host-7. A fresh session-only viewer password is separately Argon2-hashed
at all seven nodes so Raft forwarding can authenticate at receiving node and
leader. No admin account is created; no password is sent to browser, mailbox,
URLs or logs. Temporary plaintext password files are mode 0600 and immediately
removed after user database creation.

Verify all seven actual authenticated `/ui` HTML responses before advertising
capability. On probe failure storage can still be ready but no console capability
is published. Local native image smoke requires all seven real summaries, five
views and leader-forwarded reads. Unit tests alone do not validate an OCI image.

## API and shared budget

Same existing origin-gated, uncached session bearer endpoint:

```http
POST /api/demo/sessions/{sessionId}/commands
Authorization: Bearer <existing in-memory session capability>
Content-Type: application/json

{"command":"console","node":"demo-host-3","view":"summary"}
```

Authenticated session GET returns `consoleNodes` and `consoleViews` only when
READY and all seven native probes succeeded. An older backend omits capability;
show unavailable when backend link data is absent. Every read shares the same
24-command total, one-command-at-a-time gate, 90-second idle and 30-minute
absolute lease, four simultaneous tasks and 24 daily starts. Unsupported views
are rejected before consuming budget. Capability is absent while closing.
Existing bounded PUT, GET, DELETE, import/download, repair, scrub and smoke
remain unchanged.

Completed command output is JSON within existing mailbox output. Match
accepted command ID, completed state, strict envelope identity/node/view/schema.
No claims of complete data on failure or capped results.

```json
{"type":"kagi-console-view-v1","node":"demo-host-3","view":"summary","data":{}}
```

| View ID | Fixed native route | Returned live fields |
| --- | --- | --- |
| summary | /ui/api/summary | Actual local identity/role/leader/site/rack/term/commit, aggregate object/byte/fragment/health counts and I/O rates, fixed roster |
| cluster | /ui/api/cluster | Viewer role, actual Raft leader/voters/quorum/term/commit/apply, roster and node task counts only |
| telemetry | /ui/api/summary | Selected node’s `local.telemetry` current sample and aggregate I/O rates, not accumulated histories |
| objects | /ui/api/objects?prefix=demo%2F | Up to 12 allowed demo-key names, versions/sizes/shard counts, explicit truncation flag |
| buckets | /ui/api/buckets | Up to 12 safe bucket names, versioning, retention/hold fields, explicit truncation flag |

No supplied URI, method, port, headers, query, credentials or arbitrary API
action is accepted. Fixed GET to private loopback, validated generated CA with
TLS1.3, no redirect/proxy, five-second socket timeout. Private native response
cap 128 KiB JSON (256 KiB HTML internal probe only); strict 4,096-byte sanitized
ASCII response, never truncate JSON. No raw logs, paths, peer URLs, OS/device
identifiers, task targets/messages, keys/credentials, internal APIs, arbitrary
object bodies, admin writes, audit events or SSE. Unsupported metrics are null,
not fake zeroes. Existing watchdog and sweeper are unchanged.

## Review gate for actual native node UI transport

CloudFront viewers connect on normal HTTPS 443, not seven arbitrary public
listening ports. Custom origin port is a different concept
([AWS CloudFront origin settings](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/DownloadDistValuesOrigin.html)).
Seven same-hostname anchor links (`#kagi-node-demo-host-1` through `-7`)
appear in the existing terminal only after the authenticated READY response
contains the exact complete, ordered capability roster and views. The first
click requests that node's overview; all subsequent view buttons explicitly
read a selected node using the same session mailbox. No automatic data reads,
SSE, new endpoint, popups or additional network capability. `kagi live nodes`
re-displays guidance when capabilities are known. Direct bookmarks do not
create sessions. The terminal shows actual reported counters and an explicit
"Not reported" for missing native values; every successful view is a labeled
snapshot, not a live stream. Closing, expiry, capability loss or shell exit
removes the private panel, and out-of-order responses cannot populate it.

The pinned [native Kagi console](https://github.com/ckcameron/kagi-object-store/blob/b8fb4f80b402bfe36dc30b27957579fb7c04dc17/docs/WEB-CONSOLE.md)
embeds inline CSS/JS, hard-coded root API paths, periodic 2s/2.5s requests and
SSE; this does not fit current strict CSP, routing or quota unchanged. The
portfolio viewer renders five bounded native projections as its own HTML/CSS,
using text-only DOM construction with exact response schema validation. No
upstream inline HTML, scripts, styles or admin controls are served to visitors.

The existing browser owner alone holds the bearer in memory. Validate the
session ID, accepted command ID, expected node and view, exact schema and
4KiB cap. Render the capability only while ready. No token in URL, browser
storage, link, native guest, iframe, cookies or postMessage. The existing
single command mailbox and quota remain shared. Manual view buttons disable
while command is pending or the budget is exhausted. No broad CSP or CORS
changes. Full admin UI, SSE, additional budget or public node ports requires
separate security and cost review. Native OCI image smoke, scan and separately
approved cloud validation remain predeployment gates; mock browser smoke alone
is not native runtime verification.

### Native telemetry read bound

The pinned native summary embeds `TelemetryStore::current()`, a single latest sample per node. The initial `/ui/api/telemetry` implementation returned fleet-wide histories and exceeded the 128 KiB worker-only JSON cap on an actual seven-process smoke. The corrected telemetry view reads the same fixed native summary, verifies both requested node identity and the nested sample identity, and projects only timestamp and four aggregate rates. It never fetches the growing history; the number of current samples remains independent of the 30-minute lease. The 128 KiB private read cap, 4 KiB browser output cap, TLS, role, timeout, session and shared command budgets are unchanged. Missing samples are reported as null. Local release smoke emits only fixed node/view labels, bounded response size, and a controlled error category or HTTP status; it never logs raw responses, credentials, device names or paths. It verifies every node summary and all five views including real object visibility and deletion through a verified leader and distinct follower.

Offline reproduction used the verified native binaries from the earlier immutable Kagi image and the exact pinned upstream revision. Seven authenticated HTML probes, seven native summaries, and all five views on a real leader/follower passed. With more native telemetry history accumulated between reads, measured maximum raw current-sample response was 29,074 bytes on the seven-process test; projected viewer response remained approximately 203 bytes for Performance and at most 1,620 bytes for all tested views. This local result does not replace a fresh immutable image scan or deployed service smoke.

### Exact object version compatibility

The native object version is a 64-bit integer (observed live value `1798432384285557879`), which exceeds JavaScript's 53-bit safe-integer range. The browser's bounded Objects-envelope parser preserves only actual `data.objects[i].version` number tokens as canonical decimal strings **before** JSON parsing, with strict uint64 range, duplicate-key and grammar checks. The existing backend numeric wire format and future decimal strings are accepted without rounding; unknown/null versions remain null. Other fields retain their existing strict schema, and malformed/noncanonical version tokens reject the whole projection. No raw JSON, unsafe HTML, extra commands, image rebuild or broader network access is required.
