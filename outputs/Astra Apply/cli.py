"""Codex command interface. All commands print JSON. Live sends are only reachable through apply."""
import sys, argparse, json, os, traceback
from pathlib import Path
import core, sources, tailoring, workspace, applications, answers, inbox, connections
from core import now,conn,read_job,dump,profile,preferences,init
def input_json(value):
    if value=='-':return json.load(sys.stdin)
    return json.loads(Path(value).read_text(encoding='utf-8-sig'))
def get_ids(v):
    try:ids=[int(x.strip().strip('#')) for x in v.split(',')]
    except ValueError:raise argparse.ArgumentTypeError('Comma-separated numeric job IDs required.')
    if len(set(ids))!=len(ids):raise argparse.ArgumentTypeError('Remove duplicate job IDs.')
    return workspace.ids_checked(ids)
def cli():
    parser=argparse.ArgumentParser(description='Crew Apply · local job workspace')
    cmd=parser.add_subparsers(dest='op',required=True)
    for name in ['doctor','status','profile','settings','mail-query','inbox','sync','applications','boards','network','pipeline']:
        cmd.add_parser(name)
    p=cmd.add_parser('who',help='People you know at a company, best first');p.add_argument('company',help='Company name, or #job ID')
    p=cmd.add_parser('people-import',help="LinkedIn's Connections.csv, or a JSON list of people");p.add_argument('file')
    p=cmd.add_parser('referral',help='Record a referral request. Sends nothing.')
    p.add_argument('id',type=int);p.add_argument('person',help='LinkedIn profile address or slug')
    p.add_argument('--status',default='asked',choices=connections.STATUSES);p.add_argument('--note',default='')
    for name in ['list','find']:
        p=cmd.add_parser(name)
        p.add_argument('--limit',type=int,default=30)
        p.add_argument('--hours',type=int)
        p.add_argument('--salary',type=int)
        p.add_argument('--min-score',type=int,default=0)
        p.add_argument('--query',default='')
        p.add_argument('--source',default='')
        p.add_argument('--stage',default='')
        p.add_argument('--all',action='store_true')
        p.add_argument('--watch',action='store_true')
        p.add_argument('--sort',choices=['score','posted','created'],default='score')
        p.add_argument('--remote',action='store_true')
        p.add_argument('--unique',action='store_true')
        if name=='find':
            p.add_argument('--deep',action='store_true')
            p.add_argument('--only',nargs='+')
            p.add_argument('--new',action='store_true')
            p.add_argument('--prepare',type=int,default=0,metavar='N',help='Prepare Word and PDF files for up to 30 matching unprepared jobs in this search. No submission.')
    p=cmd.add_parser('alerts');p.add_argument('eml')
    p=cmd.add_parser('add');p.add_argument('urls',nargs='*');p.add_argument('--json')
    for name in ['job','brief','note','answer','record','resolve','stage','research','attach']:
        p=cmd.add_parser(name);p.add_argument('id',type=int)
        if name in ['note','record','stage','attach']:p.add_argument('value')
        if name=='resolve':p.add_argument('outcome',choices=['sent','unsent']);p.add_argument('proof')
        if name=='answer':p.add_argument('label');p.add_argument('value')
    for name in ['set-profile','set-settings','mail-import']:
        p=cmd.add_parser(name);p.add_argument('json',help='Path to a JSON document, or - for standard input')
    for name in ['prepare','save','review','inspect','refresh','plan','apply','files','rehearse','shortlist']:
        p=cmd.add_parser(name);p.add_argument('ids',type=get_ids)
        if name=='prepare':p.add_argument('--force',action='store_true');p.add_argument('--custom',help='One job only. JSON with edits and optional cover letter.')
        if name=='shortlist':
            p.add_argument('--title',default='')
            p.add_argument('--output',help='Optional new local .zip path for offline review')
        if name=='apply':
            p.add_argument('--browser-handoff',action='store_true',help='Reserve one authorized job for direct Codex browser completion')
            p.add_argument('--scope',required=True)
            p.add_argument('--authorization',required=True)
            p.add_argument('--skip-input',action='store_true',help='Stop each application at a personal step without waiting for input')
    p=cmd.add_parser('simulate');p.add_argument('--scenario',default='success');p.add_argument('--site',default='Greenhouse',choices=['Greenhouse','Lever','Ashby','SmartRecruiters','Workday'])
    p=cmd.add_parser('map');p.add_argument('ids',type=get_ids);p.add_argument('--inspect',action='store_true')
    p=cmd.add_parser('read-page');p.add_argument('url')
    a=parser.parse_args()
    init()
    if a.op in ('map','read-page'):
        import page_reader as reader
        return reader.mapped(a.ids,a.inspect) if a.op=='map' else reader.summary(sources.from_url(a.url))
    if a.op=='doctor':return workspace.diagnostics()
    if a.op=='network':return connections.overview()
    if a.op=='pipeline':return connections.pipeline()
    if a.op=='who':
        with conn() as db:
            job=int(a.company[1:]) if a.company.startswith('#') and a.company[1:].isdigit() else None
            company=read_job(db,job)['company'] if job else a.company
            people=connections.at(db,company,job)
        return dict(company=company,count=len(people),people=people[:40])
    if a.op=='people-import':
        path=Path(a.file)
        if path.suffix.lower()=='.csv':return connections.add(connections.parse_csv(path.read_text(encoding='utf-8-sig',errors='replace')))
        return connections.add(input_json(a.file))
    if a.op=='referral':return connections.mark(a.id,a.person,a.status,a.note)
    if a.op=='status':
        d=workspace.snapshot()
        return dict(jobs=len(d['jobs']),matches=sum(x['matches'] and x['stage'] in workspace.active_stages for x in d['jobs']),
            saved=sum(j['saved'] for j in d['jobs']),prepared=sum(j['stage']=='ready' for j in d['jobs']),
            submitted=sum(x['status']=='confirmed' for x in d['attempts']),live_submission='locked unless a specific apply batch is authorized',
            master=d['master'],database=str(core.DB),gmail_desktop=d['gmail'],sources=len(d['sources']),source_errors=[x for x in d['sources'] if x['issue']])
    if a.op=='alerts':
        from alerts import extract
        return extract(Path(a.eml).read_bytes())
    if a.op=='mail-query':return {'query':inbox.gmail_query()}
    if a.op=='mail-import':return inbox.ingest(input_json(a.json))
    if a.op=='sync':return inbox.sync()
    if a.op=='inbox':return workspace.snapshot()['mail']
    if a.op=='applications':return workspace.snapshot()['attempts']
    if a.op=='boards':return workspace.snapshot()['sources']
    if a.op in ('profile','settings'):
        with conn() as db:return profile(db) if a.op=='profile' else preferences(db)
    if a.op in ('set-profile','set-settings'):
        d=input_json(a.json)
        if a.op=='set-settings':
            with conn() as db:sources.specs(preferences(db)|d,True)
        core.config_update(a.op[4:],d);return dict(updated=list(d))
    if a.op in ('find','list'):
        if a.op=='find':workspace.prepare_count(a.prepare)
        run=sources.discover(deep=a.deep,only=a.only) if a.op=='find' else None
        checked=set(run.pop('seen')) if run else set()
        with conn() as db:rows=workspace.list_jobs(db)
        out=[];seen=set()
        for j in sorted(rows,key=lambda j:(j[a.sort],j['score'],j['posted']),reverse=True):
            if run and (a.new and j['id'] not in run['added'] or (a.only or a.prepare) and j['id'] not in checked):continue
            if a.stage and j['stage']!=a.stage:continue
            if not a.all and not a.stage and (not j['matches'] or j['stage'] not in workspace.active_stages):continue
            if a.hours and (not j['posted'] or now()-j['posted']>a.hours*3600):continue
            if a.salary and (j.get('pay_max') or j.get('pay_min') or 0)<a.salary:continue
            if a.source and a.source.casefold() not in [x.casefold() for x in j['sources']]:continue
            if a.remote and j.get('mode')!='Remote':continue
            if a.watch and 'Watchlist' not in j['why']:continue
            if a.min_score>j['score']:continue
            hay=core.words(' '.join([j['title'],j['company'],j['location'],*j['skills']])).split()
            if not set(core.words(a.query).split()).issubset(set(hay)):continue
            ident=(core.company_key(j['company']),core.words(j['role']))
            if a.unique and ident in seen:continue
            seen.add(ident)
            out.append({k:j[k] for k in ['id','company','role','location','mode','score','skills','gaps','flags','safety','pay_min','pay_max','source','stage','url','posted','people'] if k in j})
        response=dict(scan=run,count=len(out),jobs=out[:max(0,a.limit)])
        if run and a.prepare:
            response['packages']=workspace.prepare_best([j['id'] for j in out],min(a.prepare,max(0,a.limit)))
            selected={item['job'] for item in response['packages']['done']}
            with conn() as db:
                for j in out:
                    if j['id'] in selected:j['stage']=read_job(db,j['id'])['stage']
            response['jobs']=sorted(out,key=lambda j:j['id'] not in selected)[:max(0,a.limit)]
        return response
    if a.op=='add':
        items=[dict(url=x) for x in a.urls]
        if a.json:
            data=input_json(a.json);items+=data if isinstance(data,list) else [data]
        return workspace.execute_task('import',dict(items=items),lambda *a:None,lambda:False)
    if a.op=='job':return workspace.detail(a.id)
    if a.op=='attach':return sources.attach(a.id,a.value)
    if a.op in ('brief','research'):
        with conn() as db:
            j=read_job(db,a.id)
            core.safeguards.ensure_job(j)
            return dict(company=j['company'],role=j['role'],url=j['url'],brief=applications.bundle(db,j)[1],gaps=j['gaps'],skills=j['skills'])
    if a.op=='note':return core.action(a.id,'note',a.value)['note']
    if a.op=='answer':answers.set_answer(a.id,a.label,a.value);return {'updated':a.id}
    if a.op=='record':return core.action(a.id,'manual',a.value)['stage']
    if a.op=='resolve':applications.reconcile(a.id,a.outcome=='sent',a.proof);return {'resolved':a.id}
    if a.op=='stage':return core.action(a.id,'stage',a.value)['stage']
    if a.op=='save':
        with conn(True) as db:
            for idx in a.ids:
                j=read_job(db,idx)
                db.execute('update jobs set saved=1 where id=?',(idx,))
                if j['stage']=='new':core.stage(db,idx,'saved')
        return {'saved':a.ids}
    if a.op=='shortlist':
        import shortlists
        dest=Path(a.output).resolve() if a.output else None
        if dest and (dest.suffix.lower()!='.zip' or dest.exists() or not dest.parent.is_dir()):
            raise ValueError('Choose a new .zip filename in an existing folder.')
        with conn() as db:
            items=[]
            for idx in a.ids:
                rows=core.files_for(db,idx)
                if not rows:raise ValueError(f'Prepare documents first for job #{idx}.')
                items.append(dict(job=idx,batch=rows[0]['batch']))
        key=shortlists.save(items,a.title)
        if dest:
            _,raw=shortlists.archive(key)
            with dest.open('xb') as file:file.write(raw)
        return dict(shortlist=key,ids=a.ids,view='#shortlist-'+key,output=str(dest) if dest else None)
    if a.op=='files':
        with conn() as db:return {i:core.files_for(db,i) for i in a.ids}
    if a.op in ('inspect','refresh','prepare','rehearse'):
        if a.op=='prepare' and a.custom:
            if len(a.ids)!=1:raise ValueError('A custom edit file needs one role.')
            return tailoring.prepare(a.ids[0],custom=input_json(a.custom))
        return workspace.execute_task(a.op,{'ids':a.ids,'force':getattr(a,'force',False)},lambda *a:None,lambda:False)
    if a.op=='review':
        with conn() as db:return {i:applications.review(db,read_job(db,i)) for i in a.ids}
    if a.op=='plan':return applications.plan(a.ids)
    if a.op=='apply':return applications.execute(a.ids,a.scope,a.authorization,browser_handoff=a.browser_handoff,skip_input=a.skip_input)
    if a.op=='simulate':return applications.trial(a.scenario,a.site)
if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    try:print(dump(cli()))
    except Exception as exc:
        print(dump({'error':str(exc)[:600]}));sys.exit(1)
