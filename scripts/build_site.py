#!/usr/bin/env python3
"""Build independent, semantic static HTML pages from owner-approved public data."""
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from html import escape
import json,sys
ROOT=Path(__file__).resolve().parents[1]
SITE=ROOT/"site"
TZID=ROOT/"scripts/zsh/tzdata/America/Los_Angeles"
if TZID.is_file():
    with TZID.open("rb") as tzfile:PACIFIC=ZoneInfo.from_file(tzfile,key="America/Los_Angeles")
else:PACIFIC=ZoneInfo("America/Los_Angeles")
P=json.loads((ROOT/"data/profile.json").read_text())
RESUMES=json.loads((ROOT/"data/resumes.json").read_text()) if (ROOT/"data/resumes.json").exists() else []
A=json.loads((ROOT/"data/activity.json").read_text()) if (ROOT/"data/activity.json").exists() else {"entries":[],"events":[],"statuses":{},"checked_at":None}
def e(s):return escape(str(s),quote=True)
def link(url,text,cls=""):
    return f'<a href="{e(url)}"'+(f' class="{e(cls)}"' if cls else '')+f'>{e(text)}</a>'
def tag(x):return f'<span class="tag">{e(x)}</span>'
def tags(seq):return '<div class="skill-list">'+''.join(map(tag,seq))+'</div>'
def img(path,alt,cls=""):
    return f'<img src="{e(path)}" alt="{e(alt)}"'+(f' class="{e(cls)}"' if cls else '')+' decoding="async">'
def brand(name,file,background=None):
    if file and (SITE/'assets/brands'/file).is_file():
        light=" light" if background=="light" or (background is None and file in {"aws.svg","psu.svg","freegeek.svg","rnw.jpg","smyrc.png","cloudmark.png","dlr.svg","ornl.svg","llnl.svg","llnl.png","lanl.svg","uaf.svg","uaf.png","amazon.svg"}) else ""
        asset=img("assets/brands/"+file,name+" logo").replace(' decoding=',' loading="lazy" decoding=')
        return f'<div class="brand-box{light}">{asset}</div>'
    return f'<div class="brand-box"><span>{e(name)}</span></div>'
def media_brand():
    """Owner-provided mark, kept readable on a light inset against the dark HUD."""
    return f'<div class="brand-box light media-brand">{img("assets/brands/"+P["media_logo"],"CK Cameron Media, LLC logo")}</div>'
def logo_link(row,namekey="company"):
    b=brand(row[namekey],row.get('logo'),row.get("logo_background"))
    return f'<a href="{e(row["url"])}" aria-label="{e(row[namekey])} official website">{b}</a>' if row.get('url') else b
def roster_link(row):
    """Always display the organization's name even if its logo is available."""
    name=row["name"]
    logo=row.get("logo")
    if logo and (SITE/'assets/brands'/logo).is_file():
        mark=brand(name,logo,row.get("logo_background"))+'<span class="roster-name">'+e(name)+'</span>'
    else:
        mark='<span class="roster-name roster-text-only">'+e(name)+'</span>'
    return f'<a class="roster-item" href="{e(row["url"])}">{mark}</a>' if row.get("url") else f'<div class="roster-item">{mark}</div>'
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
# Generate a complete navigable cube for every public deep link. The visitor's
# guest exists exactly once per document, on the primary CK Cameron face. JS can load an
# internal detail into its correct face without navigating away from that VM.
PAGE_CONTENTS={}
CUBE_FACES=[
    ("profile","front","CK Cameron","01 / ZSH PROFILE"),
    ("software","back","Development","02 / SOURCE"),
    ("career","left","Career","03 / EXPERIENCE"),
    ("community","bottom","Activism","04 / VOLUNTEERING"),
    ("personal","top","Personal","05 / INTERESTS"),
    ("home","right","Services Offered","06 / CONSULTING")
]
def face_for_page(fname):
    if fname in {"index.html","terminal.html","profile.html","blog.html"}:return "profile"
    if fname=="services.html":return "home"
    if fname in {"index.html","calendar.html","privacy.html"}:return "profile"
    if fname=="about.html" or fname.startswith("personal-"):return "personal"
    if fname in {"advocacy.html","commonwealth.html"}:return "community"
    if fname=="architecture.html" or fname.startswith("software"):return "software"
    return "career"
def render(fname,title,active,content):
    PAGE_CONTENTS[fname]=(title,active,content)
def nav_subpages(key):
    return {
        "profile":[("profile.html#profile-activity","Recent Activity"),("profile.html#profile-calendar","Calendar"),("blog.html","Blog")],
        "software":[("software-kagi-demo.html","Kagi demo"),*[(f"software-{row['id']}.html",row["name"]) for row in P["projects"]]],
        "career":[*[(f"career-{x['id']}.html",x['company']) for x in P["career"]],("achievements.html","Leadership and Accomplishments"),("career.html#resume-downloads","Tailored resumes")],
        "community":[("commonwealth.html","CommonWealth Collective")],
        "personal":[("personal-interests.html","Interests and Hobbies"),("personal-cats.html","Cats & Photographs")],
        "home":[("services.html#service-engineering-consultation","Engineering consultation"),("services.html#service-enterprise-cloud-and-systems-architecture","Enterprise cloud and systems architecture"),("services.html#service-custom-software-development","Custom software development"),("services.html#service-systems-migrations","Systems migrations"),("services.html#service-engineering-leadership-consulting","Engineering leadership consulting"),("services.html#service-contact","Discuss a project")]
    }[key]
def cube_hub(fname,overview):
    face_key=face_for_page(fname)
    is_detail=fname not in {"index.html","terminal.html","about.html","career.html","software.html","advocacy.html","services.html"}
    detail=PAGE_CONTENTS[fname][2] if is_detail else ""
    faces=[];controls=[]
    fallback={"home":"services.html","profile":"index.html","software":"software.html","career":"career.html","personal":"about.html","community":"advocacy.html"}
    for key,position,title,label in CUBE_FACES:
        selected=key==face_key
        detail_selected=selected and is_detail
        detail_content=detail if detail_selected else ""
        detail_attr="" if detail_selected else " hidden"
        overview_attr=" hidden" if detail_selected else ""
        slot_content=terminal if selected else ""
        faces.append(f'<section class="cube-face" id="cube-face-{key}" data-face="{key}" data-position="{position}" aria-label="{e(title)} face"><header class="cube-face-heading"><span class="cube-face-kicker">{e(label)}</span><span class="cube-face-label">{e(title)}</span><a class="cube-back" href="index.html#face={key}" data-face-target="{key}"{detail_attr}>‹ Face overview</a></header><div class="cube-face-body" tabindex="0" aria-label="{e(title)} content"><div class="cube-overview"{overview_attr}>{overview[key]}</div><div class="cube-detail" data-page="{e(fname) if detail_selected else ""}"{detail_attr}>{detail_content}</div><div class="cube-terminal-slot" hidden>{slot_content}</div></div></section>')
        sub=''.join(link(href,text) for href,text in nav_subpages(key))
        controls.append(f'<div class="cube-nav-item"><a class="cube-select" href="{fallback[key]}" data-face-target="{key}" aria-controls="cube-face-{key}" aria-current="{str(selected).lower()}">{e(title)}</a><button type="button" class="cube-menu-toggle" aria-label="Show {e(title)} pages" aria-controls="nav-menu-{key}" aria-expanded="false">▾</button><div class="cube-dropdown" id="nav-menu-{key}" hidden>{sub}</div></div>')
    return '<section class="cube-hub" aria-label="Portfolio navigation cube"><nav class="cube-controls" aria-label="Choose a cube face">'+''.join(controls)+'</nav><aside id="site-map-drawer" class="site-map-drawer" aria-label="Site map and guest files" hidden><header><h2>Site map / guest files</h2><button id="site-map-close" type="button" aria-label="Close site map">×</button></header><p>Read-only view of the shipped guest snapshot, not live edits. Hidden metadata and other system files are omitted. Expand folders to see shipped files. Copy a directory command for the native terminal.</p><div id="site-map-tree"></div><p id="site-map-feedback" role="status"></p></aside><div class="cube-scene"><div class="cube-ambient" aria-hidden="true"></div><div class="cube-object" id="portfolio-cube" data-active-face="'+face_key+'">'+''.join(faces)+'</div></div><p class="cube-status" id="cube-status" aria-live="polite">Face '+str([f[0] for f in CUBE_FACES].index(face_key)+1).zfill(2)+' / 06</p></section>'
def render_document(fname,overview):
    title=PAGE_CONTENTS[fname][0]
    page_title="CK Cameron Media, LLC" if fname=="index.html" else "CK Cameron Media, LLC | "+title
    logo=img("assets/brands/ck-cameron-media-horizontal-outline.png","CK Cameron Media, LLC","company-logo")
    ascii_mark=e((SITE/"assets/brands/interrobang-ascii.txt").read_text())
    legal=fname in {"privacy.html","architecture.html","software-repositories.html","software-linuxulator.html","leadership.html","education.html","skills.html"}
    body_content=PAGE_CONTENTS[fname][2] if legal else cube_hub(fname,overview)
    map_button='' if legal else '<button id="site-map-toggle" class="site-map-toggle" aria-label="Site map / guest files" aria-controls="site-map-drawer" aria-expanded="false" type="button">☰ Site map</button>'
    head=f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,interactive-widget=resizes-content"><meta name="theme-color" content="#030509"><meta name="description" content="CK Cameron Media, LLC — engineering leadership, distributed systems, software and community work."><title>{e(page_title)}</title><link rel="alternate" hreflang="en" href="{e(fname)}?lang=en"><link rel="alternate" hreflang="de" href="{e(fname)}?lang=de"><link rel="alternate" hreflang="ja" href="{e(fname)}?lang=ja"><link rel="alternate" hreflang="es" href="{e(fname)}?lang=es"><link rel="icon" href="assets/favicon.svg" type="image/svg+xml"><link rel="stylesheet" href="assets/style.css"><link rel="stylesheet" href="assets/terminal.css"><link rel="stylesheet" href="assets/cyber.css"><link rel="stylesheet" href="assets/hud.css"><link rel="stylesheet" href="assets/cube.css"><script defer src="assets/locale.js"></script><script defer src="assets/app.js"></script><script defer src="assets/ascii-shader.js"></script><script defer src="assets/terminal.js"></script><script defer src="assets/cube.js"></script><script defer src="assets/site-map.js"></script><script defer src="assets/public-calendar.js"></script></head>
<body class="cube-site {'home-page' if fname=='index.html' else 'subpage'}"><canvas id="ascii-field" aria-hidden="true"></canvas><pre class="brand-ascii" aria-hidden="true">{ascii_mark}</pre><a class="skip" href="#main">Skip to content</a><header class="company-header">{map_button}<a class="company-brand" href="index.html" data-face-target="profile">{logo}</a></header>
<main id="main" class="shell cube-main" tabindex="-1">{body_content}</main>
<footer class="footer"><div class="shell"><span>{link("mailto:"+P["email"],P["email"],"teal")} · Original work © 2026 CK Cameron Media, LLC · All rights reserved.</span><span><a href="privacy.html" target="_blank" rel="noopener" data-locale-link>Privacy &amp; attribution</a> · <a href="assets/zsh/SOURCES.html" target="_blank" rel="noopener" data-locale-link>Source &amp; licenses ↗</a> · {link(P["github"],"GitHub ↗")}</span><nav class="locale-links" aria-label="Automatic translation"><span>Automatic translation:</span> <a href="?lang=en" lang="en" hreflang="en" data-portfolio-language="en">English</a> · <a href="?lang=de" lang="de" hreflang="de" data-portfolio-language="de">Deutsch</a> · <a href="?lang=ja" lang="ja" hreflang="ja" data-portfolio-language="ja">日本語</a> · <a href="?lang=es" lang="es" hreflang="es" data-portfolio-language="es">Español</a><span data-locale-status role="status" hidden></span></nav></div></footer></body></html>'''
    (SITE/fname).write_text(head)
def pacific_date(value):
    try:
        parsed=datetime.fromisoformat(value)
        return parsed.astimezone(PACIFIC) if parsed.tzinfo is not None else None
    except (ValueError,TypeError,OverflowError):return None

def fdate(value,event=False):
    parsed=pacific_date(value)
    return parsed.strftime("%d %b %Y %H:%M %Z" if event else "%d %b %Y") if parsed else ""

def date_key(value):
    parsed=pacific_date(value)
    return parsed.date().isoformat() if parsed else ""
def activity(sources,stream_id,title,scroll=False):
    """Render a public-only source subset; each filter owns its own panel."""
    pool=[item for item in A.get("entries",[]) if item["source"] in sources]
    if len(sources)>1:
        counts={source:0 for source in sources};items=[]
        for item in pool:
            source=item["source"]
            if counts[source]<5:items.append(item);counts[source]+=1
    else:items=pool[:14]
    rows=[]
    for item in items:
        source=item["source"]
        rows.append(f'<article class="feed-row" data-source="{e(source)}" data-date="{e(date_key(item["date"]))}"><div><span class="source-badge" data-source="{e(source)}">{e(source)}</span><div class="date">{e(fdate(item["date"]))}</div></div><div>{link(item["url"],item["title"])}<p>{e(item["detail"])}</p></div></article>')
    statuses=''.join(f'<li><span>{e(k)}</span><span>{e(v)}</span></li>' for k,v in A.get("statuses",{}).items() if k in sources)
    filter_id=stream_id+"-filter"
    filters=(f'<label class="meta" for="{filter_id}">Source <select class="filter" id="{filter_id}" data-feed-filter><option value="all">All sources</option>'+''.join(f'<option>{e(x)}</option>' for x in sources)+'</select></label>') if len(sources)>1 else ''
    empty='empty hidden' if rows else 'empty'
    body=''.join(rows)+f'<p data-feed-empty class="{empty}">No public entries from this source in the latest snapshot.</p>'
    if scroll:body='<div class="dated-scroll" tabindex="0" aria-label="Scrollable public activity output">'+body+'</div>'
    return f'<section class="card activity-stream" data-activity-stream="{e(stream_id)}"><div class="activity-head"><h3>{e(title)}</h3>{filters}</div><p class="meta" data-feed-count>{len(items)} updates shown</p>'+body+f'<p class="footnote">Last checked: '+e(fdate(A.get("checked_at")) or 'Not yet checked')+'. Public sources only.</p><ul class="status-list">'+statuses+'</ul></section>'
def calendar(scroll=False):
    rows=[]
    for item in A.get("events",[]):
        if item.get("source") != "Public calendar":continue
        rows.append(f'<div class="feed-row" data-date="{e(date_key(item["date"]))}"><div class="date">{e(fdate(item["date"],event=True))}</div><div>{link(item["url"],item["title"])}<p>Personal public calendar</p></div></div>')
    status=A.get("statuses",{}).get("Public calendar","not configured · personal public calendar only")
    empty='empty hidden' if rows else 'empty'
    body=''.join(rows)+f'<div class="{empty}" data-calendar-empty>No verified personal public events are published in the current snapshot.</div>'
    if scroll:body='<div class="dated-scroll" tabindex="0" aria-label="Scrollable personal public calendar output">'+body+'</div>'
    return '<section class="card public-calendar"><h3>Personal public events</h3><p class="meta">'+e(status)+'</p>'+body+'<p class="footnote">Only deliberately published personal events appear here. Private calendar entries and organizational calendars are excluded.</p></section>'
SOCIAL_LINKS=[("LinkedIn",P["linkedin"]),("GitHub",P["github"]),("CommonWealth Collective","https://commonwealthcollective.org/"),("Substack",P["substack"]),("Patreon",P["patreon"])]
identity_social='<div class="identity-social" aria-label="Public profiles">'+''.join(link(url,label,"button") for label,url in SOCIAL_LINKS if url)+'</div><p class="identity-contact">Discord: '+e(P["discord_handle"])+'</p>'
identity_text=f'<div class="identity-text"><h2>{e(P["name"])} ({e(P["pronouns"])})</h2><p class="identity-contact">{link("mailto:"+P["email"],P["email"])} | {link(P["public_phone_uri"],P["public_phone"])}</p><p class="identity-location">Los Angeles, California</p><p class="identity-roles">{e(P["public_identity_roles"])}</p><p class="identity-key">GPG keygrip (last 8): {e(P["gpg"]["primary_keygrip"][-8:])} | {link(P["gpg"]["url"],"Public key")}</p></div>'
def calendar_workbench():
    ref=date_key(A.get("checked_at"))[:7]
    return '<section class="calendar-workbench" data-month="'+e(ref)+'"><div class="calendar-output"><section id="profile-activity">'+heading("Recent Activity")+'<p>Aggregated dated public activity from GitHub, LinkedIn and CommonWealth Collective. Source availability is shown below.</p>'+activity(("GitHub","LinkedIn","CommonWealth"),"profile-activity","Recent public activity",True)+'</section><section id="profile-calendar">'+heading("Calendar")+calendar(True)+'</section></div><aside class="month-calendar card" aria-label="Public month navigator"><h3>Browse by date</h3><div class="month-controls"><button type="button" data-month-prev aria-label="Previous month">‹</button><span data-month-title aria-live="polite"></span><button type="button" data-month-next aria-label="Next month">›</button></div><div class="month-week" aria-hidden="true"><span>Su</span><span>Mo</span><span>Tu</span><span>We</span><span>Th</span><span>Fr</span><span>Sa</span></div><div class="month-days" data-month-days role="group" aria-label="Select day"></div><button type="button" data-month-all>Show month</button><p data-month-status role="status"></p><p class="footnote">● Public activity · ◆ personal public event. Dates use Pacific Time (PST/PDT). No private events.</p></aside></section>'
terminal='<pre class="terminal-brand-ascii" aria-hidden="true">'+e((SITE/"assets/brands/interrobang-ascii.txt").read_text())+'</pre><section id="portfolio-terminal" class="portfolio-terminal" data-kagi-api="/api/demo"><noscript>Enable JavaScript to run the real browser-local Zsh guest.</noscript></section>'
render("index.html","CK Cameron","CK Cameron","")
render("terminal.html","Interactive terminal","Terminal",terminal)
render("calendar.html","Personal public calendar","Calendar",calendar_workbench())
# Keep historical URLs functional without retaining duplicate documentation.
# The CI publisher intentionally does not delete S3 keys.
render("architecture.html","Architecture documentation moved","Development",
       desc("Project source","Architecture documentation","Current architecture and deployment documentation live in the portfolio GitHub repository.")+
       buttons([(P["github"]+"/ckcameron.net/blob/main/README.md#aws-architecture","Portfolio architecture on GitHub ↗"),
                (P["github"]+"/ckcameron.net/blob/main/docs/ha-deployment.md","Deployment documentation on GitHub ↗"),
                ("downloads/portfolio-deployment.zip","Download portfolio source and IaC"),
                (P["projects"][0]["url"]+"/blob/main/docs/ARCHITECTURE.md","Kagi architecture on GitHub ↗"),
                ("software.html","Development")]))
def resume_cards():
    """Owner-approved public PDF downloads, never unbacked placeholder links."""
    if not RESUMES:return ""
    cards=[]
    for row in RESUMES:
        path=row["path"]
        if not (SITE/path).is_file():raise ValueError("Missing approved public resume: "+path)
        label=f"Download {row['title']} resume (PDF)"
        button=f'<a class="button primary" href="{e(path)}" download type="application/pdf">{e(label)} ↓</a>'
        cards.append(card(row["title"],row["summary"],'<p class="meta">PDF · '+str(row["pages"])+' pages · '+str(round(row["size_bytes"]/1024))+' KiB</p>'+button))
    return '<section id="resume-downloads">'+heading("Tailored resumes")+ '<p>Four role-focused versions of my experience. Choose the resume most relevant to your team.</p><div class="grid-2">'+''.join(cards)+'</div></section>'
career=desc("01 / career","Career","Select any position for responsibilities, results and systems.")+buttons([("https://www.linkedin.com/in/ckcameron","LinkedIn ↗")])
career+='<div class="grid-2">'+''.join(card(label,years+" years") for label,years in P["experience_years"])+'</div>'+heading("Professional experience").replace('<div class="section-heading">','<div class="section-heading" id="professional-experience">')
for row in P["career"]:
    career+=f'<article class="card job-card job-stack">{logo_link(row)}<div class="job-content"><h3>{e(row["company"])}</h3><p class="job-date">{e(row["dates"])}</p><b>{e(row["role"])}</b><p>{e(row["summary"])}</p>{link("career-"+row["id"]+".html","View role & accomplishments →","button")}</div></article>'
services=desc("Consulting / CK Cameron Media, LLC","Services Offered","Available for commissioned consulting and engineering engagements. Scope, feasibility, schedule and terms are agreed case by case.")
for title,summary,deliverables in [
    ("Engineering consultation","Technical direction and independent judgment for complex systems.",["Architecture and design reviews","Reliability, security, operational risk and technical-debt assessment","Actionable modernization and implementation roadmaps"]),
    ("Enterprise cloud and systems architecture","Design and improve resilient cloud and hybrid systems informed by enterprise AWS and distributed-storage experience.",["Reference architecture, networking, storage and service selections","Infrastructure as code and deployment architecture","Reliability, disaster recovery, security and cost tradeoffs"]),
    ("Custom software development","Design and build purpose-specific software and systems.",["Backend, API, distributed and systems software","Automation, tooling and proof-of-concept development","Testing, documentation and maintainability"]),
    ("Systems migrations","Plan and carry out modernization and workload migrations.",["Discovery, dependency mapping and target architecture","Migration sequencing, rollback and data-integrity validation","Operational handover and deployment automation"]),
    ("Engineering leadership consulting","Help organizations improve technical leadership and engineering effectiveness.",["Team design, mentoring and manager-of-managers practices","Engineering workflows, quality, CI/CD and customer feedback loops","Roadmaps, technical recruiting strategy and stakeholder alignment"])
]:
    services+=card(title,summary,bullets(deliverables)).replace('<article class="card">',f'<article class="card" id="service-{title.lower().replace(" ","-")}">',1)
services+=card("Discuss a project","Tell me your goals, constraints, desired outcomes and timeline. Rates and engagement details are agreed after scoping.",buttons([("mailto:"+P["email"],P["email"]),(P["linkedin"],"LinkedIn ↗"),(P["github"],"GitHub ↗")])).replace('<article class="card">','<article class="card" id="service-contact">',1)
render("services.html","Services Offered","Career",services)
for row in P["career"]:
    content=f'<div class="breadcrumbs">{link("career.html","Career")} / {e(row["company"])}</div>'+desc("Career / "+row["dates"],row["company"],row["role"])+f'<div class="card detail-panel">{logo_link(row)}<p>{e(row["summary"])}</p><div class="detail-block"><h2>Responsibilities</h2>{bullets(row["responsibilities"])}</div><div class="detail-block"><h2>Selected accomplishments</h2>{bullets(row["outcomes"])}</div><div class="detail-block"><h2>Technology & practice</h2>{tags(row["stack"])}</div>{buttons([("career.html","Back to CV"),(row["url"],"Organization ↗")])}</div>'
    related=[case for case in CASES if case.get("related")==row["id"]]
    if related: content+=heading("Selected engagements")+case_cards(related)
    render("career-"+row["id"]+".html",row["company"],"Career",content)
featured=P["featured_kagi"]
software=desc("02 / development","Development","My engineering interests range from distributed storage and systems programming to cloud architecture, reliability, infrastructure automation, cybersecurity, AI/ML, and open-source development.")
software+='<section class="card"><h3>Languages, DSLs and formats I write in</h3>'+tags(P["programming_languages"])+'<p>'+e(P["cloud_provider_skills"])+'</p></section>'+buttons([(P["github"],"My GitHub profile ↗")])
kagi_demo=desc("Development","Kagi demo","Explore the Kagi Object Store visitor demo.")+'<section id="kagi-demo">'+heading(featured["title"])+card("Try a real Kagi demo",featured["summary"],bullets(featured["features"])+
    '<p>'+e(featured["visitor"])+'</p><p>'+e(featured["commands"])+'</p><p class="footnote">'+e(featured["limits"])+'</p>'+
    buttons([("software-kagi.html","Kagi GitHub repository"),(featured["source"],"Source and documentation ↗")]))+"</section>"
render("software-kagi-demo.html","Kagi demo","Development",kagi_demo)
software+='<section id="kagi-demo">'+buttons([("software-kagi-demo.html","Kagi demo →")])+'</section>'
software+=heading("Public projects")+'<div class="links">'+''.join(link("software-"+row["id"]+".html",row["name"],"button") for row in P["projects"])+'</div>'
render("software.html","Development","Development",software)
# Old wrapper/excluded fork URLs no longer contain project listings or diagrams.
for retired in ("software-repositories.html","software-linuxulator.html"):
    render(retired,"Development","Development",desc("Project source","Development","Project links are now directly under Development.")+buttons([("software.html","Development")]))
for row in P["projects"]:
    render("software-"+row["id"]+".html",row["name"],"Development",
           desc("Development",row["name"],"")+f'<p>{link(row["url"],row["url"],"button")}</p>')
adv=desc("03 / advocacy","Advocacy & activism","I care about community, open knowledge, queer and trans liberation, mutual aid, anti-racism and resisting oppression. Building systems for people is not separate from those values.")
adv+='<ul class="activism-roles">'+''.join(f'<li id="{e(row["id"])}"><strong>{e(row["name"])} — {e(row["role"])}</strong><p>{e(row["body"])}</p></li>' for row in P["advocacy"])+'</ul>'
adv+=buttons([("commonwealth.html","CommonWealth Collective")])
render("advocacy.html","Volunteering & activism","Activism",adv)
collective=next(row for row in P["advocacy"] if row["id"]=="commonwealth")
cw=buttons([("advocacy.html","Volunteering & activism"),("commonwealth.html","CommonWealth Collective")])+desc("Collective / mutual aid","CommonWealth Collective",collective["body"])
cw+=card("Community platform and founding work","The Collective is being built around mutual aid, transparent governance, volunteer service documentation and skill exchange. The public website is a test environment; do not submit real personal information.",buttons([("https://commonwealthcollective.org/","Collective website ↗"),("https://github.com/CommonWealth-Collective/CommonWealth-Collective","Project repository ↗"),("https://commonwealthcollective.org/fundraising","Fundraising roadmap ↗")]))
render("commonwealth.html","CommonWealth Collective","Activism",cw)
def technical_accomplishments():
    return '<div class="grid-2">'+''.join(card(row["title"],row["body"],buttons(row["links"])) for row in P["technical_accomplishments"])+'</div>'
ach=desc("04 / selected work","Leadership and Accomplishments","Firsthand accounts of projects I personally led or built, from multi-exabyte scientific storage to global Amazon.com transportation systems, enterprise transformation and engineering organization design.")
ach+='<div class="metrics"><div class="metric"><b>Multi-EB</b><span>National laboratory storage systems</span></div><div class="metric"><b>Global</b><span>Amazon.com transportation systems</span></div><div class="metric"><b>~80%</b><span>Travel for nationwide AWS engagements</span></div><div class="metric"><b>3–5</b><span>Engineering-manager direct reports</span></div></div>'
for group,ids in [
    ("Space science, research and archives",{"dlr","national-labs","vatican","nasa"}),
    ("Global transportation and enterprise cloud",{"amazon-risk","amazon-telematics","american-genetics","aws-enterprise"}),
    ("Robotics, engineering leadership and product",{"graymatter-infrastructure","graymatter-product"}),
]:
    ach+=heading(group)+case_cards([row for row in CASES if row["id"] in ids])
org=heading("Organizations I have worked for or with")+'<p>Selected employers, customers, engineering consulting, systems architecture and project engagements.</p>'
org+='<section id="notable-organizations">'+heading("Notable organizations","client and organization index")+'<div class="brand-strip">'+''.join(roster_link(row) for row in P["clients"] if not (row.get("additional_customer") or row.get("additional_partner")))+'</div>'
org+=heading("Other customers I’ve worked with")+'<p>Across my career, I have worked with these additional customer organizations:</p><div class="brand-strip">'+''.join(roster_link(row) for row in P["clients"] if row.get("additional_customer"))+'</div><p class="footnote">These organization names identify my prior project and customer experience, not a list of direct employers. Links refer to the organizations themselves, not independent verification of my personal contributions or endorsement by the organizations. Restricted or unavailable marks are represented by text.</p></section>'
org+=heading("Additional consulting & architecture engagements")+'<div class="brand-strip">'+''.join(roster_link(row) for row in P["clients"] if row.get("additional_partner"))+'</div><p class="footnote">Additional professional engagements and collaborators, primarily in engineering consulting or systems architecture. Roles varied by engagement; these are not direct employers and specific engagements are not described here.</p>'
ach+=heading("Engineering and systems accomplishments")+technical_accomplishments()
ach+=heading("Additional experience")+ '<div class="grid-2">'+card("High-throughput spam-filtering infrastructure","Cloudmark: operated global telecommunications and ISP filtering infrastructure; directed zero-downtime border-network work and optimized storage throughput.",buttons([("career-cloudmark.html","Cloudmark experience")]))+card("Community infrastructure","CommonWealth Collective and Free Geek: community organizing, open technology and participatory governance.",buttons([("advocacy.html","Community work")]))+'</div>'
render("achievements.html","Leadership and Accomplishments","Expertise",ach+org+heading("Leadership experience")+card("Management scope",P["leadership"]["summary"])+card("Organizational complexity",P["leadership"]["complexity"])+heading("Professional strengths")+card("Integrity, accountability and creative vision",P["leadership"]["strengths"],tags(P["skills"]["Leadership and nontechnical"]))+card("Management and mentoring",P["leadership"]["philosophy"])+card("Strengths-led, participatory management",P["management_philosophy"])+card("Practicality and curiosity",P["learning_philosophy"]))
for row in CASES:
    content=f'<div class="breadcrumbs">{link("achievements.html","Case studies")} / {e(row["title"])}</div>'+desc(row["domain"],row["title"],row["intro"])
    content+=f'<div class="two-col"><article class="card detail-panel"><div class="detail-block"><h2>My role</h2><p>{e(row["lead"])}</p></div><div class="detail-block"><h2>What I led and built</h2>{bullets(row["work"])}</div><div class="detail-block"><h2>Engineering significance</h2><p>{e(row["takeaway"])}</p></div>{tags(row["tags"])}{buttons([("achievements.html","All case studies"),("career-"+row["related"]+".html" if row.get("related") else None,"Related career role")])}</article><aside class="card"><h3>Project context</h3>{case_brands(row)}<div class="detail-block"><h2>Scope</h2><p>{e(row["scale"])}</p></div><p class="footnote">This is a personal professional account. Organization names and marks are for identification only; links do not imply sponsorship or endorsement. No confidential client configuration, data or operational detail is included.</p></aside></div>'
    render("case-"+row["id"]+".html",row["title"],"Expertise",content)
sk=desc("04 / technical breadth","Technologies, languages & skills","Technical specialties, systems I work with, languages I speak and the disciplines that keep me curious.")
sk+='<div class="grid-2">'+''.join(f'<article class="card"><h3>{e(k)}</h3>{tags(v)}</article>' for k,v in P["skills"].items() if k!="Leadership and nontechnical")+'</div>'+heading("Languages")
sk+='<div class="grid-2">'+''.join(card(n,l) for n,l in P["languages"])+'</div>'+heading("Things that fascinate me")+card("Always learning","I am fascinated by the hard problems at the intersection of systems, mathematics, security and human communities.",bullets(P["fascinations"]))
render("skills.html","Technologies & skills","Expertise",sk)
edu=desc("01 / education","Portland State University","Bachelor of Arts, Sociology · 2003–2007 · Portland, Oregon")
edu+=f'<div class="card job-card">{brand("Portland State University","psu.svg")}<div><p>{e(P["education_perspective"])}</p></div></div>'
render("education.html","Education","Career",edu)
about=desc("05 / about me","Personal","Engineer, scientist, autistic, humanist, cat dad, idealist, sociologist, musician and lifelong troublemaker. Based in LA, originally from the People's Republic of Portland, Oregon. I’ve also lived and worked in Japan.")
about+='<section id="interests">'+heading("Interests and Hobbies")+'<p>'+e(', '.join(label for _,label in P["interests"]))+'</p></section><div id="household"></div>'
interests=desc("Personal","Interests and Hobbies","My interests and hobbies.")+ '<p>'+e(', '.join(label for _,label in P["interests"]))+'</p><div class="visual-gallery">'+''.join(f'<figure>{img("assets/interests/"+key+".svg",label)}<figcaption>{e(label)}</figcaption></figure>' for key,label in P["interests"] if key!='cats')+'</div>'
cats=desc("Personal","Cats & Photographs","Ayka and The Cattywampas.")+'<section class="card personal-gallery"><div class="visual-gallery">'+''.join(f'<figure><a href="assets/cats/{name}.jpg">{img("assets/cats/"+name+".jpg",label)}</a><figcaption>{e(label)}</figcaption></figure>' for name,label in (("ayka-1","Ayka"),("ayka-2","Ayka"),("cattywampas-1","The Cattywampas"),("cattywampas-2","The Cattywampas"),("together","Ayka & The Cattywampas")))+'</div></section>'
render("personal-interests.html","Interests and Hobbies","Personal",interests)
render("personal-cats.html","Cats & Photographs","Personal",cats)
gpg=P["gpg"]
render("about.html","About me","About me",about)
privacy=desc("Site notes","Privacy & attribution","A public portfolio designed with privacy, accessibility and provenance in mind.")
privacy+=(card("No personal profiles or data sales","CK Cameron Media, LLC does not collect or store personal visitor profiles, account records, or data for analytics, advertising or tracking. The site does not request names or contact details from ordinary visitors. We do not and will not sell any visitor data or personal information, including technical data.")+
    card("Public data only","The portfolio displays public articles, repository events and commits, curated public LinkedIn links, and explicitly public calendar entries. No private calendar, direct messages, tracking cookies, analytics, third-party scripts or secret tokens are included in the static pages. Links to external sites and email correspondence are separate from this website.")+
    card("Necessary security processing","Operating and protecting the site requires processing connection IP addresses and request metadata. The site's security logging retains records of blocked requests for 14 days; these may contain IP addresses and request paths. Authorization, cookie and internal origin authentication headers and query strings are redacted. These limited technical records are used for site security, not visitor profiling or marketing.")+
    card("Temporary and local sessions","The Zsh guest runs in your browser with RAM-only state and no network adapter or shared host filesystem. Browser features that use connection information return only the public-facing connection IP already observed by the site, without additional diagnostic telemetry or caching; the normal security processing above still applies. Browser/device information and permitted location information are displayed locally without persistence. The optional hosted Kagi demonstration uses transient session credentials, operational state and data you explicitly submit during the session; temporary session data is removed during cleanup. Do not submit personal or sensitive information to the demonstration."))+heading("Artwork and credits")+card("Visual attribution","Interest illustrations are original site assets. The CK Cameron Media, LLC logo is used here with the owner’s authorization. Other organization logos and marks belong to their respective owners and are displayed solely to identify organizations. No endorsement is implied.")
if (ROOT/"data/brands.json").exists():privacy+='<div class="card"><ul>'+''.join(f'<li>{link(x["source"],x["file"]+" · source")}</li>' for x in json.loads((ROOT/"data/brands.json").read_text()))+'</ul></div>'
render("privacy.html","Privacy & attribution","About me",privacy)
(SITE/"assets/favicon.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect rx="10" width="64" height="64" fill="#101a29"/><path d="m13 20 13 12-13 12m17 0h20" fill="none" stroke="#57e2c6" stroke-width="6"/></svg>')
# Each face contains actual usable content, not an icon linking to a duplicate
# rectangular dashboard. All long-form pages are rendered into their owning
# face on direct URLs as well as same-document navigation.
profile_key='<section id="contact-key" class="card"><h3>OpenPGP contact key</h3><p>Use my public key for encrypted correspondence or signature verification. The fingerprint below is for the newer key published with the verified contact address on my GitHub account.</p><p class="meta">'+e(gpg["algorithm"])+' · expires '+e(gpg["expires"])+'</p><p class="key-fingerprint">'+e(gpg["fingerprint"])+'</p><p>Primary GnuPG keygrip: '+e(gpg["primary_keygrip"])+'</p>'+buttons([(gpg["url"],"Download armored public key ↓"),(gpg["source"],"Compare with GitHub ↗"),("https://commonwealthcollective.org/","CommonWealth Collective ↗")])+'</section>'
profile_overview=f"""<section class="card profile-json"><div class="profile-dossier">{img("assets/brands/ck.jpg","CK Cameron profile portrait","portrait")}<div class="profile-details"><h2>CK Cameron</h2><p class="meta">Los Angeles, CA · People's Republic of Portland, OR</p><dl><dt>role</dt><dd>{e(P["public_identity_roles"])}</dd><dt>focus</dt><dd>Distributed storage · cloud · reliability · security</dd><dt>languages</dt><dd>EN · JP · DE · ES</dd><dt>interests</dt><dd>Systems · mutual aid · cats</dd></dl>{media_brand()}<p>I design, build and lead complex distributed systems and community institutions.</p>{buttons([("about.html","About me"),("personal-interests.html","Interests"),("profile.html#contact-key","Public key"),("mailto:"+P["email"],"Email")])}</div></div></section>"""
visual_index='<section class="visual-index" aria-label="Explore my work">'+''.join(f'<a class="visual-tile" href="{page}">{img("assets/visuals/"+asset+".svg","")}<span><b>{e(title)}</b><small>{e(subtitle)}</small></span></a>' for page,asset,title,subtitle in (("software.html","distributed","Distributed systems","Software / infrastructure"),("career.html","engineering","Engineering leadership","Architecture / people"),("advocacy.html","community","Community & mutual aid","Advocacy / collective")) )+'</section>'
BLOG=json.loads((ROOT/"data/blog.json").read_text())
blog=desc("Public writing","Blog","Announcements about this site, my work and other writing. Verified public Substack entries appear when available.")
blog+=heading("Site announcements & writing")
for post in sorted(BLOG,key=lambda item:item["date"],reverse=True):
    blog+='<article class="card blog-post"><p class="meta">'+e(post["date"])+' · '+e(post["category"])+'</p><h3>'+e(post["title"])+'</h3>'+''.join('<p>'+e(line)+'</p>' for line in post["body"])+buttons(post["links"])+'</article>'
blog+=activity(("Substack",),"blog-stream","Public Substack posts")+buttons([(P["substack"],"Substack ↗")])
render("blog.html","Blog","CK Cameron",blog)
navigation_note=card("Navigation","The six tabs are sibling directories under /home/ckguest: CK Cameron, Development, Career, Activism, Personal, and Services Offered. Use ls, cd ~/Development, or cd ~/\"CK Cameron\"/Blog; help lists commands.")
profile_overview=identity_text+identity_social+profile_key+navigation_note+buttons([("profile.html#profile-activity","Recent Activity ↓"),("profile.html#profile-calendar","Calendar ↓"),("blog.html","Blog →"),("profile.html#profile-portrait","Portrait & profile ↓")])+visual_index+'<section id="profile-portrait">'+profile_overview+'</section>'+calendar_workbench()+'<section id="profile-blog">'+heading("Blog")+card("Public writing","Site announcements, other writing and verified published Substack posts when available.",buttons([("blog.html","Read the blog"),(P["substack"],"Substack ↗")]))+'</section>'

career_overview=career
career_overview+='<section id="career-education">'+heading("Education")+edu+'</section><section id="career-skills">'+sk+'</section>'+buttons([("achievements.html","Leadership and Accomplishments")])+resume_cards()
render("career.html","Career & CV","Career",career_overview)
# Retain previous deep links as small compatibility documents; no redundant guest directories.
for retired,anchor,label in (("leadership.html",None,"Leadership and Accomplishments"),("education.html","career-education","Education"),("skills.html","career-skills","Technologies & skills")):
    render(retired,label,"Career",desc("Career",label,"Available directly on the Career page.")+buttons([("career.html#"+anchor if anchor else "achievements.html",label)]))
render("profile.html","Public profile and portrait","CK Cameron",profile_overview)
def face_visual(asset,title):
    return '<figure class="face-visual">'+img("assets/visuals/"+asset+".svg","")+'<figcaption>'+e(title)+'</figcaption></figure>'
overview={"home":services,"profile":card("CK Cameron","Public profile, links, recent activity and calendar.",buttons([("profile.html","Read profile"),("calendar.html","Calendar"),("blog.html","Blog")])),"career":face_visual("engineering","Engineering leadership / architecture")+career_overview,"software":face_visual("distributed","Distributed systems / source")+software,"personal":about,"community":face_visual("community","Community / mutual aid")+adv}
guest_overview={**overview,"profile":profile_overview}

for fname in PAGE_CONTENTS:render_document(fname,overview)
if "--guest-content" in sys.argv:
    from guest_site_content import generate
    generate(guest_overview,PAGE_CONTENTS,CUBE_FACES,ROOT/"scripts/zsh/site-content.json",A.get("checked_at"),SOCIAL_LINKS,P["projects"],P["github"],identity=P,resume_rows=RESUMES,blog_posts=BLOG,activity_entries=A.get("entries",[]),activity_statuses=A.get("statuses",{}))
    (ROOT/"scripts/zsh/public-key.asc").write_bytes((SITE/P["gpg"]["url"]).read_bytes())

# Static HTTPS hosting artifacts: no private dates, API credentials or source configuration are published.
print("Built",len(list(SITE.glob("*.html"))),"pages")
