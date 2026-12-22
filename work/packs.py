from pathlib import Path
import sys, json
sys.path.insert(0,str(Path.cwd()))
import core as c,tailoring as t,answers as ans,applications as a,sources
from PIL import Image
root=Path('../../work')
def run(i,category,lead,overrides,letter=None):
 sources.refresh(i)
 with c.conn() as db:
  j=c.read_job(db,i)
  qs=c.get(db,'inspection:'+str(i))['fields']
 for prefix,v in overrides.items():
  match=set(q['label'] for q in qs if q['label'].startswith(prefix))
  if len(match)!=1:raise ValueError(prefix)
  ans.set_answer(i,match.pop(),v)
 base=t.draft(j)
 # Use the configured experience bank for every role.
 if lead:base['7.0']=lead
 custom={'edits':base}
 if letter:custom['letter']=letter
 t.prepare(i,custom=custom,force=True)
 with c.conn() as db:
  files,_=a.bundle(db,j)
  folder=Path(files['pdf']['path']).parent
  for k in ['resume','letter']:
   im=Image.open(folder/(k+'.png'));im.thumbnail((430,556));im.save(root/f'{k}{i}.png')
  print(i,j['company'],folder.name,a.review(db,j)['blockers'],flush=True)
if __name__=='__main__':
 for item in json.loads((root/sys.argv[1]).read_text(encoding='utf8')):
  try:run(*item)
  except Exception as e:print(item[0],str(e)[:200],flush=True)
