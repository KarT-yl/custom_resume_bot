"""Who you know, and who he has asked for a referral.

Connections are other people's details. They stay in the local database: never copy them
into the shared folder or a repository.

Levels, the best being 3, and not LinkedIn's 1st/2nd/3rd degree:
  1  a connection
  2  a connection from your university
  3  a connection from your university who has also worked at your employer (named in the profile)
"""
import csv, datetime as dt, io, re
from urllib.parse import unquote
from core import conn, words, company_key, now, read_job, event, profile

LEVELS = {3: 'Same university + employer', 2: 'Same university', 1: 'Connection'}
BOOST = {3: 12, 2: 9, 1: 5}
STATUSES = ('planned', 'asked', 'replied', 'referred', 'declined', 'no answer')
# Only names that really are the same employer. Anything else must match by name.
ALIASES = {
    'amex': 'american express', 'jpmorgan': 'jpmorgan chase', 'jpmorganchase': 'jpmorgan chase',
    'jpmorgan chase co': 'jpmorgan chase', 'jpmorgan chase and co': 'jpmorgan chase',
    'pricewaterhousecoopers': 'pwc', 'amazon web services': 'amazon', 'aws': 'amazon',
    'amazon web services aws': 'amazon', 'hashicorp ibm': 'ibm', 'jones financial': 'edward jones',
    'ernst young': 'ey', 'ernst and young': 'ey', 'jones lang lasalle': 'jll', 'google cloud': 'google',
}
SAME_WITH_SUFFIX = {'systems', 'consulting', 'group', 'technologies', 'services', 'financial', 'us'}


def key(company):
    name = company_key(str(company or ''))
    return ALIASES.get(name, name)


def same_company(job_key, person_key):
    if not job_key or not person_key:
        return False
    if job_key == person_key or person_key.startswith(job_key + ' '):
        return True
    rest = job_key[len(person_key):].split() if job_key.startswith(person_key + ' ') else []
    return bool(rest) and rest[0] in SAME_WITH_SUFFIX


def headline_company(headline):
    """Current employer from a headline such as 'SWE @American Express | ...'. Blank when unsure."""
    for part in re.split(r'\s*[|·•]\s*', str(headline or '')):
        if re.search(r'(?i)^\W*(?:ex\b|prev|former|incoming)|\b(?:intern|student|alumn\w*)\b', part):
            continue
        found = re.search(r'(?:@\s*|\bat\s+)(.+)$', part)
        if found:
            return re.split(r'\s+[-–—]\s+|,|\(|//', found[1])[0].strip()[:80]
    return ''


def slug_of(value):
    found = re.search(r'/in/([^/?#\s]+)', str(value or ''))
    slug = unquote(found[1] if found else str(value or '')).strip().strip('/').lower()
    if not slug or len(slug) > 200 or re.search(r'[\s/\\<>"]', slug):
        raise ValueError('A LinkedIn profile address is required.')
    return slug


def day(value):
    text = str(value or '').strip()
    for pattern in ('%Y-%m-%d', '%d %b %Y', '%b %d, %Y', '%d-%b-%y', '%m/%d/%Y', '%m/%d/%y'):
        try:
            return dt.datetime.strptime(text, pattern).date().isoformat()
        except ValueError:
            pass
    return ''


def level(person):
    if not person['school']:
        return 1
    return 3 if person['coworker'] else 2


def label(number, employer=''):
    return LEVELS[number].replace('employer', employer or 'employer')


def rank(person):
    """Level first, then people already chatted with, former colleagues, and older connections."""
    return (-level(person), -person['chatted'], -person['coworker'], person['connected'] or '9999', person['name'])


def upsert(db, row):
    name = ' '.join(str(row.get('name') or '').split())[:120]
    address = row.get('url') or row.get('slug')
    # Someone seen by name only is held under '~name' until an import brings their profile address.
    holder = '~' + words(name).replace(' ', '-')
    slug = slug_of(address) if address else holder
    if slug == '~':
        raise ValueError('Each person needs a name.')
    old = db.execute('select * from people where slug=?', (slug,)).fetchone()
    if not old and address:
        old = db.execute('select * from people where slug=?', (holder,)).fetchone()
    elif not old:
        same = db.execute('select * from people where lower(name)=lower(?)', (name,)).fetchall()
        if len(same) == 1:
            old, slug = same[0], same[0]['slug']
    if not name and not old:
        raise ValueError('Each person needs a name.')
    text = {k: ' '.join(str(row.get(k) or '').split())[:300] for k in ('headline', 'company', 'position', 'location')}
    if not text['company']:
        text['company'] = headline_company(text['headline'])[:300]
        if old and old['company']:
            text['company'] = ''  # A headline guess never replaces a known employer.
    text['name'] = name
    text['connected'] = day(row.get('connected'))
    flags = {k: int(bool(row.get(k))) for k in ('school', 'coworker', 'chatted')}
    employer = key(profile(db)['employer'])
    if employer and key(row.get('company') or text['company']) == employer:
        flags['coworker'] = 1
    if old:
        merged = {k: text[k] or old[k] for k in text} | {k: max(flags[k], old[k]) for k in flags} | {'slug': slug}
        db.execute('update people set %s,updated=? where id=?' % ','.join(k + '=?' for k in merged),
                   [*merged.values(), now(), old['id']])
        return False
    values = {'slug': slug} | text | flags
    db.execute('insert into people(%s,updated) values(%s?)' % (','.join(values), '?,' * len(values)),
               [*values.values(), now()])
    return True


def add(rows):
    if not isinstance(rows, list) or not 1 <= len(rows) <= 40000:
        raise ValueError('Provide a list of people.')
    result = {'added': 0, 'updated': 0, 'skipped': 0}
    with conn(True) as db:
        for row in rows:
            try:
                result['added' if upsert(db, row) else 'updated'] += 1
            except (ValueError, AttributeError):
                result['skipped'] += 1
        event(db, None, 'network', 'Connections saved · %(added)d new, %(updated)d updated' % result)
    return result


def parse_csv(text):
    """LinkedIn's own Connections.csv export. Email addresses in it are not kept."""
    lines = text.lstrip('﻿').splitlines()
    start = next((i for i, line in enumerate(lines) if line.startswith('First Name,')), None)
    if start is None:
        raise ValueError('Choose the Connections.csv file from your LinkedIn data export.')
    rows = []
    for item in csv.DictReader(io.StringIO('\n'.join(lines[start:]))):
        url = item.get('URL') or ''
        if '/in/' not in url:
            continue
        rows.append(dict(url=url, name=' '.join(filter(None, [item.get('First Name'), item.get('Last Name')])),
                         company=item.get('Company'), position=item.get('Position'),
                         headline=item.get('Position'), connected=item.get('Connected On')))
    if not rows:
        raise ValueError('That file has no connections in it.')
    return rows


def everyone(db):
    people = [dict(r) for r in db.execute('select * from people')]
    for person in people:
        person['key'] = key(person['company'])
    return sorted(people, key=rank)


def public(person, asked=None, employer=''):
    return {k: person[k] for k in ('id', 'slug', 'name', 'headline', 'company', 'position', 'connected',
                                   'school', 'coworker', 'chatted')} | dict(
        level=level(person), label=label(level(person), employer),
        url='' if person['slug'].startswith('~') else 'https://www.linkedin.com/in/' + person['slug'] + '/',
        asked=asked)


def asks(db):
    return [dict(r) for r in db.execute(
        'select a.*,p.name,p.slug from asks a join people p on p.id=a.person order by a.asked desc,a.id desc')]


def at(db, company, job=None):
    """Everyone known at a company, best first, with any referral request already made."""
    wanted = key(company)
    related = [a for a in asks(db) if a['job'] == job or key(a['company']) == wanted]
    # The last one wins: a request about this job over others, then the newest.
    made = {a['person']: a for a in sorted(related, key=lambda a: (a['job'] == job, a['asked'], a['id']))}
    employer = profile(db)['employer']
    return [public(p, made.get(p['id']), employer) for p in everyone(db) if same_company(wanted, p['key'])]


def annotate(db, jobs):
    """Add who you know to each job and lift its ranking. Call after matching, so a
    connection never makes an unqualified job count as a fit."""
    people = everyone(db)
    if not people:
        return
    employer = profile(db)['employer']
    made = {}
    for a in asks(db):
        made.setdefault(a['job'], []).append(a['status'])
    found = {}
    for j in jobs:
        wanted = key(j['company'])
        if wanted not in found:
            found[wanted] = [p for p in people if same_company(wanted, p['key'])]
        here = found[wanted]
        if not here:
            continue
        best = level(here[0])
        j['people'] = dict(count=len(here), level=best, label=label(best, employer),
                           names=[p['name'] for p in here[:3]], asked=made.get(j['id'], []))
        j['score'] = min(99, j['score'] + BOOST[best])
        j['why'] = j['why'] + ['You know someone here']


def next_step(priority, here, already):
    """The priority matrix: how wanted the role is, against whether he knows someone there."""
    if not here:
        return 'apply'
    if already:
        return 'already asked'
    # A wanted role with a contact waits for a referral; a backup role is not worth holding.
    return 'message first' if priority > 0 else 'apply'


def pipeline(limit=80):
    """Unsent matching jobs, best first, each with what to do next. Sends nothing."""
    import json
    from core import preferences, qualifies, tier
    with conn() as db:
        prefs = preferences(db)
        rows = db.execute("select id,data,stage from jobs where stage in ('new','saved','ready')").fetchall()
        people, history = everyone(db), asks(db)
    out = []
    for r in rows:
        j = json.loads(r['data'])
        if not qualifies(j, prefs):
            continue
        # Titles above his level, and clearance roles, are never worth a message or an application.
        if re.search(r'(?i)\b(director|principal|staff|head|vp|lead|senior(?! associate)|sr|TS/SCI|clearance)\b', j['title']):
            continue
        wanted = key(j['company'])
        here = [p for p in people if same_company(wanted, p['key'])]
        already = [a for a in history if key(a['company']) == wanted and a['status'] != 'planned']
        priority = tier(j['title'], prefs)[0]
        best = here[0] if here else None
        out.append(dict(id=r['id'], company=j['company'], role=j.get('role') or j['title'], priority=priority,
                        step=next_step(priority, here, already), contact=best and best['name'],
                        level=level(best) if best else 0, score=min(99, j.get('score', 0) + (BOOST[level(best)] if best else 0)),
                        posted=j.get('posted') or 0))
    order = {'message first': 0, 'already asked': 1, 'apply': 2}
    out.sort(key=lambda x: (order[x['step']], -x['priority'], -x['level'], -x['score'], -x['posted']))
    return dict(total=len(out), counts={s: sum(x['step'] == s for x in out) for s in order}, jobs=out[:limit])


def mark(job, person, status='asked', note=''):
    """Record a referral request. It never sends anything."""
    if status not in STATUSES:
        raise ValueError('Status must be one of: ' + ', '.join(STATUSES))
    with conn(True) as db:
        j = read_job(db, job)
        row = db.execute('select id,name from people where id=? or slug=?',
                         (person, slug_of(person))).fetchone()
        if not row:
            raise ValueError('That person is not in your saved connections.')
        old = db.execute('select id,note from asks where person=? and job=?', (row['id'], job)).fetchone()
        if old:
            db.execute('update asks set status=?,note=? where id=?', (status, note or old['note'], old['id']))
        else:
            db.execute('insert into asks(person,job,company,role,asked,status,note) values(?,?,?,?,?,?,?)',
                       (row['id'], job, j['company'], j['role'], now(), status, note[:600]))
        if status != 'planned':
            db.execute('update people set chatted=1 where id=?', (row['id'],))
        event(db, job, 'referral', j['company'] + ' · ' + row['name'] + ' · ' + status)
    return {'job': job, 'person': row['name'], 'status': status}


def set_status(ask, status):
    if status not in STATUSES:
        raise ValueError('Unknown referral status.')
    with conn() as db:
        row = db.execute('select job,person from asks where id=?', (ask,)).fetchone()
    if not row:
        raise ValueError('No such referral request.')
    return mark(row['job'], row['person'], status)


def overview():
    with conn() as db:
        people = everyone(db)
        jobs = db.execute("select id,data,stage from jobs where stage!='archived'").fetchall()
        import json
        openings = {}
        for r in jobs:
            data = json.loads(r['data'])
            openings.setdefault(key(data['company']), dict(company=data['company'], jobs=[]))['jobs'].append(
                dict(id=r['id'], role=data.get('role') or data['title'], stage=r['stage']))
        companies = []
        employer = profile(db)['employer']
        for wanted, entry in openings.items():
            here = [public(p, employer=employer) for p in people if same_company(wanted, p['key'])]
            if here:
                companies.append(entry | dict(people=here[:12], count=len(here), level=here[0]['level']))
        companies.sort(key=lambda c: (-c['level'], -c['count'], c['company'].lower()))
        return dict(total=len(people),
                    levels={str(n): sum(level(p) == n for p in people) for n in (3, 2, 1)},
                    no_company=sum(not p['company'] for p in people),
                    best=[public(p, employer=employer) for p in people if level(p) == 3][:30],
                    companies=companies, asks=asks(db))
