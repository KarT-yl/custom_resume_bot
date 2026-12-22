"""Start a temporary local dashboard and run the interactive Edge regression suite."""
import os,sys,tempfile,threading,subprocess
from pathlib import Path
app=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(app))
with tempfile.TemporaryDirectory(prefix='Astra-ui-') as temp:
    os.environ['ASTRA_DATA']=temp
    os.environ['PYTHONUTF8']='1'
    import core,server,workspace,sources,tailoring
    if core.HOME!=Path(temp):raise SystemExit('Test requires a clean process.')
    core.init()
    # The UI may test a scan, but it cannot reach any live board in this process.
    import network
    def deny(*a,**kw):raise RuntimeError('Internet disabled in interface tests')
    network.addresses=deny
    def mock_scan(progress,deep=False,only=None,cancel=None):
        progress(0,1,'Reading example board')
        j=dict(title='Product Analyst',company='Sample Data',location='Chicago, IL',
                description='Support data quality using SQL and Power BI. Two years of experience required.',posted=core.now())
        row=sources.import_row(j)
        second=sources.import_row(j|dict(company='Demo Company',title='Business Analyst'))
        ids=[x['id'] for x in (row,second)]
        return dict(added=ids,seen=ids,matched=2,cached=0,errors=[])
    sources.discover=mock_scan
    core.config_update('profile',dict(preferred='Demo',email='test@example.test',phone='2025550119',linkedin='https://example.test/profile'))
    for org,title in [('Sample Labs','Data Analyst'),('Example Org','Implementation Consultant')]:
        sources.import_row(dict(title=title,company=org,location='Chicago, IL',description='Use Excel, Power BI and SQL to report on and improve business processes.',posted=core.now()))
    runtime=Path(sys.executable).resolve().parents[1]/'node'
    node=runtime/'bin'/'node.exe'
    with server.Server(0) as http:
        thread=threading.Thread(target=http.serve_forever,daemon=True)
        thread.start()
        try:
            run=subprocess.run([str(node) if node.is_file() else 'node',str(app/'tests/dashboard.cjs'),str(http.server_port)],
                env=dict(os.environ,NODE_PATH=str(runtime/'node_modules')),timeout=180)
            if run.returncode:raise SystemExit(run.returncode)
            s=workspace.snapshot()
            assert s['attempts']==[]
            assert len(s['files'])==8 and len(s['mail'])==2
            assert len([m for m in s['mail'] if m['category']=='security' and m['reviewed']])==1
            assert len(s['shortlists'])==1 and len(s['shortlists'][0]['items'])==2
            assert s['profile']['answers']=={'What is your preferred shift?':'Daytime'}
            assert s['profile']['phoneType']=='Mobile'
            assert s['profile']['experience'][0]['company']=='Demo employer'
            assert s['profile']['experience'][0]['start']=='2024-03'
            assert len(s['profile']['education'])==1
            assert s['settings']['maxYears']==4
            assert workspace.detail(1)['job']['note']=='UI regression note'
            assert len(s['jobs'])==7
            assert len([j for j in s['jobs'] if j['safety'] and not j['matches']])==1
            assert not any(j.get('needs_copy') for j in s['jobs'])
            print('Verified isolated database, answers, files, notes, inbox and empty application ledger.')
        finally:
            http.shutdown();thread.join(timeout=3)
            http.jobs.executor.shutdown(wait=True,cancel_futures=True)
