"""Unix-socket HTTP facade for the offline visitor guest.

Only exact Kagi demo paths cross a second virtual serial port. The parent
browser independently validates requests and asks the visitor before submitting
one existing, bounded broker command. No network adapter or credentials.
"""
# Bind before loading the serial codec. Avoid importing http.server (and its
# email, SSL and CGI stacks) under the single emulated CPU at shell startup.
import os
import socket

MAX_BODY = 2048
MAX_FRAME = 4096
MAX_HEADERS = 8192
SOCKET = "/run/kagi/demo.sock"
KEY_CHARS = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._-")
ALNUM = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789")

def allowed(method, path):
    if method == "GET" and path == "/v1/raft/status":
        return True
    fields = path.split("/")
    if len(fields) != 5 or fields[:2] != ["", "v1"] or fields[3] != "demo":
        return False
    operation, key = fields[2], fields[4]
    if not 1 <= len(key) <= 64 or key[0] not in ALNUM or any(c not in KEY_CHARS for c in key):
        return False
    return (operation == "object" and method in {"GET", "PUT", "DELETE"}
            or operation == "scrub" and method == "GET"
            or operation == "repair" and method == "PUT")

class SerialBridge:
    def __init__(self):
        import termios
        import tty
        # The spare emulated UART has no modem carrier. Opening nonblocking
        # and selecting local mode avoids waiting for nonexistent DCD.
        self.fd = os.open("/dev/ttyS1", os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        tty.setraw(self.fd)
        config = termios.tcgetattr(self.fd)
        config[2] |= termios.CLOCAL | termios.CREAD
        termios.tcsetattr(self.fd, termios.TCSANOW, config)
        termios.tcflush(self.fd, termios.TCIOFLUSH)
        os.set_blocking(self.fd, True)

    def request(self, method, path, body):
        import binascii
        import json
        import select
        import time
        ident = os.urandom(16).hex()
        packet = json.dumps({"id": ident, "method": method, "path": path,
                             "body": binascii.b2a_base64(body, newline=False).decode("ascii")},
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
                    payload = binascii.a2b_base64(reply["body"], strict_mode=True)
                    if (type(reply["code"]) is not int or not 100 <= reply["code"] <= 599 or len(payload) > MAX_BODY
                            or reply["type"] not in {"application/octet-stream", "application/json", "text/plain"}):
                        continue
                    return reply["code"], reply["type"], payload
                except (ValueError, TypeError, KeyError):
                    pass
                finally:
                    line.clear()
                    overflow = False
        return 504, "text/plain", b"Browser response timed out; inspect state before retrying.\n"

REASONS = {200:"OK", 400:"Bad Request", 403:"Forbidden", 404:"Not Found",
           408:"Request Timeout", 409:"Conflict", 410:"Gone", 413:"Content Too Large",
           429:"Too Many Requests", 502:"Bad Gateway", 503:"Service Unavailable",
           504:"Gateway Timeout"}

def respond(conn, code, kind, body):
    reason = REASONS.get(code, "Demo Response")
    headers = (f"HTTP/1.0 {code} {reason}\r\nContent-Type: {kind}\r\n"
               f"Content-Length: {len(body)}\r\nConnection: close\r\n\r\n")
    conn.sendall(headers.encode("ascii") + body)

def parse_request(conn):
    """Single bounded HTTP/1.x request. Never forward raw headers or targets."""
    buf = bytearray()
    while b"\r\n\r\n" not in buf:
        data = conn.recv(4096)
        if not data or len(buf) + len(data) > MAX_HEADERS + MAX_BODY:
            raise ValueError("Invalid header framing")
        buf.extend(data)
    header, body = bytes(buf).split(b"\r\n\r\n", 1)
    if len(header) > MAX_HEADERS:
        raise ValueError("Excessive headers")
    rows = header.decode("ascii").split("\r\n")
    method, path, version = rows[0].split(" ")
    if version not in {"HTTP/1.0", "HTTP/1.1"}:
        raise ValueError("Unsupported HTTP version")
    fields = {}
    for row in rows[1:]:
        name, sep, value = row.partition(":")
        name = name.lower()
        if not sep or not name or any(c not in ALNUM and c != "-" for c in name):
            raise ValueError("Invalid header")
        if name in fields:
            raise ValueError("Duplicate header")
        fields[name] = value.strip()
    if fields.get("host") not in {"kagi.demo", "kagi.demo:80"}:
        return 403, "text/plain", b"Use the documented local Kagi demo host.\n"
    if not allowed(method, path):
        return 403, "text/plain", b"Only documented Kagi demo routes are allowed.\n"
    if "transfer-encoding" in fields or "expect" in fields:
        return 400, "text/plain", b"Use a single fixed Content-Length, without Expect.\n"
    length = fields.get("content-length", "0")
    if not 1 <= len(length) <= 4 or not length.isascii() or not length.isdigit() or int(length) > MAX_BODY:
        return 413, "text/plain", b"Demo body limit is 2048 bytes.\n"
    count = int(length)
    object_put = method == "PUT" and path.startswith("/v1/object/")
    if bool(count) != object_put or len(body) > count:
        return 400, "text/plain", b"Only object PUT accepts a nonempty body.\n"
    while len(body) < count:
        data = conn.recv(count-len(body))
        if not data:
            raise ValueError("Incomplete request body")
        body += data
    return method, path, body

def main():
    # The private directory is created with guest ownership by PID1. Bind
    # immediately so a client can connect while the serial port initializes.
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as server:
        server.bind(SOCKET)
        os.chmod(SOCKET, 0o600)
        server.listen(1)
        bridge = SerialBridge()
        while True:
            conn, _ = server.accept()
            with conn:
                conn.settimeout(5)
                try:
                    parsed = parse_request(conn)
                    if isinstance(parsed[0], int):
                        result = parsed
                    else:
                        result = bridge.request(*parsed)
                    respond(conn, *result)
                except (OSError, ValueError):
                    try:
                        respond(conn,400,"text/plain",b"Invalid or incomplete local request.\n")
                    except OSError:
                        pass

if __name__ == "__main__":
    main()
