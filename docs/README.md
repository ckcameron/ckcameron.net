# Portfolio documentation index

This directory is the in-repository source of truth for operator and developer documentation. The [public portfolio](https://ckcameron.net/) is a separate, generated static website; the repository documentation is not a replacement for the native shell.

## Navigate the system

| Subject | Read this first |
|---|---|
| Architecture and trust boundaries | [Architecture overview](architecture-overview.md) · [diagram](portfolio-architecture.svg) |
| Native shell, source reproduction, licensing | [Browser-local Zsh](browser-zsh.md) |
| Cube, site navigation, accessibility | [HUD design](hud-redesign.md) · [WebKit compatibility](webkit-compatibility.md) |
| Guest bridge, privacy and media | [Browser action boundaries](inspect-prank.md) |
| Public résumé assets | [Résumé reproduction and verification](resume-assets.md) |
| Static release, GitHub Actions and coverage | [CI/CD](ci-cd.md) |
| Dedicated AWS deployment and DNS | [Multi-region static delivery](ha-deployment.md) · [Route 53 migration](route53-migration.md) |
| TLS, HTTP/3 and managed transport limits | [Transport security](transport-security.md) |
| Separately hosted visitor Kagi lab | [Demo backend](demo-backend.md) · [Native viewer boundary](node-view-boundary.md) · [Native container hardening](kagi-native-hardening.md) |

## Public portfolio routes

- [CK Cameron](https://ckcameron.net/) — real offline terminal, profile, contact links, Blog, Recent Activity and personal public calendar.
- [Development](https://ckcameron.net/software.html) — engineering interests, languages, cloud provider skills, project repository links and the [Kagi demo](https://ckcameron.net/software-kagi-demo.html) subdirectory.
- [Career](https://ckcameron.net/career.html) — employment, leadership, accomplishments and [four tailored résumés](https://ckcameron.net/resume).
- [Activism](https://ckcameron.net/advocacy.html) — volunteering and [CommonWealth Collective](https://commonwealthcollective.org/).
- [Personal](https://ckcameron.net/about.html) — interests and photographs.
- [Services Offered](https://ckcameron.net/services.html) — consulting services.

Every route has a semantic accessible-page view in addition to the genuine native guest. [Public corresponding-source and license notices](https://ckcameron.net/assets/zsh/SOURCES.html) identify the exact hosted archive; see [original work and third-party license scope](../LICENSE).

Return to [repository README](../README.md).
