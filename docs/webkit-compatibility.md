# Safari / WebKit native Zsh worker compatibility

The guest remains a genuine disposable Linux/Zsh virtual machine in a
dedicated browser worker, with no network adapter, host disk, arbitrary remote
shell or persistent guest state. Safari uses WebKit, including on iOS; browser
engine behavior cannot be verified by changing only Chromium's viewport.

## Narrow content security policy correction

WebKit 26.0 reproduced the launch failure with the prior worker-only
`worker-src blob:` policy: the engine enforced that directive when loading the
same-origin static module imports `v86.js` and `client.js` from `worker.js`.
The module worker closed before the OS booted. The dedicated behavior for
`/assets/zsh/worker.js` now uses:

```text
default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; connect-src 'self'; worker-src 'self' blob:; base-uri 'none'; frame-ancestors 'none'; form-action 'none'; object-src 'none';
```

The document CSP is unchanged; it allows same-origin worker scripts but does not
allow WebAssembly compilation, blob workers, unrestricted JavaScript eval or
external script/network origins. Only the existing worker behavior permits
Wasm JIT, same-origin static module loading and the pinned v86 blob scheduling
worker. This is a transport/header correction; the pinned guest runtime,
ramdisk, source archive and guest memory remain unchanged.

The Terraform wrapper directly consumes `../site.yaml`, so it does not
maintain a separate security policy.

The separate WebKit CI test runs both an intentionally old worker-policy fixture
(which must reject static imports) and the exact current deployment policy
(which must boot real Zsh and execute a native command through trusted touch and
physical keyboard input). It uses Playwright's WebKit engine with an iPhone
device profile on Linux; it is not a physical Apple-device certification.
On a real iPhone, if an error remains after the new headers are deployed, the
exact iOS version and visible guest error will help distinguish a different
engine or device memory limitation. No browser telemetry is added.

Upstream WebKit references:
- [Safari Technology Preview 141 implemented wasm-unsafe-eval](https://webkit.org/blog/12434/release-notes-for-safari-technology-preview-141/)
- [WebKit issue 235408: implementation of wasm-unsafe-eval](https://bugs.webkit.org/show_bug.cgi?id=235408)

For the guest build and source-archive snapshot, see [browser-zsh.md](browser-zsh.md).
This note supersedes only the historical worker-src header example in that
immutable guest-release documentation; it does not change the corresponding
guest source contents.

## Desktop 3D cube composition

The desktop cube uses the equivalent product of the shared camera/cube rotation and each face orientation directly on each of the six geometric surfaces. WebKit can incorrectly flatten nested transformed compositor layers: a far-side page appeared mirrored over the terminal, and side/top surfaces could be omitted even though computed geometry was correct. Applying the shared matrix per face preserves synchronized 3D rotation without nesting the rotation in a second transformed layer. Inactive surfaces remain translucent wireframes; their page headings, text and controls are not painted over the active page. All six pages remain mounted with the same native terminal session, routing and accessibility semantics. Mobile and reduced-motion layouts remain flat. The browser regression checks every desktop face and saves actual screenshots; mobile native WebKit startup and physical typing remain independently required.
