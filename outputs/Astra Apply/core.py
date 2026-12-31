"""Crew Apply's local data model. A run belongs to this Windows user, never a cloud account."""
import contextlib, datetime as dt, hashlib, json, os, re, sqlite3, time, unicodedata
from pathlib import Path
import safeguards
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

ROOT = Path(__file__).resolve().parent
HOME = Path(os.getenv("ASTRA_DATA") or Path(os.environ.get("LOCALAPPDATA",Path.home()))/"AstraApply")
SKILL = Path(os.getenv("CODEX_HOME") or Path.home()/".codex")/"skills"/"resume-agent"
DB = HOME/"astra.sqlite3"
STAGES = ("new","saved","ready","attention","applying","uncertain","applied","interview","offer","rejected","closed","archived")
LOCKED = {"applying","uncertain","applied","interview","offer","rejected","closed"}
SETTINGS = dict(locations="Chicago",remote=True,us_only=True,
    titles="SAP, Solution Engineer, Forward Deployed Engineer, Business Analyst, Data Analyst, Business Intelligence, Transformation, Solution Consultant, Implementation, AI Analyst, Strategy Analyst, Product Analyst, Operations Analyst, Reporting Analyst, Solutions Consultant, Analytics, Technology Consultant, Business Systems, Business Process, AI Consultant, Sales Engineer, Solution Advisor, Project Analyst, Associate Consultant, Customer Success, Solutions Engineer, Data Quality, Data Operations, Value Advisor, Technical Consultant, Revenue Operations, Professional Services, Enterprise Applications, IT Analyst, Support Analyst, Application Analyst, Systems Analyst, AI Adoption, AI Enablement, AI Implementation, Process Analyst, ERP Analyst, Automation Analyst, Digital Transformation",
    exclude="Example Consulting", watch="",
    senior=False, fulltime=True, minSalary=0, maxYears=3, minScore=45, maxBatch=15,
    fresh=0, interval=0, boards="", includeRemoteUnknown=False, stretch=False, simpleForms=False,
    focus="", second="", okay="", backup="", fewer="", never="", sapAiOnly=False, entryEngineerMinPay=0)
PROFILE = dict(first="",last="",preferred="",email="",phone="",linkedin="",city="",state="",
    country="",address="",postal="",school="",degree="",graduation="",employer="",position="",
    authorized="",sponsorship="",relocate="",salary="",start="",travel="",portfolio="",answers={},experience=[],education=[],phoneType="")
if os.getenv("ASTRA_DATA"):
    PROFILE.update(first="Alex",last="Example",preferred="Alex",email="alex@example.test",
                   phone="2025550124",linkedin="https://example.test/alex",city="Chicago",state="Illinois",
                   country="United States",school="Example College",degree="BS",employer="Example Consulting",position="Analyst")
def now():return int(time.time())
def dump(x):return json.dumps(x,ensure_ascii=False,separators=(',',':'),sort_keys=True)
def digest(x):return hashlib.sha256((x if isinstance(x,bytes) else dump(x).encode())).hexdigest()
def words(s):return re.sub(r'[^a-z0-9]+',' ',unicodedata.normalize('NFKD',str(s)).lower()).strip()
def terms(s):return [x.strip() for x in re.split(r'[,\n]',s) if x.strip()]
def code(s):return re.sub('[^a-z0-9]+','',words(s))
def flat(s):return re.sub(r'\s+',' ',str(s or '')).strip()
def stamp(s):
    if not s:return 0
    try:
        if str(s).isdigit():
            v=int(s)
            return v//1000 if v>10000000000 else v
        a=dt.datetime.fromisoformat(str(s).replace('Z','+00:00'))
        return int((a if a.tzinfo else a.replace(tzinfo=dt.UTC)).timestamp())
    except (ValueError,OverflowError,TypeError):return 0

def clean_url(url):
    if not isinstance(url,str) or len(url)>3000 or re.search(r'[\s\\\x00-\x1f]',url):
        raise ValueError("Paste a full HTTPS posting link.")
    u=urlsplit(url)
    if (u.scheme!='https' or not u.hostname or not re.fullmatch(r'[a-zA-Z0-9.-]+',u.hostname)
        or '.' not in u.hostname or u.port not in (None,443) or u.username is not None or u.password is not None):
        raise ValueError("Use a public HTTPS job link without login details.")
    q=[(k,v) for k,v in parse_qsl(u.query,keep_blank_values=True) if not k.lower().startswith(('utm_','gh_src','trk','trackingid','refid','sourceid','fbclid','gclid'))]
    return urlunsplit(('https',u.hostname,u.path or '/',urlencode(q),''))
def title_short(t):
    t=re.sub(r'\s*\((?:(?:req|job)[# ]*)?\d{4,10}\)\s*$','',t,flags=re.I)
    t=re.sub(r'\s*\((?:remote|hybrid|on[- ]site)(?:\s*[-,|]\s*(?:US|USA|United States))?\)\s*$','',t,flags=re.I)
    return flat(re.split(r'\s+[-–|]\s+(?:SAP Next Gen|United States|USA\b|Remote\b|Hybrid\b|[A-Z][a-z]+,\s*[A-Z]{2}\b)',t,flags=re.I)[0]).strip()
def company_key(company):
    name=re.sub(r'\s+\([A-Z]{2,12}\)$','',company)
    return re.sub(r'(?: llc| llp| l l p| inc| ltd| corp| corporation| limited)+$','',words(name))
def core_title(title,company):
    pieces=re.split(r'\s+\|\s+',title)
    if len(pieces)>1 and company_key(pieces[-1])==company_key(company):title=' | '.join(pieces[:-1])
    return title_short(title)
def match(s,keywords):
    padded=' '+words(s)+' '
    return [w for w in keywords if ' '+words(w)+' ' in padded]
def target_titles(title,p):
    """Target titles found in a posting title. Forward Deployed Engineer also covers 'Forward Deployed Software Engineer'."""
    targets=terms(p['titles']);hits=match(title,targets)
    if match(title,['forward deployed']) and match(title,['engineer','engineers']):
        hits+=[t for t in targets if words(t)=='forward deployed engineer' and t not in hits]
    return hits
# Vocabulary grounded in the saved master, ordered in the skills paragraph by posting relevance.
SKILLS={
'SAP S/4HANA':['s4hana','s/4hana','s/4 hana'],'SAP OTC/SD':['order to cash','otc','sap sd','o2c'],
'SAP EWM':['ewm'],'SAP Signavio':['signavio'],'SAP Fiori':['fiori'],'SAP Activate':['sap activate'],
'SAP Autonomous ERP':['autonomous erp'],'SAP Business AI':['sap business ai','business ai'],
'SAP Joule':['joule'],'SAP Joule Studio':['joule studio'],'SQL':['sql','structured query language'],
'Python':['python'],'Power BI':['power bi','powerbi'],'Tableau':['tableau'],'Excel':['excel'],
'ETL':['etl','data pipelines'],'APIs':['api','apis'],'ServiceNow':['servicenow'],'data validation':['data quality','validate data','data validation','data integrity'],
'process mapping':['process mapping','business processes','process improvement','process analysis'],
'KPI reporting':['kpi','kpis','performance metrics','metrics'],'dashboard development':['dashboard','dashboards','data visualization'],
'forecasting':['forecasting'],'sentiment analysis':['sentiment analysis'],'generative AI':['genai','generative ai','gen ai'],
'agentic AI':['agentic ai','ai agents','ai agent','autonomous agents'],'LLMs':['llm','llms','large language models'],
'Microsoft 365 Copilot':['copilot'],'Copilot Studio':['copilot studio'],'ChatGPT':['chatgpt'],'Claude':['claude'],
'GenWizard':['genwizard'],'AI workflow automation':['ai automation','ai workflow automation','automating workflows','workflow automation'],'prompt engineering':['prompt engineering','prompting'],
'agent evaluation':['agent evaluation','ai evaluation'],'regression testing':['regression testing','regression tests'],
'React':['react'],'JavaScript':['javascript'],'HTML':['html'],'CSS':['css']}
def skill_hits(j):
    body=' '+words(j['title']+' '+requirements(j))+' '
    return [k for k,v in SKILLS.items() if any(' '+words(a)+' ' in body for a in v)]
def requirements(j):
    s=j.get('description','')
    return re.split(r'(?i)\n(?:As a leader in enterprise applications|Equal employment opportunity|Our commitment to diversity|We are an equal opportunity)',s)[0]
def gaps(j):
    candidates=['marketing analytics','Google Analytics','Adobe Analytics','AWS','Azure','GCP','Microsoft Fabric','OneLake','Power Automate','Power Apps','Alteryx','Visio','NetSuite','Jira','Confluence','SAP BTP','SAP Analytics Cloud','Snowflake','dbt','Airflow','Databricks','Looker','Salesforce','Workday','PMP','CPA','ABAP','SuccessFactors','Guidewire','Kubernetes','German','Java','security clearance']
    return match(requirements(j),candidates)[:10]
def years_required(s):
    # Use the lower end of a range, keep alternative degree routes together,
    # and avoid counting company history and benefits as required experience.
    pat=re.compile(r"\b(\d{1,2})\s*(?:\+|(?:-|to|–|—)\s*\d+\s*\+?)?\s*(?:years?|yrs?)\b",re.I)
    required=[]
    number_names='zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty'.split()
    s=re.sub(r'\b(?:one|two|three|four|five|six|seven|eight|nine|ten)\s+\((\d+\+?)\)\s+(?=years?\b)',r'\1 ',s,flags=re.I)
    s=re.sub(r'\b(?:or more|or greater)\s+(?=years?\b)','',s,flags=re.I)
    s=re.sub(r'\b('+'|'.join(number_names)+r')(?=\s*(?:\+\s*)?(?:years?|yrs?)\b)',lambda m:str(number_names.index(m[1].lower())),s,flags=re.I)
    for line in re.split(r'\n|(?<=[.!?])\s+',s):
        years=[]
        if re.search(r'(?i)\b(?:average of|our team has|combined total of|we are an established|with a combined)\b',line):continue
        if re.search(r'(?i)\bbachelor.{0,70}years?.{0,45}or (?:a )?high school',line):
            line=re.split(r'(?i)\bor (?:a )?high school',line)[0]
        for m in pat.finditer(line):
            after=re.sub(r"^[’']s\s+","",line[m.end():m.end()+125]).lstrip(" ’'").lower()
            before=line[max(0,m.start()-45):m.start()].lower()
            if int(m[1])>=25 or re.search(r'(?:for (?:over )?|last |past )$',before):continue
            if re.search(r'^(?:ago|anniversary|of (?:service|employment)|with (?:us|our)|old)\b',after):continue
            if re.search(r'^(?:(?:of |in |as |working |leading |managing |supporting |developing |implementing |using |building |delivering |designing |selling |driving |providing )|\w+(?:[ /-]+\w+){0,9}\s+experience\b|experience\b)',after) or re.search(r'(?:at least|minimum(?: of)?|experience[: ]+)\s*$',before):
                years.append(int(m[1]))
        if years:required.append(max(years))
    return max(required,default=None)
def remote_limit(j,p):
    if j.get('mode')!='Remote' or match(j.get('location',''),terms(p['locations'])):return False
    body=j.get('description','')
    if re.search(r'\b(?:east|west) coast only\b',j['title'],re.I) and match(p['locations'],['Chicago','Evanston','Oak Park','Naperville']):return True
    if p['us_only'] and re.search(r'(?i)(?:only open to|only available to|must (?:be|have)|applicants must)[^.\n]{0,85}(?:work authorization in|authorized to work in|resident of|based in|located in) (?:Mexico|Canada|India|UK|United Kingdom|Germany|France|Brazil|Australia)\b',body):return True
    m=re.search(r'(?im)^(?:eligible locations?|must (?:currently )?(?:reside|live|be based) in|candidates must (?:reside|live|be based) in)\s*:?\s*([^\n;]{5,180})',body)
    if not m:return False
    limits=m[1]
    if match(limits,terms(p['locations'])) or re.search(r'\b(?:USA?|United States|anywhere|nationwide|worldwide)\b',limits,re.I):return False
    if re.search(r'\b(?:metro area|within \d+ miles|greater .+ area|commuting distance|hybrid)\b',limits,re.I):return True
    return False
def senior_role(j):
    return bool(re.search(r'\b(?:sr|senior|principal|head of|vp|director|chief|staff|lead|manager|distinguished|architect|iii|iv)\b',j['title'],re.I) or 'senior' in (j.get('level') or '').lower())
# Job-type priorities: points added to the score for a matching title.
TIERS=(('focus',20,'Top priority'),('second',15,'High priority'),('okay',6,'Also wanted'),('backup',-4,'Backup role'),('fewer',-12,'Fewer of these'))
ENGINEER_TITLES=('solutions engineer','solution engineer','sales engineer','solutions consultant','solution consultant','presales','pre sales')
def tier(title,p):
    for key,points,label in TIERS:
        if match(title,terms(p[key])):return points,label
    return 0,''
def ruled_out(j,p):
    """Why the saved preferences reject this role, or '' if they do not."""
    title=j['title']
    if match(title,terms(p['never'])):return 'Role type you do not want'
    ai=r'(?i)\b(?:AI|agentic|Joule)\b'
    if (p['sapAiOnly'] and re.search(r'(?i)\b(?:SAP|ERP|S/4 ?HANA)\b',title) and not re.search(ai,title)
            and not re.search(r'(?i)\b(?:Joule|agentic|SAP Business AI|SAP AI)\b',requirements(j))):return 'SAP or ERP role without SAP AI'
    floor=p['entryEngineerMinPay']
    if floor and match(title,ENGINEER_TITLES):
        if senior_role(j) or (years_required(requirements(j)) or 0)>2:return 'Solutions engineering above entry level'
        low,high=j.get('pay_min') or 0,j.get('pay_max') or 0
        if high and ((low or high)+high)/2<floor:return 'Solutions engineering below your pay floor'
    return ''
def unrelated(j,p):
    if ruled_out(j,p):return True
    hits=target_titles(j['title'],p)
    if not hits:return True
    return all(words(x)=='sap' for x in hits) and bool(re.search(r'\b(recruiter|recruitment|talent acquisition|internship|account executive|cdl|truck driver|drivers?|substance abuse)\b',j['title'],re.I))
REFUSES=re.compile(r"\b(?:cannot|unable to|not|\w+n['’]t|cant|dont|wont|no|without)\b(?! (?:\w+ )?(?:restrictions?|limits?|limitations?|deadline|cap)\b)(?:(?!\b(?:we|but|every)\b).){0,55}?\bsponsor(?:s|ing|ship)?\b|\bsponsorship\b.{0,25}?\b(?:not(?! (?:limited|restricted|only|just)\b)|unavailable|\w+n['’]t|cant|dont|wont)\b",re.I)
VISA=re.compile(r"\b(?:visas?|immigration|h-?1b|work authori[sz]ation|employment|candidates?|applicants?|individuals|this (?:role|position|job)|eligible|available|offer|provide|without (?:\w+ ){0,3}sponsorship)\b",re.I)
def no_sponsorship(body):
    """A refusal to sponsor a work visa, not an executive, fiscal or event sponsor."""
    for line in re.split(r'[.;!?]\s+|\n',body):
        if 'sponsor' not in line.lower() or re.search(r'(?i)\b(?:every|all) (?:role|candidate|position|applicant)s?\b',line) and re.search(r'(?i)\bwe (?:do |can |are able to )?sponsor\b',body):continue
        line=re.sub(r'(?i)\b(?:executive|c-suite|c-level|board-level|project|program|fiscal|event|leadership|corporate)[ -]sponsor\w*|(?:\bnot|\b\w+n[\x27\u2019]t) discriminate\b|\bsponsor\w* (?:for|of) (?:an? |any )?(?:export|security)\b','',line)
        if REFUSES.search(line) and (VISA.search(line) or len(line.split())<=8):return True
    return False
def score(j,p,profile):
    title=j['title']; body=j.get('description',''); loc=j.get('location','')
    good=target_titles(title,p)
    hs=skill_hits(j)
    near=bool(match(loc,terms(p['locations'])))
    remote=j.get('mode')=='Remote'
    unknown=not j.get('country') and not near
    years=years_required(requirements(j))
    senior=senior_role(j)
    banned=bool(match(j['company'],terms(p['exclude'])))
    watch=bool(match(j['company'],terms(p['watch'])))
    codes=safeguards.job_codes(j)
    flags=[safeguards.LABELS[k] for k in codes];why=[]
    points=3
    if good:points+=19;why.append('Target role')
    if near or (p['remote'] and remote):points+=18;why.append('Local' if near else 'Remote')
    else:flags.append('Outside preferred area')
    if near and terms(p['locations']) and match(loc,terms(p['locations'])[:1]):points+=8;why.append('Preferred location')
    extra,label=tier(title,p);points+=extra
    if extra>0:why.append(label)
    elif extra<0:flags.append(label)
    if ruled_out(j,p):flags.append(ruled_out(j,p))
    if unknown:flags.append('Check work location')
    if remote_limit(j,p):flags.append('Location restriction in posting')
    if remote and not near and j.get('country')=='US' and loc and not re.search(r'(?im)^location\s*:\s*remote\s*$',body) and not re.search(r'(?i)\b(?:USA?|united states|worldwide|north america|Illinois|IL)\b',loc):
        flags.append('Check remote restrictions')
    if j.get('summary_only'):flags.append('Summary only')
    if re.search(r'(?i)\b(?:travel (?:up to )?(?:[5-9][0-9]|100)\s*%|(?:[5-9][0-9]|100)\s*% (?:or more )?travel)(?!\w)',body):flags.append('Frequent travel')
    if j.get('needs_copy'):flags.append('Description needed')
    if unrelated(j,p):flags.append('Outside target roles')
    if re.search(r'\bSAP\b|S/4HANA|Signavio',title+' '+j['company'],re.I):points+=12;why.append('SAP background')
    if re.search(r'analyst|consultant|advisor|implementation|analytics|business intelligence|engineer',title,re.I):points+=7
    if watch:points+=5;why.append('Watchlist')
    if not senior:points+=5
    else:flags.append('Senior title')
    if years is not None:
        if years>p['maxYears']:flags.append(f'{years}+ years requested');points-=min(23,(years-p['maxYears'])*5)
        else:points+=5
    if senior and not p['senior']:points-=16
    if banned:flags.append('Excluded employer')
    if j.get('pay_max') and p['minSalary']>j['pay_max']:flags.append('Below salary floor')
    if no_sponsorship(body):
        flags.append('Sponsorship unavailable')
    if profile['sponsorship']=='Yes' and 'Sponsorship unavailable' in flags:points-=35
    if j.get('posted') and 0<=now()-j['posted']<259200:points+=4;why.append('Under 72 hours')
    missing=gaps(j)
    if missing:points-=min(len(missing)*3,12)
    if 'marketing analytics' in missing:points-=6
    if re.search(r'\b(sap|s/4hana|signavio|transformation)\b',title,re.I):points+=6
    if not re.search('analyst|consultant|advisor|business intelligence|engineer',title,re.I) and re.search('partner|developer|specialist|account executive',title,re.I):points-=6
    if j.get('posted') and now()-j['posted']>90*86400:points-=12;flags.append('Posted over 90 days ago')
    if re.search(r'(?i)(?:must (?:be|reside)|only (?:available|open)|required to live)[^\n.]{0,65}(?:states?|within|based|located|commut|region)',body) and remote and 'Check remote restrictions' not in flags:flags.append('Check remote restrictions')
    if re.search(r'(?i)\b(?:U\.?S\.? citizen(?:ship)?|security clearance)\b',body):flags.append('Check citizenship or clearance')
    if j.get('level')=='Entry Level':points+=6;why.append('Entry level')
    points+=min(21,len(hs)*3)
    return dict(safety=codes,score=max(0,min(99,points)),skills=hs,years=years,flags=flags,why=why,gaps=missing)
@contextlib.contextmanager
def conn(write=False):
    HOME.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(DB,timeout=20)
    db.row_factory=sqlite3.Row
    db.execute('pragma foreign_keys=ON')
    try:
        if write:db.execute('begin immediate')
        yield db
        db.commit()
    except BaseException:
        db.rollback();raise
    finally:db.close()
def init():
    with conn() as db:
        db.execute('pragma journal_mode=WAL')
        db.executescript("""
        CREATE TABLE IF NOT EXISTS config(k TEXT PRIMARY KEY, v TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY, identity TEXT UNIQUE, fingerprint TEXT,
            data TEXT NOT NULL, stage TEXT DEFAULT 'new', saved INTEGER DEFAULT 0, created INTEGER, seen INTEGER,
            note TEXT DEFAULT '', issue TEXT DEFAULT '', verified INTEGER DEFAULT 0);
        CREATE INDEX IF NOT EXISTS job_fingerprint ON jobs(fingerprint);
        CREATE TABLE IF NOT EXISTS aliases(alias TEXT PRIMARY KEY,job INTEGER REFERENCES jobs);
        CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, ts INTEGER,job INTEGER REFERENCES jobs,
           kind TEXT, summary TEXT, detail TEXT);
        CREATE TABLE IF NOT EXISTS files(id INTEGER PRIMARY KEY, job INTEGER REFERENCES jobs,ts INTEGER,kind TEXT,
            path TEXT UNIQUE,sha TEXT, batch TEXT, description TEXT);
        CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY,kind TEXT,ts INTEGER,updated INTEGER, status TEXT,
            current INTEGER,total INTEGER, info TEXT, payload TEXT, result TEXT);
        CREATE TABLE IF NOT EXISTS sources(name TEXT PRIMARY KEY,ts INTEGER, count INTEGER, issue TEXT);
        CREATE TABLE IF NOT EXISTS mail(id TEXT PRIMARY KEY,ts INTEGER,job INTEGER REFERENCES jobs,subject TEXT,
            sender TEXT,category TEXT, snippet TEXT, reviewed INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS attempts(id INTEGER PRIMARY KEY,job INTEGER REFERENCES jobs,ts INTEGER,
            batch TEXT, status TEXT, snapshot TEXT, evidence TEXT DEFAULT '', detail TEXT DEFAULT '');
        CREATE UNIQUE INDEX IF NOT EXISTS submitted_once ON attempts(job) WHERE status IN ('sending','uncertain','confirmed');
        CREATE TABLE IF NOT EXISTS people(id INTEGER PRIMARY KEY, slug TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
            headline TEXT DEFAULT '', company TEXT DEFAULT '', position TEXT DEFAULT '', location TEXT DEFAULT '',
            connected TEXT DEFAULT '', school INTEGER DEFAULT 0, coworker INTEGER DEFAULT 0,
            chatted INTEGER DEFAULT 0, updated INTEGER);
        CREATE TABLE IF NOT EXISTS asks(id INTEGER PRIMARY KEY, person INTEGER REFERENCES people,
            job INTEGER REFERENCES jobs, company TEXT, role TEXT, asked INTEGER, status TEXT DEFAULT 'asked',
            note TEXT DEFAULT '', UNIQUE(person,job));
        """)
    with conn(True) as db:
        # Saved settings hide new default titles. Add these two once, so removing them later is respected.
        if not get(db,'engineerTitles'):
            saved=get(db,'settings',{})
            if 'titles' in saved:
                have={words(t) for t in terms(saved['titles'])}
                new=[t for t in ('Solution Engineer','Forward Deployed Engineer') if words(t) not in have]
                first,*rest=terms(saved['titles']) or ['']
                put(db,'settings',saved|dict(titles=', '.join(t for t in [first,*new,*rest] if t)))
            put(db,'engineerTitles',1)
        if get(db,'rankingVersion')!=9 or get(db,'guardVersion')!=safeguards.VERSION:
            reindex(db)
            put(db,'rankingVersion',9)
            put(db,'guardVersion',safeguards.VERSION)
def reindex(db):
    prefs=preferences(db);person=profile(db)
    for r in db.execute('select id,data from jobs').fetchall():
        j=json.loads(r['data'])
        if not db.execute("select 1 from files where job=? limit 1",(r['id'],)).fetchone() and db.execute('select stage from jobs where id=?',(r['id'],)).fetchone()[0] not in LOCKED:
            j['role']=core_title(j['title'],j['company'])
        j.update(score(j,prefs,person))
        db.execute("update jobs set data=? where id=?",(dump(j),r['id']))
def get(db,key,default=None):
    row=db.execute("SELECT v FROM config WHERE k=?",(key,)).fetchone()
    return json.loads(row[0]) if row else default
def put(db,key,val):db.execute("INSERT OR REPLACE INTO config VALUES (?,?)",(key,dump(val)))
def preferences(db):return SETTINGS | get(db,'settings',{})
def profile(db):return PROFILE | get(db,'profile',{})
def config_update(key,data):
    if key not in ('profile','settings') or type(data)!=dict:raise ValueError('Invalid preferences.')
    with conn(True) as db:
        existing=profile(db) if key=='profile' else preferences(db)
        for k,v in data.items():
            if k not in existing or type(v) is not type(existing[k]):raise ValueError(f'Invalid field {k}')
            if isinstance(v,str):
                if len(v)>5000:raise ValueError('Please shorten the value.')
                v=v.strip()
            if k in ['sponsorship','authorized','relocate'] and v not in ['Yes','No','']:raise ValueError('Choose Yes, No or leave blank.')
            if k in ('experience','education'):
                from history_fields import validate
                v=validate(k,v)
            if k=='phoneType' and v not in ('','Mobile','Home','Work'):raise ValueError('Check your phone type.')
            if k=='answers' and (len(v)>200 or any(not isinstance(a,str) or not q.strip() or len(q)>600 or len(a)>2500 for q,a in v.items())):raise ValueError('Check your saved answers.')
            if type(v)==int and not 0<=v<={'maxBatch':100,'maxYears':50,'interval':168,'fresh':8760,'minScore':99}.get(k,10000000):raise ValueError(f'Invalid value for {k}')
            if k=='maxBatch' and not v:raise ValueError('Set a positive batch size.')
            existing[k]=v
        put(db,key,existing)
        reindex(db)
        event(db,None,'settings','Search preferences saved' if key=='settings' else 'Application profile saved')
def event(db,job,kind,summary,detail=''):
    db.execute('insert into events(ts,job,kind,summary,detail) values (?,?,?,?,?)',(now(),job,kind,summary,detail))
def read_job(db,idx):
    r=db.execute('select * from jobs where id=?',(idx,)).fetchone()
    if not r:raise ValueError('No such job.')
    return unpack(r)
def unpack(r):
    x=dict(r);j=json.loads(x.pop('data'));return j|x
def same_area(a,b,p):
    if a.get('mode')==b.get('mode')=='Remote' and a.get('country')==b.get('country'):return True
    cities=terms(p['locations'])
    return bool(set(match(a.get('location',''),cities)) & set(match(b.get('location',''),cities))) and a.get('country')==b.get('country')
def consolidate(db,primary,secondary):
    """Preserve prior records, changing aliases only for an unused, verified duplicate."""
    a,b=read_job(db,primary),read_job(db,secondary)
    if primary==secondary or b['stage']!='new' or b['saved'] or b['note'] or b.get('binding') or a['stage'] in LOCKED:raise ValueError('Job already in use.')
    if a['title']!=b['title'] or not same_area(a,b,preferences(db)):raise ValueError('Different openings.')
    employer,alias=company_key(a['company']),company_key(b['company'])
    if employer!=alias:
        # Some aggregators shorten the employer name. Require the same full text on an official board.
        if not (a.get('binding') and b['source']=='HiringCafe' and len(alias)>=6 and employer.startswith(alias+' ')
                and len(words(a['description']))>700 and words(a['description'])==words(b['description'])):
            raise ValueError('Different openings.')
    if a.get('ref') and b.get('ref') and a['ref']!=b['ref']:raise ValueError('Distinct requisitions.')
    left,right=[set(words(x['description']).split()) for x in (a,b)]
    if min(len(left),len(right))<35 or len(left & right)<.94*min(len(left),len(right)):raise ValueError('Verify different job descriptions.')
    if files_for(db,secondary) or get(db,'answers:'+str(secondary)) or db.execute('select 1 from mail where job=?',(secondary,)).fetchone():raise ValueError('Secondary job has history.')
    db.execute('update aliases set job=? where job=?',(primary,secondary))
    data=json.loads(db.execute('select data from jobs where id=?',(primary,)).fetchone()[0])
    data['sources']=sorted(set(a['sources']+b['sources']))
    db.execute('update jobs set data=? where id=?',(dump(data),primary))
    stage(db,secondary,'archived','Verified duplicate of #'+str(primary))
def posting_text(value):
    """Ignore only presentation changes between feeds. Keep punctuation and numbers."""
    return flat((value or '').replace('•',' ').replace(r'\[','[').replace(r'\]',']'))

def write_job(db,j,source=None):
    j=dict(j)
    for f in ('company','title','location','description'):
        if not isinstance(j.get(f,''),str):raise ValueError('Invalid text.')
    if safeguards.blocked(safeguards.scan(' '.join(j.get(x,'') for x in ('company','title','location','ref') if isinstance(j.get(x),str)))):
        raise ValueError('Security review needed. Unsafe job metadata was excluded.')
    j['company']=flat(j.get('company'))[:140];j['title']=flat(j.get('title'))[:240]
    if not j['company'] or not j['title']:raise ValueError('A company and job title are required.')
    j['description']=j.get('description','').strip()[:65000]
    if j.get('url'):
        original_url=j['url']
        j['url']=clean_url(original_url)
        if (j.get('source'),urlsplit(j['url']).hostname) in [('Himalayas','himalayas.app'),('HiringCafe','hiringcafe.com')]:
            j['aliases']=[*j.get('aliases',[]),j['url']]
            j['url']=original_url
    if j.get('apply'):j['apply']=clean_url(j['apply'])
    j['role']=core_title(j['title'],j['company'])
    incoming_source=source or j.get('source','Manual')
    j['source']=source or j.get('source','Manual')
    j['location']=flat(j.get('location'))[:1800]
    j['posted']=stamp(j.get('posted'))
    if j.get('expires') and j['expires']<now():raise ValueError('Listing has expired.')
    key=j.pop('key',None) or j.get('url') or 'manual:'+digest((j['company'],j['title'],j['location']))
    fp=digest((code(j['company']),code(j['role']),code(j['location'])))
    aliases=list(dict.fromkeys(x for x in [key,j.get('url'),j.get('apply'),*(j.pop('aliases',[]) or [])] if x))
    found=db.execute('select job from aliases where alias in ('+','.join('?' for _ in aliases)+')',aliases).fetchall()
    ids={x[0] for x in found}
    if len(ids)>1:raise ValueError("Conflicting job identities. Check for duplicates.")
    idx=next(iter(ids),None)
    if not idx:
        similar=db.execute("select * from jobs where fingerprint=? or (json_extract(data,'$.company')=? and json_extract(data,'$.role')=?)",(fp,j['company'],j['role'])).fetchall()
        for item in similar:
            old=unpack(item)
            if item['fingerprint']!=fp and not same_area(old,j,preferences(db)):continue
            if old.get('ref') and j.get('ref') and old['ref']!=j['ref']:continue
            if old['stage']=='archived' and old['issue'].startswith('Verified duplicate of #'):continue
            if (j.get('ref') and old.get('ref')==j.get('ref')) or (old['source']!=j['source'] and (old['source'] in ['Manual','Himalayas','Jobicy','Remotive','HiringCafe','Indeed','LinkedIn','Imported'] or j['source'] in ['Manual','Himalayas','Jobicy','Remotive','HiringCafe','Indeed','LinkedIn','Imported'])):
                idx=item['id'];break
    is_new=idx is None
    if not is_new:
        row=db.execute('select data,stage from jobs where id=?',(idx,)).fetchone()
        old=json.loads(row[0])
        authoritative=old.get('binding') or old.get('source')=='Employer'
        secondary=not j.get('binding') and j.get('source')!='Employer'
        if row[1] in LOCKED or (j.get('summary_only') and old.get('description') and not old.get('summary_only')) or (old.get('description') and not j.get('description')) or (authoritative and secondary):
            j=old
        else:
            if j.get('description'):
                old.pop('needs_copy',None)
                if old.get('description') and posting_text(j['description'])==posting_text(old['description']):
                    j['description']=old['description']
            if j.get('source')!='HiringCafe':
                old.pop('summary_only',None)
                old.pop('posting_id',None)
            if j.get('binding') or j.get('source')=='Employer':
                for absent in ('expires','pay_min','pay_max','type','level','questions','ref'):
                    if absent not in j:old.pop(absent,None)
            j=old|j
        j['sources']=sorted(set(old.get('sources',[old['source']])+[incoming_source]))
    else:j['sources']=[j['source']]
    j.update(score(j,preferences(db),profile(db)))
    if is_new:
        idx=db.execute('insert into jobs(identity,fingerprint,data,created,seen) values(?,?,?,?,?)',(key,fp,dump(j),now(),now())).lastrowid
    else:
        fp=digest((code(j['company']),code(j['role']),code(j['location'])))
        db.execute('update jobs set data=?,seen=?,fingerprint=? where id=?',(dump(j),now(),fp,idx))
    db.executemany('insert or ignore into aliases values(?,?)',[(a,idx) for a in aliases])
    return idx,is_new
def stage(db,idx,new,reason=''):
    old=read_job(db,idx)
    if new not in STAGES:raise ValueError('Unknown stage')
    db.execute('update jobs set stage=?,issue=? where id=?',(new,reason,idx))
    event(db,idx,'stage',old['company']+' · '+new,reason or old['role'])
def action(idx,op,value=None):
    with conn(True) as db:
        j=read_job(db,idx)
        if op=='save':
            db.execute('update jobs set saved=? where id=?',(int(not j['saved']),idx))
            if j['stage'] in ('new','saved'):stage(db,idx,'new' if j['saved'] else 'saved')
        elif op=='note':db.execute('update jobs set note=? where id=?',(str(value or '')[:6000],idx))
        elif op=='stage':
            if j['stage']=='applying':raise ValueError('Application in progress.')
            if value=='archived' and j['stage'] not in LOCKED:stage(db,idx,value)
            elif value=='new' and j['stage'] in ['attention','archived']:stage(db,idx,'saved' if j['saved'] else 'new')
            elif value in ('interview','offer','closed','rejected') and j['stage'] in ('applied','interview','offer','rejected','closed'):stage(db,idx,value)
            else:raise ValueError('That change needs a verified application record.')
        elif op=='manual':
            if j['stage'] in LOCKED-{'uncertain'}:raise ValueError('Already recorded.')
            if not isinstance(value,str) or len(value.strip())<5:raise ValueError('Add your confirmation reference or evidence.')
            if j['stage']=='uncertain':
                db.execute("update attempts set status='confirmed',detail=? where job=? and status='uncertain'",(value[:800],idx))
            else:db.execute("insert into attempts(job,ts,batch,status,snapshot,detail) values(?,?,?,'confirmed',?,?)",(idx,now(),'external',dump({'title':j['title'],'source':'user report'}),value[:800]))
            stage(db,idx,'applied','Confirmed manually')
        else:raise ValueError('Unknown action')
        return read_job(db,idx)
def files_for(db,idx=None):
    return [dict(r) for r in db.execute("select id,job,ts,kind,path,sha,batch from files "+("where job=? " if idx else "")+"order by id desc", (idx,) if idx else ())]
def location_ok(j,p):
    if match(j['location'],terms(p['locations'])):return not p['us_only'] or j.get('country','') in ('','US','Worldwide')
    if not p['remote'] or j.get('mode')!='Remote':return False
    return not p['us_only'] or j.get('country') in ('US','Worldwide') or (not j.get('country') and p['includeRemoteUnknown'])
def qualifies(j,p):
    if safeguards.blocked(j.get('safety')):return False
    if match(j['company'],terms(p['exclude'])) or unrelated(j,p):return False
    if not location_ok(j,p):return False
    if not p['senior'] and senior_role(j):return False
    if remote_limit(j,p):return False
    if not p.get('stretch') and (j.get('years') or 0)>p['maxYears']:return False
    # 'Contract Data Analyst' marked full time may analyze contracts. A trailing '(Contract)' is still a contract job.
    title=re.sub(r'(?i)^contract (?=\w)','',j['title']) if re.fullmatch(r'(?i)full.?time',j.get('type','').strip()) and not re.search(r'(?i)\b(?:months?|weeks?|days?|engagement|assignment|fixed.term|interim)\b',j['title']) else j['title']
    if p['fulltime'] and re.search(r'\b(intern|internship|part.?time|temporary|contractor|contract|apprentice)\b',j.get('type','')+' '+title,re.I):return False
    if (j.get('posted') or 0)>now()+86400:return False
    if p['fresh'] and (not j.get('posted') or now()-j['posted']>p['fresh']*3600):return False
    if j.get('posted') and now()-j['posted']>max(p['fresh'],24*180)*3600:return False
    if j.get('pay_max') and j['pay_max']<p['minSalary']:return False
    return True
