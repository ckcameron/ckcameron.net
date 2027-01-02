"""Test the guest's local-only request boundary independently from v86."""
import importlib.util
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("kagi_curl_bridge",ROOT/"scripts/zsh/kagi-curl-bridge.py")
bridge=importlib.util.module_from_spec(spec)
spec.loader.exec_module(bridge)

class CurlGuestTests(unittest.TestCase):
    def test_only_exact_demo_routes(self):
        for method,path in [
            ("GET","/v1/raft/status"),("GET","/v1/object/demo/key"),
            ("PUT","/v1/object/demo/key"),("DELETE","/v1/object/demo/key"),
            ("GET","/v1/scrub/demo/key"),("PUT","/v1/repair/demo/key")]:
            self.assertTrue(bridge.allowed(method,path))
        for method,path in [
            ("CONNECT","internal:443"),("GET","http://internal/"),
            ("GET","/v1/object/demo/../key"),("GET","/v1/object/demo/%2F"),
            ("GET","/v1/object/demo/key?x=1"),("GET","/v1/object/private/key"),
            ("POST","/v1/object/demo/key"),("GET","/v1/repair/demo/key"),
            ("PUT","/v1/scrub/demo/key"),("GET","/ui"),("GET","/v1/raft/status\n")]:
            self.assertFalse(bridge.allowed(method,path), (method,path))
    def test_guest_binary_and_facade_present(self):
        import sys
        sys.path.insert(0,str(ROOT/"scripts"))
        from zsh_completion_cache import read_verified_guest
        fs=read_verified_guest(ROOT/"site/assets/zsh")
        self.assertTrue(fs.entries["usr/bin/curl"][3].startswith(b"\x7fELF"))
        self.assertEqual(fs.entries["opt/kagi/curl-bridge.py"][3],(ROOT/"scripts/zsh/kagi-curl-bridge.py").read_bytes())
        self.assertEqual(fs.entries["usr/share/man/man1/kagi-curl.1"][3],(ROOT/"scripts/zsh/kagi-curl.1").read_bytes())
        for lib in ("libcurl.so.4","libnghttp2.so.14","libidn2.so.0","libunistring.so.5","libbrotlidec.so.1","libcares.so.2","libpsl.so.5","libzstd.so.1"):
            self.assertIn("usr/lib/"+lib,fs.entries)

    def test_http_framing(self):
        class Conn:
            def __init__(self, chunks): self.chunks=list(chunks)
            def recv(self,n):
                if not self.chunks:return b""
                value=self.chunks.pop(0)
                if len(value)>n:self.chunks.insert(0,value[n:])
                return value[:n]
        request=lambda lines,body=b"":Conn([("PUT /v1/object/demo/key HTTP/1.1\r\n"+lines+"\r\n\r\n").encode(),body])
        self.assertEqual(bridge.parse_request(request("Host: kagi.demo\r\nContent-Length: 3",b"foo")),("PUT","/v1/object/demo/key",b"foo"))
        self.assertEqual(bridge.parse_request(request("Host: external.example\r\nContent-Length: 3",b"foo"))[0],403)
        self.assertEqual(bridge.parse_request(request("Host: kagi.demo\r\nTransfer-Encoding: chunked"))[0],400)
        self.assertEqual(bridge.parse_request(request("Host: kagi.demo\r\nContent-Length: 2049"))[0],413)
        with self.assertRaises(ValueError): bridge.parse_request(request("Host: kagi.demo\r\nContent-Length: 1\r\nContent-Length: 3",b"foo"))
        with self.assertRaises(ValueError): bridge.parse_request(request("Host: kagi.demo\r\nContent-Length: 3",b"x"))
        self.assertEqual(bridge.parse_request(Conn([b"GET /v1/raft/status HTTP/1.1\r\nHost: kagi.demo\r\n\r\n"])),("GET","/v1/raft/status",b""))
        self.assertEqual(bridge.parse_request(Conn([b"GET /ui HTTP/1.1\r\nHost: kagi.demo\r\n\r\n"]))[0],403)
