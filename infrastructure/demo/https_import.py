"""Fetch bounded public HTTPS objects only, without a routable visitor shell."""
from contextlib import closing
import http.client
import ipaddress
import socket
import ssl
import sys
from protocol import parse_url, MAX_IMPORT, MAX_URL

def public_ipv4(value):
    a=ipaddress.IPv4Address(value)
    return a.is_global and not (a.is_multicast or a.is_reserved or a.is_loopback or a.is_link_local or a.is_private or a.is_unspecified)

def resolve(host):
    # The worker has IPv4-only HTTPS egress. Fail closed if any returned IPv4
    # address is not public. The exact validated address is used for connect.
    ips=sorted({a[4][0] for a in socket.getaddrinfo(host,443,socket.AF_INET,socket.SOCK_STREAM)})
    if not ips or not all(public_ipv4(ip) for ip in ips):
        raise ValueError("Non-public or unavailable destination")
    return ips[0]

class PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self,host,ip):
        context=ssl.create_default_context()
        context.minimum_version=ssl.TLSVersion.TLSv1_2
        super().__init__(host,443,timeout=3,context=context)
        self.ip=ip
    def connect(self):
        # Numeric IPv4 connect, no DNS lookup, no proxy, original hostname
        # retained for SNI, certificate verification and HTTP Host.
        sock=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
        try:
            sock.settimeout(self.timeout)
            sock.connect((self.ip,443))
            self.sock=self._context.wrap_socket(sock,server_hostname=self.host)
        except BaseException:
            sock.close()
            raise

def fetch(url):
    host,path=parse_url(url)
    with closing(PinnedHTTPS(host,resolve(host))) as connection:
        connection.request("GET",path,headers={"Accept-Encoding":"identity","Accept":"*/*","User-Agent":"Kagi-visitor-object-import/1","Connection":"close"})
        with connection.getresponse() as response:
            # Never follow redirects, authenticate, decompress, send headers
            # supplied by the visitor or return external response headers.
            if response.status!=200 or response.getheader("Content-Encoding","identity").lower()!="identity":
                raise ValueError("Public server must return HTTP 200 uncompressed")
            lengths=response.headers.get_all("Content-Length") or []
            if len(lengths)>1 or (lengths and (not lengths[0].isdigit() or int(lengths[0])>MAX_IMPORT)):
                raise ValueError("Object exceeds size limit")
            # A separate subprocess has a strict 10s deadline, including DNS,
            # headers and body, even for a byte-at-a-time malicious endpoint.
            data=response.read(MAX_IMPORT+1)
            if len(data)>MAX_IMPORT or (lengths and len(data)!=int(lengths[0])):
                raise ValueError("Object exceeds size limit or is incomplete")
            return data

if __name__=="__main__":
    try:
        url=sys.stdin.buffer.read(MAX_URL+1).decode("ascii")
        sys.stdout.buffer.write(fetch(url))
    except Exception:
        sys.exit(1)
