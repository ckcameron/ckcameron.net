"""Regional REST API broker and separately scheduled cleanup for isolated Kagi Fargate tasks."""
import base64
import datetime
import hmac
import json
import logging
import os
import secrets
import time
import uuid
from protocol import *

LOG = logging.getLogger(__name__)
LOG.setLevel(logging.INFO)

def respons(status, data):
    return {"statusCode": status, "headers": {"content-type":"application/json",
            "cache-control":"no-store", "x-content-type-options":"nosniff"},
            "body": json.dumps(data, separators=(",",":"))}

def error(status, text):
    return respons(status, {"error":text})

def conditional(exc):
    return getattr(exc, "response", {}).get("Error", {}).get("Code") == "ConditionalCheckFailedException"

def valid_subnets(subnets):
    """The template supplies 2-3 distinct AZ subnets, never a single-AZ fallback."""
    return (isinstance(subnets, list) and 2 <= len(subnets) <= 3
            and all(isinstance(s, str) and re.fullmatch(r"subnet-[a-z0-9]+",s) for s in subnets)
            and len(set(subnets)) == len(subnets))

def origin_authorized(headers,origin):
    # Compare bytes so a malformed non-ASCII header cannot trigger a TypeError.
    return hmac.compare_digest(headers.get("x-demo-origin","").encode("utf-8"),origin.encode("utf-8"))

class Store:
    def __init__(self, table):
        self.table=table

    def get(self, slot):
        return self.table.get_item(Key={"pk":slot}, ConsistentRead=True).get("Item")

    def reserve(self, slot, row):
        try:
            self.table.put_item(Item=row, ConditionExpression="attribute_not_exists(pk)")
            return True
        except Exception as exc:
            if conditional(exc): return False
            raise

    def take_daily_budget(self, now):
        day=datetime.datetime.fromtimestamp(now, datetime.timezone.utc).strftime("%Y%m%d")
        try:
            self.table.update_item(Key={"pk":"day-"+day},
              UpdateExpression="SET #ttl = :ttl ADD launches :one",
              ExpressionAttributeNames={"#ttl":"ttl"},
              ConditionExpression="attribute_not_exists(launches) OR launches < :limit",
              ExpressionAttributeValues={":ttl":now+172800,":one":1,":limit":MAX_DAILY_STARTS})
            return True
        except Exception as exc:
            if conditional(exc): return False
            raise

    def change(self, row, updates, condition="", condition_values=None):
        names={f"#a{i}":k for i,k in enumerate(updates)}
        values={f":a{i}":v for i,v in enumerate(updates.values())}
        values[":sid"]=row["sessionId"]
        values.update(condition_values or {})
        if "#state" in condition: names["#state"]="state"
        if "#cmd" in condition: names["#cmd"]="commandState"
        if "#stages" in condition: names["#stages"]="startupStages"
        try:
            return self.table.update_item(Key={"pk":row["pk"]},
                UpdateExpression="SET "+", ".join(f"{k} = :a{i}" for i,k in enumerate(names) if k.startswith("#a")),
                ConditionExpression="sessionId = :sid"+(" AND ("+condition+")" if condition else ""),
                ExpressionAttributeNames=names, ExpressionAttributeValues=values,
                ReturnValues="ALL_NEW")["Attributes"]
        except Exception as exc:
            if conditional(exc): return None
            raise

    def release(self,row,unissued=False):
        self.table.delete_item(Key={"pk":row["pk"]},
              ConditionExpression="sessionId = :sid"+(" AND launchIssued = :false" if unissued else ""),
              ExpressionAttributeValues={":sid":row["sessionId"],**({":false":False} if unissued else {})})

def public(row):
    result={k:row[k] for k in ("sessionId","state","expiresAt","commandId","commandState","output",
                              "remainingCommands") if k in row}
    if row["state"]=="ready" and row.get("consoleNodes")==list(CONSOLE_NODES):
        result["consoleNodes"]=list(CONSOLE_NODES)
        result["consoleViews"]=list(CONSOLE_VIEWS)
    if row["state"]=="ready" and row.get("adminNodes")==list(CONSOLE_NODES):
        result["adminNodes"]=list(CONSOLE_NODES)
    if "startupStages" in row:
        result["startupStages"]=[{"id":item["id"],"elapsedSeconds":int(item["elapsedSeconds"])} for item in row["startupStages"]]
    if "provenance" in row:
        result["provenance"]=row["provenance"]
    for k in ("expiresAt","remainingCommands"):
        if k in result: result[k]=int(result[k])
    return result

class Broker:
    def __init__(self,store,ecs,settings,clock=time.time):
        self.store=store
        self.ecs=ecs
        self.cfg=settings
        self.clock=clock

    def start(self):
        # Fail before taking a daily launch or reserving a slot if network
        # configuration was accidentally reduced to a single subnet.
        if not valid_subnets(self.cfg.get("subnets")):
            return error(503,"Demo requires two or three distinct AZ subnets.")
        taskdefs=self.cfg.get("tasks")
        if not isinstance(taskdefs,list) or len(taskdefs)!=MAX_CONCURRENT or len(set(taskdefs))!=MAX_CONCURRENT or not all(isinstance(t,str) and t for t in taskdefs):
            return error(503,"Demo task configuration is invalid.")
        now=int(self.clock())
        for i in range(MAX_CONCURRENT):
            slot=f"slot-{i}"
            sid=f"s{i}-"+uuid.uuid4().hex
            token=secrets.token_urlsafe(32)
            row={"pk":slot,"sessionId":sid,"tokenHash":token_hash(token),
                 "state":"starting","expiresAt":now+MAX_SECONDS,
                 "idleUntil":now+IDLE_SECONDS,"remainingCommands":MAX_COMMANDS,
                 "createdAt":now,"launchIssued":False,
                 "startupStages":extend_startup([], "admitted", 0)}
            digest=self.cfg.get("imageDigest", "")
            if re.fullmatch(r"sha256:[a-f0-9]{64}",digest):
                row["provenance"]={"sourceRevision":UPSTREAM_REVISION,"imageDigest":digest,"mode":"prebuilt"}
            if self.store.reserve(slot,row): break
        else:
            return error(429,"All demo sessions are occupied; try again later.")
        if not self.store.take_daily_budget(now):
            self.store.release(row)
            return error(429,"Today's demonstration launch budget is exhausted.")
        # Mark issuance before the external call. An uncertain launch is never
        # blindly repeated or automatically replaced with another task.
        row=self.store.change(row,{"launchIssued":True},"#state = :starting",{":starting":"starting"})
        if row is None: return error(409,"Session reservation changed.")
        try:
            response=self.ecs.run_task(cluster=self.cfg["cluster"],taskDefinition=self.cfg["tasks"][i],
                launchType="FARGATE",count=1,startedBy=sid,clientToken=sid,
                enableExecuteCommand=False,networkConfiguration={"awsvpcConfiguration":{
                  "subnets":self.cfg["subnets"],"securityGroups":[self.cfg["sg"]],"assignPublicIp":"ENABLED"}},
                overrides={"containerOverrides":[{"name":"kagi", "environment":[
                  {"name":"DEMO_SLOT","value":slot},{"name":"DEMO_SESSION","value":sid}]}]})
        except Exception:
            LOG.warning("ECS launch response uncertain; reserved slot remains quarantined.")
            self.store.change(row,{"state":"failed","output":"Launch failed or could not be confirmed."})
            return error(503,"Launch could not be confirmed; no automatic retry.")
        tasks=response.get("tasks",[])
        if len(tasks)!=1:
            # ECS definitively returned no task. A malformed nonempty response
            # is treated as uncertain instead of freeing its reservation.
            if not tasks:
                self.store.release(row)
            else:
                self.store.change(row,{"state":"failed","output":"Unexpected launch response."})
            return error(503,"Kagi task did not start.")
        # Worker might already be running; change only taskArn, never state.
        self.store.change(row,{"taskArn":tasks[0]["taskArn"]})
        return respons(202,{**public(row),"token":token})

    def action(self,method,path,headers,body):
        now=int(self.clock())
        if not origin_authorized(headers,self.cfg["origin"]):
            return error(403,"Demo API must be accessed through the portfolio.")
        if path=="/api/demo/health" and method=="GET":
            return respons(200,{"enabled":True,"maxSeconds":MAX_SECONDS,"idleSeconds":IDLE_SECONDS,
                    "maxCommands":MAX_COMMANDS,"maxConcurrent":MAX_CONCURRENT,"maxDailyStarts":MAX_DAILY_STARTS,"maxImportBytes":MAX_IMPORT})
        if path=="/api/demo/sessions" and method=="POST":
            if body!={}: return error(400,"Expected empty JSON object.")
            return self.start()
        parts=path.split("/")
        if len(parts) not in (5,6) or parts[:4]!=["","api","demo","sessions"]:
            return error(404,"Unknown demo route.")
        session=parts[4]
        try: slot=slot_for(session)
        except ValueError: return error(404,"Unknown demo session.")
        row=self.store.get(slot)
        if not row or row.get("sessionId")!=session:
            return error(410,"Session no longer available.")
        operation=parts[5] if len(parts)==6 else ""
        auth=headers.get("authorization","")
        token=auth[7:] if auth.startswith("Bearer ") else (
            body.get("token","") if operation=="close" and method=="POST" and set(body)=={"token"} else "")
        if not authorized(row,session,token): return error(403,"Invalid session token.")
        if method=="GET" and not operation:
            if (row["expiresAt"]<=now or row["idleUntil"]<=now) and row["state"] not in TERMINAL:
                return error(410,"Session expired.")
            return respons(200,public(row))
        if method!="POST" or operation not in {"commands","heartbeat","close"}:
            return error(404,"Unknown demo route.")
        if operation=="close":
            if body not in ({},{"token":token}): return error(400,"Invalid close body.")
            if row["state"] not in TERMINAL:
                self.store.change(row,{"state":"closing","idleUntil":now,"command":{},"output":""},
                    "#state = :starting OR #state = :ready",{":starting":"starting",":ready":"ready"})
            return respons(202,{"state":"closing"})
        if row["expiresAt"]<=now or row["idleUntil"]<=now or row["state"] in TERMINAL:
            return error(410,"Session expired or closing.")
        live="#state IN (:starting,:ready) AND expiresAt > :now AND idleUntil > :now"
        values={":starting":"starting",":ready":"ready",":now":now}
        if operation=="heartbeat":
            if body!={}: return error(400,"Expected empty JSON object.")
            updated=self.store.change(row,{"idleUntil":min(now+IDLE_SECONDS,int(row["expiresAt"]))},live,values)
            if not updated: return error(410,"Session expired or closing.")
            return respons(200,{"state":updated["state"],"expiresAt":int(updated["expiresAt"])})
        try: command=command_payload(body)
        except (ValueError,UnicodeError) as exc: return error(400,str(exc))
        if row["state"]!="ready": return error(409,"Kagi is still starting.")
        if command["command"]=="console" and row.get("consoleNodes")!=list(CONSOLE_NODES):
            return error(409,"Native console views are not verified for this session.")
        if command["command"]=="admin" and (row.get("adminNodes")!=list(CONSOLE_NODES) or (command["path"]!="/ui" and command["node"] not in row.get("adminAuthenticated",[]))):
            return error(409,"Native administration unavailable or login required.")
        if row.get("commandState") in {"queued","running"}:
            return error(409,"Another command is in flight.")
        if row["remainingCommands"]<=0: return error(429,"Session command limit reached.")
        cid=uuid.uuid4().hex
        previous=int(row["remainingCommands"])
        updated=self.store.change(row,{"commandId":cid,"commandState":"queued","command":command,
                             "remainingCommands":previous-1,"output":""},
                "#state = :ready AND expiresAt > :now AND idleUntil > :now AND "
                "(attribute_not_exists(#cmd) OR #cmd IN (:complete,:failed)) AND remainingCommands = :prior",
                {":ready":"ready",":now":now,":complete":"completed",":failed":"failed",":prior":previous})
        if not updated: return error(409,"Session or command changed; check status before retrying.")
        return respons(202,{"commandId":cid})

    def sweep(self):
        now=int(self.clock())
        # Alternate the first checked slot each minute. Even an exhausted
        # invocation timeout must not perpetually starve the other session.
        for offset in range(MAX_CONCURRENT):
            i=(now//60+offset)%MAX_CONCURRENT
            try:
                row=self.store.get(f"slot-{i}")
                if row: self.sweep_one(row,now)
            except Exception:
                # A transient read failure in one slot must not skip its peer.
                LOG.warning("Cleanup check failed; retained slot for next sweep.",exc_info=False)
        return {"swept":MAX_CONCURRENT}

    def sweep_one(self,row,now):
        expired=row["expiresAt"]<=now or row["idleUntil"]<=now or row["state"] in TERMINAL
        if expired and row["state"] not in TERMINAL:
            # Do not close based solely on a stale idle deadline. A valid
            # heartbeat may have won between this read and the sweep write.
            updated=self.store.change(row,{"state":"closing","command":{},"output":""},
                "#state IN (:starting,:ready) AND (expiresAt <= :now OR idleUntil <= :now)",
                {":starting":"starting",":ready":"ready",":now":now})
            if not updated:
                return
            row=updated
        task=row.get("taskArn")
        if not task:
            if not row.get("launchIssued"):
                if expired: self.store.release(row,unissued=True)
                return
            # Reconcile only this uniquely started-by task. Ambiguous no-task
            # issuance is intentionally quarantined for operator review.
            tasks=self.ecs.list_tasks(cluster=self.cfg["cluster"],startedBy=row["sessionId"]).get("taskArns",[])
            if len(tasks)==1:
                task=tasks[0]; self.store.change(row,{"taskArn":task})
            else:
                return
        result=self.ecs.describe_tasks(cluster=self.cfg["cluster"],tasks=[task])
        tasks=result.get("tasks",[])
        if len(tasks)!=1: return  # never infer STOPPED from absence
        if tasks[0]["lastStatus"]=="STOPPED":
            if row["state"]!="closed":
                self.store.change(row,{"state":"closed","closedAt":now,"command":{},"output":""})
            elif row.get("closedAt",now)+30<=now:
                self.store.release(row)
            return
        if expired:
            self.store.change(row,{"state":"closing"})
            self.ecs.stop_task(cluster=self.cfg["cluster"],task=task,reason="Kagi demo lease expired or closed")

def parse_event(event):
    headers={}
    for k,v in (event.get("headers") or {}).items():
        key=str(k).lower()
        if key in headers and key in {"authorization","x-demo-origin","content-type"}:
            raise ValueError("Ambiguous header")
        headers[key]=str(v)
    for k,values in (event.get("multiValueHeaders") or {}).items():
        if str(k).lower() in {"authorization","x-demo-origin","content-type"} and len(values)!=1:
            raise ValueError("Ambiguous header")
    method=event.get("httpMethod") or event.get("requestContext",{}).get("http",{}).get("method","")
    path=event.get("path") or event.get("rawPath","")
    raw=event.get("body") or ""
    if not isinstance(raw,str) or len(raw)>MAX_BODY*2: raise ValueError("Request too large")
    data=base64.b64decode(raw,validate=True) if event.get("isBase64Encoded") else raw.encode()
    if len(data)>MAX_BODY: raise ValueError("Request too large")
    body=json.loads(data) if data else {}
    if not isinstance(body,dict): raise ValueError("Expected JSON object")
    return method,path,headers,body

def service_clients():
    import boto3
    from botocore.config import Config
    # No SDK retries on potentially ambiguous writes/launches. A later
    # collector tick will reconcile; the worker has its own hard watchdog.
    store=Store(boto3.resource("dynamodb",config=Config(connect_timeout=2,read_timeout=3,
          retries={"total_max_attempts":1})).Table(os.environ["TABLE"]))
    ecs=boto3.client("ecs",config=Config(connect_timeout=3,read_timeout=8,
                  retries={"total_max_attempts":1}))
    return store,ecs

def sweeper_handler(event,context):
    """Separate reserved-concurrency Lambda; requires no task definitions/secret."""
    if event.get("source")!="aws.events":
        return error(400,"Invalid cleanup event.")
    store,ecs=service_clients()
    return Broker(store,ecs,{"cluster":os.environ["CLUSTER"]}).sweep()

def lambda_handler(event,context):
    cfg={"cluster":os.environ["CLUSTER"],"tasks":[os.getenv(f"TASK_DEFINITION_{i}","") for i in range(MAX_CONCURRENT)],
         "subnets":os.environ["SUBNETS"].split(","),"sg":os.environ["TASK_SG"],
         "origin":os.environ["ORIGIN_TOKEN"],"imageDigest":os.getenv("IMAGE_DIGEST","")}
    if not re.fullmatch(r"[A-Za-z0-9_-]{32,128}",cfg["origin"]):
        return error(503,"Demo origin configuration is invalid.")
    if not valid_subnets(cfg["subnets"]):
        return error(503,"Demo network configuration is invalid.")
    try:
        args=parse_event(event)
    except (ValueError,TypeError,UnicodeError): return error(400,"Invalid request.")
    if not origin_authorized(args[2],cfg["origin"]):
        return error(403,"Demo API must be accessed through the portfolio.")
    try:
        store,ecs=service_clients()
        return Broker(store,ecs,cfg).action(*args)
    except Exception:
        LOG.warning("Demo request failed.",exc_info=False)
        return error(503,"Demo service unavailable; inspect session status before retrying.")
