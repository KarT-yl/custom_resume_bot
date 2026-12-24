"""Who you know: levels, company matching, imports and referral requests. All data is made up."""
import unittest
from test_astra import Isolated, record, job, core, workspace
import connections

CSV = '''Notes:
"Some export notes, with a comma."

First Name,Last Name,URL,Email Address,Company,Position,Connected On
Ada,Example,https://www.linkedin.com/in/ada-example,ada@example.test,Sample Labs,Analyst,03 May 2024
Ben,Example,https://www.linkedin.com/in/ben-example/,,Shared Co,Consultant,01 Jan 2025
'''


def person(slug, **more):
    return dict(url='https://www.linkedin.com/in/' + slug, name=slug.title(), company='Sample Labs') | more


class Network(Isolated):
    def setUp(self):
        super().setUp()
        core.config_update('profile', dict(employer='Shared Co'))

    def test_levels_and_order(self):
        connections.add([person('plain', connected='2020-01-01'), person('alum', school=True),
                         person('best', school=True, coworker=True)])
        with core.conn() as db:
            here = connections.at(db, 'Sample Labs, Inc.')
        self.assertEqual([p['level'] for p in here], [3, 2, 1])
        self.assertEqual(here[0]['slug'], 'best')

    def test_company_names(self):
        same = connections.same_company
        key = connections.key
        self.assertTrue(same(key('American Express'), key('Amex')))
        self.assertTrue(same(key('Cisco'), key('Cisco Systems')))
        self.assertTrue(same(key('Cisco Systems'), key('Cisco')))
        self.assertTrue(same(key('IBM'), key('Hashicorp/IBM')))
        self.assertFalse(same(key('American Express'), key('American')))
        self.assertFalse(same(key('Meta'), key('Metadata Labs')))

    def test_headlines(self):
        read = connections.headline_company
        self.assertEqual(read('SWE @American Express | SDE Intern @Amazon Summer 2023'), 'American Express')
        self.assertEqual(read('Associate Product Lead @ Savage | Prev. Product @ Microsoft'), 'Savage')
        self.assertEqual(read('CS Student at Example University'), '')
        self.assertEqual(read('Ex-Engineer at Cisco'), '')
        self.assertEqual(read('Marketing Events Manager'), '')

    def test_csv_import_keeps_flags_and_no_email(self):
        connections.add([person('ada-example', school=True, company='')])
        result = connections.add(connections.parse_csv(CSV))
        self.assertEqual((result['added'], result['updated']), (1, 1))
        with core.conn() as db:
            rows = {p['slug']: p for p in connections.everyone(db)}
        self.assertEqual(rows['ada-example']['school'], 1)
        self.assertEqual(rows['ada-example']['company'], 'Sample Labs')
        self.assertEqual(rows['ada-example']['connected'], '2024-05-03')
        self.assertEqual(rows['ben-example']['coworker'], 1)
        self.assertNotIn('ada@example.test', str(rows))
        with self.assertRaises(ValueError):
            connections.parse_csv('a,b\n1,2')

    def test_connection_lifts_rank_without_changing_fit(self):
        idx = record()
        core.config_update('settings', dict(minSalary=0, maxYears=1))
        before = workspace.snapshot()['jobs'][0]
        stored = job(idx)['score']
        connections.add([person('alum', school=True)])
        after = workspace.snapshot()['jobs'][0]
        self.assertEqual(after['matches'], before['matches'])
        self.assertEqual(after['score'], min(99, before['score'] + 9))
        self.assertEqual(after['people']['level'], 2)
        self.assertIn('You know someone here', after['why'])
        self.assertEqual(job(idx)['score'], stored)  # The saved score is left alone.

    def test_name_only_person_gets_address_later(self):
        connections.add([dict(name='Ada Example', company='Shared Co', school=True)])
        result = connections.add(connections.parse_csv(CSV))
        self.assertEqual((result['added'], result['updated']), (1, 1))
        with core.conn() as db:
            ada = connections.at(db, 'Sample Labs')[0]
        self.assertEqual((ada['slug'], ada['level']), ('ada-example', 3))

    def test_referral_record(self):
        idx = record()
        connections.add([person('alum', school=True)])
        connections.mark(idx, 'alum')
        with core.conn() as db:
            here = connections.at(db, 'Sample Labs', idx)
        self.assertEqual(here[0]['asked']['status'], 'asked')
        self.assertEqual(here[0]['chatted'], 1)
        connections.set_status(here[0]['asked']['id'], 'replied')
        view = connections.overview()
        self.assertEqual([a['status'] for a in view['asks']], ['replied'])
        self.assertEqual(view['companies'][0]['count'], 1)
        self.assertEqual(workspace.detail(idx)['people'][0]['asked']['status'], 'replied')
        with self.assertRaises(ValueError):
            connections.mark(idx, 'nobody')


if __name__ == '__main__':
    unittest.main()
