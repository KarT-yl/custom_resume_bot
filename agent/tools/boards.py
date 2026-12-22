"""Pull and screen postings from employers' public Ashby, Greenhouse and Lever boards. Sends nothing.
    python -B boards.py                  search the company list below
    python -B boards.py slug slug ...    search these companies (names found on LinkedIn)
    python -B boards.py pick 0,4,7       write those results for: cli.py add --json FILE
"""
import os, tempfile
from pathlib import Path
import json, re, sys, sqlite3, urllib.request, html
from concurrent.futures import ThreadPoolExecutor
sys.stdout.reconfigure(encoding='utf-8')

# Replace with the employers you follow, or pass board slugs on the command line.
NAMES = """figma cloudflare verkada mongodb ramp""".split()

OUT = Path(tempfile.gettempdir()) / 'crew-apply'
OUT.mkdir(exist_ok=True)
if sys.argv[1:2] == ['pick']:
    found = json.load(open(OUT / 'keep.json', encoding='utf-8'))
    rows = [dict(company=k['co'], title=k['title'], location=k['loc'], description=k['body'], url=k['url']) for k in (found[int(i)] for i in sys.argv[2].split(','))]
    json.dump(rows, open(OUT / 'add.json', 'w', encoding='utf-8'))
    print(OUT / 'add.json', '- check company names before adding')
    sys.exit()
NAMES = sys.argv[1:] or NAMES

def get(url):
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.load(r)
    except Exception:
        return None

def text(s):
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', html.unescape(s or '')))

def board(n):
    out = []
    d = get(f'https://api.ashbyhq.com/posting-api/job-board/{n}?includeCompensation=true')
    if d:
        for j in d.get('jobs', []):
            out.append(('ashby', n, j.get('title'), j.get('location') or '', j.get('jobUrl'),
                        (j.get('compensation') or {}).get('compensationTierSummary') or '', j.get('descriptionPlain') or '', j.get('publishedAt', '')[:10]))
    d = get(f'https://boards-api.greenhouse.io/v1/boards/{n}/jobs?content=true')
    if d:
        for j in d.get('jobs', []):
            out.append(('gh', n, j.get('title'), (j.get('location') or {}).get('name', ''), j.get('absolute_url'), '', text(j.get('content')), (j.get('first_published') or j.get('updated_at') or '')[:10]))
    d = get(f'https://api.lever.co/v0/postings/{n}?mode=json')
    if isinstance(d, list):
        for j in d:
            body = (j.get('descriptionPlain') or '') + ' ' + ' '.join(text(x.get('content')) for x in j.get('lists', []))
            s = j.get('salaryRange') or {}
            out.append(('lever', n, j.get('text'), j.get('categories', {}).get('location', ''), j.get('hostedUrl'),
                        f"{s.get('min','')}-{s.get('max','')}" if s else '', body, ''))
    return out

GOOD = re.compile(r'deploy|forward.deployed (strateg|analyst)|strateg.*operation|operations.*strateg|solutions? (consultant|analyst|engineer)|implementation|onboarding|customer success (associate|specialist|engineer|analyst|manager)|business (analyst|operations)|product (operations|analyst|specialist)|data analyst|ai (strategist|consultant|analyst|success|enablement|transformation)|associate consultant|enablement|engagement associate|value engineer|chief of staff associate', re.I)
BAD = re.compile(r'senior|\bsr\.?\b|staff|principal|director|head of|\blead\b|manager, |\bvp\b|intern\b|internship|forward.deployed .*engineer|software|account executive|enterprise (implementation|solutions) (manager|consultant)|\bII\b|\bIII\b|federal|clearance|latam|emea|apac', re.I)
US = re.compile(r'united states|\bUS\b|remote|new york|nyc|san francisco|\bSF\b|austin|dallas|houston|utah|lehi|salt lake|seattle|boston|chicago|atlanta|los angeles|denver|, (NY|CA|TX|UT|WA|MA|IL|GA|CO)\b', re.I)
NOTUS = re.compile(r'london|india|canada|toronto|germany|berlin|paris|singapore|australia|brazil|mexico|dublin|tokyo|israel|spain|poland|netherlands|united kingdom|\bUK\b', re.I)

c = sqlite3.connect((Path(os.environ['LOCALAPPDATA']) / 'AstraApply' / 'astra.sqlite3').as_uri() + '?mode=ro', uri=True)
seen = set()
for (data,) in c.execute('select data from jobs'):
    d = json.loads(data)
    seen.add((d.get('url') or '').split('?')[0].rstrip('/'))
    seen.add(re.sub(r'\W', '', (d.get('company', '') + d.get('title', '')).lower()))

with ThreadPoolExecutor(12) as p:
    results = list(p.map(board, NAMES))
print('boards found:', sum(1 for r in results if r))
keep = []
for r in results:
    for src, n, title, loc, url, pay, body, posted in r:
        if not title or not GOOD.search(title) or BAD.search(title):
            continue
        if not US.search(loc) or (NOTUS.search(loc) and not re.search(r'united states|new york|san francisco', loc, re.I)):
            continue
        if (url or '').split('?')[0].rstrip('/') in seen or re.sub(r'\W', '', (n + title).lower()) in seen:
            continue
        if not pay:
            m = re.findall(r'\$\s?\d{2,3},\d{3}\s*(?:-|–|—|to)\s*\$?\s?\d{2,3},\d{3}|\$\d{2,3}[kK]\s*(?:-|–|—|to)\s*\$?\d{2,3}[kK]', body)
            pay = m[0] if m else ''
        yrs = re.findall(r'(\d+)\s*(?:\+|-\s*\d+|–\s*\d+)?\+?\s*years?', body)
        nums = [int(x.replace(',', '')) for x in re.findall(r'\d[\d,]*', pay)][:2]
        nums = [x * 1000 if x < 1000 else x for x in nums]
        if nums and max(nums) < 85000:
            continue
        if yrs and int(yrs[0]) >= 3:
            continue
        if re.search(r'security clearance|U\.?S\.? citizen(ship)? (is )?required|must be a U\.?S\.? citizen', body, re.I):
            continue
        keep.append(dict(src=src, co=n, title=title, loc=loc, url=url, pay=pay, yrs=yrs[:3], posted=posted, body=body))
json.dump(keep, open(OUT / 'keep.json', 'w', encoding='utf-8'))
for i, k in enumerate(keep):
    print(i, k['co'], '|', k['title'][:60], '|', k['loc'][:35], '|', k['pay'][:28], '|', k['yrs'], '|', k['posted'])
