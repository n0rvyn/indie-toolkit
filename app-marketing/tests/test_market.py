import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
import market as m
import dev


class Campaign(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.c = Path(temp.name)/'test'
        self.b = m.read(m.KB/'example.json')

    def cli(self, *args):
        return json.loads(subprocess.check_output([sys.executable, '-B', ROOT/'scripts/market.py', *args]))

    def test_rank(self):
        for cat, order in [('garmin',['bili','xhs','zhihu']), ('mac',['seo','reddit','youtube'])]:
            result = m.rank(dict(self.b,category=cat),3,30)
            self.assertEqual([t['id'] for t in result['targets']], order)
            for t in result['targets']:
                self.assertTrue(all(t[k] for k in m.FIELDS+['tested']))
        records, cats = m.registry()
        self.assertEqual(set(records),set(' '.join(cats.values()).split()))
        self.assertEqual(records['x']['chrome'],'禁用')
        self.assertTrue(m.due({'checked':'2020-01-01'},30))
        self.assertFalse(m.due({'checked':m.date.today().isoformat()},30))
        self.assertTrue(m.due({'checked':'待查'},30))

    def test_fit(self):
        with self.assertRaises(ValueError):
            m.rank(dict(self.b,region='TW'),1,30)
        result = m.rank(dict(self.b, language='en',region='US',exclude=['reddit']),1,30)
        self.assertEqual(result['targets'][0]['id'],'garmin')
        with self.assertRaises(ValueError):
            m.rank(dict(self.b,prefer=['x']),1,30)
        with self.assertRaises(ValueError):
            m.rank(self.b,0,30)

    def test_feedback(self):
        original = self.cli('plan',self.c,m.KB/'example.json','--top','3','--days','30')
        path = self.c/'xhs'
        with self.assertRaises(FileExistsError):
            m.prepare(self.c,original)
        with self.assertRaises(ValueError):
            m.target(self.c,'../xhs')
        (path/'post.md').write_text('Account comparison')
        stamp = self.cli('preview',self.c,'xhs')['digest']
        (path/'media').mkdir()
        (path/'media/one.png').write_bytes(b'fixture')
        with self.assertRaises(ValueError):
            m.receipt(path,'https://example.org/123','demo',stamp)
        self.cli('record',self.c,'xhs','https://example.org/123','demo',m.digest(path))
        sample = dict(m.read(path/'sample.json'),views=100,clicks=20,window='week1',format='slides',
                      source='fixture',feedback='explain account regions')
        m.save(path/'data.json',sample)
        self.cli('observe',self.c,'xhs',path/'data.json')
        with self.assertRaises(FileExistsError):
            m.measure(path,sample)
        with self.assertRaises(ValueError):
            m.measure(path,dict(sample,views=-1))
        row, = self.cli('report',self.c)
        self.assertEqual(row['clicks_per_views'],0.2)
        self.assertIsNone(row['downloads_per_clicks'])
        edit = dict(category='garmin',region='CN',language='zh-Hans',id='xhs',move=1,
                    evidence=row['evidence'],reason='fixture',guidance=row['feedback'],reviewer='demo')
        m.save(self.c/'reviews.json',[edit])
        second = self.cli('plan',self.c.parent/'next',m.KB/'example.json','--top','1','--days','30',
                          '--reviews',self.c/'reviews.json')
        self.assertEqual(second['targets'][0]['id'],'xhs')
        self.assertIn(row['feedback'],(self.c.parent/'next/xhs/brief.md').read_text())
        self.assertEqual(m.read(self.c/'campaign.json'),original)
        with self.assertRaises(ValueError):
            m.rank(self.b,1,30,[dict(edit,region='US')])

    def article(self):
        m.prepare(self.c,m.rank(dict(self.b,category='ai',prefer=['dev'],rationale='fixture'),1,30))
        (self.c/'dev/post.md').write_text('# Title\nBody')
        (self.c/'dev/evidence.md').write_text('account: demo\npolicy: permitted\ncost: free\nsource: https://example.org')
        return dev.run(self.c,'demo')['approval_digest']

    @patch('dev.api')
    def test_dev(self, api):
        token = self.article()
        api.assert_not_called()
        with self.assertRaises(ValueError):
            dev.run(self.c,'other',token)
        api.assert_not_called()
        item = dict(id=1,url='https://dev.to/demo/a',user={'username':'demo'},title='Title',
                    body_markdown='Body',published_at='today',comments_count=3)
        api.side_effect = [{'username':'demo'}, {'id':1}, item, item]
        self.assertEqual(dev.run(self.c,'demo',token)['url'],item['url'])
        self.assertEqual(dev.run(self.c,'demo',collect=True)['comments_count'],3)
        with self.assertRaises(ValueError):
            dev.run(self.c,'demo',token)
        self.assertEqual(api.call_count,4)

    @patch('dev.api')
    def test_timeout(self, api):
        token = self.article()
        api.side_effect = [{'username':'demo'},TimeoutError()]
        with self.assertRaises(TimeoutError):
            dev.run(self.c,'demo',token)
        with self.assertRaises(ValueError):
            dev.run(self.c,'demo',token)
        self.assertFalse((self.c/'dev/receipt.json').exists())
        self.assertEqual(api.call_count,2)

    @patch('dev.api')
    def test_wrong_author(self, api):
        token = self.article()
        api.return_value = {'username':'other'}
        with self.assertRaises(ValueError):
            dev.run(self.c,'demo',token)
        self.assertEqual(api.call_count,1)

    @patch('dev.api')
    def test_policy(self, api):
        stamp = self.article()
        notes = self.c/'dev/evidence.md'
        notes.write_text(notes.read_text()+'\nchange')
        with self.assertRaises(ValueError):
            dev.run(self.c,'demo',stamp)
        notes.write_text('')
        stamp = dev.run(self.c,'demo')['approval_digest']
        with self.assertRaises(ValueError):
            dev.run(self.c,'demo',stamp)
        api.assert_not_called()

    def test_only_and_move(self):
        plan = m.rank(dict(self.b,only=['zhihu','bili']),3,None)
        self.assertEqual([r['id'] for r in plan['targets']],['bili','zhihu'])
        self.assertTrue(all(r['review_due'] for r in plan['targets']))
        self.assertEqual(len(self.cli('refresh','--all')),len(m.registry()[0]))
        edit = dict(category='garmin',region='CN',language='zh-Hans',id='bili',move=-1,
                    evidence='fixture',reason='test',guidance='test',reviewer='demo')
        plan = m.rank(dict(self.b,exclude=['xhs']),1,30,[edit])
        self.assertEqual(plan['targets'][0]['id'],'zhihu')

    def test_duplicate_only(self):
        with self.assertRaises(ValueError):
            m.rank(dict(self.b, only=['dev','dev']), 3, 30)

    def test_public_link(self):
        for invalid in ['https://:example@example.org/', 'https://a@example.org/',
                        'https://', 'https://a b.com', 'https://host:bad']:
            self.assertFalse(m.url(invalid))
        self.assertTrue(m.url('https://example.org/post/1'))

    @patch('dev.api')
    def test_ambiguous_approval(self, api):
        self.article()
        notes = self.c/'dev/evidence.md'
        valid = notes.read_text()
        for invalid in [valid+'\nPolicy: denied', valid+'\ncost: paid',
                        valid.replace('https://example.org','https://')]:
            notes.write_text(invalid)
            token = dev.run(self.c,'demo')['approval_digest']
            with self.assertRaises(ValueError):
                dev.run(self.c,'demo',token)
        api.assert_not_called()
