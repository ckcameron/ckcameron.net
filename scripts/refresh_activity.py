#!/usr/bin/env python3
"""Refresh only public sources. No browser cookies, private account feeds or calendar credentials."""
import concurrent.futures as futures
import datetime as dt
import email.utils
import json
import re
import urllib.error
import urllib.parse as urlparse
import urllib.request as urlrequest
import xml.etree.ElementTree as ET
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "data/public-sources.json"
OUT = ROOT / "data/activity.json"
UTC = dt.timezone.utc
MAX_BYTES = 2_000_000
def iso(value):
    if not isinstance(value,str) or not value: return None
    try:
        d=dt.datetime.fromisoformat(value.replace("Z","+00:00"))
        if d.tzinfo is None: return None
        return d.astimezone(UTC).isoformat()
    except ValueError:
        try:
            d=email.utils.parsedate_to_datetime(value)
            return d.astimezone(UTC).isoformat() if d.tzinfo else None
        except (ValueError,TypeError,OverflowError): return None

def safe_url(value, host_set=None):
    if not isinstance(value,str) or any(ord(c)<32 for c in value): return None
    try: p=urlparse.urlsplit(value)
    except ValueError: return None
    if p.scheme!="https" or not p.hostname or p.username or p.password or p.port not in (None,443): return None
    if host_set and p.hostname not in host_set: return None
    return value

def title(value):
    # HTML is never embedded or trusted. Only bounded plain-text titles are shown.
    if not isinstance(value,str): return ""
    return " ".join(value.split())[:220]

class RestrictedRedirect(urlrequest.HTTPRedirectHandler):
    """Follow redirects only within the already approved public source hosts."""
    def __init__(self, hosts): self.hosts=hosts
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if not safe_url(newurl,self.hosts): raise ValueError("redirect outside public source")
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def request(url, hosts):
    if not safe_url(url,hosts): raise ValueError("URL not on approved public host")
    opener=urlrequest.build_opener(RestrictedRedirect(hosts))
    req=urlrequest.Request(url,headers={"User-Agent":"PortfolioPublicFeed/1.0","Accept":"application/json, application/rss+xml, application/atom+xml, text/xml"})
    with opener.open(req,timeout=12) as r:
        data=r.read(MAX_BYTES+1)
        if len(data)>MAX_BYTES: raise ValueError("response exceeds limit")
        return data

def get_json(url,hosts):
    return json.loads(request(url,hosts))

def entry(source,name,date,url,detail=""):
    # Normalize and validate data at ingestion: the renderers consume plain
    # text records, never an upstream HTML body or author contact information.
    d=iso(date);u=safe_url(url);t=title(name)
    if not (d and u and t): return None
    return {"source":source,"title":t,"date":d,"url":u,"detail":title(detail)}

def github(c):
    host={"api.github.com"}; items=[]
    for raw in get_json(f"https://api.github.com/users/{c['github_user']}/events/public?per_page=50",host):
        if raw.get("public") is False: continue
        repo=raw.get("repo",{}).get("name","")
        if repo not in c['repositories']: continue
        payload=raw.get("payload",{});typ=raw.get("type","")
        if typ=="PullRequestEvent":
            pr=payload.get("pull_request",{})
            link=pr.get("html_url") or (f"https://github.com/{repo}/pull/{payload['number']}" if isinstance(payload.get("number"),int) else None)
            name=pr.get("title") or f"Pull request {payload.get('action','updated')}"
            detail=f"{repo} · {payload.get('action','updated')}"
        elif typ=="PushEvent":
            link=f"https://github.com/{repo}/commits/{payload.get('head')}" if re.fullmatch(r"[a-f0-9]{40,64}",str(payload.get("head",""))) else f"https://github.com/{repo}/commits"
            name=f"Repository update · {repo.rsplit('/',1)[-1]}"
            detail=repo
        elif typ=="ReleaseEvent":
            release=payload.get("release",{});link=release.get("html_url");name=release.get("name") or release.get("tag_name");detail=repo
        elif typ=="IssuesEvent":
            issue=payload.get("issue",{});link=issue.get("html_url");name=issue.get("title");detail=f"{repo} · issue {payload.get('action','updated')}"
        else: continue
        x=entry("GitHub",name,raw.get("created_at"),link,detail)
        if x and safe_url(x["url"],{"github.com"}): items.append(x)
    # A quiet public event feed must not hide active repositories: read each default
    # branch's latest public commit, never list private repositories or private refs.
    def latest(repo):
        try:
            rows=get_json("https://api.github.com/repos/"+repo+"/commits?per_page=1",host)
            if not isinstance(rows,list) or not rows: return None
            d=rows[0];commit=d.get('commit',{})
            # First line only; do not reproduce commit body or author email.
            return entry("GitHub",str(commit.get("message","")).split("\n")[0],commit.get("committer",{}).get("date"),d.get("html_url"),repo+" · latest commit")
        except Exception:return None
    with futures.ThreadPoolExecutor(max_workers=3) as ex:
        items.extend(x for x in ex.map(latest,c['repositories']) if x is not None)
    return items,[]

def commonwealth(c):
    base=c["commonwealth_api"].rstrip("/");hosts={"commonwealthcollective.org","www.commonwealthcollective.org"};root="https://commonwealthcollective.org"
    a=get_json(base+"/announcements",hosts)
    entries=[]
    for row in a.get("announcements",[]):
        if row.get("is_test") is True: continue
        x=entry("CommonWealth",row.get("title"),row.get("publish_at") or row.get("created_at") or row.get("published_at"),root+"/", "Published public notice · test-site source")
        if x: entries.append(x)
    # Collective news belongs in the activity stream only, never CK's personal calendar.
    return entries,[]

def substack(c):
    url=c["substack_rss"]
    host=urlparse.urlsplit(url).hostname
    raw=request(url,{host})
    # Avoid entity expansion/DOCTYPE and limit input already imposed.
    if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper(): raise ValueError("unsupported XML declaration")
    tree=ET.fromstring(raw);entries=[]
    for item in tree.findall(".//item"):
        x=entry("Substack",item.findtext("title"),item.findtext("pubDate"),item.findtext("link"),"Public essay")
        if x: entries.append(x)
    for item in tree.findall(".//{http://www.w3.org/2005/Atom}entry"):
        ns="{http://www.w3.org/2005/Atom}";link=item.find(ns+"link")
        x=entry("Substack",item.findtext(ns+"title"),item.findtext(ns+"published") or item.findtext(ns+"updated"),link.get("href") if link is not None else None,"Public essay")
        if x: entries.append(x)
    if tree.tag not in ("rss","{http://www.w3.org/2005/Atom}feed"): raise ValueError("not RSS/Atom")
    return entries,[]

def linkedin(c):
    # LinkedIn does not expose a generally available personal-post RSS feed.
    # Only user-curated public permalinks, or an approved export into this file.
    return [x for p in c["linkedin_public_posts"] if (x:=entry("LinkedIn",p.get("title"),p.get("date"),p.get("url"),"Public post")) and safe_url(x["url"],{"www.linkedin.com","linkedin.com"})],[]

def calendar(c):
    # Only owner-curated appearances and an explicitly confirmed public personal
    # feed. No private account, authentication, secret link, or Collective event feed.
    rows=list(c.get("personal_public_events",[]))
    url=c.get("public_calendar_json")
    if url and c.get("public_calendar_verified_public") is True:
        parsed=urlparse.urlsplit(url)
        hostname=parsed.hostname
        if not safe_url(url,{hostname}) or parsed.query or parsed.fragment or hostname in {"commonwealthcollective.org","www.commonwealthcollective.org","commonwealthcollective.website","www.commonwealthcollective.website"}:
            raise ValueError("Expected an explicitly verified public personal calendar URL")
        rows.extend(get_json(url,{hostname}).get("events",[]))
    return [],[x for r in rows if isinstance(r,dict) and (x:=entry("Public calendar",r.get("title"),r.get("date"),r.get("url"),"Public appearance"))]

def snapshot():
    c=json.loads(CONFIG.read_text());old=json.loads(OUT.read_text()) if OUT.exists() else {"entries":[],"events":[]}
    entries=[];events=[];statuses={};now=dt.datetime.now(UTC)
    handlers={"GitHub":github,"CommonWealth":commonwealth,"Substack":substack,"LinkedIn":linkedin,"Public calendar":calendar}
    def run(name_f):
        name,f=name_f
        try:
            e,v=f(c)
            status="current"
            if name=="LinkedIn" and not e:status="public links needed"
            if name=="Public calendar" and not v:
                configured=bool(c.get("personal_public_events") or (c.get("public_calendar_json") and c.get("public_calendar_verified_public") is True))
                status="no public events" if configured else "not configured · personal public calendar only"
            return name,e,v,status
        except Exception:
            # Never republish stale calendar records from an unavailable or removed
            # feed; their current public visibility cannot be verified. Retain only
            # curated manual entries and keep the failure status explicit.
            if name=="Public calendar":
                _,manual=calendar({"personal_public_events":c.get("personal_public_events",[])})
                return name,[],manual,"unavailable · feed not published"
            # Ordinary public activity may retain a stale snapshot, but not events.
            return name,[x for x in old.get("entries",[]) if x["source"]==name],[],"unavailable · last snapshot"
    with futures.ThreadPoolExecutor(max_workers=5) as pool:
        for name,e,v,status in pool.map(run,handlers.items()):
            entries.extend(e)
            if name=="Public calendar":events.extend(x for x in v if x.get("source")=="Public calendar")
            statuses[name]=status
    unique={}
    for x in sorted(entries,key=lambda y:y["date"],reverse=True):unique.setdefault(x["url"],x)
    upcoming={x["url"]+"|"+x["date"]+"|"+x["title"]:x for x in events if dt.datetime.fromisoformat(x["date"])>=now}
    if statuses.get("Public calendar")=="current" and not upcoming:
        statuses["Public calendar"]="no public events"
    # Bound each public source independently so GitHub churn cannot crowd all
    # other sources out of the default personal activity snapshot.
    counts={}; retained=[]
    for x in unique.values():
        source=x["source"];cap=30 if source=="GitHub" else 14
        if counts.get(source,0)>=cap:continue
        counts[source]=counts.get(source,0)+1;retained.append(x)
    out={"checked_at":now.isoformat(),"statuses":statuses,"entries":retained,"events":sorted(upcoming.values(),key=lambda x:x["date"])[:14]}
    tmp=OUT.with_suffix(".tmp");tmp.write_text(json.dumps(out,indent=2)+"\n");tmp.replace(OUT)
    print(json.dumps({"entries":len(out["entries"]),"events":len(out["events"]),"statuses":statuses}))
if __name__=="__main__": snapshot()
