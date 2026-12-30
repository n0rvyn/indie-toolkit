import sys
from pathlib import Path
import unittest
from datetime import date, timedelta
from tempfile import TemporaryDirectory
import json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import maintenance as m

class MaintenanceTest(unittest.TestCase):
    day=date(2026,12,21)

    def test_cadence(self):
        c=dict(start=str(self.day),topics=['one','two'],reserve=[{'a':1},{'b':1}])
        self.assertFalse(m.schedule(c,self.day)['reserve'])
        self.assertEqual(m.schedule(c,self.day+timedelta(days=11))['reserve'],{'b':1})
        with self.assertRaises(ValueError):
            m.schedule(c,self.day+timedelta(days=1))

    def test_unknown_and_cooldown(self):
        self.assertIn('未知',m.gates({},self.day)[1])
        data={'last_mac_attempt':'2026-11-22','apple':[dict(url='a',date=str(self.day),unrelated=True)]*7}
        self.assertIn('还差 1',m.gates(data,self.day)[2])
        self.assertIn('还差 4',m.gates(data,self.day)[0])

    def test_missing_not_zero(self):
        e=dict(channel='x',date=str(self.day),url='p')
        self.assertEqual(m.summarize([e],self.day)[0]['x']['quiet'],0)
        a=dict(e,complete=True,issues=[dict(id='one',status='open')])
        self.assertEqual(len(m.summarize([a,a],self.day)[1]),1)
        b=dict(e,complete=True,issues=[dict(id='one',status='closed',resolved=True)])
        self.assertEqual(m.summarize([a,b],self.day)[1],[])

    def test_duplicate_receipts(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            for i in range(2):
                f=root/str(i)/'test'
                (f/'media').mkdir(parents=True)
                (f.parent/'campaign.json').write_text('{}')
                (f/'post.md').write_text('same')
                (f/'receipt.json').write_text(json.dumps(dict(account='owner',url='https://example.org/p',digest=m.digest(f))))
            posts,warnings=m.inventory(root)
            self.assertFalse(warnings)
            self.assertEqual(len(posts),1)
            self.assertEqual(len(posts[0]['paths']),2)
            (f/'post.md').write_text('changed')
            self.assertTrue(m.inventory(root)[1])
