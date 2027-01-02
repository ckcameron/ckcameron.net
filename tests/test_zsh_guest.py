import hashlib,json,re,unittest,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];ASSETS=ROOT/"site/assets/zsh"
class GuestTests(unittest.TestCase):
 def test_meslo_fonts_pinned_and_local(self):
  fonts=ROOT/'site/assets/fonts';manifest=json.loads((fonts/'meslo-source.json').read_text())
  self.assertEqual(manifest['revision'],'145eb9fbc2f42ee408dacd9b22d8e6e0e553f83d')
  self.assertEqual(set(manifest['files']),{'MesloLGS-NF-Regular.ttf','MesloLGS-NF-Bold.ttf'})
  for name,info in manifest['files'].items():
   data=(fonts/name).read_bytes();self.assertTrue(data.startswith(b'\x00\x01\x00\x00'));self.assertEqual(hashlib.sha256(data).hexdigest(),info['sha256'])
  self.assertIn('Apache License',(fonts/'MESLO-APACHE-2.0.txt').read_text());self.assertIn('André Berg',(fonts/'MESLO-NF-NOTICE.txt').read_text())
  css=(ROOT/'site/assets/terminal.css').read_text();self.assertIn('"MesloLGS NF"',css);self.assertIn('"Noto Color Emoji"',css);self.assertNotIn('CommitMono',css)
 def test_pinned_kernel_bios(self):
  lock=json.loads((ROOT/"scripts/zsh/manifest.json").read_text())["files"]
  for name,upstream in [("kernel.bin","vmlinuz-lts"),("seabios.bin","seabios.bin"),("vgabios.bin","vgabios.bin")]:
   self.assertEqual(hashlib.sha256((ASSETS/name).read_bytes()).hexdigest(),lock[upstream]["sha256"])
  self.assertTrue((ASSETS/"v86.wasm").read_bytes().startswith(b"\0asm"))
  self.assertLess(sum(p.stat().st_size for p in ASSETS.iterdir() if p.is_file()),48*1024*1024)
 def test_chunked_guest(self):
  plan=json.loads((ASSETS/"ramdisk-parts.json").read_text())
  sha=hashlib.sha256();total=0
  for i,part in enumerate(plan["parts"]):
   self.assertEqual(part["name"],f"ramdisk-{i:03d}-{part['sha256'][:16]}.bin")
   b=(ASSETS/part["name"]).read_bytes();self.assertEqual(len(b),part["size_bytes"]);self.assertLessEqual(len(b),1536*1024);self.assertEqual(hashlib.sha256(b).hexdigest(),part["sha256"])
   total+=len(b);sha.update(b)
  self.assertEqual(total,plan["size_bytes"]);self.assertEqual(sha.hexdigest(),plan["sha256"]);self.assertLessEqual(total,32*1024*1024)
  from gzip import decompress
  raw=decompress(b"".join((ASSETS/x["name"]).read_bytes() for x in plan["parts"]))
  self.assertEqual(len(raw),plan["raw_size_bytes"])
  self.assertLessEqual(len(raw),64*1024*1024)
  self.assertEqual(hashlib.sha256(raw).hexdigest(),plan["raw_sha256"])
  self.assertTrue(raw.startswith(b"070701"))
  self.assertFalse((ASSETS/"initrd.cpio.gz").exists())
  self.assertIn("sha256(joined)",(ASSETS/"worker.js").read_text())
 def test_powerlevel10k_pinned_config(self):
  from gzip import decompress
  lock=json.loads((ROOT/"scripts/zsh/themes.json").read_text())
  self.assertEqual(lock["powerlevel10k.tar.gz"]["commit"],"00919c410b0b831044202028b0d77caa1a3a2f5a")
  self.assertNotIn("spaceship.tar.gz",lock)
  apk=json.loads((ROOT/"scripts/zsh/manifest.json").read_text())["files"]
  self.assertEqual(apk["zsh-vcs-5.9-r5.apk"]["sha256"],"20833a5d3671342b75ffddb5b02f11f87dedd2e73771606feb0ed91b7be00c95")
  self.assertEqual(apk["zsh-vcs-5.9-r5.apk"]["source"],apk["zsh-5.9-r5.apk"]["source"])
  self.assertEqual(lock,json.loads((ASSETS/"theme-sources.json").read_text()))
  plan=json.loads((ASSETS/"ramdisk-parts.json").read_text())
  raw=decompress(b"".join((ASSETS/x["name"]).read_bytes() for x in plan["parts"]))
  entries={};i=0
  while i<len(raw):
   self.assertEqual(raw[i:i+6],b"070701")
   f=[int(raw[i+6+j*8:i+14+j*8],16) for j in range(13)]; i+=110
   name=raw[i:i+f[11]-1].decode();i=(i+f[11]+3)&~3
   if name=="TRAILER!!!":break
   if name in ("home/ckguest/.p10k.zsh","home/ckguest/.zshrc") or name.startswith("usr/share/zsh/5.9/functions/VCS_Info/"):entries[name]=raw[i:i+f[6]]
   self.assertNotIn("/gitstatus/install",name)
   self.assertNotIn("/themes/spaceship/",name)
   i=(i+f[6]+3)&~3
  for guest,source in [("home/ckguest/.p10k.zsh","p10k.zsh"),("home/ckguest/.zshrc","zshrc")]:
   self.assertEqual(entries[guest],(ROOT/"scripts/zsh"/source).read_bytes())
  for required in ("vcs_info","Backends/VCS_INFO_detect_git","Backends/VCS_INFO_get_data_git"):
   self.assertGreater(len(entries["usr/share/zsh/5.9/functions/VCS_Info/"+required]),0,required)
  rc=entries["home/ckguest/.zshrc"]
  self.assertIn(b"stty -echo cols 160 rows 34",rc)
  for v in (b"COMPLETION_WAITING_DOTS=true",b"HIST_STAMPS='dd/mm/yyyy'",b"extended_history",b"ZSH_THEME=powerlevel10k/powerlevel10k"):
   self.assertIn(v,rc)
  p10k=entries["home/ckguest/.p10k.zsh"]
  for v in (b"POWERLEVEL9K_INSTANT_PROMPT=off",b"POWERLEVEL9K_DISABLE_GITSTATUS=true",b"POWERLEVEL9K_DISABLE_CONFIGURATION_WIZARD=true"):
   self.assertIn(v,p10k)
 def test_precomputed_completion_cache_matches_exact_guest(self):
  import sys,stat
  sys.path.insert(0,str(ROOT/'scripts'))
  from zsh_completion_cache import read_verified_guest,load_pinned_cache,inventory,add_completion_cache,DUMP_PATH,COMPLETIONS_DIR
  fs=read_verified_guest(ASSETS); pin,dump=load_pinned_cache()
  self.assertEqual(fs.entries.pop(DUMP_PATH),(stat.S_IFREG|0o600,1000,1000,dump,0,0))
  self.assertEqual(inventory(fs,pin['fpath']),pin['inventory_sha256'])
  self.assertIn(b'ZSH_DISABLE_COMPFIX=false',fs.entries['home/ckguest/.zshrc'][3])
  self.assertIn(b'compinit -i -d',fs.entries['opt/oh-my-zsh/oh-my-zsh.sh'][3])
  self.assertTrue(add_completion_cache(fs));self.assertEqual(fs.entries.pop(DUMP_PATH)[3],dump)
  fs.file(COMPLETIONS_DIR+'/_unexpected',b'#compdef unexpected',uid=1000,gid=1000)
  self.assertFalse(add_completion_cache(fs));self.assertNotIn(DUMP_PATH,fs.entries)
  fs.entries.pop(COMPLETIONS_DIR+'/_unexpected')
  name=next(n for n,e in fs.entries.items() if n.startswith('usr/share/zsh/') and stat.S_ISREG(e[0]))
  mode,uid,gid,data,major,minor=fs.entries[name];fs.file(name,data+b'\n# changed',mode,uid,gid)
  self.assertFalse(add_completion_cache(fs));self.assertNotIn(DUMP_PATH,fs.entries)
 def test_public_git_checkouts_and_owner(self):
  import gzip,stat
  lock=json.loads((ROOT/'scripts/zsh/repositories.json').read_text())
  self.assertEqual({r['name'] for r in lock['repositories']},{'python-blocklists','spamalot','XNUBSD','kagi-object-store','ckcameron.net'})
  plan=json.loads((ASSETS/'ramdisk-parts.json').read_text())
  raw=gzip.decompress(b''.join((ASSETS/x['name']).read_bytes() for x in plan['parts']))
  entries={};i=0
  while i<len(raw):
   self.assertEqual(raw[i:i+6],b'070701')
   f=[int(raw[i+6+j*8:i+14+j*8],16) for j in range(13)];i+=110
   name=raw[i:i+f[11]-1].decode();i=(i+f[11]+3)&~3
   if name=='TRAILER!!!':break
   if name.startswith('home/ckguest/repos/') or name in ('etc/gitconfig','usr/bin/git') or name in {'home/ckguest/'+r['name'] for r in lock['repositories']}:
    entries[name]=(f[1],f[2],f[3],raw[i:i+f[6]])
   i=(i+f[6]+3)&~3
  self.assertTrue(entries['usr/bin/git'][3].startswith(b'\x7fELF'))
  self.assertFalse(any(name.startswith('home/ckguest/repos/freebsd-src') or name.startswith('home/ckguest/repos/freebsd-sec') for name in entries))
  self.assertIn(b'allow = never',entries['etc/gitconfig'][3])
  for row in lock['repositories']:
   name=row['name'];base='home/ckguest/repos/'+name
   self.assertEqual(entries[base][1:3],(1000,1000))
   self.assertEqual(entries[base+'/.git'][1:3],(1000,1000))
   self.assertTrue(stat.S_ISLNK(entries['home/ckguest/'+name][0]))
   self.assertEqual(entries['home/ckguest/'+name][3],('repos/'+name).encode())
   self.assertEqual(entries[base+'/.git/HEAD'][3],b'ref: refs/heads/main\n')
   config=entries[base+'/.git/config'][3]
   self.assertIn(row['remote'].encode(),config);self.assertIn(b'allow = never',config)
   self.assertNotIn(b'safe.directory',config)
   self.assertFalse(any('/.git/hooks/' in x or '/.git/logs/' in x for x in entries))
   if row['sparse']:self.assertIn(base+'/.git/info/sparse-checkout',entries)
 def test_public_site_directory_snapshot(self):
  import sys
  sys.path.insert(0,str(ROOT/'scripts'))
  from build_zsh_guest import Ramdisk
  from zsh_site_navigation import add_site_navigation
  fs=Ramdisk();add_site_navigation(fs)
  data=json.loads((ROOT/'scripts/zsh/site-content.json').read_text())
  roots={k for k in data['directories'] if '/' not in k}
  self.assertEqual(roots,{'CK Cameron','Development','Career','Activism','Personal','Services Offered'})
  self.assertEqual({k.split('/')[-1] for k in data['directories'] if k.startswith('CK Cameron/') and k.count('/')==1},{'Calendar','Blog'})
  self.assertEqual({k.split('/')[-1] for k in data['directories'] if k.startswith('Personal/') and k.count('/')==1},{'Interests and Hobbies','Cats & Photographs'})
  for path in ('CK Cameron/Calendar','CK Cameron/Blog','Development/Kagi demo','Development/Kagi Object Store','Career/GrayMatter Robotics','Activism/CommonWealth Collective','Personal/Interests and Hobbies','Services Offered/Enterprise cloud and systems architecture'):
   self.assertIn('home/ckguest/'+path+'/README.txt',fs.entries)
   self.assertIn('home/ckguest/'+path+'/.portfolio-preview.txt',fs.entries)
   self.assertIn('home/ckguest/'+path+'/HELP.txt',fs.entries)
   self.assertIn(b'cd ~',fs.entries['home/ckguest/'+path+'/HELP.txt'][3])
  self.assertEqual(data['directories']['Activism/CommonWealth Collective']['source'],'https://www.ckcameron.net/commonwealth.html')
  self.assertNotIn('CommonWealth Collective',roots)
  major='Career/Leadership and Accomplishments'
  self.assertFalse(any(k.startswith(major+'/') for k in data['directories']))
  text=data['directories'][major]['readme']
  self.assertIn('fastest-growing robotics company on Earth',text)
  self.assertIn('now standard across its global enterprise',text)
  self.assertNotIn('including three to five engineering managers reporting directly to me',text)
  for row in json.loads((ROOT/'data/profile.json').read_text())['case_studies']:
   self.assertIn(row['title'],text)
   self.assertIn(row['takeaway'],text)
  actual=json.loads((ROOT/'site/assets/guest-tree.json').read_text())
  self.assertFalse(any(x['kind']=='directory' for x in actual['nodes']['/home/ckguest/'+major]))
  for row in json.loads((ROOT/'data/profile.json').read_text())['case_studies']:
   self.assertEqual(actual['routes']['case-'+row['id']+'.html'],'/home/ckguest/'+major)
   self.assertEqual(actual['routes']['achievements.html#case-'+row['id']],'/home/ckguest/'+major)

  for path in data['directories']:
   self.assertNotIn('Anti-fascist organizing',path)
   if path.startswith('Personal'):
    for phrase in ('Values and worldview','More than the job title','Connect and explore','OpenPGP','Indie hipster shit'):
     self.assertNotIn(phrase,data['directories'][path]['readme'])
  self.assertIn('add-zsh-hook chpwd _portfolio_chpwd',(ROOT/'scripts/zsh/zshrc').read_text());self.assertIn('[[ "$relative" == "Services Offered/"* ]] && printf \'\\n\'',(ROOT/'scripts/zsh/zshrc').read_text())
  self.assertNotIn('Public profile / original portrait',data['startup']);self.assertIn('chase@ckcameron.net',data['startup']);self.assertIn('+1(213)875-1186',data['startup']);self.assertIn('Discord: ckcameron',data['startup']);self.assertIn('https://patreon.com/CKCameron',data['startup']);self.assertIn('Founder & Executive Director @ CommonWealth Collective LA',data['startup'])
  urls=['https://www.linkedin.com/in/ckcameron','https://github.com/ckcameron','https://commonwealthcollective.org/','https://substack.com/@ckcameron','https://patreon.com/CKCameron']
  for language in ('','.de','.ja','.es'):
   startup=fs.entries['home/ckguest/CK Cameron/STARTUP'+language+'.txt'][3].decode()
   self.assertNotIn('Public profile / original portrait',startup)
   self.assertNotIn('commonwealthcollective.website',startup)
   self.assertFalse(any(line.startswith(('Explore:','Top tabs')) for line in startup.splitlines()))
   rows=[line for line in startup.splitlines() if any(url in line for url in urls)]
   self.assertEqual(len(rows),2)
   self.assertIn(' '*8+'Discord: ckcameron',rows[0]);self.assertNotIn('Discord:',rows[1])
   grip=[line for line in startup.splitlines() if 'GPG keygrip' in line]
   self.assertEqual(grip,['GPG keygrip (last 8): 8A91206E | Public key: https://www.ckcameron.net/assets/ck-cameron-public.asc'])
   position=startup.splitlines().index(grip[0])
   self.assertEqual(startup.splitlines()[position+1],'Post-quantum OpenPGP key ID: E35C6C140D07987F | Public key: https://www.ckcameron.net/assets/ck-cameron-pq-public.asc')
   self.assertLess(startup.index(grip[0]),startup.index(rows[0]))
   for url in urls:self.assertEqual(sum(line.count(url) for line in rows),1)
   for line in rows:
    self.assertLessEqual(len(line),160);self.assertLessEqual(abs(len(line)-len(line.lstrip())-(160-len(line))),1);self.assertIn(' '*8,line.strip())
  self.assertIn('SysML v2',data['directories']['Development']['readme'])
  self.assertIn('Cloud provider skills: AWS: 5/5,  GCP: 4/5,  Azure: 3.5/5',data['directories']['Development']['readme'])
  for field in ('readme','preview'):
   self.assertNotIn('FEATURED: Kagi Object Store',data['directories']['Development'][field])
   self.assertNotIn('Run kagi-demo up',data['directories']['Development'][field])
  self.assertIn('FEATURED: Kagi Object Store',data['directories']['Development/Kagi demo']['readme'])
  self.assertIn('Run kagi-demo up',data['directories']['Development/Kagi demo']['readme'])
  self.assertEqual(data['directories']['Development/Kagi demo']['source'],'https://www.ckcameron.net/software-kagi-demo.html')
  self.assertEqual({k.split('/')[-1] for k in data['directories'] if k.startswith('Activism/') and k.count('/')==1},{'CommonWealth Collective'})
  for path,title in [('Resolutions Northwest','Court-appointed family mediator'),('Sexual & Gender Minority Youth Resource Center (SMYRC)','Youth leader'),('PSU Queer Resource Center','Coordinator and Founder'),('Noisebridge','Member'),('Free Geek','Teacher'),('Pride Northwest','Board member'),('Q Center','Board member'),('Cascade AIDS Project','Board member')]:
   self.assertIn(path+' — '+title,data['directories']['Activism']['readme'])
  self.assertNotIn('Open-source development',data['directories']['Activism']['readme'])
  self.assertEqual({k.split('/')[-1] for k in data['directories'] if k.startswith('Career/') and k.count('/')==1},{'GrayMatter Robotics','Amazon Web Services','Scality','Cloudmark','Leadership and Accomplishments','Tailored resumes'})
  dates=data['directories']['Career']['readme'];self.assertNotIn('Multi-EB',dates);self.assertIn('LinkedIn: https://www.linkedin.com/in/ckcameron',dates)
  for heading in ('Education','Technologies & skills'):self.assertIn(heading,dates)
  # Career and Development share canonical language/rating data; the native
  # view is horizontally packed, centered for spoken languages, and contains
  # no product-by-product list. The job detail pages retain specific stacks.
  from build_locales import native_cells,wrap_native
  identity=json.loads((ROOT/'data/profile.json').read_text())
  dev=data['directories']['Development']['readme']
  shared='Languages, DSLs and formats I write in: '+', '.join(identity['programming_languages'])+'.'
  self.assertIn(shared,dates);self.assertIn(shared,dev)
  self.assertIn(identity['cloud_provider_skills'],dates)
  spoken=' | '.join(name+': '+level for name,level in identity['languages'])
  centered=next(row for row in dates.splitlines() if row.strip()==spoken)
  self.assertIn('Languages spoken',dates)
  self.assertLessEqual(abs(2*(len(centered)-len(centered.lstrip()))+native_cells(spoken)-160),1)
  for label in identity['career_technology_categories']:self.assertIn(label,dates)
  for product in ('AWS S3, Redshift','Kubernetes','Puppet','SaltStack','Prometheus','GlusterFS'):
   self.assertNotIn(product,dates)
  wrapped=wrap_native(dates)
  self.assertLessEqual(len(wrapped.splitlines()),44)
  self.assertTrue(all(native_cells(row)<=160 for row in wrapped.splitlines()))
  self.assertNotIn('Professional strengths',dates);self.assertIn('Professional strengths',data['directories']['Career/Leadership and Accomplishments']['readme'])
  self.assertLess(dates.index('GrayMatter Robotics'),dates.index('Amazon Web Services'));self.assertLess(dates.index('Amazon Web Services'),dates.index('Scality'));self.assertLess(dates.index('Scality'),dates.index('Cloudmark'))
  for section in ('Career',):
   for span in ('Nov 2022 – Present','Jul 2017 – Oct 2022','May 2012 – Jul 2017','Jun 2009 – May 2012'):self.assertIn(span,data['directories'][section]['readme'])
  for row in json.loads((ROOT/'data/profile.json').read_text())['career']:
   self.assertIn(row['dates'],data['directories']['Career/'+row['company']]['readme'])
  for desc in ('autistic, humanist','idealist, sociologist, musician'):self.assertIn(desc,data['directories']['Personal']['readme'])
  self.assertNotIn('romantic',data['directories']['Personal']['readme'])
  for path in data['directories'].values():
   self.assertNotIn('Offline release snapshot;',path['readme']);self.assertNotIn('Public site:',path['readme']);self.assertNotIn('Public site:',path['preview'])
  for name,entry in fs.entries.items():
   if name.startswith('home/ckguest/') and name.endswith(('README.txt','README.de.txt','README.ja.txt','README.es.txt')) and isinstance(entry[3],bytes) and '/repos/' not in name:
    from build_locales import native_cells
    self.assertTrue(all(native_cells(line)<=160 for line in entry[3].decode().splitlines()),name)
    for label in ('Public site:','Öffentliche Website:','公開サイト:','Sitio público:'):self.assertNotIn(label.encode(),entry[3],name)
  self.assertIn('home/ckguest/CK Cameron/STARTUP.txt',fs.entries)
  self.assertLess(len(data['startup']),1500);self.assertIn('(he/him/his)',data['startup']);self.assertNotIn('CK Cameron (he/him/his)',data['startup']);self.assertEqual(data['startup'].splitlines()[3],'Sr. Staff Engineer @ GrayMatter Robotics')
  self.assertNotIn('home/ckguest/CK Cameron/PORTRAIT.ans',fs.entries);self.assertNotIn('portrait_palette',data);self.assertIn('PORTFOLIO_PROFILE_PORTRAIT',(ROOT/'scripts/zsh/zshrc').read_text())
  self.assertIn(b'-----BEGIN PGP PUBLIC KEY BLOCK-----',fs.entries['home/ckguest/CK Cameron/ck-cameron-public.asc'][3])
  pq=fs.entries['home/ckguest/CK Cameron/ck-cameron-pq-public.asc'][3]
  self.assertEqual(pq,(ROOT/'site/assets/ck-cameron-pq-public.asc').read_bytes())
  self.assertEqual(__import__('hashlib').sha256(pq).hexdigest(),'e589f0f2d317d762ac0193b8a9516bf105a296dc80bba0516f87b4a5a22f7609')
  self.assertIn('GPG keygrip (last 8): 8A91206E | Public key:',data['startup'])
  self.assertEqual(json.loads((ROOT/'data/profile.json').read_text())['gpg']['primary_keygrip'],'258A9EB4695449061BD4B7FFFE40A6458A91206E')
  for root in roots:
   self.assertTrue(__import__('stat').S_ISDIR(fs.entries['home/ckguest/'+root][0]));self.assertEqual(fs.entries['home/ckguest/'+root][1:3],(1000,1000))
  self.assertIn('home/ckguest/HELP.txt',fs.entries)
  self.assertIn("bindkey '^L' _portfolio_clear_widget",(ROOT/'scripts/zsh/zshrc').read_text())
 def test_ckguest_home_identity_and_native_directories(self):
  import sys,stat
  sys.path.insert(0,str(ROOT/'scripts'))
  from build_zsh_guest import Ramdisk
  from zsh_theme import existing_ramdisk
  plan=json.loads((ASSETS/'ramdisk-parts.json').read_text())
  fs=existing_ramdisk(Ramdisk(),b''.join((ASSETS/p['name']).read_bytes() for p in plan['parts']))
  self.assertEqual(fs.entries['etc/passwd'][3],b'root:x:0:0:root:/root:/bin/sh\nckguest:x:1000:1000:Portfolio visitor:/home/ckguest:/bin/zsh\n')
  self.assertEqual(fs.entries['etc/group'][3],b'root:x:0:\nckguest:x:1000:\n')
  self.assertIn(b'HOME=/home/ckguest USER=ckguest LOGNAME=ckguest',fs.entries['init'][3]);self.assertIn(b'su -s /bin/zsh ckguest',fs.entries['init'][3]);self.assertIn(b'ulimit -u 32',fs.entries['init'][3])
  for root in ('CK Cameron','Development','Career','Activism','Personal','Services Offered','repos'):
   path='home/ckguest/'+root;self.assertTrue(stat.S_ISDIR(fs.entries[path][0]));self.assertEqual(fs.entries[path][1:3],(1000,1000));self.assertNotIn('srv/'+root,fs.entries)
  self.assertNotIn('home/guest',fs.entries)
  self.assertEqual(fs.entries['opt/portfolio/calendar.zsh'][3],(ROOT/'scripts/zsh/calendar.zsh').read_bytes())
  self.assertEqual(fs.entries['opt/portfolio/public-calendar.tsv'][3].splitlines()[0], b'unconfigured')
  self.assertEqual(fs.entries['opt/kagi/source'][3],b'/home/ckguest/repos/kagi-object-store');self.assertNotIn('opt/kagi/diagrams',fs.entries);self.assertNotIn('opt/kagi/templates',fs.entries)
 def test_exact_guest_file_tree(self):
  import sys
  sys.path.insert(0,str(ROOT/'scripts'))
  from build_guest_tree import tree
  actual=tree();tracked=json.loads((ROOT/'site/assets/guest-tree.json').read_text())
  self.assertEqual(actual,tracked)
  nodes=actual['nodes']
  for route,path in actual['routes'].items():self.assertIn(path,nodes,route)
  for path,children in nodes.items():
   groups=[not (child['kind']=='directory' or child.get('directory_target') is True) for child in children]
   self.assertEqual(groups,sorted(groups),path)

  self.assertEqual(actual['routes']['profile.html#profile-calendar'],'/home/ckguest/CK Cameron/Calendar')
  self.assertEqual(actual['routes']['career.html#resume-downloads'],'/home/ckguest/Career/Tailored resumes')
  self.assertTrue(any(x['name']=='Cargo.toml' for x in nodes['/home/ckguest/repos/kagi-object-store']))
  self.assertTrue(any(x['name']=='git' and x['kind']=='program' for x in nodes['/usr/bin']))
  self.assertFalse(any('/.git/' in p for p in nodes))
  self.assertNotIn('/srv',nodes);self.assertNotIn('/home/guest',nodes)
  self.assertTrue(any(x['name']=='Career' and x['kind']=='directory' for x in nodes['/home/ckguest']))
  self.assertNotIn('/home/ckguest/.cats',nodes)
  self.assertTrue(any(x['name']=='kagi-demo' and x['kind']=='program' for x in nodes['/usr/bin']))
  self.assertTrue(any(x['name']=='man' and x['kind']=='program' for x in nodes['/usr/bin']))
  self.assertEqual({x['name'] for x in nodes['/home/ckguest/Development'] if x['kind']=='directory'},{'Kagi demo','Kagi Object Store','XNUBSD','Python Blocklists','Spamalot','CommonWealth Collective','ckcameron.net'})
  self.assertEqual(actual['routes']['software-kagi.html'],'/home/ckguest/Development/Kagi Object Store')
  self.assertNotIn('architecture.html',actual['routes'])
  self.assertNotIn('software-repositories.html',actual['routes'])
 def test_regenerate_exact_native_public_directory_content(self):
  # Exercise the actual generation pipeline within coverage and require every
  # derived byte to remain identical to the released snapshot.
  import runpy,sys,contextlib,io
  generated=ROOT/'scripts/zsh/site-content.json'
  before=generated.read_bytes()
  html={p:p.read_bytes() for p in (ROOT/'site').glob('*.html')}
  old=sys.argv[:]
  try:
   sys.argv=[str(ROOT/'scripts/build_site.py'),'--guest-content']
   sys.path.insert(0,str(ROOT/'scripts'))
   with contextlib.redirect_stdout(io.StringIO()):
    runpy.run_path(str(ROOT/'scripts/build_site.py'),run_name='__main__')
   self.assertEqual(generated.read_bytes(),before)
   for path,raw in html.items():self.assertEqual(path.read_bytes(),raw,path)
  finally:
   sys.argv=old
   # Do not leave modified release output after any failed assertion.
   generated.write_bytes(before)
   for path,raw in html.items():path.write_bytes(raw)
 def test_published_images_and_native_directory_content(self):
  import sys,stat,hashlib
  sys.path.insert(0,str(ROOT/'scripts'))
  from build_zsh_guest import Ramdisk
  from zsh_theme import existing_ramdisk
  plan=json.loads((ASSETS/'ramdisk-parts.json').read_text())
  fs=existing_ramdisk(Ramdisk(),b''.join((ASSETS/p['name']).read_bytes() for p in plan['parts']))
  from zsh_site_navigation import add_public_images
  add_public_images(fs)
  records=json.loads((ROOT/'scripts/zsh/public-images.json').read_text())
  manifest=fs.entries['opt/portfolio/public-images.tsv'][3].decode()
  self.assertEqual(len(records),len(manifest.splitlines()))
  for item in records:
   path='home/ckguest/'+item['path'];entry=fs.entries[path]
   self.assertIn('/'+path+'\t'+item['id'],manifest)
   if item.get('reference'):
    self.assertTrue(path.endswith('.jpg.url'));self.assertIn(('https://www.ckcameron.net/assets/'+item['asset']).encode(),entry[3]);continue
   if item.get('symlink'):
    self.assertTrue(stat.S_ISLNK(entry[0]));entry=fs.entries[entry[3].decode().lstrip('/')]
   blob=(ROOT/'site/assets'/item['asset']).read_bytes()
   self.assertEqual(entry[3],blob);self.assertEqual(hashlib.sha256(blob).hexdigest(),item['sha256'])
  data=json.loads((ROOT/'scripts/zsh/site-content.json').read_text());dirs=data['directories']
  self.assertFalse(any('Recent Activity' in path for path in dirs))
  self.assertNotIn('Recent Activity',data['startup'])
  self.assertFalse(any('Recent Activity' in path for path in fs.entries))
  self.assertIn('Most recent posts:',dirs['CK Cameron/Blog']['readme'])
  profile=json.loads((ROOT/'data/profile.json').read_text())
  from guest_site_content import dirname
  for project in profile['projects']:
   leaf='Development/'+dirname(project['name'])
   self.assertFalse(any(key.startswith(leaf+'/') for key in dirs))
   self.assertIn(project['url'],dirs[leaf]['readme'])
  self.assertFalse(any(k.startswith(('Development/Repositories','Development/Templates','Development/Diagrams')) for k in dirs))
  self.assertFalse(any(item['id'].startswith(('flow-','system-','kagi-')) for item in records))
  for phrase in ('60-bit','Raft','erasure coding','Monte Carlo','4 simultaneous sessions','24 admissions','30-minute','90-second','24 commands'):
   self.assertIn(phrase,dirs['Development/Kagi demo']['readme'])
  self.assertIn('CK Cameron/Blog/2026-12-27/A portfolio you can inspect',dirs)
  self.assertIn('CK Cameron/Blog/2026-12-27/Four role-focused resumes',dirs)
  self.assertIn('Navigation: /home/ckguest',data['startup'])
  self.assertIn('CK Cameron subdirectories:',data['startup'])
  self.assertIn('Blog — posts by date; Calendar.', data['startup'])
  self.assertNotIn('Pacific calendar',data['startup'])
  self.assertIn('man portfolio',data['startup'])
  for phrase in ('CK Cameron Connect','Working with repositories','Guest source and licenses','Terminal commands','Privacy and attribution'):
   self.assertNotIn(phrase,data['startup'])
   self.assertFalse(any(phrase in path for path in dirs))
  dev=dirs['Development']['readme']
  for phrase in ('AI/ML','cybersecurity','Blood','Brainfuck','Ada/SPARK','CloudFormation','PineScript','Subdirectories:'):
   self.assertIn(phrase,dev)
  for key in ('Development','Career','Activism','Personal','Services Offered'):
   self.assertRegex(dirs[key]['readme'],r'Subdirectories:\n  .+ — .+')
  for record in dirs.values():
   self.assertNotRegex(record['readme'],r'(?i)fabricated posts|unavailable sources are not fabricated|private drafts')
  for page in (ROOT/'site').glob('*.html'):
   self.assertNotRegex(page.read_text(),r'(?i)fabricated posts|unavailable sources are not fabricated|private drafts')
 def test_localized_native_files_preserve_identity_paths_and_public_content(self):
  import sys
  sys.path.insert(0,str(ROOT/'scripts'))
  from build_zsh_guest import Ramdisk
  from zsh_theme import existing_ramdisk
  from build_locales import load_catalogs,localize_native,wrap_native
  plan=json.loads((ASSETS/'ramdisk-parts.json').read_text())
  fs=existing_ramdisk(Ramdisk(),b''.join((ASSETS/p['name']).read_bytes() for p in plan['parts']))
  data=json.loads((ROOT/'scripts/zsh/site-content.json').read_text());catalogs=load_catalogs()
  for lang,expected in [('de','Meine technischen Interessen'),('ja','分散ストレージ'),('es','Mis intereses de ingeniería')]:
   dev=fs.entries['home/ckguest/Development/README.'+lang+'.txt'][3].decode()
   self.assertIn(expected,dev);self.assertIn('Languages' if lang=='en' else 'Lua, Blood, Zig, Brainfuck',dev)
   startup=fs.entries['home/ckguest/CK Cameron/STARTUP.'+lang+'.txt'][3].decode()
   self.assertIn('chase@ckcameron.net | +1(213)875-1186',startup)
   self.assertIn('https://www.ckcameron.net/assets/ck-cameron-public.asc',startup)
   self.assertIn('  CK Cameron | Development | Career | Activism | Personal | Services Offered',startup)
   self.assertEqual(dev,wrap_native(localize_native(data['directories']['Development']['readme'],catalogs[lang])))
   self.assertIn('Cloud provider skills: AWS: 5/5,  GCP: 4/5,  Azure: 3.5/5',dev)
   self.assertIn('home/ckguest/CK Cameron/Blog/2026-12-27/README.'+lang+'.txt',fs.entries)
  self.assertIn(b'portfolio.language=',fs.entries['init'][3])
 def test_worker_only_csp(self):
  s=(ROOT/"infrastructure/site.yaml").read_text();v=re.findall(r'ContentSecurityPolicy: "([^"]+)"',s)
  self.assertEqual(len(v),2);self.assertIn("worker-src 'self'",v[0]);self.assertNotIn("wasm-unsafe-eval",v[0]);self.assertNotIn("blob:",v[0])
  self.assertIn("script-src 'self' 'wasm-unsafe-eval'",v[1]);self.assertIn("worker-src 'self' blob:",v[1]);self.assertNotIn("'unsafe-eval'",v[1]);self.assertIn("PathPattern: /assets/zsh/worker.js",s)
  self.assertEqual(next(x.strip() for x in v[1].split(";") if x.strip().startswith("worker-src")), "worker-src 'self' blob:")
  self.assertEqual(next(x.strip() for x in v[0].split(";") if x.strip().startswith("worker-src")), "worker-src 'self'")
  self.assertIn("template_body = file(\"${path.module}/../site.yaml\")",(ROOT/"infrastructure/terraform/main.tf").read_text())
 def test_isolated_guest(self):
  s=(ASSETS/"worker.js").read_text();self.assertIn("net_device:{type:'none'}",s);self.assertNotIn("network_relay_url:",s);self.assertNotIn("filesystem:",s)
  self.assertIn("memory_size:256*1024*1024",s);self.assertIn("MAX_OUTPUT=512*1024",s);self.assertIn("su -s /bin/zsh ckguest",(ROOT/"scripts/zsh/init.sh").read_text())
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
  self.assertIn("BOOT_TIMEOUT=180000,BOOT_CAP=480000",client)
  self.assertIn("vm.get_instruction_counter()",worker)
  self.assertIn("vm.is_running()",worker)
  self.assertIn("inflateRamdisk(joined.buffer,manifest)",worker)
  self.assertIn("MAX_OUTPUT=512*1024",worker)
 def test_guest_boot_timer_and_background_work(self):
  worker=(ASSETS/"worker.js").read_text()
  shader=(ROOT/"site/assets/ascii-shader.js").read_text()
  terminal=(ROOT/"site/assets/terminal.js").read_text()
  self.assertIn("fastboot:true",worker)
  self.assertIn("highres=off",worker)
  for disabled in ("nowatchdog","nosoftlockup","softlockup_panic=0","rcupdate.rcu_cpu_stall_suppress=1"):
   self.assertNotIn(disabled,worker)
  self.assertIn("portfolio:guest-state",terminal)
  self.assertIn("workerUrl.searchParams.set('use-scheduling-api','1')",terminal)
  emulator=(ASSETS/"v86.js").read_text()
  self.assertIn('location.href.includes("use-scheduling-api")',emulator)
  self.assertIn('globalThis.scheduler.postTask',emulator)
  self.assertIn("paused || guestBooting || document.hidden",shader)
  self.assertIn("if(animationSuspended())",shader)
 def test_source_gate_and_bundle(self):
  self.assertIn("verify_zsh_release.py",(ROOT/"infrastructure/publish.sh").read_text())
  manifest=json.loads((ASSETS/"source-archive.json").read_text());notice=(ASSETS/"SOURCES.html").read_text()
  self.assertIn("../../"+manifest["path"],notice)
  self.assertIn(f"Archive size: {manifest['size_bytes']:,} bytes. SHA-256: <code>{manifest['sha256']}</code>",notice)
  with zipfile.ZipFile(ROOT/"site/downloads/portfolio-deployment.zip") as z:names=set(z.namelist())
  for n in ["scripts/build_zsh_guest.py","scripts/build_zsh_sources.py","scripts/zsh/zshrc","scripts/zsh/aports/zsh.APKBUILD"]:self.assertIn("portfolio/"+n,names)
  for n in ["site/assets/zsh/kernel.bin","site/assets/zsh/v86.js","site/downloads/portfolio-zsh-corresponding-source.tar"]:self.assertNotIn("portfolio/"+n,names)
if __name__=="__main__":unittest.main()
