"""Services shared by the dashboard and Codex skill."""
from core import *
import threading,traceback,concurrent.futures,collections
import applications, inbox, sources, tailoring, answers, shortlists, connections
active_stages=('new','saved','ready','attention')
def list_jobs(db):
    p=preferences(db)
    checks={int(r['k'][11:]):json.loads(r['v']) for r in db.execute("select k,v from config where k like 'inspection:%'")}
    jobs=[]
    for row in db.execute('select * from jobs order by id'):
        j=unpack(row)
        if j.get('posted') and 0<=now()-j['posted']<259200:
            if 'Under 72 hours' not in j['why']:j['why'].append('Under 72 hours');j['score']=min(99,j['score']+4)
        elif 'Under 72 hours' in j['why']:
            j['why'].remove('Under 72 hours');j['score']=max(0,j['score']-4)
        j['matches']=qualifies_now(j,p)
        check=checks.get(j['id'],{})
        j['inspectionIssue']=check.get('detail','') if check.get('status')=='attention' and j['stage'] in active_stages else ''
        if safeguards.blocked(j.get('safety')):
            j['inspectionIssue']='Security review needed'
        for k in ['description','questions','aliases','binding','fingerprint','identity','note']:j.pop(k,None)
        jobs.append(j)
    connections.annotate(db,jobs)
    return sorted(jobs,key=lambda j:(-j['score'],-j['posted'],j['id']))
def qualifies_now(j,p):
    return qualifies(j,p) and not(j.get('expires') and j['expires']<now()) and j['score']>=p['minScore']
def redact_file(f):
    return {k:f[k] for k in ['id','job','ts','kind','batch']}|dict(name=Path(f['path']).name)
def compact_task(r,details=False):
    obj=dict(r);obj.pop('payload')
    if not details:obj.pop('result')
    else:obj['result']=json.loads(obj['result'] or '{}')
    return obj
def check_package(db,idx):
    """Summarize only the latest version. Never publish saved answers in the job list."""
    j=read_job(db,idx)
    if j['stage'] not in active_stages:return dict(group='tracked',label='See application history')
    if safeguards.blocked(j.get('safety')) or safeguards.blocked(get(db,'inspection:'+str(idx),{}).get('safety')):
        return dict(group='manual',label='Security review needed')
    if not j.get('binding') or not j.get('apply'):return dict(group='employer',label='Connect employer form')
    if j['binding'][0] in sources.FEED_ONLY:return dict(group='manual',label='Apply on employer page')
    check=get(db,'inspection:'+str(idx),{})
    if check.get('status')=='attention' and check.get('url')==j.get('apply'):
        return dict(group='manual',label='Review employer page')
    try:r=applications.review(db,j)
    except (OSError,ValueError):return dict(group='manual',label='Check local files')
    if not r['canRehearse']:return dict(group='inspect',label='Inspect public form')
    count=len(r['scan']['missing'])
    if count:return dict(group='answers',label=f"{count} required "+('answer' if count==1 else 'answers')+' missing',count=count)
    if r['blockers']:return dict(group='manual',label='Review application')
    if r['workdayEntry']:return dict(group='account',label='Workday link checked · sign-in may follow')
    return dict(group='checked',label='Public fields checked')

def snapshot():
    with conn() as db:
        jobs=list_jobs(db)
        files=[redact_file(f) for f in files_for(db)]
        latest={}
        for f in files:latest.setdefault(f['job'],f['batch'])
        for j in jobs:
            if j['id'] not in latest:continue
            check=check_package(db,j['id'])
            j['preflight']=check|dict(batch=latest[j['id']])
            if check['group']=='answers':j['inspectionIssue']=check['label']
        tasks=[compact_task(r) for r in db.execute('select * from tasks order by id desc limit 12')]
        return dict(now=now(),jobs=jobs,settings=preferences(db),profile=profile(db),
            files=files,tasks=tasks,shortlists=shortlists.recent(db),
            history=[dict(r) for r in db.execute('select * from events order by id desc limit 100')],
            sources=[dict(r) for r in db.execute("select * from sources order by name")],
            mail=[dict(r) for r in db.execute('select * from mail order by ts desc limit 300')],
            gmail=inbox.SECRET.exists(),lastMail=get(db,'lastMail',0),lastScan=get(db,'scanStarted',0),
            attempts=[dict(id=r['id'],job=r['job'],ts=r['ts'],status=r['status'],detail=r['detail'],hasProof=bool(r['evidence'])) for r in db.execute('select * from attempts order by id desc')],
            master=tailoring.MASTER_PATH.is_file() and digest(tailoring.MASTER_PATH.read_bytes())==tailoring.MASTER)
def detail(idx):
    with conn() as db:
        j=read_job(db,idx)
        review=applications.review(db,j)
        if safeguards.blocked(j.get('safety')):
            j['description']='Content withheld for review. '+safeguards.reason(j['safety'])
            j.pop('questions',None)
        return dict(job=j,review=review,people=connections.at(db,j['company'],idx),
            events=[dict(r) for r in db.execute('select * from events where job=? order by id desc',(idx,))],
            attempts=[dict(id=r['id'],ts=r['ts'],status=r['status'],detail=r['detail'],snapshot=json.loads(r['snapshot']),hasProof=bool(r['evidence'])) for r in db.execute('select * from attempts where job=? order by id desc',(idx,))])
def maintenance():
    # Never resume a send after a crash. Keep document history for expired listings.
    with conn(True) as db:
        for row in db.execute("select id from jobs where stage in ('new','saved','attention','ready') and json_extract(data,'$.expires') between 1 and ?",(now(),)).fetchall():
            stage(db,row['id'],'archived','The posting deadline has passed.')
        for a in db.execute("select * from attempts where status='sending' and ts<? and coalesce(json_extract(snapshot,'$.activeUntil'),0)<?",(now()-180,now()-60)).fetchall():
            note='Browser session interrupted. Verify receipt before any retry.'
            db.execute("update attempts set status='uncertain',detail=? where id=?",(note,a['id']))
            stage(db,a['job'],'uncertain',note)
def recover():
    maintenance()
    with conn(True) as db:
        db.execute("update tasks set status='interrupted',info='Interrupted before completion. Restart the unfinished items.' where status in ('queued','running','cancelling')")
def diagnostics():
    import sys
    runtime=Path(sys.executable).resolve().parents[1]
    with conn() as db:
        stats=dict(sqlite=db.execute('pragma quick_check').fetchone()[0],broken_links=len(db.execute('pragma foreign_key_check').fetchall()),
            submitted=db.execute("select count(*) from attempts where status='confirmed'").fetchone()[0],
            unresolved=db.execute("select count(*) from attempts where status in ('sending','uncertain')").fetchone()[0])
        records=files_for(db)
        docs={}
        issues=[]
        for r in records:
            f=Path(r['path'])
            folder=f.parent
            docs.setdefault(r['batch'],set()).add(r['kind'])
            if not f.is_file() or digest(f.read_bytes())!=r['sha']:issues.append('File #'+str(r['id'])+' changed or missing')
            if not all((folder/file).is_file() for file in ('resume.png','letter.png','brief.json','posting.json')):issues.append('Incomplete package #'+str(r['job']))
        errors=sum(kinds!={'pdf','resume','letter','letter_pdf'} for kinds in docs.values())
        runtime_ok=(runtime/'node/bin/node.exe').exists() and (runtime/'node/node_modules/playwright').is_dir()
        master=tailoring.MASTER_PATH.is_file() and digest(tailoring.MASTER_PATH.read_bytes())==tailoring.MASTER
        stats.update(packages=len(docs),files=len(records),incomplete=errors,issues=sorted(set(issues)),master=master,
                     browser_runtime=runtime_ok,refresh_hours=preferences(db)['interval'],sources=len(sources.specs(preferences(db),True)))
        stats['ok']=stats['sqlite']=='ok' and not stats['broken_links'] and not issues and not errors and master and runtime_ok
        return stats
def ids_checked(values):
    if not isinstance(values,list) or not 1<=len(values)<=100 or not all(type(i)==int and i>0 for i in values):
        raise ValueError('Choose 1 to 100 job IDs.')
    return list(dict.fromkeys(values))
def prepare_count(n):
    if type(n)!=int or not 0<=n<=30:raise ValueError('Choose up to 30 packages per search.')
    return n
def remember_packages(result):
    rows=[r for r in result['done'] if r.get('batch')]
    if len(rows)>1:
        try:result['shortlist']=shortlists.save(rows)
        except (OSError,ValueError) as exc:
            result['errors'].append('Documents saved. Could not group the packages. '+str(exc)[:150])
    return result

def prepare_best(candidates,limit,progress=lambda *a:None,cancel=lambda:False):
    """Only local files. Consider each employer and title once and backfill failed items."""
    prepare_count(limit)
    with conn() as db:
        pool={j['id']:j for j in list_jobs(db)}
        person=profile(db)
    key=lambda j:(company_key(j['company']),words(j['role']))
    seen={key(j) for j in pool.values() if j['stage'] in LOCKED or j['stage']=='ready'}
    ids=[]
    for idx in candidates:
        j=pool.get(idx)
        if not j or j.get('needs_copy') or not j['matches'] or j['stage'] not in ('new','saved') or key(j) in seen:continue
        if 'Sponsorship unavailable' in j['flags'] and person['sponsorship']=='Yes':continue
        if any(flag in j['flags'] for flag in ('Check citizenship or clearance','Check work location','Check remote restrictions')):continue
        seen.add(key(j));ids.append(idx)
    result=dict(requested=limit,eligible=len(ids),done=[],errors=[])
    for idx in ids:
        if len(result['done'])>=limit or cancel():break
        progress(len(result['done']),min(limit,len(ids)),'Preparing '+pool[idx]['company']+' · '+pool[idx]['role'])
        try:
            if pool[idx].get('summary_only'):
                expanded=sources.refresh(idx)
                with conn() as db:current=preferences(db)
                if not qualifies_now(expanded,current) or any(f in expanded['flags'] for f in ('Check citizenship or clearance','Check remote restrictions','Check work location')) or ('Sponsorship unavailable' in expanded['flags'] and person['sponsorship']=='Yes'):
                    result.setdefault('skipped',[]).append(idx)
                    continue
            result['done'].append(tailoring.prepare(idx))
        except Exception as e:result['errors'].append('#'+str(idx)+' · '+str(e)[:240])
    return remember_packages(result)
def execute_task(op,data,progress,cancel):
    if op=='scan':
        limit=prepare_count(data.get('prepare',0))
        run=sources.discover(progress,deep=bool(data.get('deep')),only=data.get('only'),cancel=cancel)
        if limit and not cancel():
            with conn() as db:ranked=list_jobs(db)
            ids=set(run['added'] if data.get('newOnly') else run['seen'])
            picked=prepare_best([j['id'] for j in ranked if j['id'] in ids],limit,progress,cancel)
            run['errors'].extend(picked.pop('errors'));run.update(picked)
        run.pop('seen',None)
        return run
    if op=='attach':
        entry=sources.attach(ids_checked(data['ids'])[0],data['url'])
        return dict(done=[entry],errors=[])
    if op=='gmail':return inbox.sync(progress)
    if op=='connect':return inbox.connect(data['credentials'],progress)
    if op=='trial':
        result=applications.trial(kind=data.get('site','Greenhouse'))
        if result['status']!='simulated':raise ValueError('The isolated browser test needs attention.')
        return dict(simulated=True,controls=len(result['answers']),detail=result['detail'],steps=result.get('steps',[]))
    if op=='import':
        items=data['items']
        if not 1<=len(items)<=40:raise ValueError('Add up to 40 links per import.')
    else:items=ids_checked(data['ids'])
    result={'done':[],'errors':[]};count=len(items)
    for i,v in enumerate(items):
        if cancel():break
        desc='Reading posting' if op=='import' else 'Job #'+str(v)
        progress(i,count,desc)
        try:
            if op=='prepare':entry=tailoring.prepare(v,force=bool(data.get('force')))
            elif op=='refresh':
                entry={'job':sources.refresh(v)['id']}
            elif op=='rehearse':entry=applications.rehearse(v)
            elif op=='inspect':
                r=applications.inspect_job(v);entry={'job':v,'fields':len(r['fields']),'status':r['status'],'detail':r['detail']}
                if r['status']=='attention':result['errors'].append(f'#{v} · '+r['detail']);continue
            elif op=='import':entry=sources.import_row(v)
            else:raise ValueError('Unknown task.')
            result['done'].append(entry)
        except Exception as e:
            result['errors'].append(('#'+str(v) if op!='import' else 'Link '+str(i+1))+' · '+str(e)[:300])
        progress(i+1,count,f"{len(result['done'])} complete · {len(result['errors'])} notices")
    return remember_packages(result) if op=='prepare' else result
class Queue:
    def __init__(self):
        self.executor=concurrent.futures.ThreadPoolExecutor(max_workers=2,thread_name_prefix='astra')
        self.stops={};self.lock=threading.RLock()
    def start(self,op,data):
        if op not in ('scan','prepare','import','inspect','refresh','trial','connect','gmail','attach','rehearse'):raise ValueError('Unknown action.')
        with self.lock,conn(True) as db:
            if len(self.stops)>8:raise ValueError('Wait for the current tasks to finish.')
            if op in ('scan','connect','gmail') and db.execute("select id from tasks where kind=? and status in ('running','queued','cancelling')",(op,)).fetchone():raise ValueError('Already running.')
            if op=='scan':
                if now()-get(db,'scanStarted',0)<90:raise ValueError('Wait 90 seconds between board scans.')
                put(db,'scanStarted',now())
            saved={} if op in ('connect','import') else {k:data[k] for k in ['ids','only','deep','force','prepare','newOnly'] if k in data}
            tid=db.execute("insert into tasks(kind,ts,updated,status,current,total,info,payload,result) values(?,?,?,'queued',0,1,'Queued',?,'{}')",(op,now(),now(),dump(saved))).lastrowid
            flag=threading.Event();self.stops[tid]=flag
            self.executor.submit(self.run,tid,op,data,flag)
            return dict(id=tid)
    def cancel(self,tid):
        with self.lock:
            if tid not in self.stops:raise ValueError('Task is no longer running.')
            self.stops[tid].set()
            with conn(True) as db:db.execute("update tasks set status='cancelling' where id=? and status in ('queued','running')",(tid,))
        return {'cancelled':True}
    def run(self,tid,op,data,flag):
        def progress(done,total,info):
            with conn(True) as db:db.execute("update tasks set current=?,total=?,info=?,updated=?,status=? where id=?",(done,total,info,now(),'cancelling' if flag.is_set() else 'running',tid))
        try:
            progress(0,1,'Starting')
            result=execute_task(op,data,progress,flag.is_set) if not flag.is_set() else {}
            errors=result.get('errors',[])
            state='cancelled' if flag.is_set() else 'partial' if errors else 'done'
            msg={'scan':f"{len(result.get('added',[]))} new roles · {result.get('matched',0)} matched before ranking",
                 'gmail':f"{result.get('added',0)} new messages",'connect':'Gmail connected','trial':'Offline form test passed'}.get(op,f"{len(result.get('done',[]))} complete")
            if op=='scan' and result.get('requested'):msg+=f" · {len(result['done'])} of {result['requested']} packages prepared"
            if op=='rehearse':
                count=sum(r.get('status')=='simulated' for r in result.get('done',[]))
                msg=f"{count} simulated · {len(result.get('done',[]))-count} need review"
            if errors:msg+=f' · {len(errors)} notices'
            if flag.is_set():msg='Stopped · '+msg
        except Exception as e:
            result={'errors':[str(e)[:400]]};state='failed';msg=str(e)[:300]
        with conn(True) as db:
            db.execute('update tasks set status=?,info=?,updated=?,result=? where id=?',(state,msg,now(),dump(result),tid))
            if state=='done':db.execute('update tasks set current=total where id=?',(tid,))
            if op!='scan':event(db,None,'task',op.title()+' · '+msg)
        with self.lock:self.stops.pop(tid,None)
    def poll(self,tid):
        with conn() as db:
            r=db.execute('select * from tasks where id=?',(tid,)).fetchone()
            if not r:raise ValueError('Task not found.')
            return compact_task(r,True)
    def tick(self):
        maintenance()
        with conn() as db:
            settings=preferences(db)
            hrs=settings['interval']
            since=now()-get(db,'scanStarted',0)
        if hrs>0 and since>=hrs*3600:
            try:self.start('scan',{})
            except ValueError:pass
