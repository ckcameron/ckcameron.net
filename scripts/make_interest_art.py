"""Original pixel-inspired vector illustrations; no external photos or trackers."""
from pathlib import Path
import json,html
ROOT=Path(__file__).resolve().parents[1]
profile=json.loads((ROOT/'data/profile.json').read_text())
art={
'cats': '<path d="M25 28V10L42 22H78L95 10V28L101 45V75H19V45Z" fill="#50dfc3"/><path d="M36 43h12v9H36zm36 0h12v9H72zM54 57h12l-6 8z" fill="#0b1523"/><path d="M20 58h22m-22 9h22m36-9h22m-22 9h22" stroke="#e7edff" stroke-width="3"/>',
'goth':'<circle cx="60" cy="44" r="34" fill="#b6a0ee"/><path d="M8 32 30 40 46 33 60 51 74 33 90 40 112 32 102 62 78 68 60 82 42 68 18 62Z" fill="#131322"/><path d="m52 58 4 3 4-3 4 3 4-3" stroke="#f78ca7" stroke-width="4" fill="none"/>',
'synth':'<rect x="13" y="17" width="94" height="63" rx="6" fill="#b6a0ee"/><path d="M23 31h73v15H23z" fill="#0b1523"/><path d="M27 38h10l6-6 6 12 7-9 8 5 6-3h22" stroke="#50dfc3" fill="none" stroke-width="2"/><path d="M23 54h74v22H23z" fill="#e7edff"/><path d="M37 54v14m12-14v14m17-14v14m13-14v14m10-14v14" stroke="#172334" stroke-width="5"/>',
'punk':'<path d="m22 12 19 10 14-11 13 11 25-10-8 65H31Z" fill="#f78ca7"/><path d="m41 22 9 21-13 8 23 22 23-22-13-8 10-22M60 73v11" stroke="#0b1523" stroke-width="4" fill="none"/><path d="M34 60h12m32 0h12" stroke="#f4d27a" stroke-width="3"/>',
'indie':'<circle cx="60" cy="45" r="33" fill="#172334" stroke="#b6a0ee" stroke-width="3"/><circle cx="60" cy="45" r="17" fill="#f78ca7"/><circle cx="60" cy="45" r="4" fill="#172334"/><path d="M22 17h76v58H22z" fill="none" stroke="#50dfc3" stroke-width="3"/><path d="M91 21 74 59" stroke="#e7edff" stroke-width="4"/>',
'carnivorous':'<path d="M58 78V45M58 65 35 50M58 62 85 49" stroke="#50dfc3" stroke-width="6" fill="none"/><path d="M59 45 33 13 19 38 38 52ZM61 45 88 13 100 38 81 52Z" fill="#f78ca7" stroke="#50dfc3" stroke-width="4"/><path d="m26 26 6 12 5-5 5 12m52-19-6 12-5-5-5 12" stroke="#e7edff" stroke-width="3"/><path d="M39 72h42l-7 18H46z" fill="#f4d27a"/>',
'cacti':'<path d="M54 15h14v64H54zM26 35h10v22h18v11H35L26 57zm78-5H94v28H68v10h28l8-10z" fill="#50dfc3"/><path d="m58 18-4-5m10 10 5-5m-41 22-5-3m77-3 4-5" stroke="#e7edff" stroke-width="2"/><path d="M40 72h44l-6 17H46z" fill="#f4d27a"/>',
'food':'<path d="M60 38c-15-27-30-23-34-2 18 2 27 12 34 23 7-11 16-21 34-23-4-21-19-25-34 2z" fill="#50dfc3"/><path d="M28 57h64l-10 30H38Z" fill="#f4d27a"/><path d="M40 67h40" stroke="#78523a" stroke-width="4"/><path d="M60 38v28" stroke="#e7edff" fill="none" stroke-width="2"/>',
'leather':'<path d="m23 15 16 5 11-5 13 11 13-11 19 8 4 18-12 8 10 34H22l9-30-12-10z" fill="#a16c53"/><path d="M34 32h52v38H34z" fill="none" stroke="#f4d27a" stroke-width="3" stroke-dasharray="3 4"/><path d="M64 32v38m-17-11h31" stroke="#131322" stroke-width="3"/>',
'martial':'<path d="m22 25 19-13 19 18 19-18 19 13-10 52H32z" fill="#d5e4ef"/><path d="m44 13 16 17 16-17M41 22l19 35 18-35" stroke="#172334" stroke-width="4"/><path d="M32 60h56v9H32zM57 66l-13 19m19-19 13 19" stroke="#f78ca7" stroke-width="7"/>',
'motorcycle':'<circle cx="28" cy="70" r="17" fill="#172334" stroke="#e7edff" stroke-width="4"/><circle cx="92" cy="70" r="17" fill="#172334" stroke="#e7edff" stroke-width="4"/><path d="m28 70 20-32 23 32H28m44 0 20-29m-5-19 8 19 13-4M40 36h25l-8-12H44z" stroke="#50dfc3" stroke-width="5" fill="none"/><path d="M48 25h27" stroke="#f78ca7" stroke-width="6"/>',
'euc':'<circle cx="60" cy="55" r="33" fill="#172334" stroke="#e7edff" stroke-width="5"/><path d="M43 29h34v47H43z" fill="#50dfc3"/><path d="M51 18h18v17H51zM24 60h20m32 0h20" stroke="#f4d27a" stroke-width="6"/><path d="m62 35-10 15h10l-7 15 18-20H61z" fill="#172334"/>',
'whiskey':'<path d="M32 20h56l-7 67H39z" stroke="#e7edff" stroke-width="4" fill="#172334"/><path d="M38 51h44l-5 32H43Z" fill="#f4a35e"/><rect x="46" y="38" width="16" height="16" rx="2" fill="#b9d6e6" transform="rotate(18 54 46)"/><rect x="61" y="49" width="15" height="16" rx="2" fill="#e7edff" opacity=".7"/>',
'travel':'<path d="M9 63 110 30 82 64 61 69 54 81 42 81 43 66 16 74Z" fill="#50dfc3"/><path d="M33 54 27 38 39 34 56 48M71 44 65 22 74 18 88 38" fill="#b6a0ee"/><path d="M10 89h100" stroke="#f4d27a" stroke-dasharray="5 6" stroke-width="2"/>',
'hikes':'<path d="m9 79 33-51 18 22 24-36 29 65z" fill="#b6a0ee"/><path d="m42 28-9 14 17-1m34-27-10 15 20-2" fill="#e7edff"/><path d="M49 89q0-15 22-24t-1-14" stroke="#f4d27a" stroke-width="6" fill="none"/><circle cx="22" cy="19" r="9" fill="#f4d27a"/>',
'resist':'<path d="M24 65 55 14l41 29-41 26-8 21-16-7 12-24z" fill="#f78ca7"/><path d="m56 18 13-5 30 26-7 10" fill="none" stroke="#e7edff" stroke-width="4"/><path d="M98 22l14-10m-7 22 12-1m-14 16 13 6" stroke="#f4d27a" stroke-width="3"/>'
}
for key,label in profile['interests']:
 svg=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 100" role="img" aria-labelledby="t"><title id="t">{html.escape(label)} illustration</title><rect width="120" height="100" fill="#111a2a"/><path d="M0 90h120M0 10h120" stroke="#243952" stroke-width="1"/>{art[key]}</svg>'
 (ROOT/'site/assets/interests'/f'{key}.svg').write_text(svg)
