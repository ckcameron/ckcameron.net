# Integrated six-face portfolio cube

The site is one interface, not a cube preview beside a separate dashboard.
The front/Home face contains the only terminal: the real isolated Zsh guest.
The remaining faces contain profile.json, software/architecture, career and
leadership, personal public calendar, and community/activities. One compact
neon masthead uses the owner-provided CK Cameron Media, LLC mark and exact
company name. A six-button navigation rail rotates the full set of content
faces; it also supports arrow keys, Home/End and horizontal swipes across
face headings. Touch/small screens, unsupported 3D and reduced-motion mode
use a flat view of the same accessible content faces. No separate pseudo shell.

All public deep URLs remain available as independently generated static
documents with the appropriate cube face and detail selected. Normal
same-origin navigation loads only the trusted static detail into its owning
face and updates browser history. Back/forward and deep anchors remain usable.
Home's guest DOM stays mounted through face changes and same-document detail
navigation, so the local VM is not restarted. Ordinary links remain usable
without JavaScript; the six faces are then stacked, and the shell requires
JavaScript/WebAssembly to start. No external scripts or execution are added.

Calendar content accepts only explicitly public personal calendar entries,
not organizational events; absent a verified source it reports unconfigured.
Community news and public project activity remain in their own face.
No private calendar entries are fetched or published.

The browser checks cover desktop/mobile layout, controls, actual deep links and
history, terminal entry, reduced motion and guest persistence across faces.
The actual Zsh smoke boots the real VM and verifies native commands, helpers,
RAM reset, explicit stop and exit.
