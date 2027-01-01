"""Bounded native administration: exact route grammar, native auth and responses."""
import base64
import json
import ssl
import tempfile
import unittest
import urllib.error
import zlib
from pathlib import Path
from unittest.mock import Mock, patch
from protocol import (command_payload, CONSOLE_NODES, MAX_ADMIN_OUTPUT,
                      MAX_ADMIN_RAW, MAX_IMPORT, DEMO_ADMIN_USER)
from admin_gateway import admin_result, perform_admin, native_response, verify_login_page
from runtime import NativeRuntime, create_console_user

NODE=CONSOLE_NODES[0]
def payload(path="/ui",method="GET",value=b"",node=NODE):
    return {"command":"admin","node":node,"method":method,"path":path,
            "body":base64.b64encode(value).decode("ascii")}
def unpack(value):
    envelope=json.loads(value)
    raw=zlib.decompress(base64.b64decode(envelope["deflate"]))
    assert len(raw)==envelope["size"]
    return envelope,raw

class AdminGatewayTests(unittest.TestCase):
    def test_valid_operations(self):
        policy={"name":"demo-sample","created_at_unix_ms":0,"default_worm":{"mode":"none","retain_until_unix_ms":None,"legal_hold":False},"versioning":True,"tags":{}}
        cases=[payload(),payload("/ui/api/summary"),payload("/ui/api/cluster"),
            payload("/ui/api/objects?prefix=demo%2F"),payload("/ui/api/objects?prefix="),
            payload("/ui/api/telemetry?after_ms=0"),payload("/ui/api/object/demo%2Fhello"),
            payload("/ui/api/object-data/demo%2Fhello"),payload("/ui/api/object-data/demo%2Fhello","PUT",b"x"*2048),
            payload("/ui/api/object-data/demo-sample/hello","DELETE"),payload("/ui/api/buckets"),
            payload("/ui/api/buckets","POST",json.dumps(policy).encode()),payload("/ui/api/cluster/membership","POST",b'{"action":"remove","id":"demo-host-2"}'),
            payload("/ui/api/cluster/repair","POST",b'{"key":"demo/hello"}')]
        for req in cases:
            with self.subTest(req=req["path"]):self.assertEqual(command_payload(req),req)

    def test_rejected_routes_methods_destinations_and_bodies(self):
        invalid=[
            payload("https://169.254.170.2/v2/credentials"),payload("//example.org/ui"),
            payload("/ui/api/../../internal"),payload("/ui/api/object/demo%252Fkey"),
            payload("/ui/api/object-data/other/key","PUT",b"x"),payload("/ui/api/object-data/demo/../secret"),
            payload("/ui/api/object-data/demo/key","PUT",b"x"*(MAX_IMPORT+1)),
            payload("/ui/api/summary","POST",b"{}"),payload("/ui/api/summary?extra=1"),payload("/ui?x=1"),
            payload("/ui/api/logs?scope=cluster"),payload("/v1/monitor/stream"),
            payload("/ui/api/disk/d1/tune","POST",b'{"scheduler":"none"}'),
            payload("/ui/api/cluster/capacity","POST",b'{"host":"demo-host-1"}'),
            payload("/ui/api/cluster/rebalance","POST",b"{}"),
            payload("/ui/api/cluster/membership","POST",b'{"action":"add","id":"external"}'),
            payload("/ui/api/cluster/scrub","POST",b'{"key":"secret/key"}'),
            payload("/ui/api/objects?prefix=demo&prefix=other"),
            payload("/ui/api/buckets","POST",b'{"name":"production"}'),
            payload("/ui",node="demo-host-8"),{**payload(),"body":"!bad!"},
            {**payload(),"destination":"http://example.net"}, {**payload(),"method":[]},
        ]
        for req in invalid:
            with self.subTest(req=req["path"]):
                with self.assertRaises(ValueError):command_payload(req)

    def test_auth_uses_fixed_loopback_and_tls(self):
        response=Mock(status=200);response.headers.get.side_effect=lambda key,default=None:default
        response.headers.get_content_type.return_value="text/html"
        response.read.return_value=b"<title>Kagi Console</title>"
        opener=Mock();opener.open.return_value.__enter__=Mock(return_value=response);opener.open.return_value.__exit__=Mock(return_value=False)
        with patch("admin_gateway.ssl.create_default_context") as context,patch("admin_gateway.urllib.request.build_opener",return_value=opener):
            verify_login_page(CONSOLE_NODES[6],"/tmp/session-ca.pem")
            context.assert_called_once_with(cafile="/tmp/session-ca.pem")
            self.assertEqual(context.return_value.minimum_version,ssl.TLSVersion.TLSv1_3)
            request=opener.open.call_args.args[0]
            self.assertEqual(request.full_url,"https://127.0.0.1:17407/ui")
            self.assertEqual(base64.b64decode(request.get_header("Authorization")[6:]).decode(),"admin:admin")
            self.assertEqual(request.get_method(),"GET")
            response.read.return_value=b"wrong"
            with self.assertRaises(ValueError):verify_login_page(NODE,"ca.pem")
            response.headers.get_content_type.return_value="application/json"
            with self.assertRaises(ValueError):verify_login_page(NODE,"ca.pem")

    def test_real_admin_role_required(self):
        with patch("admin_gateway.verify_login_page"),patch("admin_gateway.native_response",return_value=(200,b'{"can_admin":true}')):
            envelope,raw=unpack(perform_admin(payload(),"ca"))
            self.assertEqual(envelope["status"],200);self.assertEqual(json.loads(raw),{"authenticated":True})
        with patch("admin_gateway.verify_login_page"),patch("admin_gateway.native_response",return_value=(200,b'{"can_admin":false}')):
            with self.assertRaises(ValueError):perform_admin(payload(),"ca")

    def test_mutation_and_binary_and_error_are_bounded(self):
        with patch("admin_gateway.native_response",return_value=(200,b'\x00\xff')) as call:
            envelope,raw=unpack(perform_admin(payload("/ui/api/object-data/demo%2Fhello"),"ca"))
            self.assertEqual(raw,b'\x00\xff');self.assertEqual(envelope["contentType"],"application/octet-stream")
            self.assertEqual(call.call_args.args[3],"/ui/api/object-data/demo/hello")
        with patch("admin_gateway.native_response",return_value=(200,b'{"accepted":true}')) as call:
            envelope,raw=unpack(perform_admin(payload("/ui/api/object-data/demo/hello","PUT",b"content"),"ca"))
            self.assertEqual(call.call_args.args[4],b"content")
            self.assertEqual(json.loads(raw),{"accepted":True})
        with patch("admin_gateway.native_response",side_effect=urllib.error.HTTPError("https://localhost",403,"sensitive",{},None)):
            envelope,raw=unpack(perform_admin(payload("/ui/api/summary"),"ca"))
            self.assertEqual(envelope["status"],403);self.assertEqual(raw,b"")
        with self.assertRaises(ValueError):admin_result(NODE,"/ui",200,b"x"*(MAX_ADMIN_RAW+1),"application/octet-stream")
        with self.assertRaises(ValueError):admin_result(NODE,"/ui",200,b"not-json","application/json")
        import random
        raw=random.Random(8).randbytes(MAX_ADMIN_OUTPUT*2)
        with self.assertRaises(ValueError):admin_result(NODE,"/ui",200,raw,"application/octet-stream")

    def test_runtime_requires_per_node_login_and_closes(self):
        r=NativeRuntime.__new__(NativeRuntime)
        r.admin_nodes=list(CONSOLE_NODES);r.admin_authenticated=set();r.processes=[]
        r.console_nodes=[];r.viewer_passwords={}
        with patch("runtime.perform_admin",return_value='result') as native:
            with self.assertRaises(ValueError):r.command(payload("/ui/api/summary"))
            self.assertEqual(r.command(payload()),"result")
            self.assertEqual(r.command(payload("/ui/api/summary")),"result")
            with self.assertRaises(ValueError):r.command(payload("/ui/api/summary",node=CONSOLE_NODES[1]))
            self.assertEqual(native.call_count,2)
        r.close();self.assertFalse(r.admin_authenticated);self.assertFalse(r.admin_nodes)

    def test_demo_user_password_file_not_in_argv(self):
        with tempfile.TemporaryDirectory() as d:
            directory=Path(d)
            def invoke(args,**kwargs):
                path=Path(args[-1]);self.assertEqual(path.stat().st_mode&0o777,0o600)
                self.assertEqual(path.read_text(),"admin\n");self.assertEqual(args.count("admin"),2)
                self.assertEqual(args[-2],"--password-file")
            with patch("runtime.subprocess.run",side_effect=invoke):
                create_console_user(directory,DEMO_ADMIN_USER,"admin",DEMO_ADMIN_USER)
            self.assertFalse((directory/"admin.pass").exists())
