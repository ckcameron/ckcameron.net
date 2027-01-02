"""Unix-socket HTTP facade for the offline visitor guest.

Only exact Kagi demo paths cross a second virtual serial port. The parent
browser independently validates requests and asks the visitor before submitting
one existing, bounded broker command. No network adapter or credentials.
"""
import base64
import json
import os
import re
import select
import socketserver
import termios
import time
import tty
import uuid
from http.server import BaseHTTPRequestHandler

MAX_BODY = 2048
MAX_FRAME = 4096
SOCKET = "/run/kagi/demo.sock"
PATH = re.compile(r"/v1/(?:object|scrub|repair)/demo/[A-Za-z0-9][A-Za-z0-9._-]{0,63}\Z")

def allowed(method, path):
    if method == "GET" and path == "/v1/raft/status":
        return True
    if not PATH.fullmatch(path):
        return False
    return (path.startswith("/v1/object/") and method in {"GET", "PUT", "DELETE"}
            or path.startswith("/v1/scrub/") and method == "GET"
            or path.startswith("/v1/repair/") and method == "PUT")

class SerialBridge:
    def __init__(self, fd):
        self.fd = fd
        tty.setraw(fd)
        termios.tcflush(fd, termios.TCIOFLUSH)

    def request(self, method, path, body):
        ident = uuid.uuid4().hex
        packet = json.dumps({"id": ident, "method": method, "path": path,
                             "body": base64.b64encode(body).decode("ascii")},
                            separators=(",", ":")).encode("ascii") + b"\n"
        if len(packet) > MAX_FRAME:
            raise ValueError("Request exceeds frame limit")
        while packet:
            written = os.write(self.fd, packet)
            packet = packet[written:]
        deadline = time.monotonic() + 85
        line = bytearray()
        overflow = False
        while time.monotonic() < deadline:
            if not select.select([self.fd], [], [], max(0, deadline-time.monotonic()))[0]:
                break
            for byte in os.read(self.fd, 4096):
                if byte != 10:
                    if len(line) < MAX_FRAME:
                        line.append(byte)
                    else:
                        overflow = True
                    continue
                try:
                    if overflow:
                        continue
                    reply = json.loads(line)
                    if set(reply) != {"id", "code", "body", "type"} or reply["id"] != ident:
                        continue
                    payload = base64.b64decode(reply["body"], validate=True)
                    if (not 100 <= reply["code"] <= 599 or len(payload) > MAX_BODY
                            or reply["type"] not in {"application/octet-stream", "application/json", "text/plain"}):
                        continue
                    return reply["code"], reply["type"], payload
                except (ValueError, TypeError, KeyError):
                    pass
                finally:
                    line.clear()
                    overflow = False
        return 504, "text/plain", b"Browser response timed out; inspect state before retrying.\n"

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"
    def log_message(self, *_):
        pass

    def setup(self):
        self.request.settimeout(5)
        super().setup()

    def reply(self, code, content_type, body):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def handle_operation(self):
        if not allowed(self.command, self.path):
            self.reply(403, "text/plain", b"Only documented Kagi demo routes are allowed.\n")
            return
        if self.headers.get("Transfer-Encoding") is not None or len(self.headers.get_all("Content-Length", [])) > 1:
            self.reply(400, "text/plain", b"Request must have a single fixed Content-Length.\n")
            return
        value = self.headers.get("Content-Length", "0")
        if not re.fullmatch(r"[0-9]{1,4}", value) or int(value) > MAX_BODY:
            self.reply(413, "text/plain", b"Demo body limit is 2048 bytes.\n")
            return
        length = int(value)
        if (length and not (self.command == "PUT" and self.path.startswith("/v1/object/")) or
                not length and self.command == "PUT" and self.path.startswith("/v1/object/")):
            self.reply(400, "text/plain", b"Only object PUT accepts a nonempty body.\n")
            return
        body = self.rfile.read(length)
        if len(body) != length:
            self.reply(400, "text/plain", b"Incomplete body.\n")
            return
        try:
            code, kind, result = self.server.bridge.request(self.command, self.path, body)
        except (OSError, ValueError):
            code, kind, result = 503, "text/plain", b"Browser transport unavailable.\n"
        self.reply(code, kind, result)

    do_GET = do_PUT = do_DELETE = handle_operation

def main():
    # The directory is created with guest ownership by PID1, and is private.
    fd = os.open("/dev/ttyS1", os.O_RDWR | os.O_NOCTTY)
    with socketserver.UnixStreamServer(SOCKET, Handler) as server:
        os.chmod(SOCKET, 0o600)
        server.bridge = SerialBridge(fd)
        server.serve_forever()

if __name__ == "__main__":
    main()
