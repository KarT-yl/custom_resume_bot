"""Build one ready-to-run fill file for a job. No AI, and nothing is sent.

python -B pack.py JOB_ID            writes out/JOB_ID/fill.js and loads the browser extension with this job
python -B pack.py JOB_ID --letter   also attaches the cover letter where a form has a place for it

Answers to questions only this employer asks go in jobs/JOB_ID.json:
{"questions": {"The exact question": "answer"}, "answers": {"salary": "120000"}}
"""
import base64, datetime, json, os, pathlib, re, sys
HERE = pathlib.Path(__file__).resolve().parent
APP = pathlib.Path(os.environ.get('CREW_APPLY') or pathlib.Path.home() / 'Documents/Codex/2026-12-18/alr/outputs/Astra Apply')
sys.path.insert(0, str(APP))
import docx
from core import conn, read_job, profile, files_for, words
from answers import salary_target

ORDER = ['generic']


def bullets(path, companies):
    """Bullets under each employer, read from the finished resume so the form always matches it."""
    out, at = {}, None
    for p in docx.Document(path).paragraphs:
        text = p.text.strip()
        head = re.split(r'[\t\n]', text)[0].strip()
        if head in companies:
            at = head; out[at] = []
        elif p.style.name == 'List Paragraph' and at and text:
            out[at].append(text)
        elif text and at:
            at = None
    return out


def bundle(data):
    files = sorted((HERE / 'adapters').glob('*.js'), key=lambda f: (f.stem in ORDER, f.stem))
    js = [(HERE / 'core.js').read_text('utf-8')] + [f.read_text('utf-8') for f in files]
    return '\n'.join(js) + '\nCrewFill.data=' + json.dumps(data, ensure_ascii=False).replace('</', '<\\/') + ';\n'


def build(idx, letter=False):
    prof = json.loads((HERE / 'profile.json').read_text('utf-8'))
    with conn() as db:
        job, person, files = read_job(db, idx), profile(db), files_for(db, idx)
        known = [r[0] for r in db.execute('select company from people')]
    now = {f['kind']: f['path'] for f in sorted(files, key=lambda f: f['ts'])}
    if 'pdf' not in now or 'resume' not in now:
        raise SystemExit(f'Job {idx} has no finished resume. Run prepare {idx} first.')
    batches = {f['kind']: f['batch'] for f in sorted(files, key=lambda f: f['ts'])}
    if batches['pdf'] != batches['resume']:
        raise SystemExit('The newest PDF and Word resume come from different builds. Prepare the job again.')
    answers = dict(prof['answers'])
    answers['start_date_iso'] = (datetime.date.today() + datetime.timedelta(days=14)).isoformat()
    pay = salary_target(job, person)
    if pay:
        answers['salary'] = pay
    names = [e['company'] for e in person['experience']]
    found = bullets(now['resume'], names)
    if any(not found.get(n) for n in names):
        raise SystemExit('Could not find bullets for every employer in the resume: ' + ', '.join(n for n in names if not found.get(n)))
    jobs = [{'job_title': e['title'], 'company': e['company'], 'job_location': e['location'], 'start': e['start'], 'end': e['end'],
             'current': e['current'] == 'Yes', 'description': '\n'.join('• ' + b for b in found[e['company']])} for e in person['experience']]
    rules, co = list(prof['rules']), words(job['company'])
    if job.get('country') == 'US':
        rules.append({'name': 'authorized in the job country', 'match': r'^are you (?:currently |legally )*(?:authorized|eligible) to work (?:lawfully |legally )?in the country (?:for which you (?:are applying|applied|have applied)|(?:where|in which) (?:this|the) (?:job|role|position) is (?:located|based))$', 'value': True})
    # Standing answers about this employer hold only where he never worked and knows nobody.
    if co and not any(co in words(n) or words(n) in co for n in names):
        rules.append({'name': 'worked here before', 'match': r'^(?:have you|are you)(?: ever| currently| previously| or)* (?:been )?(?:work(?:ed|ing)|employed|an employee)(?: \w+){0,4} (?:' + re.escape(co) + r'|us|our company|this company)\b', 'not': r'government|authorized|with us citizens|\bus\b.*(?:citizen|visa)', 'value': False})
        if not any(co in words(n) or words(n) in co for n in known if n) and not any(c in co for c in prof.get('ask_about_contacts', [])):
            rules.append({'name': 'knows or related to someone here', 'match': r'^(?:do you (?:know|have)|are you related to) .{0,60}\b(?:anyone|relatives?|family|friends?)\b.{0,80}\b(?:' + re.escape(co) + r'|our company|here)\b', 'value': False})
    extra = HERE / 'jobs' / f'{idx}.json'
    extra = json.loads(extra.read_text('utf-8')) if extra.exists() else {}
    enc = lambda p: {'name': pathlib.Path(p).name, 'b64': base64.b64encode(pathlib.Path(p).read_bytes()).decode()}
    docs = {'resume': enc(now['pdf'])}
    if letter and 'letter_pdf' in now:
        docs['cover_letter'] = enc(now['letter_pdf'])
    data = {'job': {'id': idx, 'company': job['company'], 'title': job['title'], 'questions': extra.get('questions', {}), 'answers': extra.get('answers', {})},
            'answers': answers, 'required_only': prof['required_only'], 'rules': rules, 'experience': jobs, 'education': prof['education'], 'files': docs}
    out = HERE / 'out' / str(idx); out.mkdir(parents=True, exist_ok=True)
    (out / 'fill.js').write_text(bundle(data), 'utf-8')
    ext = HERE / 'extension'
    if ext.exists():
        (ext / 'data').mkdir(exist_ok=True)
        (ext / 'data' / 'job.json').write_text(json.dumps(data, ensure_ascii=False), 'utf-8')
        (ext / 'fill-engine.js').write_text(bundle({}).rsplit('\nCrewFill.data=', 1)[0] + '\n', 'utf-8')
    print(json.dumps({'job': idx, 'company': job['company'], 'title': job['title'], 'salary': pay, 'resume': docs['resume']['name'], 'letter': 'cover_letter' in docs, 'job_answers': len(data['job']['questions']), 'file': str(out / 'fill.js')}, ensure_ascii=False))


if __name__ == '__main__':
    if len(sys.argv) < 2 or not sys.argv[1].isdigit():
        raise SystemExit(__doc__)
    build(int(sys.argv[1]), '--letter' in sys.argv)
