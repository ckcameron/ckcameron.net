"""Real native Kagi cluster, seven processes inside one isolated Fargate task.

Uses the pinned upstream demo config generator, bootstrap and validated plan.
Only fixed loopback HTTPS calls; never uses visitor values as process arguments.
"""
import importlib.machinery
import importlib.util
import json
import base64
import sys
import os
import secrets
from pathlib import Path
import signal
import subprocess
import time
import urllib.error
import urllib.parse
import uuid
from protocol import command_payload, safe_output, MAX_IMPORT, parse_url, CONSOLE_NODES, DEMO_ADMIN_USER, DEMO_ADMIN_PASSWORD
from console_view import VIEWER, native_get, project, diagnostic_code
from admin_gateway import verify_login_page, perform_admin

ROOT = Path("/opt/visitor-demo")
STATE = Path("/opt/kagi-demo")
KAGI = "/usr/local/bin/kagi-cluster-host"

def upstream_demo():
    loader=importlib.machinery.SourceFileLoader("upstream_demo",str(ROOT/"upstream-kagi-demo"))
    spec=importlib.util.spec_from_loader(loader.name,loader)
    mod=importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod

def native_config(demo,node,project,join,join_hash,metadata,hosts,plan,state=STATE):
    cfg=demo.make_config(node,project,join,join_hash,metadata,hosts,plan,None)
    # Upstream makes one /demo mount per container. A Fargate task instead
    # gives each process its own directory and a fixed, distinct loopback port.
    directory=state/node
    def paths(value):
        if isinstance(value,dict): return {k:paths(v) for k,v in value.items()}
        if isinstance(value,list): return [paths(v) for v in value]
        if isinstance(value,str) and value.startswith("/demo/"):
            return str(directory/value[len("/demo/"):])
        return value
    cfg=paths(cfg)
    cfg["listen"]=hosts[node]["endpoint"].split("https://",1)[1]
    # Real viewer console on the private loopback listener only.
    cfg["web_console"]["enabled"]=True
    cfg["web_console"]["object_unix_identities"]={VIEWER:{"uid":1000,"gids":[1000]},DEMO_ADMIN_USER:{"uid":1000,"gids":[1000]}}
    return cfg

def create_console_user(directory,username,role,password):
    """Install a session-local console identity using a private temporary file."""
    if (username,role) not in ((VIEWER,"viewer"),(DEMO_ADMIN_USER,"admin")):
        raise ValueError("Unknown demo console identity")
    private=directory/("viewer.pass" if role=="viewer" else "admin.pass")
    fd=os.open(private,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        with os.fdopen(fd,"w") as stream:
            stream.write(password+"\n")
        subprocess.run([KAGI,"--config",str(directory/"node.yaml"),
                        "web-user-add",username,"--role",role,
                        "--password-file",str(private)],check=True,timeout=10,
                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    finally:
        private.unlink(missing_ok=True)

def create_viewer(directory,password):
    return create_console_user(directory,VIEWER,"viewer",password)

class NativeRuntime:
    def __init__(self):
        self.module=upstream_demo()
        self.plan=json.loads((ROOT/"plan.json").read_text())
        self.hosts=self.module.planned_hosts(self.plan)
        if len(self.hosts)!=7 or any(len(h["disks"])!=6 for h in self.hosts.values()):
            raise RuntimeError("Unexpected bundled plan geometry")
        for i,(node,host) in enumerate(self.hosts.items(),1):
            host["endpoint"]=f"https://127.0.0.1:{17400+i}"
        if [h["id"] for h in self.hosts.values()]!=list(CONSOLE_NODES):
            raise RuntimeError("Unexpected fixed console node identity")
        self.processes=[]
        self.viewer_passwords={}
        self.console_nodes=[]
        self.admin_nodes=[]
        self.admin_authenticated=set()
        self.console_probe_failure=None
        self.demo=self.module.Demo(STATE,timeout=55)
        self.demo.plan=self.plan
        self.demo.hosts=self.hosts
        self.demo.require_metadata_budget=True
        self.demo.endpoints=lambda *a,**kw:{h["id"]: h["endpoint"] for h in self.hosts.values()}
        self.project="visitor-"+uuid.uuid4().hex
        self.leader=None

    def start(self,notice=lambda _message:None):
        if any(STATE.iterdir()):
            raise RuntimeError("Demo task state directory must be new and empty")
        notice("plan-loaded")
        subprocess.run(["/bin/sh","/usr/local/bin/kagi-demo-bootstrap",*self.hosts],
                       check=True,timeout=30,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        join=self.module.read_text(STATE/"join.b64")
        join_hash=self.module.read_text(STATE/"join.hash")
        metadata=self.module.read_text(STATE/"metadata.b64")
        notice("identities-created")
        # Raft forwards viewer reads with authentication on both nodes.
        # Fresh session-only viewer password, independent salted hashes.
        password=secrets.token_urlsafe(32)
        for node,host in self.hosts.items():
            directory=STATE/node
            for disk in host["disks"]:
                (directory/"data"/"disks"/disk["id"]).mkdir(parents=True,mode=0o700)
            self.module.write_json(directory/"node.yaml",native_config(
                self.module,node,self.project,join,join_hash,metadata,self.hosts,self.plan))
            (directory/"password").unlink(missing_ok=True)
            create_viewer(directory,password)
            create_console_user(directory,DEMO_ADMIN_USER,"admin",DEMO_ADMIN_PASSWORD)
            self.viewer_passwords[host["id"]]=password
        for name in ("join.b64","join.hash","metadata.b64","password"):
            (STATE/name).unlink(missing_ok=True)
        notice("storage-configured")
        for node in self.hosts:
            # Never expose config, credentials or untrusted error output to
            # visitors or persistent CloudWatch Logs. Daemon stderr is local.
            with (STATE/node/"daemon.log").open("wb") as log:
                proc=subprocess.Popen([KAGI,"--config",str(STATE/node/"node.yaml"),"serve"],
                    stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
                self.processes.append(proc)
        notice("daemons-launched")
        self.leader,self.endpoints=self.demo.ready(timeout=55)
        # Readiness requires both stable agreement and a real object round trip.
        notice("quorum-verified")
        self.smoke()
        notice("object-smoke-verified")
        # Only advertise all seven when actual authenticated HTML responded.
        try:
            for ident in CONSOLE_NODES:
                native_get(ident,self.viewer_passwords[ident],STATE/"ca.pem","probe")
            self.console_nodes=list(CONSOLE_NODES)
        except (ValueError, OSError, urllib.error.HTTPError) as exc:
            self.console_nodes=[]
            # Operator-only fixed category and fixed node ID; not a browser payload.
            self.console_probe_failure=(ident,diagnostic_code(exc))
        try:
            for ident in CONSOLE_NODES:
                verify_login_page(ident,STATE/"ca.pem")
            self.admin_nodes=list(CONSOLE_NODES)
        except (ValueError,OSError,urllib.error.HTTPError):
            self.admin_nodes=[]
        return self.status()

    def ensure_live(self):
        if any(p.poll() is not None for p in self.processes):
            raise RuntimeError("A Kagi process exited; close and restart the session.")

    def follower(self):
        return next(url for node,url in self.endpoints.items() if node!=self.leader)

    def request(self,path,method="GET",data=None,leader=False):
        self.ensure_live()
        target=self.endpoints[self.leader] if leader else self.follower()
        # Upstream Demo.request uses TLSv1.3, checks generated CA, disables
        # redirects and proxies and supplies the local lab identity.
        return self.demo.request(target,path,method,data,timeout=12)

    def observe(self):
        self.ensure_live()
        self.leader,self.endpoints=self.demo.ready(timeout=12)
        leader=json.loads(self.request("/v1/raft/status",leader=True))
        return {"leader":self.leader,"term":leader["term"],"voters":len(leader["voters"]),
                "quorum":leader["quorum"],"commitIndex":leader["commit_index"],
                "appliedIndex":leader["last_applied"],
                "modeledMetadataBudgetValidated":leader.get("protection",{}).get("metadata_budget_validated"),
                "mode":"seven real native processes, one ephemeral task; modeled domains"}

    def status(self):
        return json.dumps(self.observe(),indent=2)

    def smoke(self):
        before=self.observe()
        key="demo/health-"+uuid.uuid4().hex
        path="/v1/object/"+urllib.parse.quote(key,safe="/")
        body=b"Kagi visitor demo: verified object readback.\n"
        manifest=json.loads(self.request(path,"PUT",body))
        if self.request(path)!=body:
            raise RuntimeError("Object readback mismatch")
        downloaded=json.loads(self.command({"command":"download","key":key}))
        if downloaded.get("key")!=key or base64.b64decode(downloaded["base64"])!=body:
            raise RuntimeError("Download envelope mismatch")
        after=self.observe()
        if after["commitIndex"]<=before["commitIndex"] or after["appliedIndex"]<=before["commitIndex"]:
            raise RuntimeError("Metadata commit/apply did not advance")
        self.request(path,"DELETE")
        try: self.request(path)
        except urllib.error.HTTPError as exc:
            if exc.code!=404: raise
        else: raise RuntimeError("Deleted object was still available")
        return json.dumps({"put":"committed","get":"byte-identical","delete":"verified 404","download":"byte-identical",
            "fragments":len(manifest["chunks"]),"commitIndex":after["commitIndex"]},indent=2)

    def command(self,body):
        body=command_payload(body)
        name=body["command"]
        if name=="status": return self.status()
        if name=="smoke": return self.smoke()
        if name=="admin":
            self.ensure_live()
            node=body["node"]
            if node not in self.admin_nodes or (body["path"]!="/ui" and node not in self.admin_authenticated):
                raise ValueError("Native administrator login required")
            result=perform_admin(body,STATE/"ca.pem")
            if body["path"]=="/ui": self.admin_authenticated.add(node)
            return result
        if name=="console":
            self.ensure_live()
            node,view=body["node"],body["view"]
            if node not in self.console_nodes:
                raise ValueError("Native console unavailable")
            return project(node,view,native_get(node,self.viewer_passwords[node],STATE/"ca.pem",view))
        path="/v1/object/"+urllib.parse.quote(body["key"],safe="/")
        # User values are bytes in an HTTP body, never paths/headers/commands.
        if name in {"put","import"}:
            if name=="import":
                parse_url(body["url"])
                data=subprocess.run([sys.executable,str(ROOT/"https_import.py")],input=body["url"].encode("ascii"),stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=10,check=True).stdout
                if len(data)>MAX_IMPORT: raise ValueError("Object exceeds size limit")
            else: data=body["value"].encode("utf-8")
            result=json.loads(self.request(path,"PUT",data))
            return json.dumps({"key":body["key"],"dataShards":result["data_shards"],
                "parityShards":result["parity_shards"],"fragments":len(result["chunks"]),
                "status":"committed","bytes":len(data)},indent=2)
        if name=="download":
            data=self.request(path)
            if len(data)>MAX_IMPORT: raise ValueError("Object exceeds download limit")
            return json.dumps({"type":"kagi-download-v1","key":body["key"],"base64":base64.b64encode(data).decode("ascii")},separators=(",",":"))
        if name=="get":
            return safe_output(self.request(path).decode("utf-8",errors="replace"))
        if name=="delete":
            self.request(path,"DELETE")
            return f"DELETE {body['key']}: accepted."
        p="/v1/"+name+"/"+urllib.parse.quote(body["key"],safe="/")
        if name=="scrub":
            result=json.loads(self.request(p,leader=True))
            return json.dumps({"key":body["key"],"verifiedFragments":sum(v is True for v in result.values()),
                              "totalFragments":len(result),"allValid":bool(result) and all(v is True for v in result.values())},indent=2)
        result=json.loads(self.request(p,"PUT",leader=True))
        return json.dumps({"key":body["key"],"repair":"placement committed",
                           "fragments":len(result["chunks"])},indent=2)

    def close(self):
        self.console_nodes=[]
        self.admin_nodes=[]
        self.admin_authenticated.clear()
        self.viewer_passwords.clear()
        for proc in self.processes:
            if proc.poll() is None:
                try: os.killpg(proc.pid,signal.SIGTERM)
                except ProcessLookupError: pass
        deadline=time.monotonic()+4
        for proc in self.processes:
            try: proc.wait(timeout=max(0.01,deadline-time.monotonic()))
            except subprocess.TimeoutExpired:
                try: os.killpg(proc.pid,signal.SIGKILL)
                except ProcessLookupError: pass
                proc.wait(timeout=2)
