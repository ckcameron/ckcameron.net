"""Task entry point. No inbound listener; DDB is an authenticated command mailbox."""
import os
import json
import signal
import sys
import threading
import time
import urllib.error
from protocol import *
from broker import Store
from runtime import NativeRuntime

class Worker:
    def __init__(self,store,slot,session,runtime,clock=time.time):
        self.store=store
        self.slot=slot
        self.session=session
        self.runtime=runtime
        self.clock=clock
        self.stop=threading.Event()
        self.expires=0

    def row(self):
        row=self.store.get(self.slot)
        if not row or row.get("sessionId")!=self.session:
            return None
        return row

    def valid(self,row):
        now=self.clock()
        return bool(row and row["state"] not in TERMINAL and row["expiresAt"]>now and row["idleUntil"]>now)

    def watch(self):
        # Independent hard deadline while worker is blocked in a Kagi call.
        # Fail closed if the lease cannot be read; task is essential and ECS
        # removes all its processes and ephemeral storage when it exits.
        last_ok=self.clock()
        while not self.stop.wait(2):
            if self.clock()>=self.expires: os._exit(0)
            try:
                row=self.row()
                if not self.valid(row): os._exit(0)
                last_ok=self.clock()
            except Exception:
                if self.clock()-last_ok>=15: os._exit(1)

    def run(self):
        row=self.row()
        if not self.valid(row): return
        self.expires=int(row["expiresAt"])
        threading.Thread(target=self.watch,daemon=True).start()
        try:
            # Every write is guarded by the exact session, state, previous history
            # and both leases. A rolling upgrade can temporarily pair old broker/new worker.
            history=row.get("startupStages")
            if history is None:
                history=extend_startup([], "admitted", 0)
                if not self.store.change(row,{"startupStages":history},
                    "#state = :starting AND attribute_not_exists(#stages) AND expiresAt > :now AND idleUntil > :now",
                    {":starting":"starting",":now":int(self.clock())}):
                    return
            def notice(stage):
                nonlocal history
                updated=extend_startup(history,stage,self.clock()-int(row["createdAt"]))
                if updated==history:
                    return
                if not self.store.change(row,{"startupStages":updated,"output":STAGE_LABELS[stage]},
                    "#state = :starting AND #stages = :previous AND expiresAt > :now AND idleUntil > :now",
                    {":starting":"starting",":previous":history,":now":int(self.clock())}):
                    raise RuntimeError("Startup lease or history changed")
                history=updated
            notice("worker-started")
            result=self.runtime.start(notice)
            ready=extend_startup(history,"ready",self.clock()-int(row["createdAt"]))
            updates={"state":"ready","output":safe_output(result),"startupStages":ready}
            if getattr(self.runtime,"console_nodes",None)==list(CONSOLE_NODES):
                updates["consoleNodes"]=list(CONSOLE_NODES)
            if getattr(self.runtime,"admin_nodes",None)==list(CONSOLE_NODES):
                updates["adminNodes"]=list(CONSOLE_NODES)
                updates["adminAuthenticated"]=[]
            if not self.store.change(row,updates,
                        "#state = :starting AND #stages = :previous AND expiresAt > :now AND idleUntil > :now",
                        {":starting":"starting",":previous":history,":now":int(self.clock())}):
                return
            while not self.stop.wait(1):
                row=self.row()
                if not self.valid(row): return
                if row.get("commandState") != "queued": continue
                cid=row["commandId"]
                running=self.store.change(row,{"commandState":"running"},
                    "#state = :ready AND #cmd = :queued AND commandId = :cid AND expiresAt > :now AND idleUntil > :now",
                    {":ready":"ready",":queued":"queued",":cid":cid,":now":int(self.clock())})
                if not running: continue
                try:
                    result=self.runtime.command(row["command"])
                    state="completed"
                except urllib.error.HTTPError as exc:
                    result=f"Kagi returned HTTP {exc.code}. Inspect object state before retrying a mutation."
                    state="failed"
                except Exception:
                    result="Kagi command failed or timed out; outcome may be uncertain. Inspect state before retrying."
                    state="failed"
                admin=row["command"].get("command")=="admin"
                output=result if admin and state=="completed" and isinstance(result,str) and len(result)<=MAX_ADMIN_OUTPUT else safe_output(result)
                updates={"commandState":state,"output":output,"command":{}}
                if admin and state=="completed" and row["command"]["path"]=="/ui":
                    updates["adminAuthenticated"]=sorted(set(row.get("adminAuthenticated",[]))|{row["command"]["node"]})
                self.store.change(row,updates,
                   "#state = :ready AND #cmd = :running AND commandId = :cid AND expiresAt > :now AND idleUntil > :now",
                    {":ready":"ready",":running":"running",":cid":cid,":now":int(self.clock())})
        except Exception:
            row=self.row()
            if self.valid(row):
                self.store.change(row,{"state":"failed","output":"Kagi cluster startup or worker failure."},
                     "#state IN (:starting,:ready)",{":starting":"starting",":ready":"ready"})
            raise
        finally:
            self.stop.set()
            self.runtime.close()

def local_viewer_smoke(runtime):
    """Operator-only real native viewer gate with finite non-secret diagnostics."""
    from console_view import diagnostic_code
    if runtime.console_nodes!=list(CONSOLE_NODES):
        failed=getattr(runtime,"console_probe_failure",None)
        if failed and failed[0] in CONSOLE_NODES:
            print(f"Native viewer probe failed: node={failed[0]} reason={failed[1]}",file=sys.stderr,flush=True)
        raise RuntimeError("Native node console probe failed")

    def read(node,view):
        try:
            value=runtime.command({"command":"console","node":node,"view":view})
            result=json.loads(value)
            if (result.get("type")!="kagi-console-view-v1" or result.get("node")!=node
                    or result.get("view")!=view or not isinstance(result.get("data"),dict)):
                raise ValueError("Invalid native projected envelope")
            print(f"Native viewer read passed: node={node} view={view} bytes={len(value.encode('ascii'))}",flush=True)
            return result["data"]
        except Exception as exc:
            print(f"Native viewer read failed: node={node} view={view} reason={diagnostic_code(exc)}",file=sys.stderr,flush=True)
            raise

    for node in CONSOLE_NODES:
        if read(node,"summary").get("local",{}).get("id")!=node:
            raise RuntimeError("Native summary identity mismatch")
    leader=runtime.leader
    if leader not in CONSOLE_NODES:
        raise RuntimeError("Native viewer smoke requires a verified leader")
    follower=next(node for node in CONSOLE_NODES if node!=leader)
    key="demo/viewer-smoke"
    runtime.command({"command":"put","key":key,"value":"Native viewer smoke"})
    try:
        for node in (leader,follower):
            data=read(node,"cluster")
            if data.get("viewer") is not True or data.get("quorum")!=4 or set(data.get("voters",[]))!=set(CONSOLE_NODES):
                raise RuntimeError("Native viewer Raft projection mismatch")
            data=read(node,"telemetry")
            if data.get("sampleUnixMs") is None:
                raise RuntimeError("Native viewer latest telemetry sample absent")
            data=read(node,"objects")
            if not any(x.get("key")==key for x in data.get("objects",[])):
                raise RuntimeError("Native viewer object projection omitted smoke object")
            read(node,"buckets")
    finally:
        runtime.command({"command":"delete","key":key})
    for node in (leader,follower):
        if any(x.get("key")==key for x in read(node,"objects").get("objects",[])):
            raise RuntimeError("Native viewer object projection retained deleted smoke object")
    print("Verified seven native viewer consoles, five bounded live views and follower-safe reads.",flush=True)

def local_admin_smoke(runtime):
    """Real offline UI login on all seven listeners and a bounded admin round trip."""
    import base64
    import zlib
    if runtime.admin_nodes!=list(CONSOLE_NODES):
        raise RuntimeError("Native admin probe did not verify all listeners")
    def request(node,path,method="GET",raw=b"",expected=200):
        result=json.loads(runtime.command({"command":"admin","node":node,"method":method,
            "path":path,"body":base64.b64encode(raw).decode("ascii")}))
        if (result["node"]!=node or result["path"]!=path or
                result["type"]!="kagi-admin-response-v1" or result["status"]!=expected):
            raise RuntimeError("Unexpected native administrator response")
        value=zlib.decompress(base64.b64decode(result["deflate"]))
        if len(value)!=result["size"]: raise RuntimeError("Administrator response size mismatch")
        return value
    for node in CONSOLE_NODES:
        if json.loads(request(node,"/ui")).get("authenticated") is not True:
            raise RuntimeError("Native administrator authentication failed")
    leader=runtime.leader
    follower=next(node for node in CONSOLE_NODES if node!=leader)
    summary=json.loads(request(follower,"/ui/api/summary"))
    if summary.get("local",{}).get("node_id")!=follower: raise RuntimeError("Native admin node mismatch")
    cluster=json.loads(request(leader,"/ui/api/cluster"))
    if cluster.get("can_admin") is not True: raise RuntimeError("Native administrator cannot manage cluster")
    policy={"name":"demo-admin-smoke","created_at_unix_ms":0,
        "default_worm":{"mode":"none","retain_until_unix_ms":None,"legal_hold":False},
        "versioning":True,"tags":{}}
    request(leader,"/ui/api/buckets","POST",json.dumps(policy).encode())
    path="/ui/api/object-data/demo/admin-smoke"
    body=b"Native administration round trip"
    # Endpoint may return 200 or 201 for a successful PUT; verify actual bytes
    # rather than infer success from an acknowledged or accepted operation.
    result=json.loads(runtime.command({"command":"admin","node":follower,"method":"PUT","path":path,
        "body":base64.b64encode(body).decode("ascii")}))
    if result["status"] not in (200,201): raise RuntimeError("Native admin object PUT failed")
    if request(leader,path)!=body: raise RuntimeError("Native admin GET differed from PUT")
    result=json.loads(runtime.command({"command":"admin","node":leader,"method":"DELETE","path":path,"body":""}))
    if result["status"] not in (200,204): raise RuntimeError("Native admin DELETE failed")
    request(follower,path,expected=404)
    print("Verified genuine administration login on seven private listeners and native bucket PUT, object PUT/GET/DELETE.",flush=True)


def main():
    if sys.argv[1:]==["--local-smoke"]:
        # Operator-only, no AWS calls or cloud credentials required.
        runtime=NativeRuntime()
        timer=threading.Timer(240,lambda:os._exit(1))
        timer.daemon=True
        timer.start()
        try:
            print(runtime.start(lambda stage: print(STAGE_LABELS[stage],flush=True)))
            print(runtime.smoke())
            local_viewer_smoke(runtime)
            local_admin_smoke(runtime)
        finally: runtime.close(); timer.cancel()
        return
    if len(sys.argv)!=1: raise SystemExit("Invalid worker invocation")
    import boto3
    from botocore.config import Config
    config=Config(connect_timeout=2,read_timeout=3,retries={"total_max_attempts":1})
    store=Store(boto3.resource("dynamodb",config=config).Table(os.environ["TABLE"]))
    worker=Worker(store,os.environ["DEMO_SLOT"],os.environ["DEMO_SESSION"],NativeRuntime())
    signal.signal(signal.SIGTERM,lambda *_:worker.stop.set())
    signal.signal(signal.SIGINT,lambda *_:worker.stop.set())
    worker.run()

if __name__=="__main__":
    try: main()
    except Exception:
        print("Visitor Kagi worker terminated with an error.",file=sys.stderr)
        sys.exit(1)
