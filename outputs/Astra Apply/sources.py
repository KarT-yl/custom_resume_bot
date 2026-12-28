"""Normalize public openings. Every feed has a source link, an actual posting date or an explicit unknown."""
import re, json, html, datetime as dt, threading, time
import hiringcafe
import safeguards
from urllib.parse import urlsplit,parse_qs,quote,urljoin
from concurrent.futures import ThreadPoolExecutor,as_completed
from lxml import html as LH, etree
from network import api, fetch, restricted, FetchError
from core import (flat,words,match,target_titles,terms,stamp,now,clean_url,write_job,conn,preferences,qualifies,
                  read_job,dump,digest,event,score,profile,LOCKED,stage,title_short,location_ok,core_title)

GH='https://boards-api.greenhouse.io/v1/boards/'
LEV='https://api.lever.co/v0/postings/'
ASH='https://api.ashbyhq.com/posting-api/job-board/'
SMART='https://api.smartrecruiters.com/v1/companies/'
SAP='SAPITBusinessSysteme'
WORK='https://apply.workable.com/api/v1/widget/accounts/'
# One request returns the whole board. The app reads these but has no form support for them.
FEED_ONLY=('Workable','Recruitee','Personio','Pinpoint')
DEFAULT=[
 ('SmartRecruiters',SAP,'SAP'),
 ('Greenhouse','rvohealth','RVO Health'),('Greenhouse','gitlab','GitLab'),('Greenhouse','affirm','Affirm'),('Greenhouse','coinbase','Coinbase'),
 ('Greenhouse','sofi','SoFi'),('Greenhouse','samsara','Samsara'),('Greenhouse','hubspotjobs','HubSpot'),
 ('Greenhouse','twilio','Twilio'),('Greenhouse','dropbox','Dropbox'),('Greenhouse','grafanalabs','Grafana Labs'),
 ('Greenhouse','stripe','Stripe'),('Greenhouse','workato','Workato'),('Greenhouse','elastic','Elastic'),
 ('Greenhouse','instacart','Instacart'),('Greenhouse','okta','Okta'),('Greenhouse','doordashusa','DoorDash'),
 ('Ashby','ramp','Ramp'),('Ashby','vanta','Vanta'),('Ashby','zapier','Zapier'),('Ashby','openai','OpenAI'),
 ('Lever','veeva','Veeva'),('Lever','includedhealth','Included Health'),('Lever','saviynt','Saviynt'),
 ('Workday','integritymarketing.wd1.myworkdayjobs.com/integritymarketing/Integrity','Integrity Marketing Group'),
 ('Workday','highmarkhealth.wd1.myworkdayjobs.com/highmarkhealth/highmark','Highmark Health'),
 ('Workday','chevron.wd5.myworkdayjobs.com/chevron/jobs','Chevron'),
 ('Workday','bakerhughes.wd5.myworkdayjobs.com/bakerhughes/BakerHughes','Baker Hughes'),
 ('Workday','hpe.wd5.myworkdayjobs.com/hpe/Jobsathpe','HPE'),
 ('Workday','hp.wd5.myworkdayjobs.com/hp/ExternalCareerSite','HP'),
 ('Workday','capitalone.wd12.myworkdayjobs.com/capitalone/Capital_One','Capital One'),
 ('Workday','shell.wd3.myworkdayjobs.com/shell/ShellCareers','Shell'),
 ('Workday','salesforce.wd12.myworkdayjobs.com/salesforce/External_Career_Site','Salesforce'),
 ('HiringCafe','public','HiringCafe'),('Himalayas','us','Himalayas'),('Jobicy','usa','Jobicy'),('Remotive','us','Remotive')]
DEEP=[
 ('Greenhouse','truebill','Rocket Money'),('Ashby','meridianlink','MeridianLink'),
 ('Ashby','kin','Kin Insurance'),('Ashby','webai','webAI'),('Ashby','sovra','SOVRA'),
 ('Lever','bhg-inc','BHG Financial'),('SmartRecruiters','Lakeshore','Lakeshore Learning Materials, LLC'),
 ('Workday','mpc.wd1.myworkdayjobs.com/mpc/MPCCareers','Marathon Petroleum'),
 ('Workday','icwgroup.wd5.myworkdayjobs.com/icwgroup/ICW','ICW Group'),
 ('Workday','guidehouse.wd1.myworkdayjobs.com/guidehouse/External','Guidehouse'),
 ('Workday','cardinalhealth.wd1.myworkdayjobs.com/cardinalhealth/EXT','Cardinal Health')
]+[('Greenhouse',k,v) for k,v in [('databricks','Databricks'),('cloudflare','Cloudflare'),('pinterest','Pinterest'),('lattice','Lattice'),('figma','Figma'),('brex','Brex'),('braze','Braze'),('reddit','Reddit'),('chime','Chime'),('gusto','Gusto'),('airbnb','Airbnb'),('esri','Esri'),('mongodb','MongoDB'),('robinhood','Robinhood'),('toast','Toast'),('block','Block'),('zscaler','Zscaler'),('datadog','Datadog')]]+[
 ('Ashby','notion','Notion'),('Ashby','harvey','Harvey'),('Ashby','linear','Linear'),('Ashby','perplexity','Perplexity'),
 ('Lever','palantir','Palantir'),('Workday','cvshealth.wd1.myworkdayjobs.com/cvshealth/CVS_Health_Careers','CVS Health'),
 ('Workable','huggingface','Hugging Face'),('Lever','spotify','Spotify'),('SmartRecruiters','BoschGroup','Bosch Group')]
KNOWN={(k,v.lower()):name for k,v,name in DEFAULT+DEEP}
def specs(p,deep=False):
    rows=DEFAULT.copy()
    if deep:rows+=DEEP
    for line in p['boards'].splitlines():
        if not line.strip():continue
        parts=[x.strip() for x in line.split('|')]
        if len(parts)!=3:raise ValueError('Use one board per line, e.g. Greenhouse | figma | Figma')
        s,key,name=parts
        if not name or len(name)>90 or s not in ('Greenhouse','SmartRecruiters','Ashby','Lever','Workday',*FEED_ONLY):raise ValueError('Check the board type and company name.')
        if not re.fullmatch(r'[\w.-]+\.myworkdayjobs\.com/[\w-]+/[\w-]+' if s=='Workday' else r'[\w.-]{1,80}',key):raise ValueError('Check the board identifier.')
        rows.append((s,key,name))
    if len(rows)>120:raise ValueError('Choose up to 120 boards.')
    return list({(s,k):(s,k,name) for s,k,name in rows}.values())

def text(s):
    if not s:return ''
    s=str(s)
    if '&lt;' in s and '<' not in s:s=html.unescape(s)
    if not re.search(r'</?\w+',s):return re.sub(r'\n{3,}','\n\n',html.unescape(s)).strip()[:65000]
    try:
        tree=LH.fromstring(s)
        if safeguards.strip_hidden(tree):return safeguards.MARK
        for el in tree.xpath('//style|//script|//iframe|//noscript|//svg'):el.drop_tree()
        for el in tree.xpath('//li|//p|//div|//br|//h1|//h2|//h3|//h4|//tr'):
            el.tail='\n'+(el.tail or '')
        return '\n'.join(flat(t) for t in tree.text_content().splitlines() if flat(t))[:65000]
    except (ValueError,TypeError,AssertionError):return flat(re.sub('<[^>]*>',' ',s))[:65000]
def usd(x):
    try:
        if isinstance(x,str):
            x=x.strip().lower().replace('$','').replace(',','')
            if x.endswith('k'):x=float(x[:-1])*1000
        n=int(float(x))
        return n if 15000<n<=2000000 else 0
    except (TypeError,ValueError,OverflowError):return 0
def pay(lo=None,hi=None,currency='USD',period='yearly',body=''):
    if currency and currency.upper() not in ['USD','US$','$']:return {}
    if period and not re.search(r'year|annu|^yr',period,re.I):return {}
    a,b=usd(lo),usd(hi)
    if not a and not b:
        m=re.search(r'(?:\$|USD\s*)\s*([\d,]+(?:\.\d+)?[Kk]?)\s*(?:-|–|—|to)\s*(?:USD\s*)?\$?\s*([\d,]+(?:\.\d+)?[Kk]?)',body)
        if m and not re.search(r'CAD|AUD|CANADA|CANADIAN|C\$|A\$',body[max(0,m.start()-35):m.end()+12],re.I):
            a,b=usd(m[1]),usd(m[2])
    if a>b and b:return {}
    return dict(pay_min=a,pay_max=b) if a or b else {}
def nation(loc):
    # 'Anywhere in Canada' names a country. 'Anywhere' and 'anywhere in the world' do not.
    loc=re.sub(r'(?i)\banywhere (?:in|within|across) (?!(?:the )?world\b)','',loc)
    if re.search(r'\b(worldwide|us and canada)\b',loc,re.I):return 'Worldwide'
    if re.search(r'\b(usa?|united states(?: of america)?|chicago|texas|new york|seattle|austin|san francisco|chicago)\b|U\.S\.',loc,re.I):return 'US'
    if re.search(r'\b(Canada|UK|Germany|India|Australia|Europe|LATAM|Brazil|Poland|France|Mexico|EMEA|APAC|United Kingdom|Netherlands|Ireland|Spain)\b',loc,re.I):return 'Other'
    if re.search(r'\b(anywhere|global)\b',loc,re.I):return 'Other' if re.search(r'\bonly\b',loc,re.I) else 'Worldwide'
    return ''
def mode(loc):
    if 'hybrid' in loc.lower():return 'Hybrid'
    if re.search(r'\bremote\b|work from home|home.based|distributed',loc,re.I):return 'Remote'
    return 'On-site' if re.search(r'on.site|onsite',loc,re.I) else ''
def base(src,board,company,ident,title,loc,url,**fields):
    j=dict(source=src,binding=[src,board,str(ident)],key=src+':'+board.lower()+':'+str(ident),
         company=company,title=flat(title),location=loc,url=url,description='',country=nation(loc),mode=mode(loc),posted=0)
    j.update(fields)
    return j
def gh(board,name,r):
    loc=(r.get('location') or {}).get('name','')
    desc=text(r.get('content'))
    host='https://job-boards.greenhouse.io/'+board+'/jobs/'+str(r['id'])
    j=base('Greenhouse',board,r.get('company_name') or name,r['id'],r['title'],loc,r.get('absolute_url') or host,
        description=desc,apply=host,ref=r.get('requisition_id') or str(r['id']),posted=stamp(r.get('first_published')),
        expires=stamp(r.get('application_deadline')),**pay(body=desc))
    j['mode']=mode(loc+' '+j['title'])
    j['questions']=[dict(label=flat(q.get('label'))[:400],required=bool(q.get('required')),options=[flat(v.get('label')) for v in (q['fields'][0].get('values',[]) if q.get('fields') else [])][:100]) for q in r.get('questions',[])][:100]
    return j
def lever(b,name,r):
    cat=r.get('categories',{})
    loc=cat.get('location','')
    details='\n'.join((item.get('text','')+'\n'+text(item.get('content'))) for item in r.get('lists',[]))
    desc='\n'.join([text(r.get('descriptionPlain') or r.get('description')),details,text(r.get('additionalPlain') or r.get('additional'))])
    comp=r.get('salaryRange') or {}
    return base('Lever',b,name,r['id'],r['text'],loc,r['hostedUrl'],apply=r['applyUrl'],description=desc,ref=r['id'],type=cat.get('commitment',''),
        posted=stamp(r.get('createdAt')),country=(r.get('country') or nation(loc)).upper(),mode=mode((r.get('workplaceType') or '')+' '+loc),
        **pay(comp.get('min'),comp.get('max'),comp.get('currency'),comp.get('interval'),desc))
def ash(b,name,r):
    loc=r.get('location') or ''
    more=[x.get('location','') for x in r.get('secondaryLocations',[])]
    usa=[x for x in more if mode(x)=='Remote' and nation(x)=='US']
    addr=(r.get('address') or {}).get('postalAddress',{})
    geo=addr.get('addressCountry') or nation(loc)
    if usa:loc=usa[0];geo='US'
    elif more and not loc:loc=more[0];geo=nation(loc)
    c=r.get('compensation') or {}
    salary=c.get('scrapeableCompensationSalarySummary') or ''
    # Keep the board's canonical spelling in the form binding, even on case-insensitive API lookups.
    canonical=identify(r['jobUrl'])
    if canonical and canonical[0]=='Ashby' and canonical[1].casefold()==b.casefold() and canonical[2]==r['id']:
        b=canonical[1]
    return base('Ashby',b,name,r['id'],r['title'],loc,r['jobUrl'],description=text(r.get('descriptionPlain') or r.get('descriptionHtml')),
        mode='Remote' if usa else mode(r.get('workplaceType') or loc),country='US' if geo in ('United States','US','USA') else geo,
        type=r.get('employmentType',''),apply=r.get('applyUrl') or r['jobUrl']+'/application',ref=r['id'],posted=stamp(r.get('publishedAt')),**pay(body=salary))

def smart(b,name,r):
    if r.get('active') is False:raise FetchError('Position is closed.',410)
    a=r.get('location') or {}
    loc=', '.join(v for v in [a.get('city'),a.get('region')] if v) or a.get('fullLocation','')
    desc='\n\n'.join(text(y.get('text')) for y in (r.get('jobAd') or {}).get('sections',{}).values() if y.get('text'))
    link=r.get('postingUrl') or f"https://jobs.smartrecruiters.com/{b}/{r['id']}"
    post=r.get('compensation') or {}
    m='Hybrid' if a.get('hybrid') else 'Remote' if a.get('remote') else mode(r['name']) or 'On-site'
    return base('SmartRecruiters',b,'SAP' if b==SAP else (r.get('company',{}).get('name') or name),r['id'],r['name'],loc,link,
        description=desc,ref=r.get('refNumber') or r['id'],country=a.get('country','').upper(),type=r.get('typeOfEmployment',{}).get('label',''),
        apply=r.get('applyUrl') or link,mode=m,posted=stamp(r.get('releasedDate')),level=r.get('experienceLevel',{}).get('label',''),
        **pay(post.get('min'),post.get('max'),post.get('currency'),post.get('period'),desc))
def wd(b,name,path):
    host,tenant,site=b.split('/')
    if not re.fullmatch(r'[\w.-]+\.myworkdayjobs\.com',host) or not re.fullmatch(r'/job/[^?#]+',path) or '..' in path:raise ValueError('Invalid Workday posting.')
    r=api('https://'+host+'/wday/cxs/'+tenant+'/'+site+path)
    d=r.get('jobPostingInfo')
    if not d or d.get('canApply') is False or d.get('posted') is False:raise FetchError('Position is closed.',410)
    loc=', '.join([d.get('location','')]+[str(v) for v in d.get('additionalLocations',[]) if isinstance(v,str)])
    link=d.get('externalUrl') or 'https://'+host+'/'+site+path
    desc=text(d.get('jobDescription'))
    workmode=mode(loc+' '+d['title']+' '+str(d.get('remoteType','')))
    if 'Working at Home - Texas' in loc:
        loc='Remote - Texas, '+loc
        workmode='Remote'
    return base('Workday',b,name or r.get('hiringOrganization',{}).get('name') or tenant,path,d['title'],loc,link,
        description=desc,ref=d.get('jobReqId'),type=d.get('timeType',''),apply=link,mode=workmode,
        country=nation((d.get('country') or {}).get('descriptor','')+' '+loc),posted=stamp(d.get('startDate')),dateOnly=True,**pay(body=desc))

def places(rows):
    """Join (text, country code) pairs with US places first, so a role open in several places keeps its US option."""
    rows=list(dict.fromkeys((flat(t),(c or '').upper()) for t,c in rows if t))
    rows=[(t,c or nation(t)) for t,c in rows]
    rows.sort(key=lambda x:x[1]!='US')
    return ' / '.join(t for t,_ in rows),rows[0][1] if rows else ''
def area(*parts):return ', '.join(dict.fromkeys(str(v) for v in parts if v))
def workable(b,name,rows):
    """Workable repeats a job once per place. Rows with one shortcode are the same job."""
    r=rows[0];code=r['shortcode']
    spots=[(area(x.get('city'),x.get('region'),x.get('country')),x.get('countryCode')) for row in rows for x in row.get('locations') or [] if not x.get('hidden')]
    loc,country=places(spots or [(area(x.get('city'),x.get('state'),x.get('country')),'') for x in rows])
    link=r.get('url') or 'https://apply.workable.com/'+b+'/j/'+code
    desc=text(r.get('description'))
    return base('Workable',b,name,code,r['title'],loc,link,apply=r.get('application_url') or link,description=desc,ref=r.get('code') or code,
        type=r.get('employment_type') or '',country=country,mode='Remote' if r.get('telecommuting') else mode(loc+' '+r['title']),
        posted=stamp(r.get('published_on') or r.get('created_at')),dateOnly=True,level=r.get('experience') or '',**pay(body=desc))
def utc(s):return stamp(re.sub(r' UTC$','+00:00',s or ''))
def recruitee(b,name,r):
    loc,country=places([(area(x.get('city') or x.get('name'),x.get('state'),x.get('country')),x.get('country_code')) for x in r.get('locations') or []] or [(r.get('location'),r.get('country_code'))])
    link=r.get('careers_url') or 'https://'+b+'.recruitee.com/o/'+r['slug']
    desc='\n\n'.join(filter(None,[text(r.get('description')),text(r.get('requirements'))]))
    c=r.get('salary') or {}
    return base('Recruitee',b,r.get('company_name') or name,r['slug'],r['title'],loc,link,apply=r.get('careers_apply_url') or link,description=desc,ref=str(r['id']),
        type=(r.get('employment_type_code') or '').replace('_',' '),country=country,
        mode='Remote' if r.get('remote') else 'Hybrid' if r.get('hybrid') else 'On-site' if r.get('on_site') else mode(loc+' '+r['title']),
        posted=utc(r.get('published_at')),expires=utc(r.get('close_at')),**pay(c.get('min'),c.get('max'),c.get('currency'),c.get('period'),desc))
def personio_host(b):return b if re.fullmatch(r'[\w-]+\.jobs\.personio\.(?:de|com)',b) else b+'.jobs.personio.de'
def personio(b,name,r):
    get=lambda k:flat(r.findtext(k) or '')
    loc,country=places([(get('office'),'')]+[(x.text,'') for x in r.findall('additionalOffices/office')])
    link='https://'+personio_host(b)+'/job/'+get('id')
    desc='\n\n'.join(filter(None,((x.findtext('name') or '').strip()+'\n'+text(x.findtext('value')) for x in r.findall('jobDescriptions/jobDescription')))).strip()
    return base('Personio',b,name,get('id'),get('name'),loc,link,apply=link,description=desc,ref=get('id'),country=country,
        type=(get('schedule')+' '+get('employmentType')).replace('_',' ').strip(),level=get('seniority'),mode=mode(loc+' '+get('name')),
        posted=stamp(get('createdAt')),**pay(body=desc))
def pinpoint(b,name,r):
    a=r.get('location') or {}
    loc=area(a.get('city') or a.get('name'),a.get('province'))
    ident=r['path'].rstrip('/').split('/')[-1]
    desc='\n\n'.join(filter(None,(text(r.get(k)) for k in ('description','key_responsibilities','skills_knowledge_expertise','benefits'))))
    shown=r.get('compensation_visible')
    # The feed has no posting date or country. Both stay unknown instead of being guessed.
    return base('Pinpoint',b,name,ident,r['title'],loc,r['url'],apply=r['url'],description=desc,ref=(r.get('job') or {}).get('requisition_id') or ident,
        type=r.get('employment_type_text') or '',mode={'remote':'Remote','hybrid':'Hybrid','onsite':'On-site'}.get(r.get('workplace_type'),''),expires=stamp(r.get('deadline_at')),
        **(pay(r.get('compensation_minimum'),r.get('compensation_maximum'),r.get('compensation_currency'),r.get('compensation_frequency'),desc) if shown else pay(body=desc)))
def positions(b):
    """English first. A board without English postings is read again in its own language."""
    for query in ('?language=en',''):
        raw=fetch('https://'+personio_host(b)+'/xml'+query,accept='application/xml')
        try:rows=etree.fromstring(raw.encode(),etree.XMLParser(resolve_entities=False,no_network=True)).findall('position')
        except (etree.XMLSyntaxError,ValueError) as e:raise FetchError('The job site returned an unreadable response.') from e
        if rows:return rows
    return []
def feed_jobs(src,b,name):
    if src=='Workable':
        pack=api(WORK+b+'?details=true');groups={}
        for r in pack['jobs']:groups.setdefault(r['shortcode'],[]).append(r)
        for rows in groups.values():yield workable(b,pack.get('name') or name,rows)
    elif src=='Recruitee':
        for r in api('https://'+b+'.recruitee.com/api/offers/')['offers']:
            if r.get('status','published')=='published':yield recruitee(b,name,r)
    elif src=='Personio':
        for r in positions(b):yield personio(b,name,r)
    elif src=='Pinpoint':
        for r in api('https://'+b+'.pinpointhq.com/postings.json')['data']:yield pinpoint(b,name,r)

def himalaya(r):
    loc=', '.join(r.get('locationRestrictions') or ['Worldwide'])
    url=r['applicationLink']
    if urlsplit(clean_url(url)).hostname!='himalayas.app':raise ValueError('Unrecognized Himalayas link.')
    return dict(source='Himalayas',company=r['companyName'],title=r['title'],location=loc,url=url,
        mode='Remote',country=nation(loc),description=text(r.get('description') or r.get('excerpt','')),
        type=r.get('employmentType',''),posted=stamp(r.get('pubDate')),expires=stamp(r.get('expiryDate')),
        **pay(r.get('minSalary'),r.get('maxSalary'),r.get('currency'),r.get('salaryPeriod')))
def himalaya_detail(url):
    match=re.fullmatch(r'/companies/[\w.-]+/jobs/[\w.-]+/?',urlsplit(url).path)
    if not match:raise FetchError('Paste a specific Himalayas posting URL.')
    return himalaya(api('https://himalayas.app/jobs/api'+match.group(0))['job'])
def remote_rows(src,deep,p=None):
    if src=='Himalayas':
        pref=terms((p or {}).get('titles',''))
        defaults=['SAP','business analyst','data analyst','implementation','analytics','AI consultant','solutions consultant']
        queries=hiringcafe.rotate(list(dict.fromkeys([k.lower() for k in defaults if not pref or match(k,pref)]+[k.lower() for k in pref])),(p or {}).get('searchStart',0),10 if deep else 4)
        for term in queries:
            for page in range(1,3 if deep else 2):
                a=api('https://himalayas.app/jobs/api/search?q='+quote(term)+'&country=US&sort=recent&page='+str(page))
                if not a['jobs']:break
                for r in a['jobs']:yield himalaya(r)
                if deep:time.sleep(.35)
    if src=='Jobicy':
        for r in api('https://jobicy.com/api/jobs?geo=usa&count=50')['jobs']:
            yield dict(source=src,company=r['companyName'],title=r['jobTitle'],location=r['jobGeo'],url=r['url'],mode='Remote',
                country=nation(r['jobGeo']),description=text(r['jobDescription']),type=', '.join(r.get('jobType',[])),
                posted=stamp(r['pubDate']),expires=stamp(r.get('expiryDate')),**pay(r.get('salaryMin'),r.get('salaryMax'),r.get('salaryCurrency'),r.get('salaryPeriod')))
    if src=='Remotive':
        for r in api('https://remotive.com/api/remote-jobs')['jobs']:
            loc=r['candidate_required_location']
            yield dict(source=src,company=r['company_name'],title=r['title'],location=loc,url=r['url'],country=nation(loc),
                mode='Remote',description=text(r['description']),posted=stamp(r['publication_date']),type=r.get('job_type',''),**pay(body=r.get('salary','')))
def fetch_one(binding,name=''):
    src,b,ident=binding
    name=name or KNOWN.get((src,b.lower()),b.replace('-',' ').title())
    if src=='Workday':return wd(b,name if name!=b.title() else '',ident)
    if not re.fullmatch(r'[\w.-]+',b) or not re.fullmatch(r'[\w-]+',str(ident)):raise ValueError('Invalid job identifier.')
    if src=='Greenhouse':return gh(b,name,api(GH+b+'/jobs/'+ident+'?questions=true&pay_transparency=true'))
    if src=='Lever':return lever(b,name,api(LEV+b+'/'+ident+'?mode=json'))
    if src=='SmartRecruiters':return smart(b,name,api(SMART+b+'/postings/'+ident))
    if src=='Ashby':
        for r in api(ASH+b+'?includeCompensation=true')['jobs']:
            if r['id']==ident and r.get('isListed',True):return ash(b,name,r)
        raise FetchError('The role no longer appears on this board.',410)
    if src in FEED_ONLY:
        for j in feed_jobs(src,b,name):
            if j['binding'][2]==ident:return j
        raise FetchError('The role no longer appears on this board.',410)
    raise FetchError('Unrecognized hiring platform.')
def published_detail(binding,name):
    """One expired listing should not discard the rest of a board."""
    try:yield fetch_one(binding,name)
    except FetchError as exc:
        if exc.status not in (404,410):raise

def board_jobs(spec,p,deep):
    src,b,name=spec
    if src=='Greenhouse':
        for r in api(GH+b+'/jobs')['jobs']:
            j=gh(b,name,r)
            if qualifies(j,p):yield from published_detail(j['binding'],j['company'])
    elif src=='SmartRecruiters':
        offset=0
        while offset<(600 if deep else 200):
            pack=api(SMART+b+'/postings?country=us&limit=100&offset='+str(offset))
            for r in pack['content']:
                j=smart(b,name,r)
                if qualifies(j,p):yield from published_detail(j['binding'],name)
            offset+=100
            if offset>=pack['totalFound'] or not pack['content']:break
        if b==SAP and terms(p['locations']) and offset<pack['totalFound']:
            for r in api(SMART+b+'/postings?city='+quote(terms(p['locations'])[0])+'&limit=100')['content']:
                j=smart(b,name,r)
                if qualifies(j,p):yield from published_detail(j['binding'],name)
    elif src=='Workday':
        h,account,site=b.split('/')
        paths=set()
        for loc in terms(p['locations'])+(['Remote'] if p['remote'] else []):
            for start in range(0,100 if deep else 40,20):
                pack=api('https://'+h+'/wday/cxs/'+account+'/'+site+'/jobs',workday_search={'appliedFacets':{},'limit':20,'offset':start,'searchText':loc})
                for x in pack['jobPostings']:
                    if x['externalPath'] in paths or not target_titles(x['title'],p):continue
                    paths.add(x['externalPath'])
                    yield wd(b,name,x['externalPath'])
                if len(pack['jobPostings'])<20:break
    elif src=='Lever':
        for x in api(LEV+b+'?mode=json'):
            if target_titles(x['text'],p):yield lever(b,name,x)
    elif src=='Ashby':
        for x in api(ASH+b+'?includeCompensation=true')['jobs']:
            if x.get('isListed',True) and target_titles(x['title'],p):yield ash(b,name,x)
    elif src in FEED_ONLY:
        for j in feed_jobs(src,b,name):
            if target_titles(j['title'],p):yield j
    elif src=='HiringCafe':yield from hiringcafe.jobs(p,deep)
    elif p['remote']:yield from remote_rows(src,deep,p)

def discover(progress=lambda *a:None,deep=False,only=None,cancel=lambda:False):
    from core import put,get
    with conn(True) as db:
        p=preferences(db)
        put(db,'scanStarted',now())
        last={r['name']:r['ts'] for r in db.execute("select * from sources where issue=''")}
        previous=get(db,'scanResults',{})
        starts=get(db,'searchStart',{});keys=get(db,'searchKeys',{})
        # Older workspaces may have results from before per-feed caching was added.
        for source in ('HiringCafe','Himalayas','Remotive','Jobicy'):
            if source in last and source not in previous:
                previous[source]=[r['id'] for r in db.execute("select id from jobs where stage<>'archived' and json_extract(data,'$.source')=?",(source,))]
    # A cached feed is reused only for the same search. Company lists for display do not affect it.
    search=digest([{k:v for k,v in p.items() if k not in ('watch','boards','interval','maxBatch','minScore')},bool(deep)])
    if only and not isinstance(only,list):raise ValueError('Choose a list of boards.')
    selected={v.casefold() for v in (only or [])}
    targets=[e for e in specs(p,deep) if not selected or e[0].casefold() in selected or e[2].casefold() in selected]
    if not targets:raise ValueError('Select a known source.')
    def one(spec):
        name=spec[0]+' · '+spec[2] if spec[0]!=spec[2] else spec[0]
        cache={'Remotive':21600,'Jobicy':3600,'Himalayas':3600,'HiringCafe':3600}.get(spec[0],0)
        if cancel() or (now()-last.get(name,0)<cache and keys.get(name)==search):return name,None,''
        found={};issue=''
        try:
            for j in board_jobs(spec,p|dict(searchStart=starts.get(name,0)),deep):
                if cancel():break
                if qualifies(j,p) and (not j.get('expires') or j['expires']>now()):
                    found[j['url']]=j
        except Exception as e:issue=str(e)[:250]
        return name,list(found.values()),issue
    total=len(targets);added=[];seen=set();errors=[];skipped=0
    progress(0,total,'Reading public job boards')
    with ThreadPoolExecutor(max_workers=6) as pool:
        futures=[pool.submit(one,s) for s in targets]
        for i,task in enumerate(as_completed(futures)):
            name,results,issue=task.result()
            if cancel():continue
            if results is None:
                skipped+=1
                seen.update(previous.get(name,[]))
            else:
                source_ids=set()
                with conn(True) as db:
                    for j in results:
                        try:
                            idx,new=write_job(db,j);seen.add(idx);source_ids.add(idx)
                            if new:added.append(idx)
                        except ValueError as e:issue=str(e)
                    db.execute('insert or replace into sources values(?,?,?,?)',(name,now(),len(results),issue))
                    if not issue:
                        previous[name]=sorted(source_ids)
                        saved=get(db,'scanResults',{})
                        saved[name]=previous[name]
                        put(db,'scanResults',saved)
                        put(db,'searchKeys',get(db,'searchKeys',{})|{name:search})
                        step={'HiringCafe':(3,5),'Himalayas':(4,10)}.get(name)
                        if step:put(db,'searchStart',get(db,'searchStart',{})|{name:starts.get(name,0)+step[bool(deep)]})
                if issue:errors.append(name+' · '+issue)
            progress(i+1,total,f'{name} · {len(added)} new')
    with conn(True) as db:event(db,None,'scan',f'{len(added)} new roles from discovery',f'{len(seen)} unique matches · {total-skipped} sources queried · {len(errors)} notices')
    return dict(added=added,matched=len(seen),errors=errors,cached=skipped,seen=sorted(seen))


def identify(url):
    u=urlsplit(clean_url(url));h=u.hostname
    path=u.path.rstrip('/')
    if h=='jobs.sap.com':
        m=re.match(r'/[\w-]+/jobs/(\d+)',path)
        if m:return ['SmartRecruiters',SAP,m[1]]
    if h=='jobs.smartrecruiters.com':
        m=re.match(r'/([\w.-]+)/(\d+)',path)
        if m:return ['SmartRecruiters',m[1],m[2]]
    if h in ('boards.greenhouse.io','job-boards.greenhouse.io'):
        m=re.match(r'/([\w.-]+)/jobs/(\d+)',path)
        if m:return ['Greenhouse',m[1],m[2]]
        qs=parse_qs(u.query)
        if 'for' in qs and 'token' in qs:return ['Greenhouse',qs['for'][0],qs['token'][0]]
    if h in ('jobs.ashbyhq.com','jobs.lever.co'):
        m=re.fullmatch(r'/([\w.-]+)/([\w-]+)(?:/(?:application|apply))?',path)
        if m:return ['Ashby' if 'ashby' in h else 'Lever',m[1],m[2]]
    if h=='apply.workable.com':
        m=re.fullmatch(r'/([\w.-]+)/j/(\w+)(?:/apply)?',path)
        if m:return ['Workable',m[1],m[2]]
    for src,host,pattern in (('Recruitee',r'([\w-]+)\.recruitee\.com',r'/o/([\w-]+)(?:/c/new)?'),
                             ('Personio',r'([\w-]+)\.jobs\.personio\.(?:de|com)',r'/job/(\d+)(?:/apply)?'),
                             ('Pinpoint',r'([\w-]+)\.pinpointhq\.com',r'(?:/[a-z]{2}(?:-[A-Za-z]{2})?)?/postings/([\w-]+)(?:/applications/new)?')):
        site=re.fullmatch(host,h);m=re.fullmatch(pattern,path)
        if site and m:return [src,h if src=='Personio' and h.endswith('.com') else site[1],m[1]]
    if h.endswith('.myworkdayjobs.com'):
        m=re.match(r'/(?:[a-z]{2}-[A-Z]{2}/)?([\w-]+)(/job/.*)',path)
        if m:
            posting=re.sub(r'/apply(?:/(?:applyManually|myInformation|myExperience|applicationQuestions\d*|voluntaryDisclosures|selfIdentify|review))?$','',m[2],flags=re.I)
            return ['Workday',h+'/'+h.split('.')[0]+'/'+m[1],posting]
    return None

def workday_name(binding):
    return KNOWN.get((binding[0],binding[1].lower()),'')
def ld_items(x):
    if isinstance(x,list):
        for item in x:yield from ld_items(item)
    if isinstance(x,dict):
        if 'JobPosting' in str(x.get('@type','')):yield x
        for key in ['@graph','mainEntity','itemListElement','item']:
            if key in x:yield from ld_items(x[key])
def parse_html(url,source):
    doc=LH.fromstring(source)
    for el in doc.xpath('//script[@type="application/ld+json"]'):
        try:items=list(ld_items(json.loads(el.text or '')))
        except (ValueError,RecursionError):continue
        if len(items)!=1:continue
        j=items[0]
        org=j.get('hiringOrganization') or {}
        name=org.get('name','') if isinstance(org,dict) else str(org)
        l=j.get('jobLocation') or {}
        if isinstance(l,list):l=l[0] if l else {}
        adr=l.get('address',{}) if isinstance(l,dict) else {}
        loc=', '.join(str(adr[k]) for k in ('addressLocality','addressRegion','addressCountry') if adr.get(k)) if isinstance(adr,dict) else flat(adr)
        if not loc:
            regions=j.get('applicantLocationRequirements') or []
            if not isinstance(regions,list):regions=[regions]
            loc=', '.join(flat(r.get('name','') if isinstance(r,dict) else r) for r in regions)
        desc=text(j.get('description',''));exp=stamp(j.get('validThrough'))
        if exp and exp<now():raise FetchError('The job posting expired.',410)
        salary=j.get('baseSalary') or {}
        amount=salary.get('value') or {} if isinstance(salary,dict) else {}
        money=pay(amount.get('minValue'),amount.get('maxValue'),salary.get('currency'),amount.get('unitText'),desc) if isinstance(amount,dict) and isinstance(salary,dict) else {}
        ref=j.get('identifier')
        if isinstance(ref,dict):ref=ref.get('value')
        if name and j.get('title') and desc:
            return dict(company=name,title=j['title'],description=desc,url=url,location=loc,source='Employer',posted=stamp(j.get('datePosted')),
                country=nation(loc),mode='Remote' if j.get('jobLocationType')=='TELECOMMUTE' else mode(loc+' '+j['title']),expires=exp,ref=str(ref or ''),**money)
    raise FetchError('No structured job description was available. Paste the posting with company and title.')
def from_url(url):
    url=clean_url(url.strip())
    binding=identify(url)
    if hiringcafe.id_from_url(url):j=hiringcafe.detail(hiringcafe.id_from_url(url))
    elif urlsplit(url).hostname=='himalayas.app':j=himalaya_detail(url)
    elif binding:
        j=fetch_one(binding,workday_name(binding))
    else:
        if restricted(urlsplit(url).hostname):raise FetchError('Open the employer link or paste the job description to import this listing.')
        from page_reader import extract
        j=extract(url,fetch(url,maxbytes=5000000,accept='text/html'))
    j['aliases']=[url]
    return j
def import_row(data):
    url=clean_url(data['url'].strip()) if data.get('url') else ''
    if data.get('lead') is True and not data.get('description','').strip():
        from alerts import normalize
        ref=normalize(url)
        if not ref or ref[0] not in ('Indeed','LinkedIn'):raise ValueError('Use a supported job alert link.')
        loc=flat(data.get('location',''))
        j=dict(url=ref[1],source=ref[0],company=data.get('company',''),title=data.get('title',''),location=loc,
               country=nation(loc),mode=mode(loc),posted=0,description='',needs_copy=True)
    elif not data.get('description','').strip():j=from_url(url)
    else:
        loc=flat(data.get('location',''))
        desc=text(data['description'])
        if len(desc)<30:raise ValueError('Include the responsibilities and qualifications from the posting.')
        j=dict(url=url,company=data.get('company',''),title=data.get('title',''),location=loc,country=nation(loc),description=desc,ref=flat(data.get('ref',''))[:90],
               source='Manual',posted=stamp(data.get('posted')),mode=mode(loc+' '+data.get('title','')),**pay(body=desc))
        if url and restricted(urlsplit(url).hostname):
            from alerts import normalize
            origin=normalize(url)
            if origin and origin[0] in ('Indeed','LinkedIn'):j.update(source=origin[0],url=origin[1])
        if url and identify(url):j['key']=':'.join([identify(url)[0],identify(url)[1].lower(),identify(url)[2]])
    with conn(True) as db:
        idx,new=write_job(db,j)
        if new:event(db,idx,'import','Imported '+j['company'],j['title'])
        return dict(id=idx,new=new)
def attach(idx,url):
    """Bind the same listing to a higher-quality primary source and keep its local history."""
    with conn() as db:prior=read_job(db,idx)
    if prior['stage'] in LOCKED or prior['stage']=='archived':raise ValueError('This job is locked or archived.')
    if prior.get('binding'):raise ValueError('This posting already has an employer form. Refresh it to check for changes.')
    fresh=from_url(url)
    if not fresh.get('binding') and fresh.get('source')!='Employer':raise ValueError('Use the employer’s own job posting.')
    def company(s):return re.sub(r'(?: llc| llp| l l p| inc| ltd| corp| corporation| limited| company)+$','',words(s))
    if company(prior['company'])!=company(fresh['company']) or words(prior['role'])!=words(core_title(fresh['title'],fresh['company'])):
        raise ValueError('The employer or role differs. Import this as a separate job.')
    if prior.get('ref') and fresh.get('ref') and words(prior['ref'])!=words(fresh['ref']):raise ValueError('Requisition IDs differ. Import separately.')
    if prior.get('country')=='US' and fresh.get('country') not in ('',None,'US','Worldwide'):raise ValueError('Employer country does not match.')
    if prior.get('mode')=='Remote' and fresh.get('mode') in ('Hybrid','On-site'):raise ValueError('Check the employer’s work location before linking.')
    if not fresh.get('location'):fresh['location']=prior.get('location','')
    if not fresh.get('country'):fresh['country']=nation(fresh['location'])
    if not fresh.get('mode'):fresh['mode']=mode(fresh['location']) or prior.get('mode','')
    fresh['aliases']=list(set(fresh.get('aliases',[])+[prior['identity']]))
    with conn(True) as db:
        current=read_job(db,idx)
        if current['stage'] in LOCKED or current['stage']=='archived' or current.get('binding'):raise ValueError('The job changed. Review the record again.')
        same,new=write_job(db,fresh)
        if same!=idx or new:raise ValueError('Conflicting listing identity.')
        db.execute('update jobs set verified=? where id=?',(now(),idx))
        event(db,idx,'link',fresh['company']+' · Employer link verified',fresh['title'])
        return dict(id=idx,source=fresh['source'],url=fresh['url'])
def refresh(idx):
    with conn() as db:j=read_job(db,idx)
    if j['stage'] in LOCKED:raise ValueError("This application record is locked.")
    if not (j.get('url') or j.get('binding')):raise ValueError('Add the official posting link before checking this role.')
    try:
        if j.get('source')=='HiringCafe' and j.get('posting_id'):fresh=hiringcafe.detail(j['posting_id'],j.get('country')=='US')
        else:fresh=fetch_one(j['binding'],j['company']) if j.get('binding') else from_url(j['url'])
        if fresh.get('expires') and fresh['expires']<now():raise FetchError('This role has expired.',410)
    except FetchError as exc:
        if exc.status in (404,410):
            with conn(True) as db:
                if read_job(db,idx)['stage'] not in LOCKED:stage(db,idx,'archived','The original listing is no longer available.')
        raise
    if words(core_title(fresh['title'],fresh['company']))!=words(j['role']):raise ValueError("Job title changed. Verify the current posting before continuing.")
    if words(fresh['company'])!=words(j['company']):raise ValueError("Employer changed. Verify before continuing.")
    if not fresh.get('location') and j.get('location'):
        fresh.update(location=j['location'],country=j.get('country',''),mode=fresh.get('mode') or j.get('mode',''))
    if not fresh.get('mode') and words(fresh.get('location',''))==words(j.get('location','')):
        fresh['mode']=j.get('mode','')
    with conn(True) as db:
        fresh['aliases']=list(set(fresh.get('aliases',[])+[j['identity']]))
        job_id,_=write_job(db,fresh)
        if job_id!=idx:raise ValueError('Ambiguous listing.')
        db.execute('update jobs set verified=? where id=?',(now(),idx))
        return read_job(db,idx)
