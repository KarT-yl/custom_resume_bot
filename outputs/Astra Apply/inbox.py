"""Read-only Gmail and local message intake. No send, modify, or delete permissions."""
import safeguards
import base64,ctypes,hashlib,json,email,email.policy,re,time,threading,secrets,webbrowser
from datetime import datetime,timezone
from http.server import BaseHTTPRequestHandler,HTTPServer
from urllib.request import urlopen,Request
from urllib.parse import urlencode,urlsplit,parse_qs
from email.utils import parsedate_to_datetime
from pathlib import Path
from core import HOME,profile,conn,get,put,words,flat,dump,now,digest,unpack,event,stage,read_job,stamp

def category(body):
    tests=[
        ('rejected',r'not (?:be )?(?:moving|move|progressing|proceeding) (?:forward|with)|other candidates|not selected|not been selected|decided not to (?:pursue|move)|regret to inform|will not be advancing|not to proceed'),
        ('offer',r'offer of employment|we(?:.re| are) (?:delighted|pleased|excited) to offer|your offer letter|employment offer'),
        ('interview',r'invitation to interview|interview (?:request|invitation|availability|confirmation|schedule|with)|schedule (?:a|an|your|the) (?:\w+ ){0,3}(?:interview|call|screen)|invite you to (?:an |a )?interview|phone screen|next round'),
        ('received',r'application (?:has been |was )?(?:received|submitted)|thank(?:s| you) for (?:applying|your application)|received your application|application confirmation'),
        ('follow-up',r'assessment|next steps|recruiter|career opportunity|following up')]
    return next((key for key,pat in tests if re.search(pat,body,re.I)),'other')

def parse_eml(raw):
    msg=email.message_from_bytes(raw,policy=email.policy.default)
    part=msg.get_body(preferencelist=('plain','html'))
    body=part.get_content() if part else ''
    if part and part.get_content_type()=='text/html':
        from sources import text
        body=text(body)
    try:t=int(parsedate_to_datetime(msg.get('Date','')).timestamp())
    except Exception:t=now()
    return dict(sender=str(msg.get('From','')),subject=str(msg.get('Subject','')),ts=t,snippet=flat(body)[:1400],id=str(msg.get('Message-ID','')),security=safeguards.scan(body))

def ingest(messages,manual=False):
    if not isinstance(messages,list) or len(messages)>200:raise ValueError('Send up to 200 messages at a time.')
    count=0;matched=0;updated=0
    with conn(True) as db:
        pool=[unpack(r) for r in db.execute("select * from jobs where saved=1 or stage not in ('new','archived')")]
        for m in messages:
            subject=flat(m.get('subject',''))[:300];sender=flat(m.get('sender',''))[:240]
            snippet=flat(m.get('snippet',''))[:1400]
            ts=stamp(m.get('ts')) or now()
            key=digest(m.get('id') or [sender,subject,snippet])
            if db.execute("select 1 from mail where id=?",(key,)).fetchone():continue
            codes=safeguards.scan(' '.join(str(m.get(k,'')) for k in ('subject','sender','snippet')))
            codes=sorted(set(codes+[c for c in m.get('security',[]) if c in safeguards.LABELS]))
            cat=category(subject+' '+snippet)
            body=' '+words(subject+' '+snippet+' '+sender)+' '
            hits=[]
            for j in pool:
                co=' '+words(j['company'])+' '
                ref=words(j.get('ref') or '')
                if (len(ref)>=6 and ' '+ref+' ' in body) or (co in body and ' '+words(j['role'])+' ' in body):hits.append(j)
            job=hits[0] if len(hits)==1 else None
            if not manual and (not hits or (cat=='other' and not safeguards.blocked(codes))):continue
            if safeguards.blocked(codes):
                cat='security'
                subject='Message held for review'
                sender='Review the original in your mailbox'
                snippet=safeguards.reason(codes)+'. No links or instructions were followed. The application status is unchanged.'
            idx=job['id'] if job else None
            db.execute("insert into mail(id,ts,job,subject,sender,category,snippet) values(?,?,?,?,?,?,?)",(key,ts,idx,subject,sender,cat,snippet[:550]))
            count+=1
            if job:
                matched+=1
                event(db,idx,'inbox',job['company']+' · '+cat,subject)
                # Never create an application from arbitrary mail. Only advance a tracked, confirmed one.
                attempt=db.execute("select ts from attempts where job=? and status='confirmed'",(idx,)).fetchone()
                if attempt and ts>=attempt['ts'] and cat=='interview' and job['stage']=='applied':
                    stage(db,idx,cat);updated+=1
        put(db,'lastMail',now())
    return dict(added=count,matched=matched,advanced=updated)
def review_message(key,idx,accept):
    with conn(True) as db:
        m=db.execute('select * from mail where id=?',(key,)).fetchone()
        if not m:raise ValueError('Message not found.')
        if idx:
            j=read_job(db,idx)
            if accept and m['category'] in ('interview','rejected','offer'):
                if j['stage'] not in ('applied','interview','offer','rejected'):raise ValueError('Confirm the application before updating its outcome.')
                stage(db,idx,m['category'])
        db.execute('update mail set reviewed=1,job=? where id=?',(idx or None,key))

# Optional independent desktop connection. User secrets never enter the local HTTP responses.
SECRET=HOME/'gmail.dpapi'
class Blob(ctypes.Structure):
    _fields_=[('size',ctypes.c_uint32),('data',ctypes.c_void_p)]
def protect(data,decode=False):
    buf=ctypes.create_string_buffer(data);src=Blob(len(data),ctypes.addressof(buf));dst=Blob()
    fn=ctypes.windll.crypt32.CryptUnprotectData if decode else ctypes.windll.crypt32.CryptProtectData
    if not fn(ctypes.byref(src),None,None,None,None,1,ctypes.byref(dst)):raise ValueError('Windows could not protect your Gmail credentials.')
    try:return ctypes.string_at(dst.data,dst.size)
    finally:ctypes.windll.kernel32.LocalFree(ctypes.c_void_p(dst.data))
def save_secret(d):
    tmp=SECRET.with_suffix('.new');tmp.write_bytes(protect(dump(d).encode()));tmp.replace(SECRET)
def get_secret():return json.loads(protect(SECRET.read_bytes(),True))
def b64(b):return base64.urlsafe_b64encode(b).decode().rstrip('=')
def exchange(data):
    try:
        with urlopen(Request('https://oauth2.googleapis.com/token',data=urlencode(data).encode()),timeout=20) as r:return json.load(r)
    except Exception:raise ValueError('Google authorization failed. Reconnect with a desktop OAuth client.') from None
def connect(client,progress=lambda *a:None,opener=webbrowser.open):
    settings=client.get('installed',{})
    cid=settings.get('client_id','');secret=settings.get('client_secret','')
    if not cid.endswith('.apps.googleusercontent.com') or not secret:raise ValueError('Choose a Google desktop OAuth client JSON file.')
    token=secrets.token_urlsafe(36);verifier=secrets.token_urlsafe(56)
    codes=[]
    class Callback(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_GET(self):
            path=urlsplit(self.path);q=parse_qs(path.query)
            if self.headers.get('Host')!=f'127.0.0.1:{server.server_port}' or path.path!='/callback' or q.get('state')!=[token]:
                self.send_error(403);return
            codes.append(q.get('code',[''])[0]);self.send_response(200);self.send_header('Content-Type','text/plain');self.end_headers()
            self.wfile.write(b'You can close this tab and return to Astra Apply.')
    with HTTPServer(('127.0.0.1',0),Callback) as server:
        uri=f'http://127.0.0.1:{server.server_port}/callback'
        args=dict(client_id=cid,redirect_uri=uri,response_type='code',access_type='offline',prompt='consent',scope='https://www.googleapis.com/auth/gmail.readonly',state=token,code_challenge=b64(hashlib.sha256(verifier.encode()).digest()),code_challenge_method='S256')
        progress(0,1,'Waiting for Gmail consent in your browser')
        opener('https://accounts.google.com/o/oauth2/v2/auth?'+urlencode(args))
        end=time.monotonic()+180;server.timeout=1
        while not codes and time.monotonic()<end:server.handle_request()
    if not codes or not codes[0]:raise ValueError('Gmail connection cancelled or timed out.')
    auth=exchange(dict(client_id=cid,client_secret=secret,grant_type='authorization_code',code=codes[0],redirect_uri=uri,code_verifier=verifier))
    if not auth.get('refresh_token'):raise ValueError('No offline Gmail grant received.')
    save_secret(dict(client_id=cid,client_secret=secret,refresh_token=auth['refresh_token']))
    return {'connected':True}
def gmail_read(path,token):
    if not re.fullmatch(r'messages(?:/[a-zA-Z0-9_-]+)?\?.+',path):raise ValueError('Unexpected Gmail request.')
    try:
        with urlopen(Request('https://gmail.googleapis.com/gmail/v1/users/me/'+path,headers={'Authorization':'Bearer '+token}),timeout=15) as res:return json.load(res)
    except Exception:raise ValueError('Could not read Gmail. Check the connection.') from None
def gmail_query():
    with conn() as db:
        tracked=[unpack(r) for r in db.execute("select * from jobs where stage in ('ready','applying','uncertain','applied','interview','offer') or saved=1 order by seen desc")]
    keys=list(dict.fromkeys(words(j['company']) for j in tracked if words(j['company']) and not safeguards.blocked(j.get('safety'))))
    if not keys:return ''
    return 'newer_than:45d -in:sent -in:trash -in:spam {'+' '.join('"'+x+'"' for x in keys[:35])+'} {subject:application subject:interview subject:offer subject:assessment subject:"next steps" subject:"thank you" subject:"thanks for applying" subject:opportunity}'
def sync(progress=lambda *a:None):
    if not SECRET.exists():raise ValueError('Use the Codex Gmail connection or connect a desktop account first.')
    q=gmail_query()
    if not q:return {'added':0,'matched':0,'advanced':0}
    token=exchange(get_secret()|dict(grant_type='refresh_token'))['access_token']
    items=gmail_read('messages?'+urlencode(dict(q=q,maxResults=60)),token).get('messages',[])
    batch=[]
    for i,row in enumerate(items):
        progress(i,len(items),'Checking recent application messages')
        d=gmail_read('messages/'+row['id']+'?format=metadata&metadataHeaders=From&metadataHeaders=Subject&fields=id,internalDate,snippet,payload(headers)',token)
        h={v['name'].lower():v['value'] for v in d['payload']['headers']}
        batch.append(dict(id=d['id'],subject=h.get('subject',''),sender=h.get('from',''),ts=d['internalDate'],snippet=d.get('snippet','')))
    return ingest(batch)
