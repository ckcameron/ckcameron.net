"""Native console RPC over the existing session-bound command mailbox.

Only explicitly validated native routes are callable, with a verified local CA.
The public demo credential exists only in the ephemeral local node user database.
No management listener, reverse proxy, IAM token, raw log or external address
is exposed to visitors.
"""
import base64
import json
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib

from console_view import NoRedirect
from protocol import (admin_request, CONSOLE_NODES, DEMO_ADMIN_USER,
                      DEMO_ADMIN_PASSWORD, MAX_ADMIN_OUTPUT, MAX_ADMIN_RAW,
                      MAX_IMPORT)


def native_response(node, ca_file, method, path, data=b"", expected="application/json"):
    """Call a fixed loopback listener; do not follow redirects or accept headers."""
    if node not in CONSOLE_NODES:
        raise ValueError("Invalid native administration node")
    port=17401+CONSOLE_NODES.index(node)
    context=ssl.create_default_context(cafile=str(ca_file))
    context.minimum_version=ssl.TLSVersion.TLSv1_3
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),
        urllib.request.HTTPSHandler(context=context),NoRedirect())
    auth=base64.b64encode(f"{DEMO_ADMIN_USER}:{DEMO_ADMIN_PASSWORD}".encode("ascii")).decode("ascii")
    headers={"Accept":expected,"Accept-Encoding":"identity","Authorization":"Basic "+auth}
    if method in ("POST","PUT"):
        headers["Content-Type"]="application/octet-stream" if method=="PUT" else "application/json"
    request=urllib.request.Request(f"https://127.0.0.1:{port}{path}",
        data=data if method in ("POST","PUT") else None,headers=headers,method=method)
    with opener.open(request,timeout=12) as response:
        cap=MAX_IMPORT if expected=="application/octet-stream" else MAX_ADMIN_RAW
        if response.headers.get("Content-Encoding","identity")!="identity":
            raise ValueError("Unexpected native response encoding")
        length=response.headers.get("Content-Length")
        if length is not None and (not length.isdecimal() or int(length)>cap):
            raise ValueError("Native response exceeds demo bound")
        raw=response.read(cap+1)
        if len(raw)>cap:
            raise ValueError("Native response exceeds demo bound")
        if raw and response.headers.get_content_type()!=expected:
            raise ValueError("Unexpected native response type")
        return response.status,raw


def verify_login_page(node, ca_file):
    status,raw=native_response(node,ca_file,"GET","/ui",expected="text/html")
    if status!=200 or b"<title>Kagi Console</title>" not in raw:
        raise ValueError("Native login page verification failed")


def admin_result(node,path,status,raw,content_type):
    """Compress bounded native JSON/binary for a single encrypted mailbox row."""
    if raw and content_type=="application/json":
        parsed=json.loads(raw)
        # Emit only structurally valid JSON. Never deliver daemon HTML or errors.
        raw=json.dumps(parsed,ensure_ascii=True,separators=(",",":"),allow_nan=False).encode("ascii")
    if len(raw)>MAX_ADMIN_RAW:
        raise ValueError("Native response exceeds demo bound")
    result=json.dumps({"type":"kagi-admin-response-v1","node":node,"path":path,
        "status":status,"contentType":content_type,"size":len(raw),
        "deflate":base64.b64encode(zlib.compress(raw,6)).decode("ascii")},separators=(",",":"))
    if len(result)>MAX_ADMIN_OUTPUT:
        raise ValueError("Native response exceeds mailbox limit; narrow the request")
    return result


def perform_admin(body, ca_file):
    request=admin_request(body)
    node,path,method=request["node"],request["path"],request["method"]
    # Login validates genuine admin role, rather than accepting an HTML page
    # accessible to either a viewer or administrator.
    if path=="/ui":
        verify_login_page(node,ca_file)
        status,raw=native_response(node,ca_file,"GET","/ui/api/cluster")
        result=json.loads(raw)
        if status!=200 or result.get("can_admin") is not True:
            raise ValueError("Native administrator role was not verified")
        return admin_result(node,path,200,b'{"authenticated":true}',"application/json")
    route=urllib.parse.urlsplit(path)
    plain=urllib.parse.unquote(route.path)
    canonical=urllib.parse.quote(plain,safe="/-._")
    if plain=="/ui/api/objects":
        supplied=urllib.parse.parse_qs(route.query,keep_blank_values=True)["prefix"][0]
        canonical+="?"+urllib.parse.urlencode({"prefix":supplied or "demo"})
    elif plain=="/ui/api/telemetry":
        # The upstream console normally asks for an entire history and polls
        # every two seconds. Bound history to one minute, and use explicit reads.
        after=max(int(route.query.split("=")[1]),int(time.time()*1000)-60_000)
        canonical+=f"?after_ms={after}"
    is_binary=method=="GET" and plain.startswith("/ui/api/object-data/")
    content_type="application/octet-stream" if is_binary else "application/json"
    data=base64.b64decode(request["body"],validate=True)
    try:
        status,raw=native_response(node,ca_file,method,canonical,data,content_type)
    except urllib.error.HTTPError as exc:
        # Native errors may contain internal details. Retain the status only,
        # and never replay a rejected/ambiguous request on a different node.
        status=int(exc.code)
        return admin_result(node,path,status,b"",content_type)
    return admin_result(node,path,status,raw,content_type)
