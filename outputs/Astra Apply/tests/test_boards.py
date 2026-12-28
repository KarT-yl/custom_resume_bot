"""Workable, Recruitee, Personio and Pinpoint. Samples are written by hand to the field shapes the vendors serve. No network."""
import unittest
from unittest.mock import patch
from test_astra import Isolated,record,job,core,applications,sources,workspace
import network
BODY='<p>Use SQL and Python to build dashboards.</p><ul><li>1+ years of experience</li></ul>'
def wk(**k):
    return dict(title='Data Analyst',shortcode='81B46579FE',code='',employment_type='Full-time',telecommuting=False,url='https://apply.workable.com/j/81B46579FE',
        application_url='https://apply.workable.com/j/81B46579FE/apply',published_on='2026-12-20',created_at='2026-12-19',country='France',city='Paris',state='Île-de-France',
        experience='',locations=[dict(country='France',countryCode='FR',city='Paris',region='Île-de-France',hidden=False)],description=BODY)|k
CHICAGO=dict(country='United States',countryCode='US',city='Chicago',region='Illinois',hidden=False)
def rec(**k):
    return dict(id=2867588,slug='data-analyst',title='Data Analyst',company_name='Acme',careers_url='https://acme.recruitee.com/o/data-analyst',
        careers_apply_url='https://acme.recruitee.com/o/data-analyst/c/new',status='published',published_at='2026-12-15 10:26:39 UTC',close_at=None,
        employment_type_code='fulltime_permanent',remote=False,hybrid=True,on_site=False,location='Chicago, Illinois, United States',
        locations=[dict(name='Chicago',city='Chicago',state='Illinois',country='United States',country_code='US')],
        salary=dict(min=None,max=None,period=None,currency=None),description=BODY,requirements='<p>Excel</p>')|k
XML='''<?xml version="1.0" encoding="UTF-8"?><workzag-jobs><position><id>2919702</id><office>Munich</office><additionalOffices><office>Chicago</office></additionalOffices>
<name>Data Analyst</name><jobDescriptions><jobDescription><name>Your role</name><value><![CDATA[<p>Use SQL &amp; Python.</p>]]></value></jobDescription></jobDescriptions>
<employmentType>permanent</employmentType><seniority>entry-level</seniority><schedule>full-time</schedule><createdAt>2026-12-03T10:48:46+00:00</createdAt></position></workzag-jobs>'''
EMPTY='<?xml version="1.0" encoding="UTF-8"?><workzag-jobs></workzag-jobs>'
UID='a2b2e5d1-66f7-4406-852b-9b943b174986'
def pin(**k):
    return dict(id='623615',title='Data Analyst',url='https://acme.pinpointhq.com/en/postings/'+UID,path='/en/postings/'+UID,workplace_type='onsite',
        employment_type_text='Permanent - Full Time',deadline_at='2099-01-16T23:59:59+00:00',compensation_minimum=85000.0,compensation_maximum=95000.0,compensation_currency='USD',
        compensation_frequency='year',compensation_visible=True,description=BODY,key_responsibilities='<p>Report KPIs</p>',skills_knowledge_expertise='',benefits='',
        job=dict(id='1',requisition_id=''),location=dict(city='Chicago',name='Loop',province='Illinois'))|k
def feed(src,b,data):
    with patch.object(sources,'api',return_value=data):return list(sources.feed_jobs(src,b,'Given Name'))
class Boards(Isolated):
    def test_workable_merges_places(self):
        rows=[wk(),wk(city='Chicago',state='Illinois',country='United States',locations=[CHICAGO]),wk(shortcode='B2',title='Other',telecommuting=True,locations=[])]
        a,b=feed('Workable','acme',dict(name='Acme',jobs=rows))
        self.assertEqual((a['company'],a['country'],a['location']),('Acme','US','Chicago, Illinois, United States / Paris, Île-de-France, France'))
        self.assertEqual((a['binding'],a['posted']),(['Workable','acme','81B46579FE'],core.stamp('2026-12-20')))
        self.assertIn('dashboards',a['description'])
        self.assertEqual((b['mode'],b['country']),('Remote','Other'))
    def test_recruitee(self):
        a,=feed('Recruitee','acme',dict(offers=[rec(),rec(slug='x',status='closed')]))
        self.assertEqual((a['mode'],a['country'],a['type'],a['posted']),('Hybrid','US','fulltime permanent',core.stamp('2026-12-15T10:26:39+00:00')))
        self.assertIn('Excel',a['description']);self.assertNotIn('pay_min',a)
        paid,=feed('Recruitee','acme',dict(offers=[rec(salary=dict(min='85000',max='95000',period='year',currency='USD'))]))
        self.assertEqual((paid['pay_min'],paid['pay_max']),(85000,95000))
        euro,=feed('Recruitee','acme',dict(offers=[rec(salary=dict(min=85000,max=95000,period='year',currency='EUR'))]))
        self.assertNotIn('pay_min',euro)
        part,=feed('Recruitee','acme',dict(offers=[rec(employment_type_code='parttime_permanent')]))
        self.assertFalse(core.qualifies(part,core.SETTINGS|dict(locations='Chicago')))
    def test_personio(self):
        with patch.object(sources,'fetch',side_effect=[EMPTY,XML]) as get:a,=sources.feed_jobs('Personio','acme','Acme')
        self.assertEqual([c.args[0] for c in get.call_args_list],['https://acme.jobs.personio.de/xml?language=en','https://acme.jobs.personio.de/xml'])
        self.assertEqual((a['location'],a['country'],a['url']),('Chicago / Munich','US','https://acme.jobs.personio.de/job/2919702'))
        self.assertIn('Use SQL & Python.',a['description']);self.assertEqual(a['type'],'full-time permanent')
        with patch.object(sources,'fetch',return_value=XML) as get:list(sources.feed_jobs('Personio','acme.jobs.personio.com','Acme'))
        self.assertTrue(get.call_args.args[0].startswith('https://acme.jobs.personio.com/xml'))
        with patch.object(sources,'fetch',return_value='<html'),self.assertRaises(network.FetchError):sources.positions('acme')
    def test_personio_entities_are_not_read(self):
        bad='<!DOCTYPE x [<!ENTITY f SYSTEM "file:///etc/passwd">]>'+XML.split('?>',1)[1].replace('Munich','&f;')
        with patch.object(sources,'fetch',return_value=bad):a,=sources.feed_jobs('Personio','acme','Acme')
        self.assertNotIn('root:',str(a))
    def test_pinpoint(self):
        a,=feed('Pinpoint','acme',dict(data=[pin()]))
        self.assertEqual((a['binding'][2],a['pay_max'],a['posted'],a['mode'],a['location']),(UID,95000,0,'On-site','Chicago, Illinois'))
        hidden,=feed('Pinpoint','acme',dict(data=[pin(compensation_visible=False)]))
        self.assertNotIn('pay_min',hidden)
        gbp,=feed('Pinpoint','acme',dict(data=[pin(compensation_currency='GBP')]))
        self.assertNotIn('pay_min',gbp)
    def test_links(self):
        for url,want in {'https://apply.workable.com/acme/j/81B46579FE/':['Workable','acme','81B46579FE'],'https://acme.recruitee.com/o/data-analyst/c/new':['Recruitee','acme','data-analyst'],
            'https://acme.jobs.personio.de/job/2919702?language=en':['Personio','acme','2919702'],'https://acme.jobs.personio.com/job/2919702':['Personio','acme.jobs.personio.com','2919702'],
            'https://acme.pinpointhq.com/en/postings/'+UID:['Pinpoint','acme',UID],'https://apply.workable.com/j/81B46579FE':None,'https://acme.recruitee.com.evil.example/o/x':None}.items():
            with self.subTest(url):self.assertEqual(sources.identify(url),want)
    def test_settings_and_search(self):
        for s in sources.FEED_ONLY:self.assertIn((s,'acme','Acme'),sources.specs(core.SETTINGS|dict(boards=s+' | acme | Acme')))
        with self.assertRaises(ValueError):sources.specs(core.SETTINGS|dict(boards='Pinpoint | evil.example/x | X'))
        with patch.object(sources,'api',return_value=dict(name='Acme',jobs=[wk(),wk(shortcode='B2',title='Chef')])):
            self.assertEqual([j['title'] for j in sources.board_jobs(('Workable','acme','Acme'),core.SETTINGS|dict(titles='data analyst'),False)],['Data Analyst'])
    def test_refresh_and_closed(self):
        with patch.object(sources,'api',return_value=dict(name='Acme',jobs=[wk()])):
            idx=record(sources.fetch_one(['Workable','acme','81B46579FE'],'Acme'))
            self.assertEqual(sources.refresh(idx)['id'],idx)
        with patch.object(sources,'api',return_value=dict(name='Acme',jobs=[])),self.assertRaises(network.FetchError):sources.refresh(idx)
        self.assertEqual(job(idx)['stage'],'archived')
    def test_app_never_opens_these_forms(self):
        idx=record(feed('Pinpoint','acme',dict(data=[pin()]))[0])
        with patch.object(applications,'worker',side_effect=AssertionError('Browser opened')),self.assertRaisesRegex(ValueError,'not supported'):applications.inspect_job(idx)
        self.assertTrue(any('not supported' in x for x in applications.plan([idx])['jobs'][0]['blockers']))
        with core.conn() as db:self.assertEqual(workspace.check_package(db,idx)['label'],'Apply on employer page')
if __name__=='__main__':unittest.main()
