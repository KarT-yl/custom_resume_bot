"""Bounded public posting extraction. Never send form inputs or applicant data to a renderer."""
import os,json,re,http.client
from urllib.parse import urlsplit
from lxml import html
import core,network,safeguards
from network import FetchError

def public_cloud(url):
    key=os.getenv('FIRECRAWL_API_KEY','').strip()
    hosts={h.strip().lower() for h in os.getenv('ASTRA_FIRECRAWL_HOSTS','').split(',')}
    u=urlsplit(core.clean_url(url))
    if not key or u.hostname not in hosts or network.restricted(u.hostname) or u.query or u.fragment or '?' in url or '#' in url:
        raise FetchError('Cloud reading is unavailable for this address.')
    if not re.fullmatch(r'/[\w./-]{1,240}',u.path) or not re.search(r'/(jobs?|careers?|positions?|openings?)/',u.path,re.I) or re.search(r'apply|account|application|login|sign.in|token|invite|profile|private|auth|candidate|session|reset',u.path,re.I):
        raise FetchError('Only public posting paths can use cloud reading.')
    network.addresses(u.hostname)
    body=dict(url=url,formats=['html'],onlyMainContent=False,timeout=20000,skipTlsVerification=False,proxy='basic')
    c=http.client.HTTPSConnection('api.firecrawl.dev',timeout=25,context=network.TLS)
    try:
        c.request('POST','/v2/scrape',json.dumps(body),headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'})
        r=c.getresponse()
        if r.status!=200:raise FetchError('Firecrawl unavailable, HTTP '+str(r.status))
        raw=r.read(5000001)
        if len(raw)>5000000:raise FetchError('Rendered page too large.')
        obj=json.loads(raw);data=obj.get('data') or {};meta=data.get('metadata') or {}
        if not obj.get('success') or meta.get('statusCode')!=200 or not data.get('html') or urlsplit(meta.get('url') or url).hostname!=u.hostname:
            raise FetchError('Unverified rendered posting.')
        return data['html']
    except (OSError,http.client.HTTPException,json.JSONDecodeError):raise FetchError('Firecrawl response unavailable.') from None
    finally:c.close()

def extract(url,raw,cloud=True):
    import sources
    if not raw.strip():raise FetchError('Empty posting.')
    doc=html.fromstring(raw)
    if safeguards.strip_hidden(doc):raise FetchError('Security review needed for concealed content.')
    for e in doc.xpath('//script[not(@type="application/ld+json")]|//noscript|//style|//svg|//nav|//footer'):e.drop_tree()
    # Keep paragraph and list boundaries so the policy check reads one statement at a time.
    for e in doc.xpath('//li|//p|//div|//br|//h1|//h2|//h3|//h4|//h5|//h6|//tr'):e.tail='\n'+(e.tail or '')
    body=doc.text_content();text=core.flat(body)
    if safeguards.blocked(safeguards.scan(body)):raise FetchError('Security review needed before importing this page.')
    if doc.xpath('//input[@type="password"]|//iframe[contains(@src,"captcha")]') or re.search(r'verify you are human|security check|sign in to apply|access denied',text,re.I):
        raise FetchError('Employer verification required.')
    try:return sources.parse_html(url,raw)
    except FetchError as exc:
        if exc.status:raise
    for e in doc.xpath('//script|//form|//aside'):e.drop_tree()
    sections=doc.xpath('//*[@itemprop="description" or @id="job-description" or @data-automation-id="jobPostingDescription"]')
    title=doc.xpath('//h1')
    org=doc.xpath('//*[@property="og:site_name"]/@content|//*[@itemprop="hiringOrganization"]//*[@itemprop="name"]/text()')
    loc=doc.xpath('//*[@itemprop="jobLocation" or @data-automation-id="locations"]')
    if len(title)==len(sections)==1 and org and loc:
        desc='\n'.join(core.flat(x) for x in sections[0].itertext() if x.strip())
        location=core.flat(loc[0].text_content())
        if len(desc)>=180 and location and core.flat(org[0]) and core.flat(title[0].text_content()):
            return dict(source='Employer',url=url,title=core.flat(title[0].text_content()),company=core.flat(org[0]),location=location,description=desc,country=sources.nation(location),mode=sources.mode(location),posted=0,**sources.pay(body=desc))
    if cloud and os.getenv('FIRECRAWL_API_KEY') and urlsplit(url).hostname in [x.strip() for x in os.getenv('ASTRA_FIRECRAWL_HOSTS','').split(',')]:
        return extract(url,public_cloud(url),False)
    raise FetchError('No single verified job description. Use the employer posting or supply the text.')

def summary(j,check=None):
    import applications as app
    from tailoring import identity
    check=check or {}
    if safeguards.blocked(safeguards.job_codes(j)+check.get('safety',[])):
        return dict(id=j.get('id'),status='Security review needed')
    fresh=check.get('version')==app.FORM_VERSION and check.get('posting')==identity(j) and check.get('url')==j.get('apply') and 0<=core.now()-check.get('ts',0)<86400
    rows=(check.get('fields') if fresh else None) or j.get('questions') or []
    required=list(dict.fromkeys(q['label'][:135] for q in rows if q.get('required') and q.get('label')))
    lines=[core.flat(x) for x in j.get('description','').splitlines() if re.search(r'\byears?\b|experience with|proficien|SQL|Excel|SAP|Power BI',x,re.I)]
    return dict(id=j.get('id'),company=j.get('company'),role=j.get('role') or j.get('title'),location=j.get('location'),salary=[j.get('pay_min'),j.get('pay_max')],source=j.get('source'),requirements=[x[:170] for x in lines[:4]],form=check.get('status') if fresh else 'unverified',fields=len(rows),required=required[:15],requiredCount=len(required))

def mapped(ids,inspect=False):
    import applications
    if len(ids)>30:raise ValueError('Map at most 30 jobs per request.')
    results=[]
    for i in ids:
        with core.conn() as db:
            j=core.read_job(db,i);row=summary(j,core.get(db,'inspection:'+str(i),{}))
        if inspect and j.get('binding') and row.get('form')=='unverified' and j['stage'] not in core.LOCKED:
            try:
                applications.inspect_job(i)
                with core.conn() as db:row=summary(j,core.get(db,'inspection:'+str(i),{}))
            except ValueError:row['form']='review'
        results.append(row)
    return results
