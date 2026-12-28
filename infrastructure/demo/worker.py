"""Task entry point. No inbound listener; DDB is an authenticated command mailbox."""
import os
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
                self.store.change(row,{"commandState":state,"output":safe_output(result),"command":{}},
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

def main():
    if sys.argv[1:]==["--local-smoke"]:
        # Operator-only, no AWS calls or cloud credentials required.
        runtime=NativeRuntime()
        timer=threading.Timer(150,lambda:os._exit(1))
        timer.daemon=True
        timer.start()
        try:
            print(runtime.start(lambda stage: print(STAGE_LABELS[stage],flush=True)))
            print(runtime.smoke())
            # Release requires seven real authenticated native WebUI listeners.
            if runtime.console_nodes!=list(CONSOLE_NODES):
                raise RuntimeError("Native node console probe failed")
            for node in CONSOLE_NODES:
                runtime.command({"command":"console","node":node,"view":"summary"})
            for view in CONSOLE_VIEWS:
                runtime.command({"command":"console","node":CONSOLE_NODES[0],"view":view})
            for node in (CONSOLE_NODES[0],CONSOLE_NODES[-1]):
                for view in ("objects","buckets"):
                    runtime.command({"command":"console","node":node,"view":view})
            print("Verified seven native viewer consoles, five bounded live views and follower-safe reads.",flush=True)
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
