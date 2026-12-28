"""Bounded read-only projections of the real native node WebUI responses.

Visitor inputs are fixed node/view IDs, never URLs, paths, credentials,
headers or HTTP methods. Raw native responses never leave the worker.
"""
import base64
import json
import math
import re
import ssl
import time
import urllib.request
from protocol import CONSOLE_NODES, CONSOLE_VIEWS, MAX_OUTPUT, KEY_RE

MAX_NATIVE_JSON = 128 * 1024
MAX_NATIVE_HTML = 256 * 1024
VIEWER = "visitor-viewer"
ROLE = {"leader", "follower", "candidate"}
LABEL = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
PATHS = {
    "summary": "/ui/api/summary",
    "cluster": "/ui/api/cluster",
    "telemetry": "/ui/api/telemetry",
    "objects": "/ui/api/objects?prefix=demo%2F",
    "buckets": "/ui/api/buckets",
}

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def native_get(node, password, ca_file, view, *, get_time=time.time):
    """Fetch fixed native route, verified per-demo CA and no redirects."""
    if node not in CONSOLE_NODES or view not in (*CONSOLE_VIEWS, "probe"):
        raise ValueError("Unknown console node or view")
    port = 17401 + CONSOLE_NODES.index(node)
    path = "/ui" if view == "probe" else PATHS[view]
    if view == "telemetry":
        path += "?after_ms=" + str(max(0, int(get_time()*1000)-15000))
    context = ssl.create_default_context(cafile=str(ca_file))
    context.minimum_version = ssl.TLSVersion.TLSv1_3
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}),
        urllib.request.HTTPSHandler(context=context), NoRedirect())
    headers = {"Accept": "text/html" if view == "probe" else "application/json",
               "Accept-Encoding": "identity",
               "Authorization": "Basic " + base64.b64encode(
                   (VIEWER + ":" + password).encode("ascii")).decode("ascii")}
    req = urllib.request.Request(f"https://127.0.0.1:{port}{path}",
                                 headers=headers, method="GET")
    cap = MAX_NATIVE_HTML if view == "probe" else MAX_NATIVE_JSON
    with opener.open(req, timeout=5) as response:
        expected = "text/html" if view == "probe" else "application/json"
        if (response.status != 200 or response.headers.get_content_type() != expected
                or response.headers.get("Content-Encoding", "identity") != "identity"):
            raise ValueError("Unexpected native console response")
        length = response.headers.get("Content-Length")
        if length is not None and (not length.isdecimal() or int(length) > cap):
            raise ValueError("Native console response exceeds private read bound")
        raw = response.read(cap+1)
        if len(raw) > cap:
            raise ValueError("Native console response exceeds private read bound")
    if view == "probe":
        if b"<title>Kagi Console</title>" not in raw:
            raise ValueError("Native Kagi console HTML was not observed")
        return True
    return json.loads(raw)

def dictionary(x):
    return x if isinstance(x, dict) else {}

def sequence(x):
    return x if isinstance(x, list) else []

def natural(x):
    if type(x) is int and 0 <= x <= 2**63-1:
        return x
    return None

def rate(x):
    if type(x) in (int,float) and 0 <= x <= 2**63-1 and math.isfinite(x):
        return round(x, 3)
    return None

def label(x):
    return x if isinstance(x,str) and LABEL.fullmatch(x) else None

def known_node(x):
    return x if isinstance(x,str) and x in CONSOLE_NODES else None

def metrics(obj):
    obj=dictionary(obj)
    return {name:rate(obj.get(src)) for name,src in {
        "readBytesPerSecond":"total_read_bytes_per_second",
        "writeBytesPerSecond":"total_write_bytes_per_second",
        "readIops":"total_read_iops","writeIops":"total_write_iops",
    }.items()}

def node_row(item):
    item=dictionary(item)
    ident=known_node(item.get("node_id"))
    if ident is None:
        return None
    role=item.get("role")
    return {"id":ident,"reachable":item.get("reachable") is True,
            "role":role if isinstance(role,str) and role in ROLE else None,
            "leader":known_node(item.get("leader")), "site":label(item.get("site")),
            "rack":label(item.get("rack")), "term":natural(item.get("term")),
            "commitIndex":natural(item.get("commit_index"))}

def node_rows(items):
    result={}
    for item in sequence(items):
        row=node_row(item)
        if row and row["id"] not in result:
            result[row["id"]]=row
    return [result[node] for node in CONSOLE_NODES if node in result]

def project(node, view, raw):
    """Return only explicit fields from observed native responses."""
    if node not in CONSOLE_NODES or view not in CONSOLE_VIEWS:
        raise ValueError("Unknown console node or view")
    obj=dictionary(raw)
    if view == "summary":
        local=dictionary(obj.get("local"))
        if known_node(local.get("node_id")) != node:
            raise ValueError("Native console returned a different local node")
        data={"local":node_row(local),"metrics":metrics(local.get("telemetry")),
              "cluster":{k:natural(dictionary(obj.get("cluster")).get(k)) for k in
                         ("objects","logical_bytes","physical_bytes","capacity_bytes","fragments","healthy_resources")},
              "nodes":node_rows(obj.get("nodes"))}
    elif view == "cluster":
        raft=dictionary(obj.get("raft"))
        if known_node(raft.get("node_id")) != node or obj.get("can_admin") is not False:
            raise ValueError("Native viewer role or node mismatch")
        data={"viewer":True,"leader":known_node(raft.get("leader")),"term":natural(raft.get("term")),
              "quorum":natural(raft.get("quorum")),"commitIndex":natural(raft.get("commit_index")),
              "appliedIndex":natural(raft.get("last_applied")),
              "voters":[n for n in CONSOLE_NODES if n in sequence(raft.get("voters"))],
              "nodes":node_rows(obj.get("nodes"))}
        tasks={}
        for item in sequence(obj.get("nodes")):
            item=dictionary(item)
            ident=known_node(item.get("node_id"))
            value=item.get("tasks")
            if ident and isinstance(value,dict):
                tasks[ident]={k:len(value[k]) if isinstance(value.get(k),list) else None
                              for k in ("queued","running","recent")}
        data["taskCounts"]=tasks
    elif view == "telemetry":
        local=next((dictionary(n) for n in sequence(obj.get("nodes"))
                    if dictionary(n).get("node")==node),None)
        if local is None:
            raise ValueError("Native telemetry omitted requested node")
        samples=sequence(local.get("samples"))
        sample=dictionary(samples[-1]) if samples else {}
        data={"sampleUnixMs":natural(sample.get("unix_ms")),"metrics":metrics(sample)}
    elif view == "objects":
        if not isinstance(raw,list):
            raise ValueError("Unexpected native objects shape")
        rows=[]
        for item in raw:
            item=dictionary(item);key=item.get("key")
            if not isinstance(key,str) or not KEY_RE.fullmatch(key):
                continue
            rows.append({"key":key,**{k:natural(item.get(k)) for k in
                         ("bytes","version","data_shards","parity_shards")}})
        data={"objects":rows[:12],"truncated":len(rows)>12}
    else:
        if not isinstance(raw,dict):
            raise ValueError("Unexpected native buckets shape")
        rows=[]
        for name,item in obj.items():
            if label(name) is None:
                continue
            item=dictionary(item);worm=dictionary(item.get("default_worm"))
            mode=worm.get("mode")
            rows.append({"name":name,"versioning":item.get("versioning") is True,
                         "retentionMode":mode if mode in ("none","governance","compliance") else None,
                         "retainUntilUnixMs":natural(worm.get("retain_until_unix_ms")),
                         "legalHold":worm.get("legal_hold") is True})
        data={"buckets":rows[:12],"truncated":len(rows)>12}
    encoded=json.dumps({"type":"kagi-console-view-v1","node":node,"view":view,"data":data},
                       separators=(",",":"),allow_nan=False)
    if len(encoded.encode("ascii")) > MAX_OUTPUT:
        raise ValueError("Console projection exceeds session response budget")
    return encoded
