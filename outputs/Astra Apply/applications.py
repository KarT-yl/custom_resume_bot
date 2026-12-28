"""Application plans and single-use CLI execution. The web server has no submission route."""
import json, os, re, secrets, subprocess, sys, uuid, hmac
from pathlib import Path
from core import (ROOT,HOME,PROFILE,conn,read_job,now,get,put,preferences,profile,stage,files_for,
                  dump,digest,words,event,LOCKED,location_ok,terms,match,unpack,company_key)
from answers import preflight
from tailoring import briefing,identity
from sources import refresh,identify,FEED_ONLY

import safeguards
FORM_VERSION=5
def worker(payload,timeout=90):
    runtime=Path(sys.executable).resolve().parents[1]/'node'
    node=runtime/'bin'/'node.exe'
    env=dict(os.environ,NODE_PATH=str(runtime/'node_modules'),PYTHONUTF8='1')
    if payload['mode']=='authorized':
        if os.getenv('ASTRA_DATA'):raise ValueError('Sandbox cannot open a live application.')
        env['ASTRA_ONE_USE']=payload['permit']
    res=subprocess.run([str(node) if node.exists() else 'node',str(ROOT/'engine/browser.cjs')],
          input=dump(payload|dict(python=sys.executable)),env=env,encoding='utf-8',capture_output=True,
          timeout=timeout,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if res.returncode:raise ValueError(res.stderr[:220] or 'Browser did not start.')
    return json.loads(res.stdout)
def trial(scenario='success',kind='Greenhouse',controls=None):
    if scenario not in ('success','unknown','challenge','frameGate','foreignAction','duplicate','consent','branch','uncertain','login','ambiguous','unrecognized','multi','latePolicy','lateChallenge','lateHidden','ambiguousNext','lateDestination','lostFile','emailChanged','roleChanged','stalled','loop','assessment','changedAnswer','failed','account','prepopulated','implicitConsent','similarEmail','lateReview','twoChoices','extraUpload'):raise ValueError('Unknown simulation.')
    if kind not in ('Greenhouse','Lever','Ashby','SmartRecruiters','Workday'):raise ValueError('Unknown form type.')
    temp=HOME/'simulation'
    temp.mkdir(exist_ok=True,parents=True)
    for k in ('resume','letter'):(temp/(k+'.txt')).write_text('SYNTHETIC TEST APPLICANT. NOT A REAL APPLICATION.',encoding='utf8')
    mock={k:'' for k in PROFILE}|dict(first='Test',last='Applicant',phone='2025550119',linkedin='https://example.test/test',
        email='test@example.test',sponsorship='No',authorized='Yes',answers={},country='United States',city='Chicago',phoneType='Mobile',
        experience=[dict(title='Business Analyst',company='Demo Labs',location='Chicago, IL',current='Yes',start='2025-01',end='',description='Build dashboards.'),
                    dict(title='Data Intern',company='Example Co',location='Remote',current='No',start='2024-05',end='2024-09',description='Checked reports.')],
        education=[dict(school='Example College',degree='BS',major='Information Systems',start='',end='2024-05')])
    if controls is not None:
        mock.update(country='United States',city='Sample City',state='California',authorized='',sponsorship='')
    return worker(dict(mode='fixture',controls=controls,job=dict(binding=[kind,'sample','123'],country='US',role='Sample Analyst'),profile=mock,
               brief=dict(why='I enjoy solving data problems.'),scenario=scenario,resume=str(temp/'resume.txt'),
               letter=str(temp/'letter.txt'),shot=str(temp/(kind+scenario+'.png'))))
def workday_entry(job,check):
    from urllib.parse import urlsplit
    entry=check.get('entry')
    if job['source']!='Workday' or not entry or check.get('status')!='inspected':return False
    try:
        u=urlsplit(entry)
        return bool(u.scheme=='https' and not any([u.username,u.password,u.port,u.query,u.fragment])
            and u.path.rstrip('/').endswith('/apply') and identify(entry)==job['binding'])
    except (TypeError,ValueError):return False

def rehearse(idx):
    with conn() as db:
        j=read_job(db,idx);check=get(db,'inspection:'+str(idx),{})
    safeguards.ensure_job(j)
    if check.get('version')!=FORM_VERSION or now()-check.get('ts',0)>86400 or check.get('status')!='inspected' or (not check.get('fields') and not workday_entry(j,check)) or check.get('posting')!=identity(j) or check.get('url')!=j.get('apply'):
        raise ValueError('Inspect a public form before rehearsing.')
    if workday_entry(j,check):
        r=trial(kind='Workday')
        return dict(job=idx,status=r['status'],fields=sum(s['fields'] for s in r.get('steps',[])),controls=len(r['answers']),steps=r.get('steps',[]),
            detail='Sample Workday workflow only. Private employer questions have not been inspected. '+r['detail'])
    r=trial(kind=j['source'],controls=check['fields'])
    return dict(job=idx,status=r['status'],fields=len(check['fields']),controls=len(r['answers']),detail='Offline rehearsal with test data · '+r['detail'])
def inspect_job(idx):
    with conn() as db:j=read_job(db,idx)
    safeguards.ensure_job(j)
    if not j.get('binding'):raise ValueError('Use an employer application link for inspection.')
    if j['binding'][0] in FEED_ONLY:raise ValueError(j['binding'][0]+' forms are not supported by the app. Apply on the employer page.')
    # No identity, files, answers or credentials are passed on a public inspection.
    try:result=worker(dict(mode='inspect',url=j['apply'],job=dict(binding=j['binding'],role=j['role'])))
    except (ValueError,subprocess.TimeoutExpired,OSError) as exc:
        result=dict(status='attention',fields=[],detail='Unable to verify public form. '+str(exc)[:180])
    with conn(True) as db:
        safe=[{k:v for k,v in x.items() if k in ['type','name','label','options','required','option','combo','section','row','column']} for x in result['fields'] if x['type'] not in ('password','hidden')]
        codes=sorted(set(result.get('safety',[])+safeguards.scan(dump(safe))))
        if safeguards.blocked(codes):
            result.update(status='attention',fields=[],detail='Security review needed. '+safeguards.reason(codes))
            safe=[]
        put(db,'inspection:'+str(idx),dict(safety=codes,entry=result.get('entry','') if workday_entry(j,result) and not safeguards.blocked(codes) else '',version=FORM_VERSION,ts=now(),fields=safe,detail=result['detail'],status=result['status'],url=j['apply'],posting=identity(j)))
        event(db,idx,'inspection',j['company']+' · Public form check',result['detail'])
    return result
def bundle(db,j):
    records=files_for(db,j['id'])
    if not records:return {},briefing(j)
    batch=records[0]['batch']
    files={row['kind']:row for row in records if row['batch']==batch}
    folder=Path(records[0]['path']).parent
    path=folder/'brief.json'
    return files,json.loads(path.read_text(encoding='utf8')) if path.is_file() else briefing(j)
def review(db,j):
    person=profile(db);prefs=preferences(db);idx=j['id']
    files,brief=bundle(db,j)
    saved=get(db,'answers:'+str(idx),{})
    check=get(db,'inspection:'+str(idx),{})
    current=check.get('version')==FORM_VERSION and check.get('url')==j.get('apply') and check.get('posting')==identity(j) and now()-check.get('ts',0)<=86400
    fields=(check.get('fields') if current else []) or j.get('questions') or []
    if fields and j.get('questions'):
        keys={words(q.get('label','')) for q in fields}
        fields=fields+[q for q in j['questions'] if q.get('required') and words(q.get('label','')) not in keys]
    scan=preflight(j,person,saved,brief,fields,has_files='resume' in files)
    security=sorted(set(j.get('safety',[])+(check.get('safety',[]) if current else [])))
    blockers=[]
    if safeguards.blocked(security):
        blockers.append('Security review needed. '+safeguards.reason(security))
        scan=dict(fields=[],missing=[],known=False)
    if j['stage'] in LOCKED or j['stage']=='archived':blockers.append('Already tracked, archived or awaiting verification')
    if not j.get('binding') or not j.get('apply'):blockers.append('Direct employer application link required')
    elif j['binding'][0] in FEED_ONLY:blockers.append(j['binding'][0]+' forms are not supported by the app. Apply on the employer page.')
    elif not current:blockers.append('Inspect the current employer form before applying')
    elif j['source']=='Workday' and not workday_entry(j,check):blockers.append('Check the Workday application link or sign-in requirement')
    elif not workday_entry(j,check) and (check.get('status')!='inspected' or not check.get('fields')):blockers.append('Employer form needs a manual check')
    if j.get('expires') and now()>=j['expires']:blockers.append('Posting expired')
    if 'Location restriction in posting' in j.get('flags',[]):blockers.append('Check the location requirement')
    if 'Check citizenship or clearance' in j.get('flags',[]):blockers.append('Verify clearance or citizenship requirements')
    if match(j['company'],terms(prefs['exclude'])):blockers.append('Employer excluded by your preferences')
    if j.get('pay_max') and j['pay_max']<prefs['minSalary']:blockers.append('Below salary floor')
    if person['sponsorship']=='Yes' and 'Sponsorship unavailable' in j.get('flags',[]):blockers.append('Employer does not sponsor')
    if person['authorized']=='No' and j.get('country')=='US':blockers.append('Check work authorization')
    if not files: blockers.append('Prepare files first')
    elif set(files)!={'resume','pdf','letter','letter_pdf'} or not all(Path(x['path']).is_file() for x in files.values()):blockers.append('Missing files. Rebuild the package.')
    elif Path(files['resume']['path']).suffix.lower()=='.docx' and not (Path(files['resume']['path']).parent/'focus-v3').is_file():blockers.append('Regenerate the tailored resume with the current experience title before applying.')
    elif db.execute("select description from files where id=?",(files['resume']['id'],)).fetchone()[0]!=identity(j):blockers.append('Posting changed. Rebuild files.')
    if scan['missing']:blockers.append('Required answers missing')
    if not person['email'] or not person['first'] or not person['last'] or not person['phone']:blockers.append('Complete contact details')
    dup=similar_submissions(db,j)
    if dup:blockers.append('Possible previous application #'+str(dup))
    return dict(blockers=blockers,scan=scan,workdayEntry=bool(current and workday_entry(j,check)),safety=security,inspection=(check.get('detail','') if current else 'Previous inspection expired or the form reader changed. Inspect the current form.' if check else ''),canRehearse=bool(current and not safeguards.blocked(security) and check.get('status')=='inspected'),saved=saved,brief=brief)
def similar_submissions(db,j):
    for r in db.execute("select * from jobs where id<>? and stage in ('applying','uncertain','applied','interview','rejected','offer','closed')",(j['id'],)):
        o=unpack(r)
        if company_key(o['company'])==company_key(j['company']) and (words(o['role'])==words(j['role']) or (j.get('ref') and o.get('ref')==j['ref'])):return o['id']
    return None
def signature(db,j):
    files,brief=bundle(db,j)
    return digest([identity(j),j.get('binding'),j.get('apply'),j.get('questions'),j.get('country'),j.get('location'),
                  get(db,'inspection:'+str(j['id']),{}),profile(db),preferences(db),brief,
                  get(db,'answers:'+str(j['id']),{}),{k:r['sha'] for k,r in files.items()}])
def plan(ids):
    if not ids or len(set(ids))!=len(ids):raise ValueError('Provide distinct IDs.')
    with conn() as db:
        if len(ids)>preferences(db)['maxBatch']:raise ValueError('Over your configured batch limit.')
        jobs=[]
        for i in ids:
            j=read_job(db,i);check=review(db,j)
            jobs.append(dict(id=i,role=j['role'],company=j['company'],url=j.get('apply'),fingerprint=signature(db,j),
                      blockers=check['blockers'],missing=check['scan']['missing'],form_known=check['scan']['known'],workflow='Workday · later steps and sign-in checked during authorized run' if check['workdayEntry'] else 'Public form'))
        # Independent authorization generations make a verified unsent job reviewable again.
        epochs=[get(db,'epoch:'+str(idx),0) for idx in ids]
        return dict(jobs=jobs,scope=digest([jobs,epochs]),ids=ids)
def consume(db,batch,scope):
    if get(db,'consumed:'+scope):raise ValueError('This exact plan has already run. Check application history.')
    put(db,'consumed:'+scope,batch)
def reserve(db,job,batch,expected,active_until=0):
    idx=job['id']
    safeguards.ensure_job(job)
    if signature(db,job)!=expected:raise ValueError('Posting, documents or answers changed. Rebuild and review.')
    check=review(db,job)
    if check['blockers']:raise ValueError(' · '.join(check['blockers']))
    files,brief=bundle(db,job)
    for key in ('resume','letter','pdf','letter_pdf'):
        if key not in files or digest(Path(files[key]['path']).read_bytes())!=files[key]['sha']:raise ValueError('Document changed. Rebuild it first.')
    payload=dict(job=dict(role=job['role'],country=job.get('country'),binding=job['binding'],pay_min=job.get('pay_min'),pay_max=job.get('pay_max')),url=job['apply'],
         expectedFields=get(db,'inspection:'+str(idx),{})['fields'],entry=get(db,'inspection:'+str(idx),{}).get('entry',''),
         fileHashes=dict(resume=files['pdf']['sha'],letter=files['letter_pdf']['sha']),
         profile=profile(db),brief=brief,local=check['saved'],resume=files['pdf']['path'],letter=files['letter_pdf']['path'])
    # Write before any external data entry. A crashed run is never blindly retried.
    snap=dict(role=job['role'],company=job['company'],url=job['apply'],source=job['source'],fileBatch=files['resume']['batch'],hash=expected,activeUntil=active_until)
    rowid=db.execute("insert into attempts(job,ts,batch,status,snapshot) values(?,?,?,'sending',?)",(idx,now(),batch,dump(snap))).lastrowid
    stage(db,idx,'applying')
    payload['attempt']=dict(rowid=rowid,batch=batch,expected=expected)
    return payload,rowid
def verify_attempt(ticket):
    """Recheck the reserved role after a pause and before any step that can persist changes."""
    with conn() as db:
        row=db.execute("select * from attempts where id=? and batch=? and status='sending'",(ticket['rowid'],ticket['batch'])).fetchone()
        if not row:return False
        snap=json.loads(row['snapshot'])
        job=read_job(db,row['job'])
        if job['stage']!='applying' or not now()<snap.get('activeUntil',0):return False
        if job.get('expires') and job['expires']<=now():return False
        if similar_submissions(db,job):return False
        if now()-get(db,'inspection:'+str(job['id']),{}).get('ts',0)>86400:return False
        if not ticket['expected']==snap.get('hash')==signature(db,job):return False
        files,_=bundle(db,job)
        return all(digest(Path(f['path']).read_bytes())==f['sha'] for f in files.values())
def finish(db,rowid,result,shot):
    row=db.execute("select * from attempts where id=? and status='sending'",(rowid,)).fetchone()
    if not row:raise ValueError('This attempt has already been resolved.')
    status=result['status']
    if status not in ('confirmed','attention','uncertain'):status='uncertain'
    if result.get('clicked') and status=='attention':status='uncertain'
    if status=='confirmed' and (not result.get('clicked') or not shot.is_file() or shot.stat().st_size==0 or not result.get('detail')):status='uncertain'
    snapshot=json.loads(row['snapshot'])|dict(answers=result.get('answers',[]),steps=result.get('steps',[]),draft=bool(result.get('draft')))
    detail=result.get('detail','')[:1200]
    db.execute('update attempts set status=?,snapshot=?,evidence=?,detail=? where id=?',(status,dump(snapshot),str(shot) if shot.is_file() else '',detail,rowid))
    stage(db,row['job'],'applied' if status=='confirmed' else status,detail if status!='confirmed' else '')
    return status
def execute(ids,scope,phrase,browser_handoff=False,skip_input=False):
    """Not exported to any HTTP endpoint. Caller must have direct user authorization for exactly this batch."""
    if os.getenv('ASTRA_DATA'):raise ValueError('Simulation workspace. No real submissions.')
    if phrase!='APPLY '+','.join(map(str,ids)):raise ValueError('Explicit batch authorization is required.')
    if browser_handoff and len(ids)!=1:raise ValueError('One authorized job per interactive session.')
    approved=plan(ids)
    if not hmac.compare_digest(approved['scope'],scope):raise ValueError('The application plan changed or is invalid.')
    batch=uuid.uuid4().hex
    with conn(True) as db:
        consume(db,batch,scope)
        for idx in ids:put(db,'epoch:'+str(idx),batch)
    folder=HOME/'proof'/batch;folder.mkdir(parents=True)
    expires=now()+45*60;results=[]
    for item in approved['jobs']:
        idx=item['id'];shot=folder/f'{idx}.png';marker=folder/f'{idx}.json'
        rowid=None
        try:
            if now()>expires:raise ValueError('Authorization window ended.')
            if item['blockers']:raise ValueError(' · '.join(item['blockers']+item['missing'])[:1000])
            refresh(idx)
            until=min(expires,now()+1150)
            with conn(True) as db:payload,rowid=reserve(db,read_job(db,idx),batch,item['fingerprint'],until)
            if browser_handoff:
                if not verify_attempt(payload['attempt']):raise ValueError('The reservation changed.')
                with conn(True) as db:
                    finish(db,rowid,dict(status='uncertain',detail='Reserved for direct browser submission. Verify the employer response before resolving.'),shot)
                return [dict(id=idx,status='reserved',url=payload['url'],resume=payload['resume'],letter=payload['letter'],deadline=until)]
            out=worker(payload|dict(mode='authorized',skipInput=skip_input,permit=secrets.token_hex(32),deadline=until*1000,shot=str(shot),marker=str(marker)),timeout=max(1,until-now()+35))
            if out.get('draft') and out['status']=='attention':out['detail']='An employer draft may be saved. '+out['detail']
            if marker.exists() and not out.get('clicked'):out.update(status='uncertain',clicked=True)
            with conn(True) as db:status=finish(db,rowid,out,shot)
            results.append(dict(id=idx,status=status,detail=out['detail']))
        except Exception as e:
            reason=str(e)[:900]
            with conn(True) as db:
                if rowid:
                    pending=db.execute('select status from attempts where id=?',(rowid,)).fetchone()
                    if not pending or pending[0]!='sending':
                        results.append(dict(id=idx,status='uncertain',detail='Check the recorded outcome before retrying.'))
                        continue
                    status=finish(db,rowid,dict(status='uncertain' if marker.exists() else 'attention',detail=reason),shot)
                else:
                    job=read_job(db,idx);status=job['stage']
                    if status not in LOCKED and status!='archived':stage(db,idx,'attention',reason);status='attention'
            results.append(dict(id=idx,status=status,detail=reason))
    return results
def reconcile(idx,found,proof):
    if not isinstance(proof,str) or len(proof.strip())<8:raise ValueError('Describe how you verified the outcome.')
    with conn(True) as db:
        if read_job(db,idx)['stage']!='uncertain':raise ValueError('Only uncertain applications can be reconciled.')
        db.execute("update attempts set status=?,detail=? where job=? and status='uncertain'",('confirmed' if found else 'not_sent',proof[:700],idx))
        stage(db,idx,'applied' if found else 'attention','' if found else 'Verified unsent. New authorization required.')
        event(db,idx,'reconciled','Outcome verified',proof[:700])
