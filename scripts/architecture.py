"""Public architecture views: only logical boundaries and paper-design details."""
from html import escape
def diagram(title,desc,nodes,edges,frames=()):
    E=escape
    # Positions in a compact 900x350 viewBox; text never overlaps edges.
    boxes={k:(x,y,w,h) for k,x,y,w,h,_,_,_ in nodes}
    parts=[f'<svg role="img" aria-label="{E(title)}" viewBox="0 0 900 350" xmlns="http://www.w3.org/2000/svg"><title>{E(title)}</title><desc>{E(desc)}</desc>']
    for x,y,w,h,l in frames:
        parts.append(f'<rect class="frame" x="{x}" y="{y}" width="{w}" height="{h}" rx="5"/><text class="frame-text" x="{x+12}" y="{y+19}">{E(l)}</text>')
    for x1,y1,x2,y2,kind in edges:
        parts.append(f'<path class="wire {kind}" d="M{x1} {y1} L{x2} {y2}"/>')
    for k,x,y,w,h,label,detail,kind in nodes:
        parts.append(f'<rect class="node {kind}" x="{x}" y="{y}" width="{w}" height="{h}" rx="4"/><text class="node-text" x="{x+w/2}" y="{y+27}" text-anchor="middle">{E(label)}</text><text class="node-detail" x="{x+w/2}" y="{y+46}" text-anchor="middle">{E(detail)}</text>')
    return '<div class="arch-diagram" tabindex="0">'+''.join(parts)+'</svg></div>'
def views():
    site=diagram('Global edge with multi-region content','Build and validate static HTML; publish to encrypted S3 Standard in us-west-2, replicate versions to us-east-2. CloudFront WAF and Shield protect globally distributed delivery; static read failover uses the replica. DNS may be migrated to DNSSEC-signed Route 53 with manual delegation.',[
        ('feeds',25,56,155,65,'Public feeds','GitHub · CW · Substack',''),('ci',210,56,165,65,'Build & validate','CI / Python checks','node-isolated'),
        ('s3',425,54,188,65,'Primary S3','us-west-2 · 3+ AZs','node-safe'),('replica',425,221,188,65,'Backup S3','us-east-2 · 3+ AZs','node-safe'),
        ('cf',664,128,208,65,'CloudFront + WAF','global / Shield Standard','node-isolated'),('browser',664,268,208,65,'Visitor browser','HTTPS / Route 53*','node-safe')],[(180,88,210,88,''),(375,88,425,88,''),(519,119,519,221,'control'),(613,86,664,143,''),(613,254,664,179,'return'),(768,193,768,268,'return')],[(412,15,220,295,'PRIVATE S3 ORIGINS')])
    kagi=diagram('Kagi logical architecture','A request enters native/S3 interfaces, reaches metadata consensus and placement decisions, and maps to object fragments stored on failure-aware data nodes.',[
        ('client',26,130,150,65,'Client','native / S3 API',''),('api',215,130,158,65,'Gateway','object operations',''),('raft',420,45,180,65,'Raft metadata','leader + quorum','node-isolated'),('place',420,230,180,65,'Placement','failure domains / EC','node-isolated'),('a',680,38,185,62,'Data node A','object fragments','node-safe'),('b',680,135,185,62,'Data node B','object fragments','node-safe'),('c',680,232,185,62,'Data node C…','object fragments','node-safe')],[(176,162,215,162,''),(373,148,420,77,'control'),(373,180,420,262,''),(600,262,680,69,''),(600,262,680,165,''),(600,262,680,263,'')],[(409,15,466,310,'LOGICAL KAGI CLUSTER · NOT A PRODUCTION BENCHMARK')])
    aws=diagram('Proposed ephemeral multi-AZ AWS demo','CloudFront WAF forwards demo calls into the us-west-2 regional REST API; a reserved expiry worker and bounded autoscaling broker coordinate DynamoDB leases and disposable Fargate tasks across eligible availability zones.',[
        ('cf',20,132,150,65,'CloudFront','WAF / TLS 1.2–1.3',''),('api',200,132,160,65,'API Gateway','WAF / throttles',''),('broker',395,132,170,65,'Broker Lambda','caps + allowlist','node-isolated'),('db',395,45,170,62,'DynamoDB','regional lease state','node-isolated'),('sweep',395,245,170,62,'Sweeper','reserved expiry path','node-isolated'),
        ('taska',645,45,224,62,'AZ A subnet','eligible session tasks','node-safe'),('taskb',645,132,224,62,'AZ B subnet','eligible session tasks','node-safe'),('taskc',645,219,224,62,'AZ C if available','not a replicated session','node-safe')],[(170,164,200,164,''),(360,164,395,164,''),(480,132,480,107,'control'),(565,153,645,76,'control'),(565,164,645,164,'control'),(565,180,645,250,'control'),(480,245,480,197,'control'),(565,275,645,250,'control')],[(186,15,695,315,'US-WEST-2 WORKLOAD REGION · NO PUBLIC TASK INGRESS')])
    return site,kagi,aws
