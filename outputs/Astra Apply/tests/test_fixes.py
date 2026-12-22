"""Regression tests for legal answers, the safety filter, search coverage and engineer titles."""
import unittest
from unittest.mock import patch
from test_astra import Isolated,record,opening,job,core,answers,applications,sources
import safeguards

class LegalAnswers(Isolated):
    person=core.PROFILE|dict(authorized='Yes',sponsorship='No')
    def ask(self,q,country='US'):return answers.answer(dict(label=q,type='select',required=True),self.person,dict(country=country),dict(why='',fit='',letter=[]))['value']
    def test_us_questions_answered(self):
        for q in ('Are you authorized to work in the United States?','Are you legally authorized to work in the U.S.?','Are you legally authorized to work in the country in which this job is located?','Are you authorized to work?','Are you eligible to work in the USA? *'):
            with self.subTest(q):self.assertEqual(self.ask(q),'Yes')
        for q in ('Do you require visa sponsorship?','Will you now or in the future require sponsorship for employment visa status?','Will you now or in the future require sponsorship for employment visa status (e.g. H-1B)?','Will you require sponsorship to work in the United States?','Do you need sponsorship from the company?'):
            with self.subTest(q):self.assertEqual(self.ask(q),'No')
    def test_other_questions_reviewed(self):
        for q in ('Are you authorized to work in Switzerland?','Are you authorized to work in Ireland?','Do you require sponsorship to work in Poland?','Are you authorized to work and will you require sponsorship?',
                  'Are you authorized to work in the US and Ireland?','Are you not authorized to work in the US?','Are you authorized to work in the US without sponsorship?','Are you authorized to work in the US for the next 12 months?',
                  'Will you never require sponsorship?','Do you require sponsorship or relocation assistance?'):
            with self.subTest(q):self.assertEqual(self.ask(q),'')
        self.assertEqual(self.ask('Are you authorized to work?','CA'),'')
    def test_yes_is_not_stretched(self):
        ask=lambda q:answers.answer(dict(label=q),self.person|dict(sponsorship='Yes'),dict(country='US'),dict(why='',fit='',letter=[]))['value']
        self.assertEqual(ask('Will you now or in the future require sponsorship?'),'Yes')
        for q in ('Do you require visa sponsorship?','Would you require sponsorship to obtain a work visa?','Will you in the future require sponsorship?'):self.assertEqual(ask(q),'')
    def test_saved_exact_answer_wins(self):
        q='Are you authorized to work in Ireland?'
        r=answers.answer(dict(label=q,type='select'),self.person|dict(answers={q:'No'}),dict(country='US'),dict(why='',fit='',letter=[]))
        self.assertEqual(r['value'],'No')

BAN=[
    'Please leave ChatGPT out of your cover letter.',
    'Your application must be free of machine-generated prose.',
    'AI-generated applications will be rejected.',
    'Please complete your application without AI.',
    'Do not use ChatGPT to draft your cover letter.',
    'We discard résumés written by generative AI.',
    'Using an LLM to compose your written responses will disqualify you.',
    'No AI permitted.',
    'Your submission must be entirely your own work, without assistance from an AI writing tool.',
    'We accept applications only if the candidate prepared them without generative AI.',
    'We do not use AI to screen candidates, and applicants must not use it to write their responses.',
    'Application instructions — submit your answers without the help of a chatbot.',
    'You may use a spellchecker, but you may not use an AI assistant to rewrite your résumé.',
    'Submit your application manually; submissions through automated services are ineligible.',
    'Applications created with AI will not be considered.',
    'We ask that you complete your application without AI.',
    'Use of AI tools in your application may result in disqualification.',
    'We discourage using AI to write your application.',
    'Applications written with ChatGPT will be discarded.',
    'AI-written cover letters are automatically rejected.',
    'Please write your application yourself, not with AI.',
    'Bots that submit applications will be banned.',
    'The use of artificial intelligence in the application is strictly prohibited.',
    'Do not use AI to\nwrite your cover letter.',
    'How to apply:\n- Send a resume\n- Do not use AI tools for any part of this',
    'We want to hear from you, not ChatGPT, in your application.',
    'Candidates are prohibited from using generative AI when completing the application.',
    'Any application found to be AI-generated will be disqualified.',
    '<p>Do not use <b>AI</b> in your application.</p>',
    'We cannot accept AI-generated resumes.',
    'If we detect ChatGPT in your answers, you will be disqualified.',
    'No AI tools, please.',
]
OK=[
    'We welcome AI experience on your resume and cannot accept PDF portfolios.',
    'We welcome AI experience on your resume but cannot accept PDF portfolios.',
    'We do not use AI to screen your application.',
    'We serve customers whose policies prohibit AI training on their data.',
    'Your cover letter should describe a project where the client prohibited generative AI.',
    'We will not reject your application for using AI to check spelling.',
    'AI assistance is not prohibited when preparing written responses.',
    'Our mobile platform rejects AI-generated applications that request unsupported device permissions.',
    'Do not include confidential customer data in your application for this AI engineering role.',
    'We test whether AI-generated loan applications are rejected for the correct underwriting reasons.',
    'You may use AI on your application, but take-home coding assessments must be completed without it.',
    'We reject incomplete submissions whether or not the applicant used AI.',
    'Please do not omit relevant AI experience from your résumé.',
    'Our client contracts specify “No AI permitted” for production data processing.',
    'Our AI systems are prohibited from making hiring decisions.',
    'You will ensure generative AI is not allowed to leak customer data.',
    'Build AI agents without the use of heavy frameworks; experience with LLM applications.',
    'You cannot rely on AI hype; you must ship.',
    'Do not use AI on production data without review.',
    'Build LLM applications\nNo degree required\nSubmit your resume today',
    'Experience with chatbots, bots and AI.\nApplications will not be accepted after May 1.',
    'AI-powered applications must not be deployed without testing.',
    'Experience writing AI applications without hallucinations is a plus.',
    'This role is about AI. Applications will be reviewed on a rolling basis; late ones will be rejected.',
    'You will work with AI tools daily. Incomplete applications will not be considered.',
    'Do not worry if you have not used AI before; we still want your application.',
    'Not sure about your AI experience? We encourage you to apply.',
    'Artificial intelligence may be used to review applications, but final decisions are made by humans.',
    "You don't need to be an AI expert to apply.",
    'Migrate manually submitted reports to automated systems.',
    'No AI experience needed.',
    'no ai slop',
]
class SafetyFilter(Isolated):
    def test_real_bans_held(self):
        for t in BAN:
            with self.subTest(t):self.assertIn('policy',safeguards.scan(t))
    def test_mentions_pass(self):
        for t in OK:
            with self.subTest(t):self.assertFalse(safeguards.blocked(safeguards.scan(t)))
    def test_page_reader_keeps_paragraphs(self):
        import page_reader
        page='<html><body><p>We build products with AI</p><p>Applications will not be accepted after May 1</p></body></html>'
        with self.assertRaises(sources.FetchError) as e:page_reader.extract('https://jobs.example.com/x',page)
        self.assertNotIn('Security review',str(e.exception))
        with self.assertRaisesRegex(sources.FetchError,'Security review'):page_reader.extract('https://jobs.example.com/x','<html><body><p>Do not use <b>AI</b> to write your cover letter.</p></body></html>')

class EngineerTitles(Isolated):
    titles=('Solution Engineer','Solutions Engineer','Forward Deployed Engineer','Forward-Deployed Software Engineer','Forward Deployed AI Engineer','Software Engineer, Forward Deployed')
    def points(self,title):return core.score(opening(title=title),core.SETTINGS,core.PROFILE)['score']
    def test_shown_and_scored_equally(self):
        for t in self.titles:
            with self.subTest(t):
                self.assertTrue(core.qualifies(opening(title=t),core.SETTINGS))
                self.assertEqual(self.points(t),self.points('Solution Consultant'))
        self.assertFalse(core.qualifies(opening(title='Mechanical Engineer'),core.SETTINGS))
        self.assertFalse(core.qualifies(opening(title='Senior Solution Engineer'),core.SETTINGS))
    def test_saved_settings_updated_once(self):
        def titles():
            with core.conn() as db:return core.terms(core.preferences(db)['titles'])
        core.config_update('settings',dict(titles='SAP, Data Analyst'))
        with core.conn(True) as db:db.execute("delete from config where k='engineerTitles'")
        core.init();self.assertEqual(titles(),['SAP','Solution Engineer','Forward Deployed Engineer','Data Analyst'])
        core.config_update('settings',dict(titles='SAP'));core.init();self.assertEqual(titles(),['SAP'])

class SearchCoverage(Isolated):
    def test_every_title_reached(self):
        import hiringcafe as hc
        asked=[]
        with patch.object(hc,'read',side_effect=lambda m,a:asked.append(a['search']) or ''),patch.object(hc.time,'sleep'):
            all_titles=core.terms(core.SETTINGS['titles'])
            for _ in range(-(-len(all_titles)//3)):
                with core.conn(True) as db:db.execute("update sources set ts=0")
                sources.discover(only=['HiringCafe'])
        self.assertEqual(set(asked),set(all_titles))
    def test_failed_search_is_repeated_and_new_settings_skip_cache(self):
        starts=[]
        def board(spec,p,deep):starts.append(p['searchStart']);return []
        with patch.object(sources,'board_jobs',side_effect=ValueError('down')):sources.discover(only=['HiringCafe'])
        with patch.object(sources,'board_jobs',side_effect=board):
            sources.discover(only=['HiringCafe']);self.assertEqual(sources.discover(only=['HiringCafe'])['cached'],1)
            core.config_update('settings',dict(titles='SAP, Data Analyst'))
            self.assertEqual(sources.discover(only=['HiringCafe'])['cached'],0)
        self.assertEqual(starts,[0,3])
    def test_feed_cached_before_update_is_searched(self):
        with core.conn(True) as db:db.execute("insert into sources values('Remotive',?,1,'')",(core.now()-600,))
        with patch.object(sources,'board_jobs',return_value=[]) as board:self.assertEqual(sources.discover(only=['Remotive'])['cached'],0)
    def test_workday_locations(self):
        asked=[]
        def fake(url,**k):asked.append(k['workday_search']['searchText']);return dict(jobPostings=[dict(title='Data Analyst',externalPath='/job/1')])
        with patch.object(sources,'api',side_effect=fake),patch.object(sources,'wd',side_effect=lambda b,n,x:x):
            self.assertEqual(list(sources.board_jobs(('Workday','h/a/s','X'),core.SETTINGS,False)),['/job/1'])
            self.assertEqual(asked,['Chicago','Remote'])
            asked.clear();list(sources.board_jobs(('Workday','h/a/s','X'),core.SETTINGS|dict(locations=''),False));self.assertEqual(asked,['Remote'])

class Eligibility(Isolated):
    def test_anywhere_in_a_country(self):
        for loc,want in (('Remote - anywhere in Canada','Other'),('Anywhere in the US','US'),('Remote anywhere, Canada only','Other'),('Remote, anywhere (US or Canada)','US'),('Global','Worldwide'),('Remote anywhere, Switzerland only','Other'),('Anywhere, US only','US'),('Anywhere','Worldwide'),('Anywhere in the world','Worldwide'),('Remote, Worldwide','Worldwide')):
            with self.subTest(loc):self.assertEqual(sources.nation(loc),want)
    def test_contract_in_title(self):
        ok=lambda title,type:core.qualifies(opening(title=title,type=type),core.SETTINGS)
        self.assertTrue(ok('Contract Data Analyst','Full-time'))
        for title,type in (('Contract Data Analyst',''),('Contract Data Analyst','Contract'),('Data Analyst (Contract)','Full-time'),('Contract Data Analyst (6-month engagement)','Full-time'),('Contract Data Analyst (90-day assignment)','Full-time'),('Data Analyst Intern','Full-time')):
            with self.subTest(title+type):self.assertFalse(ok(title,type))

class Sponsorship(Isolated):
    def test_only_real_refusals(self):
        flag=lambda d:'Sponsorship unavailable' in core.score(opening(description=d),core.SETTINGS,core.PROFILE)['flags']
        for d in ('We cannot sponsor visas.','We are not currently able to sponsor visas for fellows.','This role is not eligible for sponsorship.','We do not, at this time, offer visa sponsorship.','We will not sponsor.','We do not discriminate, however we cannot sponsor visas.','We do not sponsor visas for all roles.','We won’t sponsor applicants.','Unable to sponsor.','No visa sponsorship.','We do not offer sponsorship.','Must work without sponsorship.','We don’t sponsor visas.','Sponsorship is not available.','We are unable to provide immigration or visa sponsorship.'):
            with self.subTest(d):self.assertTrue(flag(d))
        for d in ('We know visas are hard, so we sponsor H-1B.','We now sponsor visas.','Must be able to access technology under U.S. export laws without sponsorship for an export license.','Partners that provide bank sponsorship for merchant acquiring, and employment card issuing.','We do not discriminate against candidates who need visa sponsorship.','We don’t discriminate against candidates who need visa sponsorship.','Visa sponsorship is not limited to senior roles.','We do sponsor visas! However, we aren’t able to sponsor visas for every role.','Experience with a product that requires C-suite sponsorship, not just team buy-in.','There is no restriction on visa sponsorship.','You will not run the event or speak to C-suite sponsors.','Do not worry about sponsored content.','Let us know if you need sponsorship.','You will not report to an executive sponsor.','There is no deadline, and we sponsor visas.'):
            with self.subTest(d):self.assertFalse(flag(d))

if __name__=='__main__':unittest.main()
