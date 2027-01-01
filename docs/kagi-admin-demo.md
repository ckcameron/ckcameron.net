# Native Kagi administration in the visitor demo

Run `kagi-demo up`; confirm the live launch and wait for verified READY. Once the
worker has authenticated the native login page on all seven listeners, the
terminal offers seven **KAGI / NATIVE ADMINISTRATION** links. Each opens the
original upstream Kagi console in its own browser tab for that demo node. Use
`admin` as both the username and password. This is a deliberately public demo
fixture, **not an AWS, site, or production credential**.

The actual Kagi UI is derived from the exact pinned worker source revision
`b8fb4f80b402bfe36dc30b27957579fb7c04dc17` (CC BY-NC-SA 4.0). Its native
template, CSS and UI scripts retain the original design and functionality where
compatible with the isolated CPU-only demo. Changes pull out inline scripts for
the existing strict CSP and replace the upstream browser network transport with
the existing visitor-session mailbox. The generator and upstream input hashes
live in the repository; CI re-extracts them from the pinned source and compares
the tracked assets. The rest of the portfolio retains its existing license.

## What works

- The real seven-node Kagi cluster's node overview, cluster management and tasks,
  recent performance, objects, and bucket/lifecycle controls.
- Native administrator authentication, verified on the selected node. Object
  PUT/GET/download/DELETE, demo bucket policy and WORM defaults, repair/scrub,
  and membership operations for the existing trusted local nodes are forwarded
  to the original native routes. Kagi itself validates quorum, placement,
  authorization, ACLs and supported operations. It may reject operations;
  rejection is never silently converted into success or replayed to another node.
- The workload uses a validated, directory-backed placement plan, not actual
  block hardware. Hardware queue/cache tuning, expansion/rebalance of that
  fixed plan, outside-node admission, raw logs and unbounded security streams
  are not exported. The upstream controls for unsupported operations cannot
  bypass the broker. Container-internal paths and platform credentials are not
  exposed through a generic proxy.
- Use keys in `demo/` or a named `demo-*` bucket; input/file transfer capped
  at 2 KiB. The native console reads one minute of history at most, with bounded
  response size; narrow a request if the response limit is exceeded. Every
  admitted login, read and write consumes one of the existing 24 commands.
  This includes follow-up refreshes after successful mutations; there is no
  automatic polling of native views.

## Security and lifecycle

The worker has zero incoming security-group rules. All seven native HTTPS
listeners remain bound to fixed private loopback addresses. Separate salted
Argon2id native accounts are initialized via exclusive mode-0600 temporary
password files and removed with the task. The visitor's browser opens a
same-origin static native UI page; it conveys neither a session bearer token nor
a native node endpoint in its URL. Only a tab opened by the owning terminal,
registered against a live session generation and fixed node ID, can submit
requests. The backend independently checks the high-entropy session capability,
node-specific verified login, exact route/method/body grammar and original lease
and command budget. It supplies only the demo identity to the verified local
CA/TLS 1.3 listener, with no redirects, proxies or caller-supplied headers.

The worker returns size-bounded compressed native JSON or bounded binary data.
The browser checks identity and length before decoding; no native HTML/error
pages, raw logs, credentials or arbitrary network routes are forwarded. Closing
the terminal or expiring the existing 30-minute/90-second idle lease ends access
and destroys the task, credentials and data. No standing admin service is
created. Keep the originating terminal open while using a console; background
mobile tabs may be suspended by the browser.

## Release gate

A fresh worker container and broker are required, not merely a static site
upload. The public frontend advertises links only when the live worker verifies
all seven native admin login pages. The real network-disabled container test
must verify admin authorization on all seven native nodes and a native bucket
policy/object round trip before publishing a new immutable image digest. Reuse
the existing dedicated portfolio account and approved demo budgets, validate
the registry scan, review a scoped nonreplacing stack changeset and confirm
live HTTPS after release. Do not open public management ports or widen IAM.
