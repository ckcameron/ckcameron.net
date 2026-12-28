import json
import unittest
from email.message import Message
from unittest.mock import Mock, MagicMock, patch

from console_view import native_get, project, MAX_NATIVE_JSON, NoRedirect, ConsoleReadError, diagnostic_code
from worker import local_viewer_smoke
from protocol import command_payload, CONSOLE_NODES, CONSOLE_VIEWS, MAX_OUTPUT
from runtime import NativeRuntime, create_viewer
from pathlib import Path
import tempfile
import subprocess
import stat

NODE=CONSOLE_NODES[0]
OTHER=CONSOLE_NODES[1]

class ConsoleViewTests(unittest.TestCase):
    def test_fixed_grammar(self):
        for node in CONSOLE_NODES:
            for view in CONSOLE_VIEWS:
                request={"command":"console","node":node,"view":view}
                self.assertEqual(command_payload(request),request)
        for invalid in [
            {"node":"https://127.0.0.1:17401","view":"summary"},
            {"node":"demo-host-8","view":"summary"},
            {"node":NODE,"view":"logs"},
            {"node":NODE,"view":"/internal/v1/ui/node"},
            {"node":NODE,"view":"summary","url":"https://example.org"},
            {"node":NODE,"view":"summary","method":"POST"},
            {"node":NODE,"view":"summary","headers":{"Authorization":"evil"}},
            {"node":NODE,"view":"summary","key":"demo/file"},
            {"node":NODE,"view":"telemetry","after_ms":0},
            {"node":[NODE],"view":"summary"},
        ]:
            with self.assertRaises(ValueError):
                command_payload({"command":"console",**invalid})

    def test_private_http_fixed_mapping_tls_and_bounded_read(self):
        response=Mock(status=200,headers=Message())
        response.headers["Content-Type"]="application/json"
        response.read.return_value=b'{"nodes":[]}'
        opener=MagicMock()
        opener.open.return_value.__enter__.return_value=response
        with patch("console_view.ssl.create_default_context") as ssl_context, \
             patch("console_view.urllib.request.build_opener",return_value=opener) as make:
            self.assertEqual(native_get(OTHER,"privatepass","/private/ca.pem","telemetry"),{"nodes":[]})
            request=opener.open.call_args.args[0]
            self.assertEqual(request.full_url,"https://127.0.0.1:17402/ui/api/summary")
            self.assertEqual(request.get_method(),"GET")
            self.assertTrue(request.headers["Authorization"].startswith("Basic "))
            self.assertNotIn("privatepass",request.full_url)
            self.assertFalse(make.call_args.args[0].proxies)
            import ssl
            self.assertEqual(ssl_context.return_value.minimum_version,ssl.TLSVersion.TLSv1_3)
            self.assertIsInstance(make.call_args.args[-1],NoRedirect)
            self.assertIsNone(make.call_args.args[-1].redirect_request(None))
            response.read.assert_called_with(MAX_NATIVE_JSON+1)
            response.headers["Content-Length"]=str(MAX_NATIVE_JSON+1)
            with self.assertRaisesRegex(ConsoleReadError,"response-limit"): native_get(NODE,"pass","ca","telemetry")
            del response.headers["Content-Length"]
            response.read.return_value=b"x"*(MAX_NATIVE_JSON+1)
            with self.assertRaises(ValueError): native_get(NODE,"pass","ca","summary")
            response.read.return_value=b"{}";response.status=302
            with self.assertRaises(ValueError): native_get(NODE,"pass","ca","summary")
            with self.assertRaises(ValueError): native_get("169.254.169.254","pass","ca","summary")

    def test_native_probe_only_actual_html(self):
        response=Mock(status=200,headers=Message())
        response.headers["Content-Type"]="text/html"
        response.read.return_value=b"<title>Kagi Console</title>"
        op=MagicMock()
        op.open.return_value.__enter__.return_value=response
        with patch("console_view.ssl.create_default_context"),patch("console_view.urllib.request.build_opener",return_value=op):
            self.assertTrue(native_get(NODE,"pass","ca","probe"))
            response.read.return_value=b"not the console"
            with self.assertRaises(ValueError): native_get(NODE,"pass","ca","probe")

    def test_summary_cluster_viewer_projection_no_raw_fields(self):
        local={"node_id":NODE,"role":"leader","reachable":True,"leader":NODE,"term":2,
               "commit_index":12,"site":"demo-site-1","rack":"demo-rack-1",
               "telemetry":{"total_read_iops":3.2,"secret":"sensitive-private"},
               "endpoint":"https://10.0.0.7:443","tasks":{"queued":[{"target":"secret-name"}]}}
        out=project(NODE,"summary",{"local":local,"nodes":[local,{"node_id":"unexpected","x":"secret"}],
                                    "cluster":{"objects":1,"capacity_bytes":42,"secret":"token"}})
        self.assertEqual(json.loads(out)["data"]["local"]["id"],NODE)
        self.assertNotIn("sensitive-private",out);self.assertNotIn("10.0.0.7",out)
        self.assertNotIn("secret-name",out);self.assertNotIn("unexpected",out)
        with self.assertRaises(ValueError): project(OTHER,"summary",{"local":local})
        view={"can_admin":False,"raft":{"node_id":NODE,"leader":NODE,"voters":list(CONSOLE_NODES),"quorum":4},
              "nodes":[local],"membership":{"endpoint":"https://10.2.3.4"}}
        result=json.loads(project(NODE,"cluster",view))["data"]
        self.assertEqual(result["quorum"],4);self.assertEqual(result["taskCounts"][NODE]["queued"],1)
        self.assertNotIn("membership",result)
        with self.assertRaises(ValueError): project(NODE,"cluster",{**view,"can_admin":True})

    def test_telemetry_objects_and_buckets(self):
        # This is the exact shape of the pinned native summary's local current sample.
        # Aggregated peer history is intentionally not fetched or projected.
        result=json.loads(project(NODE,"telemetry",{"local":{"node_id":NODE,"telemetry":
            {"node":NODE,"unix_ms":2000,"total_read_iops":2.5,"total_write_iops":float("inf"),"device_path":"/secret/device"}},
            "nodes":[{"node_id":OTHER,"telemetry":{"node":OTHER,"unix_ms":9999}}]}))
        self.assertEqual(result["data"]["sampleUnixMs"],2000)
        self.assertEqual(result["data"]["metrics"]["readIops"],2.5)
        self.assertIsNone(result["data"]["metrics"]["writeIops"])
        with self.assertRaises(ValueError): project(OTHER,"telemetry",{"local":{"node_id":NODE}})
        with self.assertRaises(ConsoleReadError): project(NODE,"telemetry",{"local":{"node_id":NODE,"telemetry":{"node":OTHER,"unix_ms":3333}}})
        self.assertNotIn("device_path",json.dumps(result))
        absent=json.loads(project(NODE,"telemetry",{"local":{"node_id":NODE,"telemetry":None}}))["data"]
        self.assertIsNone(absent["sampleUnixMs"])
        self.assertTrue(all(value is None for value in absent["metrics"].values()))
        objects=[{"key":"demo/"+str(i),"bytes":10,"object_id":"private"} for i in range(20)]
        objects.append({"key":"not-demo/secret","bytes":10})
        raw=project(NODE,"objects",objects);result=json.loads(raw)["data"]
        self.assertEqual(len(result["objects"]),12);self.assertTrue(result["truncated"])
        self.assertNotIn("object_id",raw);self.assertNotIn("not-demo",raw)
        raw=project(NODE,"buckets",{"demo":{"versioning":True,"tags":{"secret":"private"},"default_worm":{"mode":"none"}}})
        self.assertEqual(json.loads(raw)["data"]["buckets"][0]["name"],"demo")
        self.assertNotIn("private",raw);self.assertLessEqual(len(raw),MAX_OUTPUT)

    def test_worker_only_calls_exact_selected_node(self):
        runtime=NativeRuntime.__new__(NativeRuntime)
        runtime.console_nodes=list(CONSOLE_NODES)
        runtime.viewer_passwords={OTHER:"local-only"}
        runtime.ensure_live=Mock()
        with patch("runtime.native_get",return_value={"local":{"node_id":OTHER}}) as get:
            output=runtime.command({"command":"console","node":OTHER,"view":"summary"})
            self.assertEqual(json.loads(output)["node"],OTHER)
            self.assertEqual(get.call_args.args[0:2],(OTHER,"local-only"))
            self.assertEqual(get.call_args.args[-1],"summary")
            runtime.console_nodes=[]
            with self.assertRaises(ValueError): runtime.command({"command":"console","node":OTHER,"view":"summary"})
            self.assertEqual(get.call_count,1)

    def test_viewer_password_file_is_private_ephemeral_and_not_in_arguments(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp)
            private=directory/"viewer.pass"
            def verify(argv, **kwargs):
                self.assertEqual(private.read_text(),"session-only-password\n")
                self.assertEqual(stat.S_IMODE(private.stat().st_mode),0o600)
                self.assertNotIn("session-only-password",argv)
                self.assertEqual(argv[-2:],["--password-file",str(private)])
                self.assertEqual(argv[argv.index("--role")+1],"viewer")
                self.assertTrue(kwargs["check"])
            with patch("runtime.subprocess.run",side_effect=verify):
                create_viewer(directory,"session-only-password")
            self.assertFalse(private.exists())
            with patch("runtime.subprocess.run",side_effect=subprocess.CalledProcessError(1,"viewer")):
                with self.assertRaises(subprocess.CalledProcessError):
                    create_viewer(directory,"session-only-password")
            self.assertFalse(private.exists())
            private.write_text("preexisting")
            with self.assertRaises(FileExistsError): create_viewer(directory,"session-only-password")
            self.assertEqual(private.read_text(),"preexisting")

    def test_safe_diagnostic_categories_do_not_leak_response_or_credentials(self):
        import urllib.error, ssl
        for exc,expected in [(ConsoleReadError("response-limit"),"response-limit"),
            (ConsoleReadError("secret-must-not-leak"),"console-read"),
            (urllib.error.HTTPError("https://secret.invalid",503,"private",{},None),"http-503"),
            (ssl.SSLError("private"),"tls-error"),(TimeoutError("secret"),"timeout"),
            (urllib.error.URLError("private"),"transport-error"),
            (ValueError("secret"),"invalid-projection"),(RuntimeError("secret"),"unexpected-error")]:
            self.assertEqual(diagnostic_code(exc),expected)

    def test_local_viewer_gate_uses_actual_leader_and_follower_and_nonsecret_failure(self):
        import io
        from contextlib import redirect_stdout,redirect_stderr
        runtime=Mock(console_nodes=list(CONSOLE_NODES),leader=OTHER)
        seen=[];present=False
        def command(req):
            nonlocal present
            seen.append(req)
            if req["command"]=="put":present=True;return "{}"
            if req["command"]=="delete":present=False;return "{}"
            node,view=req["node"],req["view"]
            data={"summary":{"local":{"id":node}},"cluster":{"viewer":True,"quorum":4,"voters":list(CONSOLE_NODES)},"telemetry":{"sampleUnixMs":1},"objects":{"objects":[{"key":"demo/viewer-smoke"}] if present else []},"buckets":{"buckets":[]}}[view]
            return json.dumps({"type":"kagi-console-view-v1","node":node,"view":view,"data":data})
        runtime.command.side_effect=command
        output=io.StringIO()
        with redirect_stdout(output):local_viewer_smoke(runtime)
        self.assertIn("Verified seven native viewer consoles",output.getvalue())
        self.assertEqual({c["node"] for c in seen if c.get("view")=="summary"},set(CONSOLE_NODES))
        self.assertEqual({c["node"] for c in seen if c.get("view")=="telemetry"},{OTHER,NODE})
        self.assertFalse(present)
        runtime.command.side_effect=ConsoleReadError("response-limit")
        output=io.StringIO()
        with redirect_stderr(output),self.assertRaises(ConsoleReadError):local_viewer_smoke(runtime)
        self.assertEqual(output.getvalue(),"Native viewer read failed: node=demo-host-1 view=summary reason=response-limit\n")
        runtime.console_nodes=[];runtime.console_probe_failure=(NODE,"http-401")
        output=io.StringIO()
        with redirect_stderr(output),self.assertRaises(RuntimeError):local_viewer_smoke(runtime)
        self.assertEqual(output.getvalue(),"Native viewer probe failed: node=demo-host-1 reason=http-401\n")
