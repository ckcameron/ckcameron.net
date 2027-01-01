import json
import os
import unittest
import threading
import time
from unittest.mock import patch
from protocol import *
from broker import Broker, Store, parse_event
from runtime import native_config

class FakeECS:
    def __init__(self):
        self.tasks={}
        self.launches=[]
        self.stops=[]
        self.uncertain=False
        self.reject=False
    def run_task(self,**kwargs):
        self.launches.append(kwargs)
        if self.reject: return {"tasks":[],"failures":[{"reason":"test"}]}
        arn="arn:fake:"+kwargs["startedBy"]
        self.tasks[arn]={"taskArn":arn,"lastStatus":"RUNNING","startedBy":kwargs["startedBy"]}
        if self.uncertain: raise RuntimeError("uncertain transport")
        return {"tasks":[self.tasks[arn]]}
    def list_tasks(self,**kwargs):
        return {"taskArns":[a for a,t in self.tasks.items() if t["startedBy"]==kwargs["startedBy"] and t["lastStatus"]!="STOPPED"]}
    def describe_tasks(self,**kwargs):
        return {"tasks":[self.tasks[a] for a in kwargs["tasks"] if a in self.tasks]}
    def stop_task(self,**kwargs):
        self.stops.append(kwargs)
        self.tasks[kwargs["task"]]["lastStatus"]="STOPPED"
        return {}

def body(response):
    return json.loads(response["body"])

class ProtocolTests(unittest.TestCase):
    def test_allowlist(self):
        self.assertEqual(command_payload({"command":"put","key":"demo/ok-1.txt","value":"hello"})["value"],"hello")
        for bad in [
            {"command":"bash","argv":["-c","id"]},{"command":"get","key":"demo/../secret"},
            {"command":"get","key":"https://bad.invalid"},{"command":"get","key":"demo/a/b"},
            {"command":"put","key":"demo/a","value":"a"*513},{"command":"put","key":"demo/a","value":"\x1b[31m"},
            {"command":"put","key":"demo/a","value":"é"*257},{"command":"status","key":"demo/a"},
            {"command":"get","key":"demo/%2f"},{"command":"get","key":[]},{"command":[]},
        ]:
            with self.assertRaises((ValueError,UnicodeError),msg=str(bad)): command_payload(bad)
    def test_parse_large_body(self):
        with self.assertRaises(ValueError): parse_event({"body":"x"*8193})
    def test_sanitizes_controls(self):
        self.assertEqual(safe_output("abc\x1b\x00\u202e\n"),"abc\n")
    def test_native_config_loopback(self):
        # Actual pinned upstream config generator, if supplied by test runner.
        import importlib.util, importlib.machinery
        source=os.getenv("KAGI_DEMO_SOURCE")
        if not source: self.skipTest("KAGI_DEMO_SOURCE not provided")
        l=importlib.machinery.SourceFileLoader("upstream_kagi_test",source)
        s=importlib.util.spec_from_loader(l.name,l); mod=importlib.util.module_from_spec(s); l.exec_module(mod)
        hosts=mod.default_hosts()
        for i,h in enumerate(hosts.values()): h["endpoint"]=f"https://127.0.0.1:{17401+i}"
        cfg=native_config(mod,"node1","test","j","h","m",hosts,None)
        self.assertEqual(cfg["listen"],"127.0.0.1:17401")
        self.assertEqual(cfg["data_root"],"/opt/kagi-demo/node1/data")
        self.assertEqual(cfg["tls"]["ca"],"/opt/kagi-demo/node1/pki/ca.pem")
        self.assertTrue(cfg["web_console"]["enabled"])
        self.assertEqual(set(cfg["web_console"]["object_unix_identities"]),{"visitor-viewer","admin"})
        self.assertNotIn("s3",cfg)
        self.assertTrue(all(h["endpoint"].startswith("https://127.0.0.1:") for h in cfg["cluster"]["hosts"]))

class BackendTests(unittest.TestCase):
    def setUp(self):
        import boto3
        from moto import mock_aws
        self.mock=mock_aws()
        self.mock.start()
        self.addCleanup(self.mock.stop)
        table=boto3.resource("dynamodb",region_name="us-east-1").create_table(
            TableName="test-kagi-mailbox",KeySchema=[{"AttributeName":"pk","KeyType":"HASH"}],
            AttributeDefinitions=[{"AttributeName":"pk","AttributeType":"S"}],BillingMode="PAY_PER_REQUEST")
        self.store=Store(table)
        self.ecs=FakeECS()
        self.now=1000000000
        self.b=Broker(self.store,self.ecs,{"cluster":"demo","tasks":[f"taskdef{i}" for i in range(MAX_CONCURRENT)],"subnets":["subnet-1","subnet-2","subnet-3"],
            "sg":"sg-1","origin":"valid-origin-secret"},clock=lambda:self.now)
        self.headers={"x-demo-origin":"valid-origin-secret"}

    def start(self):
        r=self.b.action("POST","/api/demo/sessions",self.headers,{})
        self.assertEqual(r["statusCode"],202,r)
        return body(r)
    def call(self,session,op="",method="POST",data=None,token=None):
        return self.b.action(method,"/api/demo/sessions/"+session["sessionId"]+("/"+op if op else ""),
            {**self.headers,"authorization":"Bearer "+(session["token"] if token is None else token)},
            data or {})
    def row(self,s): return self.store.get(slot_for(s["sessionId"]))
    def ready(self,s):
        self.store.change(self.row(s),{"state":"ready"})

    def test_origin_and_token(self):
        self.assertEqual(self.b.action("POST","/api/demo/sessions",{}, {})["statusCode"],403)
        s=self.start()
        self.assertEqual(self.call(s,method="GET",token="x")["statusCode"],403)
        self.assertNotIn("tokenHash",body(self.call(s,method="GET")))
        self.assertNotIn("taskArn",body(self.call(s,method="GET")))
        self.assertNotIn("token",body(self.call(s,method="GET")))
        self.assertFalse(self.ecs.launches[0]["enableExecuteCommand"])
        self.assertEqual(self.ecs.launches[0]["count"],1)
        self.assertEqual(self.ecs.launches[0]["taskDefinition"],"taskdef0")
        self.assertEqual(self.ecs.launches[0]["networkConfiguration"]["awsvpcConfiguration"]["subnets"],
                         ["subnet-1","subnet-2","subnet-3"])
    def test_two_azs_minimum_before_reservation(self):
        for invalid in ([],["subnet-1"],["subnet-1","subnet-1"],["subnet-1","broken"]):
            self.b.cfg["subnets"]=invalid
            self.assertEqual(self.b.start()["statusCode"],503)
            self.assertIsNone(self.store.get("slot-0"))
        self.assertEqual(len(self.ecs.launches),0)
        self.b.cfg["subnets"]=["subnet-1","subnet-2"]
        self.start()
        self.assertEqual(self.ecs.launches[0]["networkConfiguration"]["awsvpcConfiguration"]["subnets"],
                         ["subnet-1","subnet-2"])
        self.assertEqual(self.store.get("day-20010909")["launches"],1)
    def test_idle_renewal_wins_over_stale_cleanup(self):
        s=self.start(); self.ready(s)
        stale=self.row(s)
        self.now+=IDLE_SECONDS-1
        self.assertEqual(self.call(s,"heartbeat")["statusCode"],200)
        self.now+=2
        self.b.sweep_one(stale,self.now)
        self.assertEqual(self.row(s)["state"],"ready")
        self.assertEqual(self.ecs.stops,[])
    def test_task_loss_closes_without_automatic_replacement(self):
        s=self.start(); self.ready(s); [self.start() for _ in range(MAX_CONCURRENT-1)]
        self.ecs.tasks[self.row(s)["taskArn"]]["lastStatus"]="STOPPED"
        self.b.sweep()
        self.assertEqual(self.row(s)["state"],"closed")
        self.assertEqual(self.b.start()["statusCode"],429)
        self.now+=31; self.b.sweep()
        self.assertIsNone(self.row(s))
        self.assertEqual(len(self.ecs.launches),MAX_CONCURRENT)
        self.assertEqual(self.b.start()["statusCode"],202)
        self.assertEqual(len(self.ecs.launches),MAX_CONCURRENT+1)
    def test_missing_task_is_not_evidence_of_stop(self):
        self.ecs.uncertain=True
        self.assertEqual(self.b.start()["statusCode"],503)
        self.ecs.tasks.clear()
        self.now+=MAX_SECONDS+31
        self.b.sweep(); self.b.sweep()
        self.assertIsNotNone(self.store.get("slot-0"))
        self.assertEqual(len(self.ecs.launches),1)
        self.assertEqual(self.ecs.stops,[])
    def test_one_slot_read_failure_does_not_skip_other(self):
        self.start(); s=self.start(); self.now+=IDLE_SECONDS
        get=self.store.get
        def fail_first(slot):
            if slot=="slot-0": raise RuntimeError("mailbox unavailable")
            return get(slot)
        with patch.object(self.store,"get",side_effect=fail_first): self.b.sweep()
        self.assertEqual(self.ecs.stops[0]["task"],self.row(s)["taskArn"])
    def test_independent_sweeper_entrypoint(self):
        import boto3
        from broker import sweeper_handler
        s=self.start()
        env={"TABLE":"test-kagi-mailbox","CLUSTER":"demo","AWS_DEFAULT_REGION":"us-east-1"}
        # Moto requires test credentials; no origin secret, task defs or subnets.
        with patch.dict(os.environ,env), patch.object(boto3,"client",return_value=self.ecs):
            for key in ("ORIGIN_TOKEN","TASK_DEFINITION_0","TASK_DEFINITION_1","TASK_DEFINITION_2","TASK_DEFINITION_3","SUBNETS","TASK_SG"):
                os.environ.pop(key,None)
            self.assertEqual(sweeper_handler({"source":"unexpected"},None)["statusCode"],400)
            self.assertEqual(sweeper_handler({"source":"aws.events"},None),{"swept":4})
        self.assertEqual(self.ecs.stops[0]["task"],self.row(s)["taskArn"])
    def test_worker_watchdog_on_lost_mailbox_or_hard_deadline(self):
        from worker import Worker
        for times,exit_code in (([0,16,16],1),([0,MAX_SECONDS],0)):
            w=Worker(self.store,"slot-0","test",None,clock=lambda: next(clock))
            w.expires=MAX_SECONDS
            clock=iter(times)
            with patch.object(w.stop,"wait",return_value=False), patch.object(w,"row",side_effect=RuntimeError("outage")), \
                 patch("worker.os._exit",side_effect=SystemExit(exit_code)) as terminate:
                with self.assertRaises(SystemExit) as raised: w.watch()
                self.assertEqual(raised.exception.code,exit_code)
                terminate.assert_called_once_with(exit_code)
    def test_capacity_release_only_after_stop(self):
        s=self.start(); [self.start() for _ in range(MAX_CONCURRENT-1)]
        self.assertEqual(self.b.start()["statusCode"],429)
        self.call(s,"close")
        self.b.sweep()
        self.assertEqual(self.b.start()["statusCode"],429)
        self.b.sweep()
        self.now+=31
        self.b.sweep()
        self.assertEqual(self.b.start()["statusCode"],202)
    def test_one_command_and_no_replay(self):
        s=self.start()
        self.assertEqual(self.call(s,"commands",data={"command":"status"})["statusCode"],409)
        self.ready(s)
        r=self.call(s,"commands",data={"command":"put","key":"demo/hello","value":"real"})
        self.assertEqual(r["statusCode"],202,r)
        self.assertEqual(self.call(s,"commands",data={"command":"status"})["statusCode"],409)
        self.assertEqual(self.row(s)["remainingCommands"],23)
        self.store.change(self.row(s),{"commandState":"completed","output":"done"})
        self.assertEqual(body(self.call(s,method="GET"))["output"],"done")
        self.store.change(self.row(s),{"remainingCommands":0})
        self.assertEqual(self.call(s,"commands",data={"command":"status"})["statusCode"],429)
    def test_console_command_requires_verified_session_capability_and_shared_budget(self):
        s=self.start()
        request={"command":"console","node":CONSOLE_NODES[0],"view":"summary"}
        self.assertEqual(self.call(s,"commands",data=request)["statusCode"],409)
        self.ready(s)
        self.assertEqual(self.call(s,"commands",data=request)["statusCode"],409)
        self.assertEqual(self.row(s)["remainingCommands"],MAX_COMMANDS)
        self.store.change(self.row(s),{"consoleNodes":list(CONSOLE_NODES)})
        committed=body(self.call(s,method="GET"))
        self.assertEqual(committed["consoleNodes"],list(CONSOLE_NODES))
        self.assertEqual(committed["consoleViews"],list(CONSOLE_VIEWS))
        self.assertEqual(self.call(s,"commands",data={**request,"view":"logs"})["statusCode"],400)
        other=self.start()
        forged=self.b.action("POST","/api/demo/sessions/"+s["sessionId"]+"/commands",
                    {**self.headers,"authorization":"Bearer "+other["token"]},request)
        self.assertEqual(forged["statusCode"],403)
        self.assertEqual(self.row(s)["remainingCommands"],MAX_COMMANDS)
        self.assertEqual(self.call(s,"commands",data=request)["statusCode"],202)
        self.assertEqual(self.row(s)["remainingCommands"],MAX_COMMANDS-1)
        self.assertEqual(self.call(s,"commands",data=request)["statusCode"],409)
        self.store.change(self.row(s),{"commandState":"completed","remainingCommands":0})
        self.assertEqual(self.call(s,"commands",data=request)["statusCode"],429)
        self.assertEqual(self.call(s,"close")["statusCode"],202)
        self.assertNotIn("consoleNodes",body(self.call(s,method="GET")))
        self.assertEqual(self.call(s,"commands",data=request)["statusCode"],410)

    def test_admin_requires_capability_native_login_current_session_and_quota(self):
        s=self.start();self.ready(s)
        login={"command":"admin","node":CONSOLE_NODES[0],"method":"GET","path":"/ui","body":""}
        read={**login,"path":"/ui/api/summary"}
        self.assertEqual(self.call(s,"commands",data=login)["statusCode"],409)
        self.store.change(self.row(s),{"adminNodes":list(CONSOLE_NODES),"adminAuthenticated":[]})
        self.assertEqual(body(self.call(s,method="GET"))["adminNodes"],list(CONSOLE_NODES))
        self.assertEqual(self.call(s,"commands",data=read)["statusCode"],409)
        self.assertEqual(self.row(s)["remainingCommands"],MAX_COMMANDS)
        self.assertEqual(self.call(s,"commands",data=login)["statusCode"],202)
        self.assertEqual(self.row(s)["remainingCommands"],MAX_COMMANDS-1)
        self.assertEqual(self.call(s,"commands",data=read)["statusCode"],409)
        self.store.change(self.row(s),{"commandState":"completed","adminAuthenticated":[CONSOLE_NODES[0]]})
        self.assertEqual(self.call(s,"commands",data={**read,"node":CONSOLE_NODES[1]})["statusCode"],409)
        other=self.start()
        self.assertEqual(self.call(s,"commands",data=read,token=other["token"])["statusCode"],403)
        self.assertEqual(self.call(s,"commands",data=read)["statusCode"],202)
        self.store.change(self.row(s),{"commandState":"completed","remainingCommands":0})
        self.assertEqual(self.call(s,"commands",data=read)["statusCode"],429)
        self.assertEqual(self.call(s,"close")["statusCode"],202)
        self.assertNotIn("adminNodes",body(self.call(s,method="GET")))
        self.assertEqual(self.call(s,"commands",data=read)["statusCode"],410)

    def test_heartbeat_hard_expiry_and_close_beacon(self):
        s=self.start(); self.ready(s)
        self.assertEqual(s["expiresAt"]-self.now,1800)
        self.now+=40
        self.assertEqual(self.call(s,"heartbeat")["statusCode"],200)
        self.assertEqual(self.row(s)["idleUntil"],self.now+90)
        self.now=s["expiresAt"]-1
        self.store.change(self.row(s),{"idleUntil":self.now+10})
        self.assertEqual(self.call(s,"heartbeat")["statusCode"],200)
        self.assertEqual(self.row(s)["idleUntil"],s["expiresAt"])
        self.now=s["expiresAt"]
        self.assertEqual(self.call(s,"heartbeat")["statusCode"],410)
        self.b.sweep()
        self.assertEqual(len(self.ecs.stops),1)
        # close works with a beacon's JSON token, no authorization header
        r=self.b.action("POST","/api/demo/sessions/"+s["sessionId"]+"/close",
                        self.headers,{"token":s["token"]})
        self.assertEqual(r["statusCode"],202)
    def test_uncertain_launch_reconciles_without_retry(self):
        self.ecs.uncertain=True
        self.assertEqual(self.b.start()["statusCode"],503)
        row=self.store.get("slot-0")
        self.assertEqual(row["state"],"failed")
        self.assertEqual(len(self.ecs.launches),1)
        self.b.sweep()
        self.assertEqual(len(self.ecs.launches),1)
        self.assertEqual(len(self.ecs.stops),1)
    def test_four_slots_expire_independently_and_never_extend_lease(self):
        sessions=[self.start() for _ in range(4)]
        self.assertEqual({slot_for(s["sessionId"]) for s in sessions},{f"slot-{i}" for i in range(4)})
        self.assertEqual(self.b.start()["statusCode"],429)
        for s in sessions:
            self.ready(s)
            self.store.change(self.row(s),{"idleUntil":s["expiresAt"]})
        self.now+=1799
        for s in sessions:self.assertEqual(self.call(s,"heartbeat")["statusCode"],200)
        self.now+=1
        for s in sessions:self.assertEqual(self.call(s,"heartbeat")["statusCode"],410)
        self.b.sweep()
        self.assertEqual(len(self.ecs.stops),4)
        self.assertEqual(self.b.start()["statusCode"],429)
        self.b.sweep();self.now+=31;self.b.sweep()
        self.assertTrue(all(self.row(s) is None for s in sessions))
    def test_daily_budget(self):
        for _ in range(MAX_DAILY_STARTS):
            self.assertTrue(self.store.take_daily_budget(self.now))
        self.assertEqual(self.b.start()["statusCode"],429)
        self.assertIsNone(self.store.get("slot-0"))
        self.assertEqual(len(self.ecs.launches),0)
    def test_idle_expiry(self):
        s=self.start(); self.now+=IDLE_SECONDS
        self.assertEqual(self.call(s,method="GET")["statusCode"],410)
        self.b.sweep()
        self.assertEqual(len(self.ecs.stops),1)
        self.assertEqual(self.row(s)["state"],"closing")
        self.b.sweep()
        self.assertEqual(self.row(s)["state"],"closed")
        self.now+=29; self.b.sweep()
        self.assertIsNotNone(self.row(s))
        self.now+=1; self.b.sweep()
        self.assertIsNone(self.row(s))
        self.assertEqual(len(self.ecs.launches),1)

    def test_rest_lambda_entrypoint(self):
        import boto3
        from broker import lambda_handler
        env={"CLUSTER":"demo","TASK_DEFINITION_0":"taskdef0","TASK_DEFINITION_1":"taskdef1","TASK_DEFINITION_2":"taskdef2","TASK_DEFINITION_3":"taskdef3",
             "SUBNETS":"subnet-1,subnet-2,subnet-3","TASK_SG":"sg-1","ORIGIN_TOKEN":"z"*40,
             "TABLE":"test-kagi-mailbox","AWS_DEFAULT_REGION":"us-east-1"}
        real_client=boto3.client
        def client(service,*args,**kwargs):
            return self.ecs if service=="ecs" else real_client(service,*args,**kwargs)
        with patch.dict(os.environ,env), patch.object(boto3,"client",side_effect=client):
            event={"httpMethod":"GET","path":"/api/demo/health",
                   "headers":{"X-Demo-Origin":"z"*40},
                   "multiValueHeaders":{"X-Demo-Origin":["z"*40]}}
            self.assertEqual(body(lambda_handler(event,None))["maxConcurrent"],4)
            with patch("broker.service_clients",side_effect=AssertionError("must not create clients")):
                for value in ("z"*39,"é"*40,""):
                    invalid={"httpMethod":"GET","path":"/api/demo/health","headers":{"X-Demo-Origin":value}}
                    self.assertEqual(lambda_handler(invalid,None)["statusCode"],403)
            event["multiValueHeaders"]["X-Demo-Origin"].append("duplicate")
            self.assertEqual(lambda_handler(event,None)["statusCode"],400)
            event={"httpMethod":"POST","path":"/api/demo/sessions","headers":{"X-Demo-Origin":"z"*40},
                   "body":"{}"}
            r=lambda_handler(event,None)
            self.assertEqual(r["statusCode"],202,r)
            event={"httpMethod":"GET","path":"/api/demo/sessions/"+body(r)["sessionId"],
                   "headers":{"X-Demo-Origin":"z"*40,"Authorization":"Bearer "+body(r)["token"]}}
            self.assertEqual(body(lambda_handler(event,None))["state"],"starting")
    def test_worker_claims_and_completes_mailbox(self):
        from worker import Worker
        s=self.start()
        calls=[]
        class FakeRuntime:
            console_nodes=list(CONSOLE_NODES)
            admin_nodes=list(CONSOLE_NODES)
            def start(self,notice):
                for stage in STARTUP_STAGES[2:-1]: notice(stage)
                notice("object-smoke-verified")
                return "test runtime initialized"
            def command(self,cmd): calls.append(cmd); return "test runtime result"
            def close(self): calls.append("closed")
        w=Worker(self.store,slot_for(s["sessionId"]),s["sessionId"],FakeRuntime(),clock=lambda:self.now)
        thread=threading.Thread(target=w.run,daemon=True)
        thread.start()
        try:
            deadline=time.monotonic()+5
            while self.row(s)["state"]!="ready" and time.monotonic()<deadline: time.sleep(.05)
            self.assertEqual(self.row(s)["state"],"ready")
            self.assertEqual(body(self.call(s,method="GET"))["consoleNodes"],list(CONSOLE_NODES))
            self.assertEqual([v["id"] for v in body(self.call(s,method="GET"))["startupStages"]],list(STARTUP_STAGES))
            r=self.call(s,"commands",data={"command":"get","key":"demo/test"})
            self.assertEqual(r["statusCode"],202,r)
            deadline=time.monotonic()+5
            while self.row(s)["commandState"]!="completed" and time.monotonic()<deadline: time.sleep(.05)
            self.assertEqual(self.row(s)["output"],"test runtime result")
            self.assertEqual(self.row(s)["command"],{})
            self.assertEqual(calls,[{"command":"get","key":"demo/test"}])
            login={"command":"admin","node":CONSOLE_NODES[0],"method":"GET","path":"/ui","body":""}
            self.assertEqual(self.call(s,"commands",data=login)["statusCode"],202)
            deadline=time.monotonic()+5
            while self.row(s)["commandState"]!="completed" and time.monotonic()<deadline: time.sleep(.05)
            self.assertEqual(self.row(s)["adminAuthenticated"],[CONSOLE_NODES[0]])
            self.assertEqual(self.call(s,"close")["statusCode"],202)
            self.assertEqual(self.row(s)["command"],{})
            self.assertEqual(self.row(s)["output"],"")
        finally:
            w.stop.set();thread.join(timeout=5)
        self.assertFalse(thread.is_alive())
        self.assertEqual(calls[-1],"closed")

    def test_startup_cancel_does_not_publish_late_stage(self):
        from worker import Worker
        s=self.start()
        calls=[]
        class Runtime:
            def start(inner,notice):
                notice("plan-loaded")
                self.assertEqual(self.call(s,"close")["statusCode"],202)
                notice("identities-created") # denied after closing CAS
                calls.append("unexpected")
            def close(inner): calls.append("closed")
        worker=Worker(self.store,slot_for(s["sessionId"]),s["sessionId"],Runtime(),clock=lambda:self.now)
        with self.assertRaises(RuntimeError):
            worker.run()
        row=self.row(s)
        self.assertEqual(row["state"],"closing")
        self.assertEqual([entry["id"] for entry in row["startupStages"]],list(STARTUP_STAGES[:3]))
        self.assertEqual(calls,["closed"])

class StartupStageTests(unittest.TestCase):
    def test_order_duplicate_and_bound(self):
        h=[]
        for i,stage in enumerate(STARTUP_STAGES):
            h=extend_startup(h,stage,i)
        self.assertEqual(len(h),9)
        self.assertIs(extend_startup(h,"ready",999),h)
        self.assertRaises(ValueError,extend_startup,[], "ready",0)
        self.assertRaises(ValueError,extend_startup,h,"unexpected",1)
        self.assertRaises(ValueError,extend_startup,h+h,"ready",1)
        self.assertEqual(extend_startup([], "admitted", 9999)[0]["elapsedSeconds"],1800)

class InfrastructureTests(unittest.TestCase):
    def test_demo_template_capacity_isolation_and_regional_waf(self):
        from pathlib import Path
        import ipaddress
        import yaml
        class CfnLoader(yaml.SafeLoader): pass
        def tagged(loader,tag,node):
            if isinstance(node,yaml.SequenceNode): value=loader.construct_sequence(node,deep=True)
            elif isinstance(node,yaml.MappingNode): value=loader.construct_mapping(node,deep=True)
            else: value=loader.construct_scalar(node)
            return {tag:value}
        CfnLoader.add_multi_constructor("!",tagged)
        template=yaml.load((Path(__file__).parent/"backend.yaml").read_text(),Loader=CfnLoader)
        r=template["Resources"]
        subnets=[r[k]["Properties"] for k in ("Subnet","SubnetB","SubnetC")]
        nets=[ipaddress.ip_network(x["CidrBlock"]) for x in subnets]
        self.assertFalse(any(a.overlaps(b) for i,a in enumerate(nets) for b in nets[i+1:]))
        self.assertEqual(len({x["AvailabilityZone"]["Ref"] for x in subnets}),3)
        self.assertTrue(all(not x["MapPublicIpOnLaunch"] for x in subnets))
        self.assertEqual(r["SubnetC"]["Condition"],"HasThirdAz")
        self.assertNotIn("SecurityGroupIngress",r["TaskSg"]["Properties"])
        self.assertEqual(r["Sessions"]["Properties"]["BillingMode"],"PAY_PER_REQUEST")
        self.assertEqual(r["Sessions"]["Properties"]["OnDemandThroughput"],
                         {"MaxReadRequestUnits":100,"MaxWriteRequestUnits":50})
        self.assertEqual(r["Broker"]["Properties"]["ReservedConcurrentExecutions"],8)
        self.assertEqual(r["Sweeper"]["Properties"]["ReservedConcurrentExecutions"],1)
        self.assertEqual(set(r["Sweeper"]["Properties"]["Environment"]["Variables"]),{"TABLE","CLUSTER"})
        for i in range(4):
            self.assertIn(f"slot-{i}",str(r[f"WorkerRole{i}"]["Properties"]["Policies"]))
            self.assertEqual(r[f"Task{i}"]["Properties"]["TaskRoleArn"],{"GetAtt":f"WorkerRole{i}.Arn"})
        cleanup=str(r["SweeperRole"]["Properties"]["Policies"])
        self.assertTrue(all(f"slot-{i}" in cleanup for i in range(4)))
        self.assertNotIn("ecs:RunTask",cleanup)
        self.assertNotIn("iam:PassRole",cleanup)
        self.assertEqual(r["Cleanup"]["Properties"]["Targets"][0]["Arn"],{"GetAtt":"Sweeper.Arn"})
        acl=r["RegionalApiAcl"]["Properties"]
        self.assertEqual(acl["Scope"],"REGIONAL")
        self.assertFalse(acl["VisibilityConfig"]["SampledRequestsEnabled"])
        self.assertTrue(all(not rule["VisibilityConfig"]["SampledRequestsEnabled"] for rule in acl["Rules"]))
        self.assertEqual(acl["Rules"][2]["Statement"]["RateBasedStatement"],
                         {"AggregateKeyType":"IP","EvaluationWindowSec":300,"Limit":1800})
        self.assertIn("/stages/visitor",r["RegionalApiAclAssociation"]["Properties"]["ResourceArn"]["Sub"])
        self.assertNotIn("DemoOriginSecretArn",str(acl))
    def test_edge_admission_captcha_and_rate_cap(self):
        import re
        import yaml
        from pathlib import Path
        class CfnLoader(yaml.SafeLoader): pass
        def tagged(loader,tag,node):
            if isinstance(node,yaml.SequenceNode): value=loader.construct_sequence(node,deep=True)
            elif isinstance(node,yaml.MappingNode): value=loader.construct_mapping(node,deep=True)
            else: value=loader.construct_scalar(node)
            return {tag:value}
        CfnLoader.add_multi_constructor("!",tagged)
        edge=yaml.load((Path(__file__).parents[1]/"site.yaml").read_text(),Loader=CfnLoader)["Resources"]
        rules={r["Name"]:r for r in edge["EdgeWebAcl"]["Properties"]["Rules"]}
        rate=rules["DemoAdmissionRateLimit"]
        captcha=rules["DemoAdmissionCaptcha"]
        self.assertLess(rate["Priority"],captcha["Priority"])
        self.assertEqual(rate["Action"],{"Block":{}})
        self.assertEqual(captcha["Action"],{"Captcha":{}})
        self.assertEqual(captcha["CaptchaConfig"]["ImmunityTimeProperty"]["ImmunityTime"],60)
        limit=rate["Statement"]["RateBasedStatement"]
        self.assertEqual((limit["AggregateKeyType"],limit["Limit"],limit["EvaluationWindowSec"]),("IP",10,300))
        matcher=captcha["Statement"]["RegexMatchStatement"]
        self.assertEqual(matcher,limit["ScopeDownStatement"]["RegexMatchStatement"])
        self.assertEqual([t["Type"] for t in matcher["TextTransformations"]],["URL_DECODE","NORMALIZE_PATH"])
        pattern=re.compile(matcher["RegexString"])
        self.assertTrue(pattern.fullmatch("/api/demo/sessions"))
        self.assertTrue(pattern.fullmatch("/assets/kagi-verify.html"))
        for path in ("/api/demo/health","/api/demo/sessions/id/commands","/api/demo/sessions/id/heartbeat","/api/demo/sessions/id/close","/index.html"):
            self.assertFalse(pattern.fullmatch(path))
        self.assertFalse(captcha["VisibilityConfig"]["SampledRequestsEnabled"])
        redacted=edge["EdgeWafLogging"]["Properties"]["RedactedFields"]
        self.assertIn({"SingleHeader":{"Name":"x-aws-waf-token"}},redacted)
        self.assertIn({"SingleHeader":{"Name":"cookie"}},redacted)
        self.assertIn("x-demo-origin",str(edge["Distribution"]["Properties"]).lower())
        self.assertIn("resolve:secretsmanager",str(edge["Distribution"]["Properties"]))

    def test_shell_discovery_fails_closed_before_first_write(self):
        from pathlib import Path
        import subprocess,tempfile
        script=Path(__file__).resolve().parent/"deploy.sh"
        with tempfile.TemporaryDirectory() as directory:
            d=Path(directory)
            # Fake CLI only: record each call and stop at the first write.
            aws=d/"aws"
            aws.write_text("""#!/bin/sh
printf '%s\n' "$*" >> "$AWS_CALL_LOG"
case "$1 $2" in
  'sts get-caller-identity') echo 123456789012;;
  'organizations describe-organization') echo 111111111111;;
  'secretsmanager describe-secret') ;;
  'ec2 describe-availability-zones') echo "$FAKE_ZONES";;
  'cloudformation create-stack') exit 77;;
  *) exit 78;;
esac
""")
            aws.chmod(0o755)
            (d/"broker.zip").write_text("placeholder")
            log=d/"calls"
            env={**os.environ,"PATH":str(d)+os.pathsep+os.environ["PATH"],"AWS_CALL_LOG":str(log)}
            arn="arn:aws:secretsmanager:us-west-2:123456789012:secret:demo"
            args=[str(script),"123456789012","broker.zip",arn]
            for zones,expected in ((["us-west-2a"],None),(["us-west-2b","us-west-2a","us-west-2b"],"us-west-2a, us-west-2b"),
                                   (["us-west-2d","us-west-2c","us-west-2b","us-west-2a"],"us-west-2a, us-west-2b, us-west-2c")):
                log.write_text("")
                result=subprocess.run(["sh",*args],cwd=d,env={**env,"FAKE_ZONES":json.dumps(zones)},capture_output=True,text=True)
                calls=log.read_text()
                self.assertIn("--region us-west-2",calls)
                self.assertIn("Name=zone-type,Values=availability-zone",calls)
                if expected:
                    self.assertEqual(result.returncode,77,result.stderr)
                    self.assertIn(expected,result.stdout)
                    self.assertIn("cloudformation create-stack",calls)
                else:
                    self.assertNotEqual(result.returncode,0)
                    self.assertIn("At least two",result.stderr)
                    self.assertNotIn("cloudformation create-stack",calls)

if __name__=="__main__": unittest.main()
