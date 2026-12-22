from pathlib import Path
import sys,json,concurrent.futures as cf,re
sys.path.insert(0,str(Path.cwd()))
import core as c,applications as a
names={'whoop':'WHOOP','EliseAI':'EliseAI','ramp':'Ramp','openai':'OpenAI','opengov':'OpenGov','permitflow':'PermitFlow','maintainx':'MaintainX','rogo':'Rogo','workos':'WorkOS','socure':'Socure','elevenlabs':'ElevenLabs','decagon':'Decagon','highlevel':'HighLevel','webflow':'Webflow','chime':'Chime'}
jobs=json.loads(Path('../../work/'+sys.argv[1]+'.json').read_text())
def triage(i):
 try:
  j=jobs[i];b=j['company'];j['company']=names.get(b,b.title())
  with c.conn(True) as db:
   idx=c.write_job(db,j)[0];j=c.read_job(db,idx)
  if j['stage'] in c.LOCKED or j.get('safety'):return
  r=a.inspect_job(idx)
  with c.conn() as db:v=a.review(db,c.read_job(db,idx))
  print(i,idx,b,j['title'][:24],j['location'][:13],j.get('pay_min'),j.get('pay_max'),[q[:35] for q in v['scan']['missing'] if q!='Resume'][:5],r['status'],flush=True)
 except Exception as e:print(i,str(e)[:90],flush=True)
with cf.ThreadPoolExecutor(3) as pool:list(pool.map(triage,map(int,sys.argv[2:])))
