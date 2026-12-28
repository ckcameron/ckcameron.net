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
CONSOLE_NODES = tuple(f"demo-host-{n}" for n in range(1,8))
CONSOLE_VIEWS = ("summary","cluster","telemetry","objects","buckets")
COMMANDS = {"console", "status", "put", "get", "delete", "scrub", "repair", "smoke", "import", "download"}
TERMINAL = {"closing", "closed", "failed"}
# Fixed stage IDs only; no user values or arbitrary build output.
STARTUP_STAGES = (
    "admitted", "worker-started", "plan-loaded", "identities-created",
    "storage-configured", "daemons-launched", "quorum-verified",
    "object-smoke-verified", "ready",
)
UPSTREAM_REVISION = "b8fb4f80b402bfe36dc30b27957579fb7c04dc17"
STAGE_LABELS = {
    "admitted": "Session admitted within daily and concurrency budget.",
    "worker-started": "Native worker started from the prebuilt pinned container image.",
    "plan-loaded": "Validated seven-node CPU placement plan loaded (42 directory-backed disks).",
    "identities-created": "Fresh private cluster admission, metadata, TLS and ML-DSA identities generated.",
    "storage-configured": "Seven isolated node configurations and 42 storage directories created.",
    "daemons-launched": "Seven native Kagi daemon processes launched on separate loopback HTTPS ports.",
    "quorum-verified": "Stable Raft leader, seven voters and modeled metadata protection verified.",
    "object-smoke-verified": "Committed PUT, exact GET and download, DELETE/404 verified.",
    "ready": "Live status collected; cluster ready.",
}

def extend_startup(history, stage, elapsed):
    """Return a bounded, ordered completion history; duplicate is idempotent."""
    if not isinstance(history, list) or len(history) > len(STARTUP_STAGES):
        raise ValueError("Invalid startup history")
    for i, item in enumerate(history):
        if (not isinstance(item, dict) or set(item) != {"id","elapsedSeconds"}
                or item["id"] != STARTUP_STAGES[i]
                or not 0 <= int(item["elapsedSeconds"]) <= MAX_SECONDS
                or (i and int(item["elapsedSeconds"]) < int(history[i-1]["elapsedSeconds"]))):
            raise ValueError("Invalid startup history")
    if stage in [item["id"] for item in history]:
        return history
    if len(history) == len(STARTUP_STAGES) or stage != STARTUP_STAGES[len(history)]:
        raise ValueError("Unexpected startup stage")
    elapsed = max(int(history[-1]["elapsedSeconds"]) if history else 0,
                  min(MAX_SECONDS, max(0, int(elapsed))))
    return history + [{"id": stage, "elapsedSeconds": elapsed}]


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
    if not isinstance(body, dict) or set(body) - {"command", "key", "value", "url", "node", "view"}:
        raise ValueError("Expected an allowlisted command object")
    name = body.get("command")
    if not isinstance(name, str) or name not in COMMANDS:
        raise ValueError("Unsupported command")
    if name == "console":
        if (set(body)!={"command","node","view"} or not isinstance(body["node"],str)
                or body["node"] not in CONSOLE_NODES or not isinstance(body["view"],str)
                or body["view"] not in CONSOLE_VIEWS):
            raise ValueError("Unsupported console node or read-only view")
        return body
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
