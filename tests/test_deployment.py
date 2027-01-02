"""Offline regression tests of the manual DNS cutover flow and regional deployment contract."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
INFRA = ROOT / "infrastructure"
FAKE_AWS = """#!/usr/bin/env python3
import json, os, sys
args=sys.argv[1:]
mode=os.environ["FAKE_MODE"]
if args[:2]==["sts","get-caller-identity"]:
    print("222222222222" if mode=="wrong" else "111111111111")
elif args[:2]==["cloudformation","describe-stacks"]:
    query=args[args.index("--query")+1]
    state={"CloudFrontId":"E123", "DnsTarget":"d123.cloudfront.net", "CustomDomain":"not-configured" if mode=="preview" else "example.com", "WwwDomain":"www.example.com","AnycastIpListId":"aip_example" if mode=="static" else "None"}
    print(next(value for key,value in state.items() if "'"+key+"'" in query))
elif args[:2]==["cloudfront","get-distribution"]:
    print("InProgress" if mode=="notready" else "Deployed")
elif args[:2]==["cloudfront","get-anycast-ip-list"]:
    print(json.dumps({"AnycastIpList":{"Status":"Deployed","AnycastIps":["192.0.2.1","192.0.2.2","192.0.2.3","2001:db8::1"]}}))
else:
    sys.exit("Unexpected or mutating API call "+str(args))
"""

FAKE_REPLICA_AWS = """#!/usr/bin/env python3
import os,sys
from pathlib import Path
args=sys.argv[1:]
mode=os.environ["FAKE_MODE"]
state=Path(os.environ["FAKE_REPLICA_STATE"])
if args[:2]==["sts","get-caller-identity"]:
    print("222222222222" if mode=="wrong" else "111111111111")
elif args[:2]==["organizations","describe-organization"]:
    print("111111111111" if mode=="management" else "333333333333")
elif args[:2]==["secretsmanager","describe-secret"]:
    q=args[args.index("--query")+1]
    if q=="Name": print("demo")
    elif q.startswith("ReplicationStatus"): print("Failed" if mode=="failed" else ("InSync" if mode=="existing" or state.exists() else "None"))
    elif q=="PrimaryRegion": print("us-west-2")
    elif q=="ARN": print("arn:aws:secretsmanager:us-east-1:111111111111:secret:demo-ABC123")
    else: sys.exit("Unexpected query")
elif args[:2]==["secretsmanager","replicate-secret-to-regions"]:
    if mode!="new" or "--no-force-overwrite-replica-secret" not in args or "--force-overwrite-replica-secret" in args:
        sys.exit("Unsafe or unexpected mutation")
    state.write_text("replicated")
else:
    sys.exit("Unexpected or plaintext API call")
"""

class DeploymentTests(unittest.TestCase):
    def run_dns(self, mode):
        with tempfile.TemporaryDirectory() as tmp:
            binary=Path(tmp)/"aws"
            binary.write_text(FAKE_AWS)
            binary.chmod(0o755)
            env=dict(os.environ, PATH=tmp+os.pathsep+os.environ.get("PATH",""), PORTFOLIO_ACCOUNT_ID="111111111111", PORTFOLIO_MANAGEMENT_ACCOUNT_ID="333333333333", FAKE_MODE=mode)
            return subprocess.run(["bash",str(INFRA/"dns-records.sh")],env=env,capture_output=True,text=True)
    def test_demo_origin_replication_contract(self):
        site=(INFRA/"site.yaml").read_text()
        self.assertIn("OriginProtocolPolicy: https-only, OriginSSLProtocols: [TLSv1.2]",site)
        self.assertIn("MinimumProtocolVersion: TLSv1.2_2025",site)
        self.assertIn("arn:aws:secretsmanager:us-east-1:[0-9]{12}:secret:",site)
        for mode in ("new","existing","wrong","management","failed"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp:
                binary=Path(tmp)/"aws"
                binary.write_text(FAKE_REPLICA_AWS)
                binary.chmod(0o755)
                env=dict(os.environ,PATH=tmp+os.pathsep+os.environ.get("PATH",""),FAKE_MODE=mode,FAKE_REPLICA_STATE=str(Path(tmp)/"state"))
                result=subprocess.run(["sh",str(INFRA/"demo/replicate-origin-secret.sh"),"111111111111","arn:aws:secretsmanager:us-west-2:111111111111:secret:demo-ABC123"],env=env,capture_output=True,text=True)
                if mode in ("new","existing"):
                    self.assertEqual(result.returncode,0,result.stderr)
                    self.assertEqual(result.stdout.strip(),"arn:aws:secretsmanager:us-east-1:111111111111:secret:demo-ABC123")
                    self.assertEqual((Path(tmp)/"state").exists(),mode=="new")
                else:
                    self.assertNotEqual(result.returncode,0)
                    self.assertFalse((Path(tmp)/"state").exists())
    def test_dns_alias(self):
        r=self.run_dns("alias")
        self.assertEqual(r.returncode,0,r.stderr)
        self.assertIn("www.example.com\tCNAME\td123.cloudfront.net.",r.stdout)
        self.assertIn("example.com\tALIAS/ANAME/flattened CNAME\td123.cloudfront.net.",r.stdout)
        self.assertNotIn("192.0.2.1",r.stdout)
    def test_approved_anycast(self):
        r=self.run_dns("static")
        self.assertEqual(r.returncode,0,r.stderr)
        self.assertIn("example.com\tA\t192.0.2.1",r.stdout)
        self.assertIn("example.com\tAAAA\t2001:db8::1",r.stdout)
    def test_dns_refuses_unready_or_wrong(self):
        for mode in ("preview","notready","wrong"):
            r=self.run_dns(mode)
            self.assertNotEqual(r.returncode,0,mode)
            self.assertNotIn("\tCNAME\t",r.stdout)
    def test_dnssec_stage_contract(self):
        dns=(INFRA/"dns.yaml").read_text()
        for value in ("AWS::Route53::HostedZone", "AWS::Route53::DNSSEC", "AWS::Route53::KeySigningKey", "ECC_NIST_P256", "SIGN_VERIFY", "AWS::Route53::QueryLoggingConfig", "Z2FDTNDATAQYW2", "RetentionInDays: 14", "DeletionPolicy: Retain", "aws:SourceAccount", "aws:SourceArn"):
            self.assertIn(value,dns)
        self.assertIn("Default: 'false'",dns)
        self.assertIn("DependsOn: KeySigningKey",dns)
        deploy=(INFRA/"deploy-dns.sh").read_text()
        self.assertIn("Refusing to disable existing DNSSEC signing",deploy)
        self.assertIn("PORTFOLIO_DNSSEC_MIGRATION_READY",deploy)
        self.assertNotIn("route53domains",deploy)
        docs=(ROOT/"docs/route53-migration.md").read_text()
        self.assertIn("full prior DS TTL",docs)
        self.assertIn("complete export",docs)
    def test_viewer_inspect_is_isolated_and_uncached(self):
        site=(INFRA/"site.yaml").read_text()
        resource=site.split("  ViewerInspect:",1)[1].split("  DemoOriginRequest:",1)[0]
        self.assertIn("AWS::CloudFront::Function",resource)
        self.assertIn("AutoPublish: true",resource)
        self.assertIn("event.viewer.ip",resource)
        self.assertIn("private, no-store",resource)
        self.assertNotIn("console.log",resource)
        behavior=site.split("PathPattern: /api/inspect",1)[1].split("PathPattern: /assets/zsh/worker.js",1)[0]
        for value in ("TargetOriginId: portfolio-ha","ViewerProtocolPolicy: https-only","AllowedMethods: [GET, HEAD]",
                      "CachePolicyId: 4135ea2d-6df8-44a3-9df3-4b5a84be39ad","EventType: viewer-request",
                      "FunctionARN: !GetAtt ViewerInspect.FunctionMetadata.FunctionARN"):
            self.assertIn(value,behavior)
        self.assertNotIn("OriginRequestPolicyId",behavior)
        terraform=(INFRA/"terraform/main.tf").read_text()
        self.assertIn('template_body = file("${path.module}/../site.yaml")',terraform.replace(chr(92)+"$","$"))
    def test_hsts_preload_requires_explicit_opt_in(self):
        site=(INFRA/"site.yaml").read_text()
        self.assertIn("Default: host-only",site)
        self.assertIn("HstsPreload: !Equals [!Ref HstsMode, preload-ready]",site)
        self.assertIn("HstsSubdomainsRequireCustomCertificate",site)
        self.assertEqual(site.count("IncludeSubdomains: !If [HstsSubdomains, true, false]"),2)
        self.assertEqual(site.count("Preload: !If [HstsPreload, true, false]"),2)
        self.assertIn("max-age=31536000; includeSubDomains; preload",site)
        self.assertIn("'strict-transport-security': {value: '${HstsHeader}'}",site)
        self.assertIn("HstsHeader: !FindInMap [HstsSettings, !Ref HstsMode, Header]",site)
    def test_transport_session_probe_is_bounded(self):
        verify=(INFRA/"verify-tls.sh").read_text()
        self.assertIn('-tls1_2 -no_ticket -sess_out',verify)
        self.assertIn('-tls1_2 -no_ticket -sess_in',verify)
        self.assertEqual(verify.count('-no_ticket -sess_in'),1)
        self.assertIn('Reused, TLSv1.2',verify)
        self.assertIn('for proto in h2 http/1.1',verify)
        self.assertIn('-nextprotoneg',verify)
        self.assertIn('no renegotiation attempted',verify)
        self.assertNotIn('-client_renegotiation',verify)
        self.assertIn('umask 077',verify)
    def test_local_kagi_launcher_pins_source_and_passes_only_scoped_actions(self):
        launcher=ROOT/'site/assets/kagi-local-demo.sh'
        pin='be0a412b4f8c5b033594da42cd8551f1e248b2cc'
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);bin_dir=root/'bin';bin_dir.mkdir();log=root/'calls'
            fake='''#!/bin/sh
printf '%s %s\n' "${0##*/}" "$*" >> "$CALL_LOG"
case "${0##*/}:$*" in
 id:*) echo 1000 ;;
 python3:"- "*) exec "$REAL_PYTHON" "$@" ;;
 git:*fetch*) [ "${FAIL_FETCH:-0}" = 0 ] || exit 91 ;;
 git:*rev-parse*) echo "$PIN" ;;
esac
exit 0
'''
            for name in ('id','git','python3','curl','docker'):
                path=bin_dir/name;path.write_text(fake);path.chmod(0o755)
            env={**os.environ,'PATH':str(bin_dir)+':/usr/bin:/bin','CALL_LOG':str(log),'PIN':pin,
                 'XDG_DATA_HOME':str(root/'data'),'REAL_PYTHON':sys.executable}
            demo=root/'data/kagi-demo-v0.0.2'
            # A failed initial fetch exits without publishing or building.
            interrupted=subprocess.run(['sh',str(launcher),'up'],env={**env,'FAIL_FETCH':'1'},capture_output=True,text=True)
            self.assertEqual(interrupted.returncode,91,interrupted.stderr)
            self.assertFalse((demo/'source').exists())
            self.assertFalse(list(demo.glob('.source.*')))
            self.assertNotIn('--build-profile portable up',log.read_text())
            log.unlink()
            for action in ('up','status','smoke','down'):
                completed=subprocess.run(['sh',str(launcher),action],env=env,capture_output=True,text=True)
                self.assertEqual(completed.returncode,0,completed.stderr)
            calls=log.read_text()
            self.assertTrue((demo/'source').is_dir())
            self.assertFalse(list(demo.glob('.source.*')))
            self.assertEqual(calls.count('fetch --depth=1 https://github.com/ckcameron/kagi-object-store.git '+pin),1)
            self.assertIn('checkout -q --detach '+pin,calls)
            self.assertIn('--build-profile portable up',calls)
            self.assertIn('--state-dir '+str(root/'data/kagi-demo-v0.0.2/state')+' down',calls)
            self.assertNotIn('prune',calls)
            previous=calls
            result=subprocess.run(['sh',str(launcher),'unknown'],env=env,capture_output=True,text=True)
            self.assertNotEqual(result.returncode,0)
            self.assertEqual(log.read_text(),previous)

    def test_regional_and_edge_contract(self):
        deploy=(INFRA/"deploy-site.sh").read_text()
        for region in ("us-west-2","us-east-2","us-east-1"):
            self.assertIn(region,deploy)
        site=(INFRA/"site.yaml").read_text()
        for value in ("PriceClass_All","AWS::WAFv2::WebACL","CLOUDFRONT","portfolio-ha","portfolio-replica","TLSv1.2_2025","SslSupportMethod: sni-only","AnycastIpListId"):
            self.assertIn(value,site)
        storage=(INFRA/"storage.yaml").read_text()
        for value in ("StorageClass: STANDARD","DeleteMarkerReplication: {Status: Disabled}","BucketOwnerEnforced","SSEAlgorithm: AES256","Status: Enabled"):
            self.assertIn(value,storage)
        policy=(INFRA/"storage-policy.yaml").read_text()
        self.assertIn("aws:SourceArn",policy)
        self.assertIn("aws:SecureTransport: false",policy)
        publish=(INFRA/"publish.sh").read_text()
        self.assertLess(publish.index("verify-replica.sh"),publish.index("create-invalidation"))

if __name__=="__main__":
    unittest.main()
