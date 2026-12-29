"""Generate a bounded, plain-text native guest navigation snapshot.

Only HTML fragments produced by the approved public portfolio renderer are
used. No private feeds, browser state, user-supplied terminal input, executable
HTML, or ANSI/control characters are allowed in the snapshot. The snapshot is
explicitly generated for a guest release; routine public feed refreshes do not
silently change a release's immutable initrd.
"""
import json,re,unicodedata
from html.parser import HTMLParser
from pathlib import Path,PurePosixPath
from datetime import date,datetime
from zoneinfo import ZoneInfo
from urllib.parse import urljoin,urlsplit

PUBLIC_ORIGIN='https://www.ckcameron.net/'
TAB_PAGES={'profile':'index.html','software':'software.html','career':'career.html','community':'advocacy.html','personal':'about.html','home':'services.html'}
EXTRA_TABS={}
MAX_FILE=18000
def clean(s):
    # Never permit control/format characters or bridge-marker-looking lines.
    value=''.join(c if unicodedata.category(c)[0]!='C' else ' ' for c in s)
    return re.sub(r'\s+',' ',value).strip()
def dirname(name):
    name=clean(name).replace('›','').strip()
    name=re.sub(r'[^\w\s.&’\'-]', ' ',name,flags=re.UNICODE)
    name=re.sub(r'\s+',' ',name).strip(' .-')[:76]
    if not name or name in {'.','..'}:return 'Overview'
    return name
class TextBlocks(HTMLParser):
    BLOCKS={'h1','h2','h3','h4','p','li','dt','dd','a','span','b','strong'}
    def __init__(self):
        super().__init__(convert_charrefs=True);self.stack=[];self.blocks=[];self.suppressed=0;self.ignore=[]
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if tag in {'br','hr'} and not self.suppressed:
            self.handle_data(' ');return
        if self.suppressed:
            if tag not in {'img','br','hr','meta','link','input','source'}:self.ignore.append(tag);self.suppressed+=1
            return
        if tag in {'script','style','svg','noscript','canvas','select'} or 'hidden' in attrs or attrs.get('aria-hidden')=='true':
            if tag not in {'img','br','hr','meta','link','input','source','wbr'}:self.suppressed=1;self.ignore=[tag]
            return
        if tag in self.BLOCKS:
            for frame in self.stack:frame[1].append(' ')
            self.stack.append([tag,[],attrs.get('href')])
    def handle_data(self,data):
        if not self.suppressed:
            for frame in self.stack:frame[1].append(data)
    def handle_endtag(self,tag):
        if self.suppressed:
            if self.ignore and self.ignore[-1]==tag:
                self.ignore.pop();self.suppressed-=1
            return
        if self.stack and self.stack[-1][0]==tag:
            t,parts,href=self.stack.pop();value=clean(''.join(parts))
            if not value:return
            if t=='a' and href:
                url=urljoin(PUBLIC_ORIGIN,href)
                if urlsplit(url).scheme in {'https','mailto'} and not any(c in url for c in '\r\n\x1b'):
                    self.blocks.append(('link',value+' — '+clean(url)))
            elif not self.stack or self.stack[-1][0] not in {'p','li','h1','h2','h3','h4','dd','dt','a','span','b','strong'}:
                self.blocks.append((t,value))
def read_sections(html):
    parser=TextBlocks();parser.feed(html);return parser.blocks
def generate(overview,pages,faces,output,checked_at=None,social_links=(),projects=(),github=None,*,identity,blog_posts=(),activity_entries=(),activity_statuses=None,reproduction_lines=(),reproduction_links=()):
    dirs={}
    def ensure(path,origin):
        key='/'.join(path);dirs.setdefault(key,{'source':origin,'lines':[]});return dirs[key]
    def add(root,fragment,page):
        base=list(root);path=list(root);origin=PUBLIC_ORIGIN+page
        ensure(path,origin)['source']=origin
        levels={}
        for kind,value in read_sections(fragment):
            if kind in {'h1','h2','h3','h4'}:
                depth=int(kind[1])
                if depth==1:
                    path=base.copy();levels={};ensure(path,origin)['lines'].append(value)
                else:
                    for d in list(levels):
                        if d>=depth:del levels[d]
                    label=dirname(value)
                    if depth==2 and (label==base[-1] or (base==['CK Cameron'] and value.startswith('CK Cameron ('))):path=base.copy()
                    else:levels[depth]=label;path=base+[levels[d] for d in sorted(levels)]
                    for n in range(len(base)+1,len(path)+1):ensure(path[:n],origin)
                continue
            if value and value not in ensure(path,origin)['lines']:
                ensure(path,origin)['lines'].append(('• ' if kind=='li' else '')+value)
    for key,_,label,_ in faces:
        add([label],overview[key],TAB_PAGES[key])
    for title,lines in {
        'Terminal commands':['Real offline Zsh inside a disposable Linux browser VM. Type help for built-in tools.','Use cd, ls, cat README.txt, pwd, grep, git status and other native commands. Tab completes directory and filename paths.','Use help, cats, open projects, architecture, or kagi help for supported portfolio tools.'],
        'Working with repositories':['Public revision-pinned worktrees are under ~/repos, with matching direct home shortcuts.','Use git status, git --no-pager log -1, or git ls-files --sparse. Guest networking is disabled.'],
        'Guest source and licenses':['Complete corresponding source and original licenses: '+PUBLIC_ORIGIN+'assets/zsh/SOURCES.html'],
        'Kagi demo':['The native guest is offline. Kagi live actions require explicit approval and use the separately gated visitor service. Kagi sim is explicitly simulated. Use kagi help.']
    }.items():ensure(['CK Cameron',title],PUBLIC_ORIGIN+'terminal.html')['lines']=lines
    for label,page in EXTRA_TABS.items():add([label],pages[page][2],page)
    add(['Activism','CommonWealth Collective'],pages['commonwealth.html'][2],'commonwealth.html')
    add(['CK Cameron','Privacy and attribution'],pages['privacy.html'][2],'privacy.html')
    for label,url in social_links:
        if url:ensure(['CK Cameron',label],url)['lines']=[f'Public profile: {label}',url,'Open this verified public link in your browser. The native guest intentionally has no network access.']
        else:ensure(['CK Cameron',label],PUBLIC_ORIGIN+'profile.html')['lines']=[f'{label}: public URL not supplied.']
    recent='CK Cameron/Recent Activity'
    for key in list(dirs):
        if key.startswith(recent+'/'):del dirs[key]
    record=ensure(['CK Cameron','Recent Activity'],PUBLIC_ORIGIN+'profile.html#profile-activity')
    record['source']=PUBLIC_ORIGIN+'profile.html#profile-activity'
    record['lines']=['Recent public activity from GitHub, LinkedIn and CommonWealth Collective.']
    sources={'GitHub','LinkedIn','CommonWealth'}
    verified=[]
    for item in activity_entries:
        if item.get('source') not in sources:continue
        try:
            stamp=datetime.fromisoformat(item['date'].replace('Z','+00:00'))
            target=urlsplit(item['url'])
            if not stamp.tzinfo or target.scheme!='https' or not target.hostname or target.username or target.password:continue
        except (ValueError,TypeError,KeyError):continue
        verified.append((stamp,item))
    with (Path(__file__).resolve().parent/'zsh/tzdata/America/Los_Angeles').open('rb') as timezone_file:
        pacific=ZoneInfo.from_file(timezone_file,key='America/Los_Angeles')
    for stamp,item in sorted(verified,key=lambda row:row[0],reverse=True)[:8]:
        local=stamp.astimezone(pacific)
        record['lines'].append(local.strftime('%Y-%m-%d %H:%M %Z')+' — '+item['source']+' — '+clean(item['title'])+'\n'+clean(item.get('detail',''))+'\n'+item['url'])
    if not verified:record['lines'].append('No recent public activity is available.')
    if checked_at:record['lines'].append('Last checked: '+checked_at)
    for source in sorted(sources):
        if activity_statuses and source in activity_statuses:record['lines'].append(source+': '+clean(activity_statuses[source]))

    if 'CK Cameron/Calendar' in dirs:
        dirs['CK Cameron/Calendar']['source']=PUBLIC_ORIGIN+'calendar.html#profile-calendar'
        dirs['CK Cameron/Calendar']['lines']=['Native text-only personal calendar. Enter this directory or type calendar to show the selected month.','calendar next | prev | today | YYYY-MM | YYYY-MM-DD selects a month or day. Pacific Time (America/Los_Angeles, PST/PDT); only the verified public personal snapshot is included. No private or organizational calendars.']
    for page,(title,_,fragment) in pages.items():
        if page.startswith('career-'):root=['Career','Professional experience',dirname(title)]
        elif page in {'software-repositories.html','software-linuxulator.html'}:continue
        elif page.startswith('software-'):root=['Development','Repositories','Project guides',dirname(title)]
        elif page.startswith('case-'):root=['Career','Major projects & accomplishments',dirname(title)]
        elif page in {'leadership.html','achievements.html','education.html','skills.html','architecture.html','blog.html'}:
            root={'leadership.html':['Career','Leadership philosophy'],'achievements.html':['Career','Major accomplishments'],'education.html':['Career','Education details'],'skills.html':['Career','Technologies & skills'],'architecture.html':['Development','Diagrams','System architecture'],'blog.html':['CK Cameron','Blog']}[page]
        else:continue
        add(root,fragment,page)
    # Keep presentation material separate from real Git worktree aliases.
    # The native builder verifies each linked file against the pinned archive.
    if projects:
        legacy=[key for key in dirs if key.startswith('Development/Repositories/') and not key.startswith('Development/Repositories/Project guides')]
        for key in legacy:
            target=key.replace('Development/Repositories/','Development/Repositories/Project guides/',1)
            old=dirs.pop(key)
            record=dirs.setdefault(target,{'source':old['source'],'lines':[]})
            for line in old['lines']:
                if line not in record['lines']:record['lines'].append(line)
        repositories=ensure(['Development','Repositories'],PUBLIC_ORIGIN+'software-repositories.html')
        repositories['source']=PUBLIC_ORIGIN+'software-repositories.html'
        repositories['lines']=[
            'Real pinned repository checkout aliases are listed here. Use git status and git --no-pager log -1 locally; guest networking is disabled.',
            *[(project['url'].rstrip('/').split('/')[-1]+' — '+project['url']) for project in projects if project['id']!='commonwealth'],
            'CommonWealth Collective — external organization repository (not a personal checkout).',
            'Project guides contains descriptive site pages for each selected repository.'
        ]
        ensure(['Development','Repositories','Project guides'],PUBLIC_ORIGIN+'software-repositories.html')['source']=PUBLIC_ORIGIN+'software-repositories.html'
        ensure(['Development','Diagrams'],PUBLIC_ORIGIN+'software.html#development-diagrams')['lines']=[
            'Project architecture diagrams and logical component relationships. Native text diagrams are generated from the same reviewed public project descriptions; exact upstream graphics are linked where shipped.'
        ]
        ensure(['Development','Templates'],PUBLIC_ORIGIN+'software.html#infrastructure-templates')['lines']=[
            'Each project directory explains infrastructure boundaries, build and deployment resources. Local utilities do not imply a cloud stack. No templates are executed in the offline guest.'
        ]
        for section,anchor in [('Diagrams','development-diagrams'),('Templates','infrastructure-templates')]:
            dirs['Development/'+section]['source']=PUBLIC_ORIGIN+'software.html#'+anchor
        root=ensure(['Development'],PUBLIC_ORIGIN+'software.html')
        root['lines']=[
            'My engineering interests include distributed storage, systems programming, cloud architecture, reliability, automation, AI/ML, cybersecurity, and open-source development.',
            'Languages, DSLs and formats I write in: '+', '.join(identity['programming_languages'])+'.',
            'GitHub profile: '+github,
            'FEATURED: Kagi Object Store. Run kagi-demo up (or kagi demo) to request a temporary remote cluster. The browser asks for explicit confirmation; the cluster runs outside this offline VM and is subject to availability.',
            'Use kagi-demo status, kagi-demo down, man kagi, man kagi-demo and ls /opt/kagi. The native guest has no network access; run kagi sim start for the explicitly labelled simulation.'
        ]
        for project in projects:
            label=dirname(project['name'])
            source=PUBLIC_ORIGIN+'software-'+project['id']+'.html'
            ensure(['Development','Diagrams',label],source)['lines']=[
                project['architecture'],'Logical architecture: '+' -> '.join(project['flow']),
                'Source repository: '+project['url']
            ]
            ensure(['Development','Templates',label],source)['lines']=[
                project['architecture'],'Consult project-specific resources before building or deploying; source requirements, security, cost and permissions apply.',
                *[title+' — '+project['url']+('/tree/main/' if path.endswith('/') else '/blob/main/')+path.rstrip('/') for title,path in project['resources']]
            ]
    reproduce='Development/Diagrams/System architecture/05 Reproduce the environment'
    for key in list(dirs):
        if key.startswith(reproduce+'/'):del dirs[key]
    record=ensure(reproduce.split('/'),PUBLIC_ORIGIN+'architecture.html#deploy')
    record['source']=PUBLIC_ORIGIN+'architecture.html#deploy'
    record['lines']=[*map(clean,reproduction_lines),*[clean(label)+': '+urljoin(PUBLIC_ORIGIN,url) for url,label in reproduction_links]]
    for key,label in identity.get('interests',[]):
        if key=='cats':continue
        ensure(['Personal','Interests',dirname(label)],PUBLIC_ORIGIN+'about.html#interests')['lines']=[
            'Personal interest: '+label+'. An original illustration appears inline when entering this directory. Use open illustration.svg to display it again.'
        ]
    # Date folders represent actual published posts, with one subdirectory per
    # post where several share a day. No drafts or arbitrary activity sources.
    blog_root='CK Cameron/Blog'
    for key in list(dirs):
        if key.startswith(blog_root+'/'):del dirs[key]
    posts=[]
    for post in blog_posts:
        day=date.fromisoformat(post['date']).isoformat()
        body=[clean(line) for line in post['body']]
        links=[clean(label)+' — '+urljoin(PUBLIC_ORIGIN,url) for url,label in post.get('links',[])]
        posts.append((day,clean(post['title']),clean(post['category']),body,links))
    for entry in activity_entries:
        if entry.get('source')!='Substack':continue
        url=urlsplit(entry.get('url',''))
        if url.scheme!='https' or not (url.hostname=='substack.com' or (url.hostname or '').endswith('.substack.com')):continue
        try:day=date.fromisoformat(entry['date'][:10]).isoformat()
        except (ValueError,KeyError,TypeError):continue
        if entry.get('title'):posts.append((day,clean(entry['title']),'Public Substack post',[clean(entry.get('detail',''))],[entry['url']]))
    # Newest-first; stable tie-break by title. Bound the public release content.
    posts=sorted(posts,key=lambda p:(p[0],p[1]),reverse=True)[:100]
    root=ensure(['CK Cameron','Blog'],PUBLIC_ORIGIN+'blog.html')
    root['source']=PUBLIC_ORIGIN+'blog.html'
    root['lines']=['Announcements, writing, and site updates. Most recent posts:']
    if not posts:root['lines'].append('No published posts are available.')
    seen=set()
    for idx,(day,title,category,body,links) in enumerate(posts):
        name=dirname(title);key=day+'/'+name
        if key in seen:continue
        seen.add(key)
        daily=ensure(['CK Cameron','Blog',day],PUBLIC_ORIGIN+'blog.html#date-'+day)
        summary=day+' — '+title+' ('+category+')'
        if idx<8:root['lines'].append(summary+'\n'+clean(' '.join(body))[:240])
        daily['lines'].append(title+' — '+category)
        post=ensure(['CK Cameron','Blog',day,name],PUBLIC_ORIGIN+'blog.html#date-'+day)
        post['lines']=[day+' — '+category,title,*body,*links]
    # Directory indexes include actual child names and concise descriptions from
    # the same approved content. Keep deeply nested paths useful and bounded.
    descriptions={
        'Blog':'Published announcements and writing, organized by date.',
        'Calendar':'Personal public calendar in Pacific Time.',
        'Recent Activity':'Dated public updates from GitHub, LinkedIn and CommonWealth Collective.',
        'Featured software Kagi Object Store':'Kagi demonstration, native manual and project information.',
        'Languages DSLs and formats I write in':'Programming languages, DSLs and formats used in CK’s work.',
        'Professional experience':'Employer history and selected responsibilities in reverse chronological order.',
        'Professional strengths':'Leadership, systems engineering and cross-functional strengths.',
        'Major projects & accomplishments':'Case studies and major technical accomplishments.',
        'Education':'Academic background and study at Portland State University.',
        'Education and languages':'Education, spoken languages and international experience.',
        'Education details':'Portland State University sociology degree and involvement.',
        'Campus and community':'University community engagement and leadership.',
        'International experience':'Experience living and working in Japan.',
        'Learning with others':'Personal learning interests and mentorship.',
        'Interests':'Personal interests, illustrations and photographs.',
    }
    def child_summary(key):
        name=key.rsplit('/',1)[-1]
        if name in descriptions:return descriptions[name]
        for candidate in [key,*[k for k in dirs if k.startswith(key+'/')]]:
            for value in dirs[candidate]['lines']:
                value=clean(value)
                if len(value)>=24 and not value.startswith(('Public site:', 'Read:', 'Explore:', 'GitHub profile:')) and ' — https://' not in value:
                    return value[:105].rstrip()+('…' if len(value)>105 else '')
        return 'Public information and materials about '+name+'.'
    # Every intermediate directory gets a README and preview, even if it has
    # children only. Avoid claiming live feed freshness from an offline VM.
    for key in list(dirs):
        p=key.split('/')
        for i in range(1,len(p)):ensure(p[:i],dirs[key]['source'])
    result={}
    for key,record in sorted(dirs.items()):
        children=sorted(k.rsplit('/',1)[-1] for k in dirs if k.rsplit('/',1)[0]==key and '/' in k)
        if key==blog_root:children.sort(reverse=True)
        if key=='Career/Professional experience':
            chronology=[dirname(row['company']) for row in identity['career']]
            children.sort(key=lambda child:(chronology.index(child) if child in chronology else len(chronology),child))
        lines=record['lines']
        if key in ('Career','Career/Professional experience'):
            lines=[*lines,'Professional experience (most recent first):',*[row['company']+' — '+row['dates'] for row in identity['career']]]
        title=key.rsplit('/',1)[-1]
        header=title+'\n'+('='*min(60,len(title)))+'\nPublic site: '+record['source']+'\n'
        tail='\nSubdirectories:\n'+''.join('  '+x+' — '+child_summary(key+'/'+x)+'\n' for x in children) if children else ''
        text=header+'\n'+'\n\n'.join(lines)+'\n'+tail
        preview_lines=[v for v in lines if len(v)>=35 and ' — https://' not in v][:2]
        if key=='CK Cameron':preview_lines=lines[:8]
        if key=='Development':preview_lines=lines[:5]
        if not preview_lines:
            preview_lines=[v for child in children for v in dirs[key+'/'+child]['lines'] if len(v)>=35 and ' — https://' not in v][:2]
        short=header+'\n'+'\n'.join(preview_lines or lines[:3])[:600]+'\n'+tail
        result[key]={'readme':text[:MAX_FILE],'preview':short[:1200]}
    startup_lines=[f"({identity['pronouns']})",f"{identity['email']} | {identity['public_phone']}","Los Angeles, California",identity['public_identity_roles'].replace(' | ','\n',1),'',
                   'OpenPGP: '+identity['gpg']['fingerprint'],
                   'Public key: '+urljoin(PUBLIC_ORIGIN,identity['gpg']['url'])+' | Discord: '+identity['discord_handle'],'',
                   *[label+': '+url for label,url in social_links if url],
                   '', 'Public profile / original portrait: '+PUBLIC_ORIGIN+'profile.html?view=page',
                   'Explore: ls ~ | cd ~/Development | help']
    startup_lines.extend(['','Navigation: /home/ckguest — six sibling tab directories',
                          '  CK Cameron | Development | Career | Activism | Personal | Services Offered',
                          'Use ls to see directories; cd ~/Development or cd ~/"CK Cameron"/Blog.',
                          'Top tabs, dropdowns and site map navigate these same native directories.',
                          '',
                          'CK Cameron subdirectories:',
                          '  Blog — posts by date; Calendar — Pacific calendar; Recent Activity — public updates.',
                          '  GitHub, LinkedIn, Patreon, Substack, CommonWealth Collective — verified public links.',
                          '  CK Cameron Connect, OpenPGP contact key — contact and public key.',
                          '  Terminal commands, Working with repositories, Kagi demo — native tools and guides.',
                          '  Guest source and licenses, Privacy and attribution, Navigation — site information.'])
    startup='\n'.join(startup_lines)+'\n'
    if len(startup)>18000:raise ValueError('Profile startup exceeds bounded output')
    output.write_text(json.dumps({'version':1,'public_activity_checked_at':checked_at,'startup':startup,'directories':result,'development_projects':list(projects)},ensure_ascii=False,indent=2)+'\n')
