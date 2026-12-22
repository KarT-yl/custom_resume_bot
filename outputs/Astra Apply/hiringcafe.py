"""Public search and detail methods provided by HiringCafe. No account or candidate data."""
import re,math,time
from urllib.parse import urlsplit
from core import flat,now,stamp,terms,clean_url,words,match
from network import api,HC_ENDPOINT,FetchError
def rotate(titles,start,count):
    """The next few titles, so repeated searches reach the whole list at the same request rate."""
    if len(titles)<=count:return titles
    start%=len(titles)
    return (titles[start:]+titles[:start])[:count]
def read(method,arguments):
    envelope=api(HC_ENDPOINT,cafe_read=(method,arguments),maxbytes=3500000)
    out=envelope.get('result',{})
    if envelope.get('error') or out.get('isError'):raise FetchError('HiringCafe could not complete this read. Try again later.')
    return '\n'.join(p.get('text','') for p in out.get('content',[]) if p.get('type')=='text')
def id_from_url(url):
    try:u=urlsplit(clean_url(url))
    except ValueError:return ''
    if u.hostname not in ('hiringcafe.com','www.hiringcafe.com','hiring.cafe','www.hiring.cafe'):return ''
    m=re.fullmatch(r'/job/(?:[\w.-]+-)?([a-zA-Z0-9]{8,70})/?',u.path)
    return m[1] if m else ''
def parse(content,details=False,remote_us=False):
    from sources import nation,mode,pay
    entries=re.split(r'(?m)^#{1,3} (?=\[)',content)[1:]
    for part in entries:
        header=re.match(r'\[(.+)\]\((https://[^\s]+)\)\s*\n\*\*(.+?)\*\*',part)
        if not header:continue
        title,url,org=header.groups()
        meta={k.casefold():flat(v) for k,v in re.findall(r'(?m)^- \*\*([^*]+?):\*\*[ \t]*(.+)$',part)}
        ref=meta.get('job id','')
        if not ref or id_from_url(url)!=ref:continue
        loc=meta.get('location','')
        workmode=mode(meta.get('workplace','') or loc)
        geo=nation(loc)
        if not geo and workmode=='Remote' and remote_us:geo='US'
        if details:
            body=re.split(r'(?im)^## Full description\s*$',part,maxsplit=1)
            if len(body)<2:continue
            desc=body[1].strip()
        else:
            lines=part.splitlines()
            endpoint=next((i for i,t in enumerate(lines) if t.startswith('- **Job ID:')),None)
            if endpoint is None:continue
            desc='\n'.join(lines[endpoint+1:]).strip(' \r\n-')
        comp=meta.get('compensation',meta.get('salary',''))
        salary=pay(body=comp) if 'estimat' not in comp.lower() else {}
        yield dict(company=flat(org),title=flat(title),source='HiringCafe',url=url,key='HiringCafe:'+ref,
                   location=loc,country=geo,mode=workmode,posting_id=ref,description=desc,summary_only=not details,
                   level=meta.get('seniority',''),type=meta.get('employment type',''),posted=stamp(meta.get('posted')),dateOnly=True,**salary)
def detail(ref,remote_us=False):
    text=read('get_job_details',{'job_id':ref})
    try:return next(j for j in parse(text,True,remote_us) if j['posting_id']==ref)
    except StopIteration:raise FetchError('HiringCafe did not return a current full description. Verify the original listing.')
def jobs(p,deep):
    # Keep each run bounded and retrieve full descriptions when a specific role is opened for preparation.
    cities=terms(p['locations'])
    locations=[]
    if cities:locations.append(dict(location=cities[0]))
    if p['remote']:locations.append(dict(location='United States' if p['us_only'] else 'remote',workplace_types=['Remote']))
    fields=dict(limit=20,posted_within_days=max(1,math.ceil(p['fresh']/24)) if p['fresh'] else 30)
    if p['fulltime']:fields['employment_types']=['Full Time']
    if not p['senior']:
        fields['seniority_levels']=['No Prior Experience Required','Entry Level','Mid Level']
        fields['role_type']='Individual Contributor'
    if not p['stretch']:fields['max_years_experience']=p['maxYears']
    if p.get('simpleForms'):fields['application_form_ease']=['Simple']
    if p['exclude']:fields['exclude_company_names']=terms(p['exclude'])[:10]
    titles=rotate(terms(p['titles']),p.get('searchStart',0),5 if deep else 3)
    first=True
    for name in titles:
        for place in locations:
            if not first:time.sleep(.75)
            first=False
            text=read('search_jobs',fields|place|dict(search=name))
            items=list(parse(text,remote_us=place.get('location')=='United States'))
            if not items and re.search(r'(?i)Job ID|rate limit|too many requests',text):
                raise FetchError('HiringCafe search could not be read. Try again later.')
            yield from items
