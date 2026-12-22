import sys,os,re,json,concurrent.futures as cf
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
import sources as s,core as c
with c.conn() as db:minimum=c.preferences(db)['minSalary']
def search(b):
 try:
  data=s.api(s.ASH+b+'?includeCompensation=true')
  jobs=[]
  for x in data['jobs']:
   if not x.get('isListed',True):continue
   t=x['title']
   if not re.search(r'analyst|implement|consultant|solutions engineer|operations associate|deployment|customer onboarding|AI enablement|project coordinator|business operations|product operations|technical account|AI strategist|client success associate|customer success associate|forward deployed strategist|AI adoption|AI specialist|technology associate|data operations',t,re.I):continue
   if re.search(r'\b(Sr|Senior|Manager|Lead|VP|Principal|Staff|Intern|Director|II[I-V]|Head|Security|Strategic Account|Credit|Tax|Investment|Legal|Accounting|Engineer II|Enterprise Sales|Payroll|Cyber|Financial Analyst|Counsel|Compliance)\b',t,re.I):continue
   j=s.ash(b,b,x)
   if j.get('type') not in ['FullTime','Full Time',''] or j.get('country')!='US' or (j.get('pay_max') or minimum)<minimum:continue
   if re.search(r'\b(?:[4-9]|1[0-9])\+? years? (?:of |in )',j['description'],re.I) and not re.search(r'\b[0123]\+? years? (?:of |in )',j['description'],re.I):continue
   jobs.append(j)
  return jobs
 except Exception as e:return []
names=list(dict.fromkeys(sys.argv[2:]))
with cf.ThreadPoolExecutor(7) as pool:
 rows=[j for a in pool.map(search,names) for j in a]
Path('../../work/'+sys.argv[1]+'.json').write_text(json.dumps(rows))
print(len(rows),len(set(j['company'] for j in rows)))
