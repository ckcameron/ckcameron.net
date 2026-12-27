#!/usr/bin/env python3
"""Build independent, semantic static HTML pages from owner-approved public data."""
from pathlib import Path
from datetime import datetime
from html import escape
import json
from architecture import views
ROOT=Path(__file__).resolve().parents[1]
SITE=ROOT/"site"
P=json.loads((ROOT/"data/profile.json").read_text())
A=json.loads((ROOT/"data/activity.json").read_text()) if (ROOT/"data/activity.json").exists() else {"entries":[],"events":[],"statuses":{},"checked_at":None}
def e(s):return escape(str(s),quote=True)
def link(url,text,cls=""):
    return f'<a href="{e(url)}"'+(f' class="{e(cls)}"' if cls else '')+f'>{e(text)}</a>'
def tag(x):return f'<span class="tag">{e(x)}</span>'
def tags(seq):return '<div class="skill-list">'+''.join(map(tag,seq))+'</div>'
def img(path,alt,cls=""):
    return f'<img src="{e(path)}" alt="{e(alt)}"'+(f' class="{e(cls)}"' if cls else '')+' decoding="async">'
def brand(name,file):
    if file and (SITE/'assets/brands'/file).is_file():
        light=" light" if file in {"aws.svg","psu.svg","freegeek.svg","rnw.jpg","smyrc.png","cloudmark.png","dlr.svg","ornl.svg","llnl.svg","lanl.svg","uaf.svg","amazon.svg"} else ""
        return f'<div class="brand-box{light}">{img("assets/brands/"+file,name+" logo")}</div>'
    return f'<div class="brand-box"><span>{e(name)}</span></div>'
def media_brand():
    """Owner-provided mark, kept readable on a light inset against the dark HUD."""
    return f'<div class="brand-box light media-brand">{img("assets/brands/"+P["media_logo"],"CK Cameron Media, LLC logo")}</div>'
def logo_link(row,namekey="company"):
    b=brand(row[namekey],row.get('logo'))
    return f'<a href="{e(row["url"])}" aria-label="{e(row[namekey])} official website">{b}</a>' if row.get('url') else b
CLIENTS={x["id"]:x for x in P.get("clients",[])}
CASES=P.get("case_studies",[])
def case_brands(row):
    return '<div class="case-brands">'+''.join(logo_link(CLIENTS[k],"name") for k in row["orgs"])+'</div>'
def case_cards(rows):
    return '<div class="grid-2 case-grid">'+''.join(
        f'<article class="card project-card case-card"><div class="project-id">{e(row["domain"])}</div><h3>{e(row["title"])}</h3>{case_brands(row)}<p class="case-scale">{e(row["scale"])} · {e(row["lead"])}</p><p>{e(row["intro"])}</p>{buttons([("case-"+row["id"]+".html","Case study →")])}</article>'
        for row in rows
    )+'</div>'
def buttons(pairs): return '<div class="links">'+''.join(link(url,label,"button primary" if i==0 else "button") for i,(url,label) in enumerate(pairs) if url)+'</div>'
def desc(kicker,heading,body):
    return f'<header class="page-head"><div class="eyebrow">{e(kicker)}</div><h1>{e(heading)}</h1><p>{e(body)}</p></header>'
def heading(name,cmd=""):
    return f'<div class="section-heading"><h2><span aria-hidden="true">›</span>{e(name)}</h2>{f"<span class=meta>{e(cmd)}</span>" if cmd else ""}</div>'
def bullets(lines):return '<ul>'+''.join(f'<li>{e(x)}</li>' for x in lines)+'</ul>'
def card(title,body,extra=""):return f'<article class="card"><h3>{e(title)}</h3><p>{e(body)}</p>{extra}</article>'
menus=[
("Career", [("career.html","Curriculum vitae"),*[(f"career-{x['id']}.html",x['company']) for x in P["career"]],("leadership.html","Leadership"),("education.html","Portland State University")]),
("Software",[("software.html","All projects"),*[(f"software-{x['id']}.html",x['name']) for x in P["projects"]]]),
("Advocacy",[("advocacy.html","Activism & community"),("advocacy.html#commonwealth","CommonWealth Collective"),("advocacy.html#freegeek","Free Geek"),("advocacy.html#rnw","Mediation"),("advocacy.html#smyrc","Queer advocacy")]),
("Expertise",[("achievements.html","Major accomplishments & case studies"),("achievements.html#notable-organizations","Notable organizations"),("skills.html","Technologies & skills"),("leadership.html","Engineering leadership")]),
("Terminal",[("terminal.html","Interactive terminal"),("architecture.html","System architecture"),("architecture.html#deploy","Deploy your own")]),
("About me",[("about.html","My story"),("about.html#interests","Interests"),("about.html#values","Values"),("about.html#connect","Connect")])
]
CUBE_FACES=[
    ("intro","front","Identity","01 / PROFILE","Systems · software · community","about.html","About me"),
    ("career","right","Career","02 / CV","Engineering leadership, distributed infrastructure and enterprise systems.","career.html","View CV"),
    ("software","back","Software","03 / SOURCE","Open-source infrastructure, storage and community software.","software.html","Projects"),
    ("advocacy","left","Advocacy","04 / SOLIDARITY","Mutual aid, community institutions and open knowledge.","advocacy.html","Community work"),
    ("expertise","top","Expertise","05 / SYSTEMS","Multi-exabyte storage, cloud architecture and reliability.","achievements.html","Case studies"),
    ("about","bottom","About me","06 / CONTACT","Personal values, interests and public contact information.","about.html","Connect"),
]
CUBE_PREVIEW={"Career":"career","Software":"software","Advocacy":"advocacy","Expertise":"expertise","About me":"about"}
def cube_hub():
    # Prefer the owner-selected logo, inset on a light surface for legibility.
    logo_path=P.get("media_logo") or "assets/brands/ck-cameron-media.png"
    if isinstance(logo_path,dict):
        logo_path=logo_path.get("path","assets/brands/ck-cameron-media.png")
    if not str(logo_path).startswith("assets/"):
        logo_path="assets/brands/"+Path(str(logo_path)).name
    intro_mark=img(logo_path,"CK Cameron Media, LLC logo","cube-logo") if (SITE/logo_path).is_file() else '<span class="cube-fallback" aria-hidden="true">CK<span>_</span></span>'
    faces=[]; controls=[]
    for key,position,title,label,summary,url,cta in CUBE_FACES:
        selected=key=="intro"
        mark=f'<div class="cube-brand">{intro_mark}</div>' if selected else f'<div class="cube-icon" aria-hidden="true">{e(label.split(" / ")[0])}</div>'
        hidden="" if selected else ' aria-hidden="true" inert'
        faces.append(f'<article class="cube-face" id="cube-face-{key}" data-face="{key}" data-position="{position}"{hidden}><span class="cube-face-kicker">{e(label)}</span>{mark}<h3>{e(title)}</h3><p>{e(summary)}</p>{link(url,cta+" ↗","cube-destination")}</article>')
        controls.append(f'<button type="button" class="cube-select" data-face-target="{key}" aria-controls="cube-face-{key}" aria-pressed="{str(selected).lower()}">{e(title)}</button>')
    return '<section class="cube-hub" aria-label="Rotatable portfolio navigation"><div class="cube-scene"><div class="cube-ambient" aria-hidden="true"></div><div class="cube-object" id="portfolio-cube" data-active-face="intro">'+''.join(faces)+'</div></div><div class="cube-controls" role="group" aria-label="Choose a cube face">'+''.join(controls)+'</div><p class="cube-status" id="cube-status" aria-live="polite">Face 01 / 06 · Identity</p></section>'
def nav(active):
    parts=[f'<li class="nav-item"><a class="nav-main" href="index.html" data-cube-preview="intro" {"aria-current=page" if active=="Home" else ""}><span class="nav-index" aria-hidden="true">00</span><span>Home</span></a></li>']
    for i,(name,items) in enumerate(menus):
        links="".join(f'<a href="{url}">{e(label)}</a>' for url,label in items)
        preview=f' data-cube-preview="{e(CUBE_PREVIEW[name])}"' if name in CUBE_PREVIEW else ''
        parts.append(f'<li class="nav-item"><button class="nav-main" aria-expanded="false" aria-controls="menu-{i}"{preview}{(" aria-current=page" if name==active else "")}><span class="nav-index" aria-hidden="true">{i+1:02}</span><span>{e(name)}</span><span class="caret" aria-hidden="true">›</span></button><div class="menu" id="menu-{i}">{links}</div></li>')
    return '<header class="site-top"><div class="shell bar"><a class="wordmark" href="index.html"><span class="rail-mark" aria-hidden="true">CK<span>_</span></span><span class="wordmark-text"><span class="prompt">chase@</span>ckcameron<span class="teal">.net</span><span class="terminal-cursor" aria-hidden="true"></span></span></a><button class="mobile-toggle" aria-expanded="false" aria-controls="nav">MENU +</button><nav class="nav" id="nav" aria-label="Main navigation"><ul class="nav-list">'+''.join(parts)+'</ul></nav><div class="rail-meta" aria-hidden="true"><span>◇ PROFILE NODE</span><b>CK / 01</b><span>GUEST ACCESS</span></div></div></header>'
def render(fname,title,active,content):
    head=f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#030509"><meta name="description" content="{e('CK Cameron – engineering leadership, distributed systems, software and community work.')}"><title>{e(title)} | CK Cameron</title><link rel="icon" href="assets/favicon.svg" type="image/svg+xml"><link rel="stylesheet" href="assets/style.css"><link rel="stylesheet" href="assets/terminal.css"><link rel="stylesheet" href="assets/cyber.css"><link rel="stylesheet" href="assets/hud.css"><link rel="stylesheet" href="assets/cube.css"><script defer src="assets/app.js"></script><script defer src="assets/ascii-shader.js"></script><script defer src="assets/terminal.js"></script><script defer src="assets/cube.js"></script></head>
<body class="{'home-page' if fname=='index.html' else 'subpage'}"><canvas id="ascii-field" aria-hidden="true"></canvas><a class="skip" href="#main">Skip to content</a>{nav(active)}
<main id="main" class="shell" tabindex="-1"><div class="holo-tools"><span class="signal">◈ SYSTEM // LOCAL INTERFACE</span><button id="motion-toggle" type="button" aria-pressed="false" class="motion-toggle">Motion: on</button></div>{content}</main>
<footer class="footer"><div class="shell"><span>{link("mailto:"+P["email"],P["email"],"teal")} · Original work © 2026 CK Cameron / CK Cameron Media, LLC · All rights reserved.</span><span>{link("about.html#connect","Connect")} · {link("privacy.html","Privacy & attribution")} · {link(P["github"],"GitHub ↗")}</span></div></footer></body></html>'''
    (SITE/fname).write_text(head)
def fdate(value):
    try:return datetime.fromisoformat(value).strftime("%d %b %Y")
    except (ValueError,TypeError):return ""
def activity():
    rows=[]
    for item in A.get("entries",[])[:14]:
        source=item["source"]
        rows.append(f'<article class="feed-row" data-source="{e(source)}"><div><span class="source-badge" data-source="{e(source)}">{e(source)}</span><div class="date">{e(fdate(item["date"]))}</div></div><div>{link(item["url"],item["title"])}<p>{e(item["detail"])}</p></div></article>')
    if not rows: rows.append('<p class="empty">No public entries are available yet. The feed refresh will populate this panel.</p>')
    statuses=''.join(f'<li><span>{e(k)}</span><span>{e(v)}</span></li>' for k,v in A.get("statuses",{}).items())
    return '<section class="card"><div class="activity-head"><h3>activity.stream</h3><label class="meta" for="feed-filter">Source <select class="filter" id="feed-filter"><option value="all">All sources</option>'+''.join(f'<option>{x}</option>' for x in ["GitHub","CommonWealth","Substack","LinkedIn"])+'</select></label></div><p class="meta" id="feed-count">'+str(len(A.get("entries",[])[:14]))+' updates shown</p>'+''.join(rows)+'<p id="feed-empty" class="empty hidden">No public entries from this source in the latest snapshot.</p><p class="footnote">Last checked: '+e(fdate(A.get("checked_at")) or 'Not yet checked')+'. Public sources only.</p><ul class="status-list">'+statuses+'</ul></section>'
def calendar():
    rows=[]
    for item in A.get('events',[]):
        rows.append(f'<div class="feed-row"><div class="date">{e(fdate(item["date"]))}</div><div>{link(item["url"],item["title"])}<p>{e(item["source"])}</p></div></div>')
    return '<section class="card"><h3 class="gold">upcoming.public</h3><p>Public appearances, talks, community meetings and events.</p>'+(''.join(rows) or '<div class="empty">No verified upcoming public events in the current snapshot.</div>')+'<p class="footnote">Only deliberately published events appear here. Private calendar details are excluded.</p>'+link("https://commonwealthcollective.website/calendar","Collective calendar ↗","button")+'</section>'
home=f'''
<div class="terminal-line"><span class="terminal-dot"></span><span class="prompt">root@portfolio:~$</span> whoami <span class="right">SYSTEMS / SOFTWARE / COMMUNITY</span></div>
<div class="holo-stage home-command-deck">
<section class="hero-main cube-panel" aria-labelledby="profile-title"><span class="panel-kicker"><span aria-hidden="true">◈</span> 01 / NAVIGABLE CUBE</span><span class="eyebrow">ENGINEER // ARCHITECT // ORGANIZER</span><h1 id="profile-title"><span>CK</span> Cameron.</h1>{cube_hub()}<p class="cube-tagline">Infrastructure without fragility. Engineering leadership without ego.</p></section>
<section class="console-panel" aria-labelledby="console-title"><div class="panel-kicker"><span aria-hidden="true">◈</span> 02 / GUEST CONSOLE <a href="terminal.html">FULL SCREEN ↗</a></div><h2 id="console-title" class="visually-hidden">Interactive terminal</h2><section id="portfolio-terminal" class="portfolio-terminal" data-kagi-api="/api/demo"><noscript>Enable JavaScript for the interactive terminal.</noscript></section></section>
<aside class="terminal-card" aria-label="Profile dossier"><div class="window-bar"><i></i><i></i><i></i><span>03 / profile.json</span></div><div class="profile-shell"><div class="portrait-row">{img("assets/brands/ck.jpg","CK Cameron profile portrait","portrait")}<div><p class="alias">ckcameron</p><span class="meta">Los Angeles, CA<br>People's Republic of Portland, OR</span></div></div><hr class="divider"><dl><dt>role</dt><dd>Engineering leader<br>Enterprise systems architect<br>{e(P["media_title"])}{media_brand()}</dd><dt>focus</dt><dd>Distributed storage · cloud<br>Reliability · security</dd><dt>languages</dt><dd>EN · JP · DE · ES</dd><dt>interests</dt><dd>Systems · mutual aid · cats</dd></dl><hr class="divider"><div class="cmd">$ cat about_me.md<br>{link("about.html","Read more ↗")} · {link("mailto:"+P["email"],P["email"])}<br>{link("about.html#contact-key","GPG / public key ↗")} · {link("https://commonwealthcollective.website/","CommonWealth ↗")}</div></div></aside>
</div>
<div class="metrics"><div class="metric"><b>Multi-EB</b><span>Built multi-exabyte national laboratory storage</span></div><div class="metric"><b>{e(P["leadership"]["team_scope"])}</b><span>People in teams and organizations I’ve managed</span></div><div class="metric"><b>3–5</b><span>Engineering managers reporting to me</span></div><div class="metric"><b>65%</b><span>Support resolution time reduction</span></div></div>
<section class="card home-summary" aria-label="Portfolio overview"><p class="lead">I design, build and lead complex distributed systems, from exabyte-scale object storage to enterprise cloud platforms and robotics infrastructure. I also build open-source software and community institutions, because technology should serve people.</p>{buttons([("career.html","01 / VIEW CV"),("achievements.html","02 / CASE STUDIES"),("software.html","03 / SOFTWARE"),("advocacy.html","04 / COMMUNITY"),("terminal.html","05 / TERMINAL"),("https://commonwealthcollective.website/","06 / COMMONWEALTH ↗")])}</section>
{heading("Latest activity","tail -f public.log")}
<div class="two-col">{activity()}<div>{calendar()}<div class="spacer"></div>{card("Featured project: Kagi","Rust distributed object storage with Raft metadata, failure-aware placement, erasure coding and an experimental web console.",buttons([("software-kagi.html","Explore Kagi"),(P["projects"][0]["url"],"GitHub ↗")]))}</div></div>
{heading("Selected work at scale","projects.index")}
{case_cards([row for row in CASES if row["id"] in {"national-labs","amazon-risk","graymatter-infrastructure","dlr"}])}
{buttons([("achievements.html","All major case studies")])}
{heading("Where I’ve worked","experience.index")}
<div class="brand-strip">{''.join(logo_link(x) for x in P["career"])}</div>
<p class="footnote">Organization marks identify past professional experience, not sponsorship or endorsement.</p>'''
render("index.html","Engineering portfolio","Home",home)
terminal=desc("06 / terminal","Guest console","Explore in a lightweight browser simulator or launch a real, offline Zsh Linux guest. Navigate portfolio pages, find Easter eggs and try Kagi; there is no remote host shell or persistent visitor state.")
terminal+='<section id="portfolio-terminal" class="portfolio-terminal" data-kagi-api="/api/demo"><noscript>Enable JavaScript for the interactive terminal.</noscript></section>'+buttons([("architecture.html","Architecture & deployment"),("software-kagi.html","Kagi project")])
render("terminal.html","Interactive terminal","Terminal",terminal)
site_diagram,kagi_diagram,aws_diagram=views()
architecture=desc("07 / architecture","Under the hood","Three logical diagrams reveal how the public portfolio, Kagi object store, and the proposed on-demand AWS sandbox work. Motion can be disabled in the page controls.")
architecture+=heading("01 / Portfolio build and delivery")+site_diagram+card("Multi-region static origin, dynamic public data","The build retrieves deliberately public data, generates static HTML, and validates it. CloudFront automatically scales global edge delivery and combines Shield Standard with WAF request filtering and rate limits. The primary private, versioned AES-256 encrypted S3 Standard origin in us-west-2 replicates new object versions asynchronously to us-east-2; CloudFront can fail over static reads to the replica on defined origin errors. Both buckets span at least three AZs. The custom-domain plan supports TLS 1.2 and 1.3; hybrid ML-KEM is available only on compatible TLS 1.3 clients. Live handshake, recovery and SSL Labs checks are required; no verified grade or complete post-quantum claim is made yet.")
architecture+=heading("02 / Kagi logical storage architecture")+kagi_diagram+card("Object storage and consensus","Kagi's native and S3-compatible surfaces route operations through namespace/metadata consensus and failure-aware placement. Replication or erasure coding distributes data across storage nodes. This is a logical overview, not a performance claim.",buttons([("software-kagi.html","Kagi project"),(P["projects"][0]["url"],"Kagi source ↗")]))
architecture+=heading("03 / Isolated visitor sandbox (proposed AWS deployment)")+aws_diagram+card("Real Kagi, not remote-shell access","The optional us-west-2 broker starts at most four disposable Fargate sessions, each limited to 30 minutes and a 90-second idle lease, across eligible AZ subnets. Every visitor has a tiny native cluster in one task and strictly allowlisted object commands; individual sessions do not survive task loss. Regional API Gateway, WAF, Lambda and DynamoDB handle request load within hard application session limits. A browser close is best effort; server-side expiration, a separately reserved sweeper and watchdog are authoritative. No visitor data is replicated to the static backup. This architecture has not yet been deployed or verified in the dedicated AWS account.")
architecture+=heading("04 / Browser-local Zsh guest")+card("Real shell, no remote host access", "Start the optional real Zsh 5.9 guest with Oh My Zsh and Powerlevel10k inside your browser. An offline Linux virtual machine runs in a dedicated Web Worker, with 128 MiB RAM, no NIC or host filesystem, short session and output limits, and no persistent guest state. Fixed portfolio links, hidden cat art, games, opt-in diagnostics and explicit Kagi actions are available. Native Kagi uses a separately gated API; the shell remains offline.",buttons([("terminal.html","Try real Zsh →"),("assets/zsh/SOURCES.html","Guest source & licenses ↗")]))
architecture+='<section id="deploy">'+heading("05 / Reproduce the environment")+card("Infrastructure and source bundle","Download the deployable, reviewable code bundle. CloudFormation and Terraform manage the site, while the optional sandbox has its own deployment artifacts. Use your own dedicated AWS account, short-lived credentials and reviewed spending limits. Registrar delegation remains manual: the deployment prints ACM validation CNAMEs and the CloudFront hostname; the optional Route 53 stack stages apex and www aliases plus DNSSEC signing. Route 53 is a staged migration option (*), not proof of active delegation. Static content is replicated and verified before cache invalidation.",buttons([("downloads/portfolio-deployment.zip","Download source and IaC ↓"),("https://github.com/ckcameron/kagi-object-store","Kagi source ↗")]))+'<p class="footnote">The downloadable source contains no cloud credentials, live account IDs, session tokens, visitor uploads or private calendar data. Read the included deployment instructions and review the change set before creating billable resources.</p></section>'
render("architecture.html","System architecture","Terminal",architecture)

career=desc("01 / career","Curriculum vitae","Engineering leadership · Enterprise cloud architecture · Distributed systems. Select any position for responsibilities, results and systems.")
career+=buttons([("leadership.html","Leadership"),("achievements.html","Major accomplishments"),("education.html","Education")])+heading("Professional experience")
for row in P["career"]:
    career+=f'<article class="card job-card job-stack">{logo_link(row)}<div class="job-content"><p class="job-date">{e(row["dates"])}</p><h3>{e(row["company"])}</h3><b>{e(row["role"])}</b><p>{e(row["summary"])}</p>{link("career-"+row["id"]+".html","View role & accomplishments →","button")}</div></article>'
career+=heading("Education and languages")+card("Portland State University · BA Sociology","2003–2007 · Professional experience living and working in Japan.",buttons([("education.html","Education details"),("skills.html","Language proficiencies")]))
render("career.html","Career & CV","Career",career)
for row in P["career"]:
    content=f'<div class="breadcrumbs">{link("career.html","Career")} / {e(row["company"])}</div>'+desc("Career / "+row["dates"],row["company"],row["role"])+f'<div class="card detail-panel">{logo_link(row)}<p>{e(row["summary"])}</p><div class="detail-block"><h2>Responsibilities</h2>{bullets(row["responsibilities"])}</div><div class="detail-block"><h2>Selected accomplishments</h2>{bullets(row["outcomes"])}</div><div class="detail-block"><h2>Technology & practice</h2>{tags(row["stack"])}</div>{buttons([("career.html","Back to CV"),(row["url"],"Organization ↗")])}</div>'
    related=[case for case in CASES if case.get("related")==row["id"]]
    if related: content+=heading("Selected engagements")+case_cards(related)
    render("career-"+row["id"]+".html",row["company"],"Career",content)
software=desc("02 / software","Software & research","Independent open-source projects, experimental systems, upstream contributions and community software. Project status is intentionally explicit.")
software+='<div class="grid-3">'+''.join(f'<article class="card project-card"><div class="project-id">{e(row["language"])} / {e(row["status"])}</div><h3>{e(row["name"])}</h3><p>{e(row["summary"])}</p>{tags(row["tags"])}{buttons([("software-"+row["id"]+".html","Details →"),(row["url"],"GitHub ↗")])}</article>' for row in P["projects"])+'</div>'
render("software.html","Software","Software",software)
for row in P["projects"]:
    content=f'<div class="breadcrumbs">{link("software.html","Software")} / {e(row["name"])}</div>'+desc("Software / "+row["status"],row["name"],row["summary"])+f'<div class="card detail-panel"><div class="project-id">{e(row["language"])}</div><h3>What it explores</h3><p>{e(row["details"])}</p>{tags(row["tags"])}{buttons([(row["url"],"Source on GitHub ↗"),(row.get("site"),"Project site ↗"),("software.html","Back to projects")])}</div>'
    if row["id"]=="kagi":content+=heading("See the project in action")+card("Authentic demo and benchmark recordings","Explore configuration, demo lifecycle, live console and measured workload recordings in the repository README.",buttons([(row["url"]+"#see-kagi-in-action","View recorded demos ↗")]))
    render("software-"+row["id"]+".html",row["name"],"Software",content)
adv=desc("03 / advocacy","Advocacy & activism","I care about community, open knowledge, queer and trans liberation, mutual aid, anti-racism and resisting oppression. Building systems for people is not separate from those values.")
adv+='<div class="grid-2">'+''.join(f'<article id="{e(row["id"])}" class="card"><div class="job-card">{logo_link(row,"name")}<div><p class="job-date">{e(row["role"])}</p><h3>{e(row["name"])}</h3><p>{e(row["body"])}</p>{link(row["url"],"Organization ↗","button") if row["url"] else ""}</div></div></article>' for row in P["advocacy"])+'</div>'
render("advocacy.html","Advocacy & activism","Advocacy",adv)
leader=desc("04 / leadership","Leadership is engineering, too.",P["leadership"]["summary"])
leader+=f'<div class="metrics"><div class="metric"><b>{e(P["leadership"]["team_scope"])}</b><span>People in teams and organizations I’ve managed</span></div><div class="metric"><b>{e(P["leadership"]["direct_manager_reports"])}</b><span>Direct engineering-manager reports</span></div><div class="metric"><b>8</b><span>Global systems support and solutions groups</span></div><div class="metric"><b>−65%</b><span>Scality support resolution time</span></div></div>'
leader+='<div class="grid-2">'+card("From architecture to execution","Technical credibility comes from designing, building, operating and recovering systems, not simply from having an org chart.",bullets(["Enterprise-scale storage and cloud architecture","Systems reliability, recovery and operational risk","Deployment pipelines, manufacturing systems and developer productivity"]))+card("Build the team, not the bottleneck",P["leadership"]["philosophy"],bullets(["Management of engineering managers and global groups","Organizational and technical strategy","Practice leadership and customer advocacy"]))+card("Navigate complexity and change",P["leadership"]["complexity"]) + card("Hold ourselves accountable","Measure the results that matter: reliability, time to recovery, customer experience, deployment quality and engineering sustainability. At Scality, surveyed customer satisfaction increased 20%.")+'</div>'
leader+=heading("Leadership in practice")+case_cards([row for row in CASES if row["id"] in {"aws-enterprise","amazon-risk","graymatter-infrastructure","graymatter-product"}])
leader+=heading("Leadership context")+buttons([("career-scality.html","Scality"),("career-aws.html","AWS"),("career-graymatter.html","GrayMatter Robotics"),("advocacy.html","Community leadership")])
render("leadership.html","Engineering leadership","Career",leader)
ach=desc("04 / selected work","Major accomplishments & projects","Firsthand accounts of projects I personally led or built, from multi-exabyte scientific storage to global Amazon.com transportation systems, enterprise transformation and engineering organization design.")
ach+='<div class="metrics"><div class="metric"><b>Multi-EB</b><span>National laboratory storage systems</span></div><div class="metric"><b>Global</b><span>Amazon.com transportation systems</span></div><div class="metric"><b>~80%</b><span>Travel for nationwide AWS engagements</span></div><div class="metric"><b>3–5</b><span>Engineering-manager direct reports</span></div></div>'
for group,ids in [
    ("Space science, research and archives",{"dlr","national-labs","vatican","nasa"}),
    ("Global transportation and enterprise cloud",{"amazon-risk","amazon-telematics","american-genetics","aws-enterprise"}),
    ("Robotics, engineering leadership and product",{"graymatter-infrastructure","graymatter-product"}),
]:
    ach+=heading(group)+case_cards([row for row in CASES if row["id"] in ids])
ach+='<section id="notable-organizations">'+heading("Notable organizations","client and organization index")+'<div class="brand-strip">'+''.join(logo_link(row,"name") for row in P["clients"] if not row.get("additional_customer"))+'</div>'
ach+=heading("Other customers I’ve worked with")+'<p>Across my career, I have worked with these additional customer organizations:</p><div class="brand-strip">'+''.join(logo_link(row,"name") for row in P["clients"] if row.get("additional_customer"))+'</div><p class="footnote">These organization names identify my prior project and customer experience, not a list of direct employers. Links refer to the organizations themselves, not independent verification of my personal contributions or endorsement by the organizations. Restricted or unavailable marks are represented by text.</p></section>'
ach+=heading("Additional experience")+ '<div class="grid-2">'+card("High-throughput spam-filtering infrastructure","Cloudmark: operated global telecommunications and ISP filtering infrastructure; directed zero-downtime border-network work and optimized storage throughput.",buttons([("career-cloudmark.html","Cloudmark experience")]))+card("Community infrastructure","CommonWealth Collective and Free Geek: community organizing, open technology and participatory governance.",buttons([("advocacy.html","Community work")]))+'</div>'
render("achievements.html","Major accomplishments","Expertise",ach)
for row in CASES:
    content=f'<div class="breadcrumbs">{link("achievements.html","Case studies")} / {e(row["title"])}</div>'+desc(row["domain"],row["title"],row["intro"])
    content+=f'<div class="two-col"><article class="card detail-panel"><div class="detail-block"><h2>My role</h2><p>{e(row["lead"])}</p></div><div class="detail-block"><h2>What I led and built</h2>{bullets(row["work"])}</div><div class="detail-block"><h2>Engineering significance</h2><p>{e(row["takeaway"])}</p></div>{tags(row["tags"])}{buttons([("achievements.html","All case studies"),("career-"+row["related"]+".html" if row.get("related") else None,"Related career role")])}</article><aside class="card"><h3>Project context</h3>{case_brands(row)}<div class="detail-block"><h2>Scope</h2><p>{e(row["scale"])}</p></div><p class="footnote">This is a personal professional account. Organization names and marks are for identification only; links do not imply sponsorship or endorsement. No confidential client configuration, data or operational detail is included.</p></aside></div>'
    render("case-"+row["id"]+".html",row["title"],"Expertise",content)
sk=desc("04 / technical breadth","Technologies, languages & skills","Technical specialties, systems I work with, languages I speak and the disciplines that keep me curious.")
sk+='<div class="grid-2">'+''.join(f'<article class="card"><h3>{e(k)}</h3>{tags(v)}</article>' for k,v in P["skills"].items())+'</div>'+heading("Languages")
sk+='<div class="grid-2">'+''.join(card(n,l) for n,l in P["languages"])+'</div>'+heading("Things that fascinate me")+card("Always learning","I am fascinated by the hard problems at the intersection of systems, mathematics, security and human communities.",bullets(P["fascinations"]))
render("skills.html","Technologies & skills","Expertise",sk)
edu=desc("01 / education","Portland State University","Bachelor of Arts, Sociology · 2003–2007 · Portland, Oregon")
edu+=f'<div class="card job-card">{brand("Portland State University","psu.svg")}<div><h3>A sociologist’s perspective on engineering</h3><p>Studying sociology gave me a framework for thinking about organizations, social structures, power and institutions. Those questions continue to inform my approach to systems architecture, leadership and community organizing.</p></div></div>'+heading("Campus and community")+card("Queer Resource Center","My founding work at Portland State centered on creating resources, community and advocacy for queer students.",buttons([("https://www.pdx.edu/queer-resource-center/","QRC ↗"),("advocacy.html#qrc","Advocacy")]))+heading("International experience")+card("Japan","I have lived and worked in Japan. I speak Japanese at professional proficiency; that experience informs my cross-cultural perspective and communication.",buttons([("skills.html","Language proficiencies")]))
render("education.html","Education","Career",edu)
about=desc("05 / about me","Hello, I’m CK.","Engineer, scientist, autistic humanist, cat dad, romantic and lifelong troublemaker. Based in LA, originally from the People's Republic of Portland, Oregon.")
about+=f'<section class="card profile-hero">{img("assets/brands/ck.jpg","CK Cameron profile portrait","portrait")}<div><h3>More than the job title</h3><p><strong>{e(P["media_title"])}</strong></p>{media_brand()}<p>My professional life revolves around systems, engineering and the people who build them. My personal life is just as varied: music, making things, growing things, learning and exploring. I’ve lived and worked in Japan and carry that experience with me.</p><p class="meta">Location: LA, California<br>Hometown: People&#39;s Republic of Portland, Oregon<br>Email: {link("mailto:"+P["email"],P["email"])}</p></div></section>'
about+=heading("Interests","hover / focus / tap to preview")
def interest_links(key,label):
    # Owner-supplied photos are deployed separately from source. Keep the
    # original illustrations for every non-cat interest.
    if key=="cats":
        return f'<a class="interest-link" href="assets/cats/together.jpg">Cat dad<span class="peek" aria-hidden="true">{img("assets/cats/together.jpg","")}<span>Ayka &amp; The Cattywampas</span></span></a>'+''.join(f'<a class="interest-link" href="assets/cats/{slug}-1.jpg">{e(name)}<span class="peek" aria-hidden="true">{img("assets/cats/"+slug+"-2.jpg","")}<span>{e(name)}</span></span></a>' for slug,name in (("ayka","Ayka"),("cattywampas","The Cattywampas")))
    return f'<a class="interest-link" href="assets/interests/{e(key)}.svg">{e(label)}<span class="peek" aria-hidden="true">{img("assets/interests/"+key+".svg","")}<span>{e(label)}</span></span></a>'
about+='<section class="card" id="interests"><p>Outside of engineering, I’m a '+e("cat dad")+' (Ayka and The Cattywampas), with a lifelong love of music, plants, practical craft, being outdoors and pushing back against the unjust. These links open my cats’ photos and original illustrations of other interests; hover, keyboard-focus or tap to preview each picture.</p><div class="interest-grid">'+''.join(interest_links(key,label) for key,label in P["interests"])+'</div></section>'
about+=heading("Values and worldview")+f'<section class="card" id="values"><p>These are my self-descriptions, not a demand that anyone else share them. I believe that solidarity, free inquiry, reason, equality and mutual aid are foundational to building a decent world.</p><div class="value-cloud">{"".join("<span>"+e(v)+"</span>" for v in P["values"])}</div></section>'
about+=heading("Connect and explore")+f'<section class="card" id="connect"><p>Find my work, writing and community projects, or reach me directly.</p>{buttons([(P["github"],"GitHub ↗"),(P["linkedin"],"LinkedIn ↗"),(P["substack"],"Substack ↗"),(P["patreon"],"Patreon ↗"),(P["discord"],"Discord ↗"),("mailto:"+P["email"],"Email")])}<p class="footnote">{"Patreon and Discord links will appear once the public profile and invite URLs are supplied." if not (P["patreon"] and P["discord"]) else ""}</p><h3>Projects</h3><div class="links">{"".join(link(x["url"],x["name"]+" ↗","button") for x in P["projects"])}</div></section>'
gpg=P["gpg"]
about+='<section id="contact-key" class="card"><h3>OpenPGP contact key</h3><p>Use my public key for encrypted correspondence or signature verification. The fingerprint below is for the newer key published with the verified contact address on my GitHub account.</p><p class="meta">'+e(gpg["algorithm"])+' · expires '+e(gpg["expires"])+'</p><p class="key-fingerprint">'+e(gpg["fingerprint"])+'</p>'+buttons([(gpg["url"],"Download armored public key ↓"),(gpg["source"],"Compare with GitHub ↗"),("https://commonwealthcollective.website/","CommonWealth Collective ↗")])+'</section>'
render("about.html","About me","About me",about)
privacy=desc("Site notes","Privacy & attribution","A public portfolio designed with privacy, accessibility and provenance in mind.")
privacy+=card("Public data only","The site displays public article links, public repository events and commits, and explicitly public event entries. The LinkedIn stream is curated from public permalinks. No private calendar, direct messages, cookies, analytics, third-party scripts or secret tokens are included in the static pages. The optional visitor sandbox uses transient session credentials and short-lived task state, not marketing or tracking cookies. Its infrastructure may process IP addresses and short-lived operational metadata to serve and protect requests. Do not upload personal or sensitive data. The opt-in real Zsh guest boots in a dedicated browser worker with RAM-only state and no network adapter or shared host filesystem. The explicitly invoked terminal inspect command requests your public-facing connection IP from this site’s CloudFront edge, not a third-party service. This may identify a VPN, proxy, NAT or other shared egress. The edge reflects only the IP already observed for that connection; the response is not cached, no diagnostic telemetry is added, and normal access/security/WAF handling still applies. Coarse browser and OS family, timezone and API capability labels are computed and displayed locally, not sent in the request. Inspection does not scan ports, query credentials or infer negotiated TLS details. Location is separately requested only when explicitly invoked and approved through your browser, and is displayed coarsely without persistence.")+heading("Artwork and credits")+card("Visual attribution","Interest illustrations are original site assets. The CK Cameron Media, LLC logo is used here with the owner’s authorization. Other organization logos and marks belong to their respective owners and are displayed solely to identify organizations. No endorsement is implied.")
if (ROOT/"data/brands.json").exists():privacy+='<div class="card"><ul>'+''.join(f'<li>{link(x["source"],x["file"]+" · source")}</li>' for x in json.loads((ROOT/"data/brands.json").read_text()))+'</ul></div>'
render("privacy.html","Privacy & attribution","About me",privacy)
(SITE/"assets/favicon.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect rx="10" width="64" height="64" fill="#101a29"/><path d="m13 20 13 12-13 12m17 0h20" fill="none" stroke="#57e2c6" stroke-width="6"/></svg>')
# Static HTTPS hosting artifacts: no private dates, API credentials or source configuration are published.
print("Built",len(list(SITE.glob("*.html"))),"pages")
