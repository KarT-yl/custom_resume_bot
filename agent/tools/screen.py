"""List the required form questions and safety holds for saved jobs. Sends nothing.
    python -B screen.py 12 15 18     (Astra Apply job IDs; Ashby and Greenhouse)
"""
import sys,json,re,urllib.request,html
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'outputs'/'Astra Apply'))
import core,safeguards
def get(u,data=None):
    r=urllib.request.Request(u,data=data,headers={'User-Agent':'job-client','Content-Type':'application/json','apollographql-client-name':'frontend_non_user'})
    return json.load(urllib.request.urlopen(r,timeout=30))
Q="query ApiJobPosting($o:String!,$j:String!){jobPosting(organizationHostedJobsPageName:$o,jobPostingId:$j){title applicationForm{sections{fieldEntries{... on FormFieldEntry{isRequired field}}}}}}"
STD=re.compile(r'^(first name|last name|name|full name|email|phone( number)?|resume|resume/cv|linkedin.*|location)$',re.I)
for i in map(int,sys.argv[1:]):
    with core.conn() as db: j=core.read_job(db,i)
    u=j['url']
    try: safeguards.ensure_job(j)
    except ValueError: print(f'== {i} {j["company"]} HELD by safety check');continue
    out=[]
    try:
        if 'ashbyhq' in u:
            o,jid=u.split('ashbyhq.com/')[1].split('?')[0].split('/')[:2]
            d=get('https://jobs.ashbyhq.com/api/non-user-graphql?op=ApiJobPosting',json.dumps({'operationName':'ApiJobPosting','query':Q,'variables':{'o':o,'j':jid}}).encode())['data']['jobPosting']
            if not d: print(f'== {i} {j["company"]} CLOSED');continue
            for s in d['applicationForm']['sections']:
                for f in s['fieldEntries']:
                    x=f.get('field') or {}
                    t=x.get('title','')
                    if f.get('isRequired') and not STD.match(t.strip()): out.append((t[:170],x.get('type'),[v.get('label') for v in x.get('selectableValues') or []][:4]))
        else:
            m=re.search(r'greenhouse\.io/([^/]+)/jobs/(\d+)',u)
            if m: b,jid=m.groups()
            else: print(f'== {i} {j["company"]} OTHER {u}');continue
            for q in get(f'https://boards-api.greenhouse.io/v1/boards/{b}/jobs/{jid}?questions=true')['questions']:
                t=q['label']
                if q['required'] and not STD.match(t.strip()): out.append((t[:170],'',[v['label'] for f in q['fields'] for v in f.get('values',[])][:4]))
    except Exception as e: print(f'== {i} {j["company"]} ERR {e}');continue
    print(f'== {i} {j["company"]} | {j["title"][:45]}')
    for t,ty,v in out: print('  -',t,ty or '',v or '')
