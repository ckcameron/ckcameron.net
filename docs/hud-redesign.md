# Compact wireframe HUD and rotating cube

The homepage commands a compact workstation: an accessible desktop navigation rail,
an actual six-face CSS 3D portfolio navigator, guest console and profile dossier.
Each face is a normal article with a route to a public portfolio page. Select Identity,
Career, Software, Advocacy, Expertise or About me using the buttons, arrow keys,
horizontal pointer/touch drag, or the corresponding rail category. Nonselected faces
are inert and hidden from the accessibility tree, though visible as adjacent glass
panels. The site's ordinary rail, dropdown and overview links remain available even
when 3D is unavailable. The motion toggle and reduced-motion preference eliminate
animated transitions. No auto-spinning content or application-side tracking occurs.

The current media logo appears on the front face in a light inset. The wireframe and
matrix are original code-authored assets inspired by the supplied reference, not a
downloaded commercial theme. The cube does not alter terminal, Kagi or Zsh execution.

## Regression checks

From the repository root run the usual build/package commands, Python tests and Node
terminal tests, then optionally run the local browser smoke test:

    CHROMIUM_EXECUTABLE=/path/to/chromium HUD_SCREENSHOTS=/tmp/hud-checks node tests/hud_smoke.js

Install playwright-core in a separate environment and use NODE_PATH if needed. The
browser test starts an ephemeral localhost static server, checks six-face transforms,
active/hidden/inert semantics, keyboard and click navigation, normal guest console
commands, cat art, rail controls and no document overflows on desktop and mobile.
The native Zsh guest has its own smoke test.
