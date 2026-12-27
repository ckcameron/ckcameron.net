import base64
import io
import json
import socket
import unittest
from unittest.mock import Mock, patch
from protocol import command_payload, parse_url
from https_import import resolve, public_ipv4, PinnedHTTPS, fetch
from runtime import NativeRuntime

class PublicHTTPS(unittest.TestCase):
    def test_url_grammar(self):
        self.assertEqual(parse_url("https://www.python.org/file.bin"),("www.python.org","/file.bin"))
        for url in ("http://example.com/a","https://user:pass@example.com/x","https://example.com:443/","https://example.com/a?token=abc","https://example.com/#x","https://example.com//bad","https://127.0.0.1/","https://[::1]/","https://a.internal/","https://foo.local/","https://foo.arpa/","https://foo.com/%0d%0a","https://foo.com/%5c","https://foo.com/ x","https://foo.com/\\x","https://foo.com/%"):
            with self.subTest(url=url),self.assertRaises(ValueError):
                command_payload({"command":"import","key":"demo/a","url":url})
        with self.assertRaises(ValueError):
            command_payload({"command":"import","key":"demo/a","url":"https://example.com/","headers":{"Authorization":"secret"}})
    def test_public_addresses_only(self):
        for ip in ("127.0.0.1","10.0.0.1","172.16.0.1","192.168.0.1","169.254.169.254","169.254.170.2","100.64.0.1","224.0.0.1","192.0.2.1","240.0.0.1","0.0.0.0"):
            self.assertFalse(public_ipv4(ip),ip)
        with patch("https_import.socket.getaddrinfo",return_value=[(0,0,0,"",("8.8.8.8",443)),(0,0,0,"",("169.254.170.2",443))]):
            with self.assertRaises(ValueError): resolve("foo.com")
        with patch("https_import.socket.getaddrinfo",return_value=[(0,0,0,"",("8.8.8.8",443))]):
            self.assertEqual(resolve("foo.com"),"8.8.8.8")
    def test_pinning_and_tls_hostname(self):
        conn=PinnedHTTPS("www.python.org","8.8.8.8")
        self.assertTrue(conn._context.check_hostname)
        with patch("https_import.socket.socket") as new,patch.object(conn._context,"wrap_socket") as wrap:
            conn.connect()
            new.return_value.connect.assert_called_once_with(("8.8.8.8",443))
            wrap.assert_called_once_with(new.return_value,server_hostname="www.python.org")
    def test_strict_response(self):
        for status,enc,length,data,ok in [(200,"identity",["3"],b"abc",True),(302,"identity",[],b"x",False),(200,"gzip",[],b"x",False),(200,"identity",["2049"],b"",False),(200,"identity",[],b"x"*2049,False),(200,"identity",["10"],b"x",False),(200,"identity",["1","2"],b"x",False)]:
            with self.subTest(status=status,enc=enc,length=length),patch("https_import.resolve",return_value="8.8.8.8"),patch("https_import.PinnedHTTPS") as conn:
                r=conn.return_value.getresponse.return_value.__enter__.return_value;r.status=status;r.getheader.return_value=enc;r.headers.get_all.return_value=length;r.read.return_value=data
                if ok:self.assertEqual(fetch("https://example.com/x"),data)
                else:
                    with self.assertRaises(ValueError):fetch("https://example.com/x")
                self.assertEqual(conn.return_value.request.call_count,1)
                self.assertEqual(conn.return_value.request.call_args.args,("GET","/x"))
    def test_object_round_trip_and_no_fetch_proxy(self):
        runtime=NativeRuntime.__new__(NativeRuntime)
        runtime.request=Mock(side_effect=[b'{"data_shards":2,"parity_shards":4,"chunks":[1]}',b'\x00\xff\x01'])
        with patch("runtime.subprocess.run",return_value=Mock(stdout=b"\x00\xff\x01")) as run:
            res=json.loads(runtime.command({"command":"import","key":"demo/test","url":"https://example.com/file"}))
            self.assertEqual(res["status"],"committed")
            self.assertEqual(run.call_args.kwargs["timeout"],10)
            self.assertEqual(runtime.request.call_args.args,("/v1/object/demo/test","PUT",b"\x00\xff\x01"))
        out=json.loads(runtime.command({"command":"download","key":"demo/test"}))
        self.assertEqual(base64.b64decode(out["base64"]),b"\x00\xff\x01")
        self.assertEqual(runtime.request.call_args.args,("/v1/object/demo/test",))
