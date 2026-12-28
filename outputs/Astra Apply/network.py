"""Public job posting reads. No browser cookies, private network, or opaque cross-site redirects."""
import gzip, http.client, io, ipaddress, json, re, socket, ssl, threading, time
from urllib.parse import urlsplit, urljoin
from core import clean_url
from pathlib import Path

class FetchError(ValueError):
    def __init__(self,message,status=0):super().__init__(message);self.status=status
def allowed_ip(ip):
    try:
        a=ipaddress.ip_address(ip)
        return a.is_global and not a.is_multicast and not a.is_loopback and not a.is_link_local and not a.is_reserved
    except ValueError:return False
def addresses(host):
    if host.endswith(('.internal','.localhost','.local','.home','.lan','.test','.invalid','.localdomain','.onion')):raise FetchError('Private link refused.')
    try:all_ips=list(dict.fromkeys(s[4][0] for s in socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)))
    except OSError as e:raise FetchError('Could not resolve '+host) from e
    if not all_ips or not all(map(allowed_ip,all_ips)):raise FetchError('Only public job pages are allowed.')
    return all_ips
def restricted(h):
    return any(h==x or h.endswith('.'+x) for x in ('indeed.com','linkedin.com','hiring.cafe','hiringcafe.com','glassdoor.com','ziprecruiter.com'))
TLS=ssl.create_default_context()
HC_ENDPOINT='https://hiringcafe.com/api/mcp'
def fetch(url, *, workday_search=None, cafe_read=None, maxbytes=35000000, timeout=23, hops=4, accept='application/json'):
    u=urlsplit(clean_url(url))
    h=u.hostname
    if cafe_read is not None:
        if url!=HC_ENDPOINT or not isinstance(cafe_read,tuple) or len(cafe_read)!=2:raise FetchError('Unknown public search request.')
        name,params=cafe_read
        fields={'get_job_details':{'job_id'},'search_jobs':{'search','location','workplace_types','role_type','employment_types','seniority_levels','max_years_experience','posted_within_days','limit','exclude_company_names','application_form_ease'}}
        if name not in fields or not isinstance(params,dict) or set(params)-fields[name]:raise FetchError('Unsupported public job search filter.')
        if name=='get_job_details' and not re.fullmatch(r'[a-zA-Z0-9_-]{4,100}',str(params.get('job_id',''))):raise FetchError('Invalid HiringCafe job ID.')
        accept='application/json, text/event-stream'
    elif restricted(h):raise FetchError('Paste this listing’s description or its employer link. This source opens in your browser.')
    if workday_search is not None and not (h.endswith('.myworkdayjobs.com') and re.fullmatch(r'/wday/cxs/[\w.-]+/[\w.-]+/jobs',u.path)):
        raise FetchError('Only a Workday listing search can use a request body.')
    ips=addresses(h)
    c=http.client.HTTPSConnection(h,443,timeout=timeout,context=TLS)
    # Pin the resolved public address while retaining hostname and certificate checks.
    def connect(addr,t,source_address=None):
        for ip in ips[:3]:
            try:return socket.create_connection((ip,443),timeout=t,source_address=source_address)
            except OSError as exc:err=exc
        raise err
    c._create_connection=connect
    hdr={'User-Agent':'AstraApply/1.0 (personal job search)','Accept':accept,'Accept-Encoding':'gzip','Connection':'close'}
    body=None
    if cafe_read is not None:
        body=json.dumps(dict(jsonrpc='2.0',id=1,method='tools/call',params=dict(name=name,arguments=params))).encode()
        hdr['Content-Type']='application/json'
    if workday_search is not None:
        body=json.dumps(workday_search).encode()
        hdr['Content-Type']='application/json'
    try:
        c.request('GET' if body is None else 'POST',u.path+('?'+u.query if u.query else ''),body,headers=hdr)
        r=c.getresponse()
        if r.status in (301,302,303,307,308) and hops and body is None:
            redirect=clean_url(urljoin(url,r.getheader('Location') or ''))
            if accept in ('application/json','application/xml') and urlsplit(redirect).hostname!=h:raise FetchError('Unexpected board redirect.')
            return fetch(redirect,maxbytes=maxbytes,timeout=timeout,hops=hops-1,accept=accept)
        if r.status!=200:raise FetchError(f'{h} returned HTTP {r.status}',r.status)
        data=r.read(maxbytes+1)
        if len(data)>maxbytes:raise FetchError('Feed exceeds the local size limit.')
        if r.getheader('Content-Encoding')=='gzip':
            with gzip.GzipFile(fileobj=io.BytesIO(data)) as z:data=z.read(maxbytes+1)
            if len(data)>maxbytes:raise FetchError('Please choose a smaller feed.')
        return data.decode('utf-8-sig','replace')
    except (OSError,http.client.HTTPException) as e:raise FetchError(f'{h} did not respond ({type(e).__name__}).') from e
    finally:c.close()
def api(url,**kwargs):
    for attempt in (1,2):
        try:return json.loads(fetch(url,**kwargs))
        except json.JSONDecodeError as e:raise FetchError('The job site returned an unreadable response.') from e
        except FetchError as e:
            if attempt==2 or e.status not in (0,502,503,504):raise
            time.sleep(.6)
