"""Offline tests for the writing rules on hand-written bullets. All text is made up."""
import json,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bullet_rules as R
MASTER='Trained 40 people. Built 3 tools on S/4HANA.'
def draft():
    e={f'{i}.0':f'Built AI agent number {chr(65+i)} for a team' for i in range(7,13)}
    e.update({f'{i}.0':f'Wrote report {chr(65+i)} in SQL' for i in (14,15,17,18,20,21)})
    e['extra']={'15':['Explained the first result'],'18':['Explained the second result'],'21':['Explained the third result']}
    return e
class Rules(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.vault=Path(self.tmp.name)
    def tearDown(self):self.tmp.cleanup()
    def found(self,e,facts=()):return R.problems(e,MASTER,self.vault,1,set(facts))
    def save(self,job,e):
        d=self.vault/str(job)/'batch';d.mkdir(parents=True);(d/'edits.json').write_text(json.dumps(e),encoding='utf8')
    def test_good_draft(self):self.assertEqual(self.found(draft()),[])
    def test_too_few_bullets(self):
        e=draft();del e['extra']['18'];self.assertIn('at least 3',self.found(e)[0])
    def test_ai_work_required(self):
        e=draft()
        for i in range(7,10):e[f'{i}.0']=f'Wrote document {chr(65+i)}'
        self.assertIn('AI work',self.found(e)[0])
    def test_reused_bullet(self):
        self.save(2,draft());self.assertEqual(len(self.found(draft())),15)
    def test_same_job_can_be_rebuilt(self):
        self.save(1,draft());self.assertEqual(self.found(draft()),[])
    def test_unknown_number(self):
        e=draft();e['7.0']='Built 25 AI agents'
        self.assertIn("['25']",self.found(e)[0]);self.assertEqual(self.found(e,{'25'}),[])
    def test_known_numbers(self):
        e=draft();e['7.0']='Trained 40 people on 3 AI tools for S/4HANA';self.assertEqual(self.found(e),[])
    def test_fact_file(self):
        f=self.vault/'facts.md';f.write_text('# Facts\n9 ignored\n## Numbers\n- 1,200 rows\n## Other\n77\n',encoding='utf8')
        self.assertEqual(R.fact_numbers(f),{'1200'})
if __name__=='__main__':unittest.main()
