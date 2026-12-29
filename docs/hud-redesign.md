# Integrated six-face portfolio cube

The site is one interface, not a cube preview beside a separate dashboard.
The default CK Cameron face starts the only terminal: the real isolated Zsh guest.
The remaining faces are Development, Career, Activism, Personal and Services Offered.
The actual terminal moves between the faces; the native working directory changes.
The personal public calendar and blog are CK Cameron subdirectories; CommonWealth
Collective is an Activism subdirectory. One compact
neon masthead uses the owner-provided CK Cameron Media, LLC mark and exact
company name. A six-button navigation rail rotates the full set of content
faces; it also supports arrow keys, Home/End and horizontal swipes across
face headings. Touch/small screens, unsupported 3D and reduced-motion mode
use a flat view of the same accessible content faces. No separate pseudo shell.

All public deep URLs remain available as independently generated static
documents with the appropriate cube face and detail selected. Normal
same-origin navigation loads only the trusted static detail into its owning
face and updates browser history. Back/forward and deep anchors remain usable.
The shared guest DOM stays mounted through face changes and same-document detail
navigation, so the local VM is not restarted. Ordinary links remain usable
without JavaScript; the six faces are then stacked, and the shell requires
JavaScript/WebAssembly to start. No external scripts or execution are added.

Calendar content accepts only explicitly public personal calendar entries,
not organizational events; absent a verified source it reports unconfigured.
Community news and public project activity are aggregated in CK Cameron / Recent Activity.
No private calendar entries are fetched or published.

The browser checks cover desktop/mobile layout, controls, actual deep links and
history, terminal entry, reduced motion and guest persistence across faces.
The actual Zsh smoke boots the real VM and verifies native commands, helpers,
RAM reset, explicit stop and exit.

The masthead uses the complete horizontal interrobang/brain wordmark, with no
separately rendered text. The PNG art is displayed in its original aspect
ratio; negative block margins absorb transparent padding without clipping the
artwork. Four original company artwork variants are in `site/assets/brands/`:

- `ck-cameron-media-horizontal-outline.png`: transparent original outline; live masthead uses the local SVG ultramarine/electric-blue color transfer.
- `ck-cameron-media-horizontal-black-text.png`: transparent, solid black lettering for light surfaces.
- `ck-cameron-media-horizontal-black-background.png`: black background, gradient outline lettering; on-site CK Cameron Media marks receive the same local blue transfer.
- `ck-cameron-media-horizontal-white-text.png`: black background, solid white lettering.

Motion follows the operating system's reduced-motion preference; the header no
longer has a manual motion switch. Zsh launches automatically once when the
CK Cameron face opens in a visible document. A direct non-terminal deep
link does not boot an unseen VM. Automatic startup does not steal keyboard
focus. After Stop Zsh or exit, manually Start Zsh to launch a fresh session.
