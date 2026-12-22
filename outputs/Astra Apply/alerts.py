"""Extract public job links from the user's saved alerts. No tracking links or external requests."""
import safeguards
import re,email,email.policy,html
from urllib.parse import parse_qs,urlsplit
from lxml import html as LH
from core import clean_url,flat
from sources import identify,text
from hiringcafe import id_from_url
def normalize(value):
    try:
        url=clean_url(html.unescape(value.strip()).rstrip('.,;'))
        parsed=urlsplit(url)
        domain=parsed.hostname
        if domain=='linkedin.com' or domain.endswith('.linkedin.com'):
            m=re.fullmatch(r'/(?:comm/)?jobs/view/(?:[^/]*-)?(\d{4,22})/?',parsed.path)
            if m:return 'LinkedIn','https://www.linkedin.com/jobs/view/'+m[1]+'/'
        elif domain=='indeed.com' or domain.endswith('.indeed.com'):
            query=parse_qs(parsed.query)
            token=(query.get('jk') or query.get('vjk') or [''])[0]
            if re.fullmatch(r'[a-fA-F0-9]{8,32}',token):return 'Indeed','https://www.indeed.com/viewjob?jk='+token
        elif id_from_url(url):return 'HiringCafe',url.split('?')[0]
        elif domain=='himalayas.app' and re.fullmatch(r'/companies/[\w.-]+/jobs/[\w.-]+/?',parsed.path):return 'Himalayas',url.split('?')[0]
        else:
            binding=identify(url)
            if binding:return binding[0],url.split('?')[0] if '/embed/' not in parsed.path else 'https://job-boards.greenhouse.io/'+binding[1]+'/jobs/'+binding[2]
    except (ValueError,TypeError):return None
def extract(raw):
    if len(raw)>2200000:raise ValueError('Use an email under 2 MB.')
    msg=email.message_from_bytes(raw,policy=email.policy.default)
    part=msg.get_body(preferencelist=('html','plain'))
    if not part:raise ValueError('No readable email body.')
    content=part.get_content()
    if not isinstance(content,str):raise ValueError('Use a readable alert email.')
    if safeguards.blocked(safeguards.scan(str(msg.get('Subject',''))+' '+content)):
        raise ValueError('Alert held for security review. Use a verified employer link directly.')
    entries={}
    def add(url,label='',details=''):
        result=normalize(url)
        if not result:return
        source,url=result
        if url in entries or len(entries)>=40:return
        label=flat(label)[:220]
        if re.fullmatch(r'(?i)(see|view|open|apply|learn more)(?: now| here| (?:this )?(?:job|posting|opportunity))?[ >→]*',label):label=''
        entries[url]=dict(url=url,source=source,title=label,context=flat(details).replace(url,'')[:400])
    if part.get_content_type()=='text/html':
        doc=LH.fromstring(content or '<html></html>')
        if safeguards.strip_hidden(doc):raise ValueError('Hidden instructions found in the alert. Review the employer directly.')
        for node in doc.xpath('//script|//style|//iframe|//noscript'):node.drop_tree()
        for anchor in doc.xpath('//a[@href]'):
            label=flat(' '.join(anchor.itertext()))
            nearby=label
            for ancestor in list(anchor.iterancestors())[:5]:
                s=flat(' '.join(ancestor.itertext()))
                if len(s)>500:break
                nearby=s
                if len(s)>len(label)+18:break
            add(anchor.get('href'),label,nearby)
    else:
        lines=content.splitlines()
        for n,line in enumerate(lines):
            for url in re.findall(r'https://[^\s<>"\]]+',line):
                add(url,'',' '.join(lines[max(0,n-2):n]))
    return list(entries.values())
