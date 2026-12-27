"""Public visitor-session limits and input grammar. No command is a shell command."""
import re
import hashlib
import hmac
from urllib.parse import urlsplit

MAX_SECONDS = 1800
IDLE_SECONDS = 90
MAX_COMMANDS = 24
MAX_CONCURRENT = 4
MAX_DAILY_STARTS = 24
MAX_BODY = 4096
MAX_VALUE = 512
MAX_IMPORT = 2048
MAX_URL = 400
MAX_OUTPUT = 4096
SESSION_RE = re.compile(r"^s([0-3])-[0-9a-f]{32}$")
KEY_RE = re.compile(r"^demo/[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{43}$")
COMMANDS = {"status", "put", "get", "delete", "scrub", "repair", "smoke", "import", "download"}
TERMINAL = {"closing", "closed", "failed"}

def slot_for(session):
    match = SESSION_RE.fullmatch(session)
    if not match:
        raise ValueError("Invalid session")
    return "slot-" + match.group(1)

def token_hash(token):
    if not isinstance(token, str) or not TOKEN_RE.fullmatch(token):
        raise ValueError("Invalid session token")
    return hashlib.sha256(token.encode("ascii")).hexdigest()

def authorized(row, session, token):
    try:
        return row and row.get("sessionId") == session and hmac.compare_digest(
            row["tokenHash"], token_hash(token))
    except (ValueError, KeyError, TypeError):
        return False

def parse_url(url):
    if not isinstance(url,str) or not 1 <= len(url) <= MAX_URL or not url.isascii() or any(ord(c)<=32 or ord(c)>=127 for c in url):
        raise ValueError("Invalid URL")
    if "\\" in url or "?" in url or "#" in url:
        raise ValueError("Queries, fragments and backslashes are not supported")
    u=urlsplit(url)
    host=u.hostname
    if u.scheme != "https" or not host or u.netloc.lower()!=host or u.username or u.password:
        raise ValueError("Use a public HTTPS hostname, without credentials or explicit ports")
    labels=host.split(".")
    if len(labels)<2 or len(host)>253 or not all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?",x) for x in labels) or not re.fullmatch(r"[a-z][a-z0-9-]+",labels[-1]):
        raise ValueError("Public DNS hostname required")
    if labels[-1] in {"localhost","local","internal","test","invalid","example","onion","arpa","home","lan","corp"}:
        raise ValueError("Public DNS hostname required")
    path=u.path or "/"
    if not path.startswith("/") or path.startswith("//") or re.search(r"%(?![0-9a-fA-F]{2})|%(?:0[0-9a-f]|1[0-9a-f]|7f|5c)",path,re.I):
        raise ValueError("Invalid URL path")
    return host,path

def command_payload(body):
    if not isinstance(body, dict) or set(body) - {"command", "key", "value", "url"}:
        raise ValueError("Expected an allowlisted command object")
    name = body.get("command")
    if not isinstance(name, str) or name not in COMMANDS:
        raise ValueError("Unsupported command")
    expected = {"command"} if name in {"status", "smoke"} else {"command","key"}
    if name == "import":
        expected.add("url")
    if name == "put":
        expected.add("value")
    if set(body) != expected:
        raise ValueError("Invalid arguments for command")
    if "key" in expected and (not isinstance(body["key"], str) or not KEY_RE.fullmatch(body["key"])):
        raise ValueError("Key must be demo/ followed by 1-64 safe characters")
    if "url" in expected:
        parse_url(body["url"])
    if "value" in expected:
        value = body["value"]
        if (not isinstance(value, str) or any(ord(c) < 32 and c not in "\n\t" or ord(c)==127 for c in value)
                or len(value.encode("utf-8")) > MAX_VALUE):
            raise ValueError("Value must be at most 512 UTF-8 bytes; no terminal control characters")
    return body

def safe_output(value):
    """All command output remains data. The client must render with textContent."""
    import unicodedata
    return "".join(c for c in str(value) if c in "\n\t" or
                   not unicodedata.category(c).startswith("C"))[:MAX_OUTPUT]
