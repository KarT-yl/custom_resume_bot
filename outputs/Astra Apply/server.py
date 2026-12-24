"""Loopback-only dashboard. Live execution is deliberately not an HTTP action."""
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from urllib.parse import urlsplit,quote
import json,mimetypes,os,threading,sys,time,base64,secrets,traceback,io,zipfile
from core import (ROOT,HOME,conn,init,digest,config_update,action,event,now,read_job,stage,Path)
import workspace as ws
import sources,applications,answers,inbox,shortlists,connections

PORT=int(os.getenv('ASTRA_PORT','48771'))
WEB=ROOT/'web'
def verified(path,root):
    p=Path(path).resolve()
    if not p.is_relative_to(root.resolve()) or not p.is_file():raise ValueError('Local file unavailable.')
    return p
def attachment(idx,mode):
    with conn() as db:
        if mode=='evidence':
            r=db.execute('select evidence from attempts where id=?',(idx,)).fetchone()
            if not r or not r[0]:raise ValueError('No proof image.')
            return verified(r[0],HOME/'proof')
        r=db.execute("select * from files where id=?",(idx,)).fetchone()
        if not r:raise ValueError('File not found.')
        f=verified(r['path'],HOME/'vault')
        if digest(f.read_bytes())!=r['sha']:raise ValueError('File differs from the saved record.')
        if mode=='preview':return verified(f.parent/('letter.png' if r['kind'].startswith('letter') else 'resume.png'),HOME/'vault')
        return f
def package(idx):
    """Bundle one exact document version, without any notes or profile records."""
    with conn() as db:
        r=db.execute('select batch,job from files where id=?',(idx,)).fetchone()
        if not r:raise ValueError('Package unavailable.')
        members=db.execute('select id,kind from files where job=? and batch=? order by id',(r['job'],r['batch'])).fetchall()
    if len(members)!=4 or {m['kind'] for m in members}!={'resume','letter','pdf','letter_pdf'}:raise ValueError('Incomplete package.')
    data=io.BytesIO()
    with zipfile.ZipFile(data,'w',zipfile.ZIP_DEFLATED) as archive:
        for member in members:
            f=attachment(member['id'],'file')
            archive.writestr(f.name,f.read_bytes())
            if member['kind']=='resume':name=f.stem+'_Application.zip'
    return name,data.getvalue()
def post_action(server,path,d):
    if path=='task':return server.jobs.start(d['kind'],d.get('data',{}))
    if path=='stop':return server.jobs.cancel(int(d['id']))
    if path=='settings':
        with conn() as db:cfg=ws.preferences(db)|d
        sources.specs(cfg,True)
        config_update(path,d)
    elif path=='profile':config_update(path,d)
    elif path=='job':action(int(d['id']),d['op'],d.get('value'))
    elif path=='batch':
        if d['op'] not in ('archive','save'):raise ValueError('Unsupported bulk change.')
        with conn(True) as db:
            n=0
            for idx in ws.ids_checked(d['ids']):
                j=read_job(db,idx)
                if j['stage'] in ws.LOCKED:continue
                if d['op']=='archive':stage(db,idx,'archived')
                else:
                    db.execute("update jobs set saved=1 where id=?",(idx,))
                    if j['stage']=='new':stage(db,idx,'saved')
                n+=1
            return {'count':n}
    elif path=='connections':
        raw=base64.b64decode(d['csv'],validate=True).decode('utf-8-sig',errors='replace')
        return connections.add(connections.parse_csv(raw))
    elif path=='referral':
        if d.get('ask'):return connections.set_status(int(d['ask']),d['status'])
        return connections.mark(int(d['job']),int(d['person']),d.get('status','asked'))
    elif path=='who':
        with conn() as db:return {'company':str(d['company'])[:140],'people':connections.at(db,str(d['company'])[:140])[:60]}
    elif path=='answer':answers.set_answer(int(d['id']),d['label'],d.get('value',''))
    elif path=='alerts':
        from alerts import extract
        return {'items':extract(base64.b64decode(d['eml'],validate=True))}
    elif path=='inbox':
        if 'eml' in d:rows=[inbox.parse_eml(base64.b64decode(d['eml'],validate=True))]
        else:rows=[{k:d.get(k,'') for k in ('sender','subject','snippet')}]
        if not rows[0].get('subject'):raise ValueError('A message subject is required.')
        return inbox.ingest(rows,True)
    elif path=='review':inbox.review_message(d['key'],int(d.get('id') or 0),d.get('accept') is True)
    elif path=='resolve':applications.reconcile(int(d['id']),d['found'] is True,d['proof'])
    elif path=='disconnect':
        if d.get('confirm')!='disconnect':raise ValueError('Confirm disconnect.')
        inbox.SECRET.unlink(missing_ok=True)
    elif path=='shutdown':
        if server.jobs.stops:raise ValueError('Finish or cancel current tasks before quitting.')
        threading.Thread(target=server.shutdown,daemon=True).start()
    else:raise ValueError('No such dashboard action.')
    return {'ok':True}
class Handler(BaseHTTPRequestHandler):
    server_version='Crew Apply'
    sys_version=''
    def log_message(self,*args):pass
    def reply(self,data,mime='application/json; charset=utf-8',code=200,download=None):
        if not isinstance(data,bytes):data=json.dumps(data,ensure_ascii=False,separators=(',',':')).encode()
        self.send_response(code)
        self.send_header('Content-Type',mime)
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Cross-Origin-Resource-Policy','same-origin')
        self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        if download:self.send_header('Content-Disposition',"attachment; filename*=UTF-8''"+quote(download))
        self.send_header('Content-Length',str(len(data)));self.end_headers()
        self.wfile.write(data)
    def permitted(self):
        host=f'127.0.0.1:{self.server.server_port}'
        origin=self.headers.get('Origin','http://'+host)
        return self.headers.get('Host')==host and origin=='http://'+host and self.headers.get('Sec-Fetch-Site','none') in ('none','same-origin')
    def serve(self):
        if not self.permitted():return self.reply({'error':'Local workspace only.'},code=403)
        path=urlsplit(self.path).path
        if path=='/health':return self.reply({'app':'Crew Apply','version':2,'pid':os.getpid()})
        if path.startswith('/api/'):
            if self.headers.get('X-Astra')!='workspace':return self.reply({'error':'Dashboard request required.'},code=403)
            suffix=path[5:]
            if self.command=='POST':
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<=4000000 or self.headers.get_content_type()!='application/json':raise ValueError('Use a JSON request under 4 MB.')
                d=json.loads(self.rfile.read(n))
                if type(d)!=dict:raise ValueError('Expected an object.')
                return self.reply(post_action(self.server,suffix,d))
            if suffix=='state':return self.reply(ws.snapshot())
            if suffix=='network':return self.reply(connections.overview())
            if suffix.startswith('job/'):return self.reply(ws.detail(int(suffix[4:])))
            if suffix.startswith('task/'):return self.reply(self.server.jobs.poll(int(suffix[5:])))
            return self.reply({'error':'Unknown dashboard command'},code=404)
        if self.command!='GET':return self.reply({'error':'Unsupported operation.'},code=405)
        parts=path.strip('/').split('/')
        if len(parts)==2 and parts[0]=='shortlist':
            name,data=shortlists.archive(parts[1])
            return self.reply(data,'application/zip',download=name)
        if len(parts)==2 and parts[0]=='package':
            name,data=package(int(parts[1]))
            return self.reply(data,'application/zip',download=name)
        if len(parts)==2 and parts[0] in ('file','preview','evidence'):
            mode,idx=parts
            f=attachment(int(idx),mode)
            return self.reply(f.read_bytes(),mimetypes.guess_type(f.name)[0] or 'application/octet-stream',download=f.name if mode=='file' else None)
        if path=='/':path='/index.html'
        if path not in ('/index.html','/app.js','/icons.js','/style.css','/logo.svg','/hero.svg','/font.woff2','/display.woff2'):
            return self.reply({'error':'Not found.'},code=404)
        f=verified(WEB/path[1:],WEB)
        mime={'.js':'application/javascript','.css':'text/css','.svg':'image/svg+xml','.woff2':'font/woff2'}.get(f.suffix,'text/html; charset=utf-8')
        return self.reply(f.read_bytes(),mime)
    def handle_safe(self):
        try:self.serve()
        except (ConnectionError,BrokenPipeError):return
        except (ValueError,KeyError,TypeError,AttributeError,IndexError) as exc:self.reply({'error':str(exc)[:350]},code=400)
        except Exception as exc:
            with (HOME/'errors.log').open('a',encoding='utf-8') as log:traceback.print_exc(file=log)
            self.reply({'error':'Unable to complete this request. See the local error log.'},code=500)
    do_GET=do_POST=handle_safe
class Server(ThreadingHTTPServer):
    allow_reuse_address=False
    def __init__(self,port):
        super().__init__(('127.0.0.1',port),Handler)
        self.jobs=ws.Queue()
        self.next_tick=0
    def service_actions(self):
        if time.monotonic()>=self.next_tick:
            self.next_tick=time.monotonic()+60
            self.jobs.tick()
def main():
    with Server(PORT) as http:
        init();ws.recover()
        try:http.serve_forever()
        finally:http.jobs.executor.shutdown(wait=True,cancel_futures=True)
if __name__=='__main__':main()
