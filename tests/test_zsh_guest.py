import hashlib,json,re,unittest,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];ASSETS=ROOT/"site/assets/zsh"
class GuestTests(unittest.TestCase):
 def test_pinned_kernel_bios(self):
  lock=json.loads((ROOT/"scripts/zsh/manifest.json").read_text())["files"]
  for name,upstream in [("kernel.bin","vmlinuz-lts"),("seabios.bin","seabios.bin"),("vgabios.bin","vgabios.bin")]:
   self.assertEqual(hashlib.sha256((ASSETS/name).read_bytes()).hexdigest(),lock[upstream]["sha256"])
  self.assertTrue((ASSETS/"v86.wasm").read_bytes().startswith(b"\0asm"))
  self.assertLess(sum(p.stat().st_size for p in ASSETS.iterdir() if p.is_file()),32*1024*1024)
 def test_chunked_guest(self):
  plan=json.loads((ASSETS/"ramdisk-parts.json").read_text())
  sha=hashlib.sha256();total=0
  for i,part in enumerate(plan["parts"]):
   self.assertEqual(part["name"],f"ramdisk-{i:03d}-{part['sha256'][:16]}.bin")
   b=(ASSETS/part["name"]).read_bytes();self.assertEqual(len(b),part["size_bytes"]);self.assertLessEqual(len(b),1536*1024);self.assertEqual(hashlib.sha256(b).hexdigest(),part["sha256"])
   total+=len(b);sha.update(b)
  self.assertEqual(total,plan["size_bytes"]);self.assertEqual(sha.hexdigest(),plan["sha256"])
  self.assertFalse((ASSETS/"initrd.cpio.gz").exists())
  self.assertIn("sha256(joined)",(ASSETS/"worker.js").read_text())
 def test_worker_only_csp(self):
  s=(ROOT/"infrastructure/site.yaml").read_text();v=re.findall(r'ContentSecurityPolicy: "([^"]+)"',s)
  self.assertEqual(len(v),2);self.assertIn("worker-src 'self'",v[0]);self.assertNotIn("wasm-unsafe-eval",v[0]);self.assertNotIn("blob:",v[0])
  self.assertIn("script-src 'self' 'wasm-unsafe-eval'",v[1]);self.assertIn("worker-src blob:",v[1]);self.assertNotIn("'unsafe-eval'",v[1]);self.assertIn("PathPattern: /assets/zsh/worker.js",s)
 def test_isolated_guest(self):
  s=(ASSETS/"worker.js").read_text();self.assertIn("net_device:{type:'none'}",s);self.assertNotIn("network_relay_url:",s);self.assertNotIn("filesystem:",s)
  self.assertIn("memory_size:256*1024*1024",s);self.assertIn("MAX_OUTPUT=512*1024",s);self.assertIn("su -s /bin/zsh guest",(ROOT/"scripts/zsh/init.sh").read_text())
 def test_real_guest_only_and_no_idle_timer(self):
  terminal=(ROOT/"site/assets/terminal.js").read_text()
  client=(ASSETS/"client.js").read_text();worker=(ASSETS/"worker.js").read_text()
  self.assertIn("input.hidden=state!=='ready'",terminal)
  self.assertIn("pt-key-capture",terminal)
  self.assertNotIn("make('form','pt-form')",terminal)
  self.assertNotIn("SIMULATED SHELL",terminal)
  self.assertNotIn("shell.execute(line)",terminal)
  for forbidden in ("IDLE_TIMEOUT","LIFE_TIMEOUT","Guest idle for two minutes"):
   self.assertNotIn(forbidden,client)
  self.assertNotIn("MAX_LIFETIME_MS",worker)
  self.assertIn("BOOT_TIMEOUT=180000",client)
  self.assertIn("MAX_OUTPUT=512*1024",worker)
 def test_source_gate_and_bundle(self):
  self.assertIn("verify_zsh_release.py",(ROOT/"infrastructure/publish.sh").read_text())
  self.assertIn("../../"+json.loads((ASSETS/"source-archive.json").read_text())["path"],(ASSETS/"SOURCES.html").read_text())
  with zipfile.ZipFile(ROOT/"site/downloads/portfolio-deployment.zip") as z:names=set(z.namelist())
  for n in ["scripts/build_zsh_guest.py","scripts/build_zsh_sources.py","scripts/zsh/zshrc","scripts/zsh/aports/zsh.APKBUILD"]:self.assertIn("portfolio/"+n,names)
  for n in ["site/assets/zsh/kernel.bin","site/assets/zsh/v86.js","site/downloads/portfolio-zsh-corresponding-source.tar"]:self.assertNotIn("portfolio/"+n,names)
if __name__=="__main__":unittest.main()
