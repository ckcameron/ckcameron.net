from pathlib import Path
import json, unittest, html.parser, importlib.util
from urllib.parse import urlsplit,parse_qs
ROOT=Path(__file__).resolve().parents[1]
SITE=ROOT/'site'
spec=importlib.util.spec_from_file_location('refresh',ROOT/'scripts/refresh_activity.py')
refresh=importlib.util.module_from_spec(spec);spec.loader.exec_module(refresh)
class Parser(html.parser.HTMLParser):
 def __init__(self):super().__init__();self.links=[];self.images=[];self.ids=set()
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if a.get('id'):self.ids.add(a['id'])
  if tag=='a' and 'href' in a:self.links.append(a['href'])
  if tag=='img' and 'src' in a:self.images.append(a['src'])
class TestSite(unittest.TestCase):
 def test_all_routes_and_assets(self):
  profile=json.loads((ROOT/"data/profile.json").read_text());pages=list(SITE.glob('*.html'));self.assertEqual(len(pages),22+len(profile["career"])+len(profile["projects"])+len(profile.get("case_studies",[])))
  for p in pages:
   q=Parser();q.feed(p.read_text());self.assertIn('main',q.ids,p)
   for u in q.links+q.images:
    if ':' in u or u.startswith('#'):continue
    parsed=urlsplit(u);target=parsed.path or p.name;anchor=parsed.fragment
    if parsed.query and 'lang' in parse_qs(parsed.query):self.assertIn(parse_qs(parsed.query)['lang'][0],('en','de','ja','es'))
    # These exact five operator-supplied photos are absent in the public
    # source package by design, and must be staged separately on deployment.
    optional_photos={f'assets/cats/{name}-{n}.jpg' for name in ('ayka','cattywampas') for n in (1,2)}|{'assets/cats/together.jpg'}
    if target not in optional_photos: self.assertTrue((SITE/target).is_file(),(p.name,u))
    if target.endswith('.html') and anchor and not anchor.startswith('face='):
     a=Parser();a.feed((SITE/target).read_text());self.assertIn(anchor,a.ids,(p.name,u))
 def test_privacy_and_guest_source_are_footer_resources(self):
  for page in SITE.glob('*.html'):
   body=page.read_text()
   footer=body.split('<footer class="footer">',1)[1]
   self.assertIn('href="privacy.html" target="_blank" rel="noopener" data-locale-link',footer)
   self.assertIn('href="assets/zsh/SOURCES.html" target="_blank" rel="noopener" data-locale-link',footer)
   self.assertNotIn('profile-connect',body)
   self.assertNotIn('CK Cameron · Connect',body)
  privacy=(SITE/'privacy.html').read_text()
  self.assertNotIn('id="portfolio-terminal"',privacy)
  self.assertIn('Public data only',privacy)
  source=(SITE/'assets/zsh/SOURCES.html').read_text()
  self.assertIn('data-portfolio-language="ja"',source)
  self.assertIn('data-portfolio-language="de"',source)
  self.assertIn('data-portfolio-language="es"',source)
  self.assertIn('src="../locale.js"',source)
 def test_privacy_data_minimization_and_no_sale(self):
  privacy=html.unescape((SITE/'privacy.html').read_text())
  self.assertIn('does not collect or store personal visitor profiles',privacy)
  self.assertIn('We do not and will not sell any visitor data or personal information',privacy)
  self.assertIn('records of blocked requests for 14 days',privacy)
  self.assertIn('temporary session data is removed during cleanup',privacy)
  self.assertIn('no network adapter or shared host filesystem',privacy)
  sys=__import__('sys')
  sys.path.insert(0,str(ROOT/'scripts'))
  from build_locales import LABELS,load_catalogs
  titles=('No personal profiles or data sales','Public data only',
          'Necessary security processing','Temporary and local sessions')
  catalogs=load_catalogs()
  for title in titles:
   paragraph=next(key for key in LABELS if len(key)>70 and f'<h3>{title}</h3><p>{key}</p>' in privacy)
   for i,lang in enumerate(('de','ja','es')):
    self.assertEqual(catalogs[lang][title],LABELS[title][i])
    self.assertEqual(catalogs[lang][paragraph],LABELS[paragraph][i])
    self.assertNotEqual(catalogs[lang][paragraph],paragraph)
  edge=(ROOT/'infrastructure/site.yaml').read_text()
  self.assertIn('RetentionInDays: 14',edge)
  self.assertIn('DefaultBehavior: DROP',edge)
  self.assertIn('ActionCondition: {Action: BLOCK}',edge)
 def test_case_studies_and_organizations(self):
  data=json.loads((ROOT/'data/profile.json').read_text())
  index=(SITE/'achievements.html').read_text()
  for case in data.get('case_studies',[]):
   path='case-'+case['id']+'.html'
   self.assertIn('id="case-'+case['id']+'"',index)
   self.assertIn('achievements.html#case-'+case['id'],(SITE/path).read_text())
   self.assertIn(case["title"],html.unescape(index))
   self.assertIn(case["title"],html.unescape((SITE/path).read_text()))
   self.assertTrue(all(x in {c['id'] for c in data['clients']} for x in case['orgs']))
  self.assertIn('multi-exabyte',index.lower())
  self.assertIn('last-mile delivery telematics',index.lower())
  self.assertIn('American Genetics',index)
 def test_profile_interests_and_social(self):
  personal=(SITE/'about.html').read_text();html=personal+(SITE/'personal-interests.html').read_text()+(SITE/'personal-cats.html').read_text()
  self.assertNotIn('hover / focus / tap to preview',html);self.assertNotIn('assets/cats/',personal);self.assertNotIn('assets/interests/',personal)
  for key,label in json.loads((ROOT/'data/profile.json').read_text())['interests']:
   if key=='cats':
    for slug in ('ayka','cattywampas'):
     for n in (1,2): self.assertIn(f'assets/cats/{slug}-{n}.jpg',html)
    self.assertIn('assets/cats/together.jpg',html)
    self.assertIn('The Cattywampas',html)
   else:
    self.assertIn('assets/interests/'+key+'.svg',html)
    self.assertTrue((SITE/'assets/interests'/f'{key}.svg').is_file())
  self.assertIn('chase@ckcameron.net',html);self.assertIn('Japan',html)
  for title in ('OpenPGP contact key','More than the job title','Connect and explore','Values and worldview','Indie hipster shit','Anti-fascist organizing'):
   self.assertNotIn(title,html)
  self.assertNotIn('Anti-fascist organizing',(SITE/'advocacy.html').read_text())
  self.assertIn('Enterprise cloud and systems architecture',(SITE/'services.html').read_text())
 def test_public_identity(self):
  profile=json.loads((ROOT/'data/profile.json').read_text())
  self.assertEqual(profile['name'],'CK Cameron')
  self.assertEqual(profile['email'],'chase@ckcameron.net')
  self.assertEqual(profile['media_title'],'Owner of CK Cameron Media, LLC')
  for page in ('profile.html',):
   self.assertIn(html.escape(profile['public_identity_roles']),(SITE/page).read_text())
  for page in SITE.glob('*.html'):
   source=page.read_text()
   self.assertIn('mailto:chase@ckcameron.net',source,page.name)
   self.assertNotIn('Chase (CK) Cameron',source,page.name)
   self.assertNotIn('Chase CK Cameron',source,page.name)
   self.assertNotIn('ck@ckcameron.net',source,page.name)
 def test_architecture_and_contact_key(self):
  profile=json.loads((ROOT/'data/profile.json').read_text())
  self.assertIn('3C5F BE3E 7F15 33A2 7CB1 7F57 41D8 C56C 1253 C7CB',(SITE/'profile.html').read_text())
  self.assertTrue((SITE/profile['gpg']['url']).read_text().startswith('-----BEGIN PGP PUBLIC KEY BLOCK-----'))
  html=(SITE/'architecture.html').read_text()
  self.assertEqual(html.count('<svg role="img"'),0)
  self.assertNotIn('id="portfolio-terminal"',html)
  self.assertIn('github.com/ckcameron/ckcameron.net/blob/main/README.md#aws-architecture',html)
  self.assertIn('downloads/portfolio-deployment.zip',html)
  self.assertTrue((SITE/'downloads/portfolio-deployment.zip').is_file())
  for page in ('index.html','terminal.html'):
   self.assertIn('data-kagi-api="/api/demo"',(SITE/page).read_text())
 def test_curated_repository_and_activism_content(self):
  p=json.loads((ROOT/'data/profile.json').read_text());pages={k:html.unescape((SITE/k).read_text()) for k in ('software.html','software-repositories.html','software-linuxulator.html','advocacy.html','career.html','profile.html')}
  self.assertNotIn('FreeBSD Linuxulator',pages['software-repositories.html']);self.assertNotIn('github.com/ckcameron/freebsd-src',pages['software-repositories.html']);self.assertNotIn('Latest GitHub activity',pages['software.html'])
  self.assertNotIn('id="portfolio-terminal"',pages['software-repositories.html']);self.assertNotIn('id="portfolio-terminal"',pages['software-linuxulator.html']);self.assertNotIn('Recent Activity',pages['profile.html'])
  for title in ('Court-appointed family mediator','Youth leader','Coordinator and Founder','wrote its constitution','Teacher','Member','Pride Northwest','Q Center','Cascade AIDS Project','Board member'):
   self.assertIn(title,pages['advocacy.html'])
  career=pages['career.html'];menu=career.split('id="nav-menu-career"',1)[1].split('</div>',1)[0]
  self.assertTrue(menu.rfind('Tailored resumes')>menu.rfind('Leadership and Accomplishments'))
  self.assertEqual([r['company'] for r in p['career']],['GrayMatter Robotics','Amazon Web Services','Scality','Cloudmark'])
 def test_owner_rephrasing_is_consistent_across_site_surfaces(self):
  p=json.loads((ROOT/'data/profile.json').read_text())
  guest=json.loads((ROOT/'scripts/zsh/site-content.json').read_text())['directories']
  for page,directory,phrases in [
   ('career.html','Career',('12 years of engineering leadership and 24 years in software development','Technical Roadmapping','Architecture Governance')),
   ('career-graymatter.html','Career/GrayMatter Robotics',('computer vision and CUDA tooling','SCRUM practices','product stakeholders and engineering')),
   ('career-aws.html','Career/Amazon Web Services',('enabling cost savings','online in 2019; by 2021','driver compliance frameworks and performance analysis tools')),
   ('career-cloudmark.html','Career/Cloudmark',('1.5 million email signatures per second, 365 days a year','heterogeneous storage systems','reducing overall systems downtime by half')),
   ('career-scality.html','Career/Scality',('driving revenue from deepened relationships with existing customers','vast archives, and enterprises of every size'))]:
   html_text=html.unescape((SITE/page).read_text())
   for phrase in phrases:
    self.assertIn(phrase,html_text,page)
    self.assertIn(phrase,guest[directory]['readme'],directory)
  for text in [json.dumps(p),*(r['readme'] for r in guest.values())]:
   for stale in ('20 million signatures','zero-downtime border-network','served as IT manager','heterogenous storage','Cuda tooling'):
    self.assertNotIn(stale,text)
 def test_public_url_boundary(self):
  for u in ['http://localhost','https://user:pass@github.com','https://github.com.evil.invalid/','javascript:alert(1)']:
   self.assertIsNone(refresh.safe_url(u,{'github.com'}))
  self.assertEqual(refresh.safe_url('https://github.com/ckcameron',{'github.com'}),'https://github.com/ckcameron')
 def test_no_invalid_events(self):
  self.assertIsNone(refresh.entry('GitHub','x','not a date','https://github.com'))
  self.assertIsNone(refresh.entry('LinkedIn','x','2026-12-26T20:00:00Z','javascript:alert(1)'))
 def test_activity_sources(self):
  p=(ROOT/'data/activity.json')
  if not p.exists():self.skipTest('Snapshot not yet generated')
  d=json.loads(p.read_text())
  for x in d['entries']+d['events']:
   self.assertIn(x['source'],{'GitHub','CommonWealth','Substack','LinkedIn','Public calendar'})
   self.assertTrue(refresh.safe_url(x['url']));self.assertTrue(refresh.iso(x['date']))
if __name__=='__main__':unittest.main()
