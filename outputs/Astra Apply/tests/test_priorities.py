"""Job-type priorities: what ranks first, what is ruled out."""
import unittest
from test_astra import core
import connections

PREFS=core.SETTINGS|dict(titles='AI Consultant, Deployment Strategist, Solutions Engineer, SAP, Product Manager, Data Analyst, SAP AI',
    focus='AI Consultant',second='Deployment Strategist, SAP AI',fewer='Product Manager',never='Data Analyst',sapAiOnly=True,entryEngineerMinPay=110000)
def role(title,description='',**more):return dict(title=title,description=description,company='Example')|more

class Priorities(unittest.TestCase):
    def test_order(self):
        points=[core.tier(t,PREFS)[0] for t in ('AI Consultant','Deployment Strategist','Office Administrator','Product Manager')]
        self.assertEqual(points,sorted(points,reverse=True))
    def test_never_wanted(self):
        self.assertTrue(core.unrelated(role('SAP Data Analyst','Joule rollout'),PREFS))
    def test_sap_only_when_about_sap_ai(self):
        self.assertTrue(core.unrelated(role('SAP SD Consultant','Configure pricing. We use AI in our own hiring.'),PREFS))
        self.assertFalse(core.unrelated(role('SAP SD Consultant','Roll out Joule agents for order teams.'),PREFS))
        self.assertFalse(core.unrelated(role('SAP AI Consultant'),PREFS))
    def test_solutions_engineering_is_entry_level_and_well_paid(self):
        self.assertFalse(core.unrelated(role('Solutions Engineer','1+ years of experience',pay_min=110000,pay_max=130000),PREFS))
        self.assertTrue(core.unrelated(role('Senior Solutions Engineer'),PREFS))
        self.assertTrue(core.unrelated(role('Solutions Engineer','4+ years of experience in presales'),PREFS))
        self.assertTrue(core.unrelated(role('Solutions Engineer',pay_min=80000,pay_max=100000),PREFS))
    def test_matrix(self):
        self.assertEqual(connections.next_step(20,[],[]),'apply')
        self.assertEqual(connections.next_step(20,['person'],[]),'message first')
        self.assertEqual(connections.next_step(20,['person'],['asked']),'already asked')
        self.assertEqual(connections.next_step(-4,['person'],[]),'apply')
    def test_no_preferences_changes_nothing(self):
        plain=core.SETTINGS
        self.assertEqual(core.ruled_out(role('SAP SD Consultant'),plain),'')
        self.assertEqual(core.tier('AI Consultant',plain),(0,''))

if __name__=='__main__':unittest.main()
