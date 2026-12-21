import json
from pathlib import Path
import sys
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import http.client
import threading

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import market
import handoff
import finder


class Manual(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.c=Path(tmp.name)
        self.out=self.c/'kit'
        market.save(self.c/'campaign.json',{'brief':{'app':'<app>'},'targets':[{'id':'bili'}]})
        self.b=self.c/'bili'
        (self.b/'media').mkdir(parents=True)
        (self.b/'media/cover.png').write_bytes(b'123')
        (self.b/'post.md').write_text('# Title\n\n<Body>\n\n#One #Two')

    def test_kit(self):
        handoff.build(self.c,self.out,[])
        self.assertEqual((self.out/'text/bili.txt').read_text(),'Title\n\n<Body>\n\nOne Two')
        page=(self.out/'index.html').read_text()
        self.assertIn('&lt;Body&gt;',page)
        self.assertNotIn('<app>',page)
        self.assertEqual([f.name for f in (self.out/'bili').iterdir()],['01-cover.png'])
        with self.assertRaises(FileExistsError):
            handoff.build(self.c,self.out,[])

    def test_wrong_order(self):
        market.save(self.b/'handoff.json',{'order':['other']})
        with self.assertRaises(ValueError):
            handoff.build(self.c,self.out,[])

    def test_likes(self):
        market.receipt(self.b,'https://example.org/p','test',market.digest(self.b))
        old=dict(views=0,replies=1,clicks=None,minutes=None,proceeds=None,saves=None,downloads=None,
                 window='1',format='video',source='fixture',feedback=None)
        market.measure(self.b,old)
        self.assertIsNone(market.report(self.c)[0]['likes'])
        for val in [-1,True,2.1]:
            with self.assertRaises(ValueError):
                market.measure(self.b,dict(old,likes=val,window='2'))
        market.measure(self.b,dict(old,likes=0,shares=1,window='2'))
        self.assertIn(0,[row['likes'] for row in market.report(self.c)])

    def test_finder(self):
        handoff.build(self.c,self.out,[])
        svc,url=finder.server(self.out)
        with svc:
            thread=threading.Thread(target=svc.serve_forever,daemon=True)
            thread.start()
            try:
                origin, prefix=url.rstrip('/').rsplit('/',1)
                def call(method,path,headers=None):
                    conn=http.client.HTTPConnection(*svc.server_address,timeout=4)
                    try:
                        conn.request(method,'/'+prefix+'/'+path,headers=headers or {})
                        result=conn.getresponse()
                        return result.status,result.read()
                    finally:
                        conn.close()
                self.assertEqual(call('GET','bili/01-cover.png',{'Range':'bytes=0-1'}),(206,b'12'))
                self.assertEqual(call('GET','../campaign.json')[0],404)
                auth={'Origin':origin,'X-Finder':'1'}
                with patch.object(finder.subprocess,'run') as run:
                    run.return_value.returncode=0
                    self.assertEqual(call('POST','finder/bili')[0],403)
                    self.assertEqual(call('POST','finder/..',auth)[0],403)
                    self.assertEqual(call('POST','finder/bili',auth)[0],204)
                    run.assert_called_once_with(['/usr/bin/open','-a','Finder',str(self.out.resolve()/'bili')])
            finally:
                svc.shutdown()
                thread.join()

    def test_order_and_receipt(self):
        (self.b/'media/second.png').write_bytes(b'456')
        original = market.digest(self.b)
        config = self.b/'handoff.json'
        market.save(config, {'order':['cover.png','second.png']})
        self.assertEqual(original, market.digest(self.b))
        config.write_text(json.dumps({'order':['second.png','cover.png']}))
        preview = json.loads(subprocess.check_output([
            sys.executable, '-B', Path(market.__file__), 'preview', self.c, 'bili']))
        self.assertEqual(Path(preview['media'][0]).name, 'second.png')
        self.assertNotEqual(preview['digest'], original)
        with self.assertRaises(ValueError):
            market.receipt(self.b, 'https://example.org/p', 'a', original)
        market.receipt(self.b, 'https://example.org/p', 'a', preview['digest'])
        handoff.build(self.c, self.out, [])
        self.assertEqual((self.out/'bili/01-second.png').read_bytes(), b'456')
        config.write_text('{}')
        with self.assertRaisesRegex(ValueError, 'receipt'):
            handoff.build(self.c, self.c/'changed', [])

    def test_article_guides_and_placement(self):
        (self.c/'campaign.json').write_text(json.dumps(
            {'brief':{'app':'demo'}, 'targets':[{'id':'zhihu'}]}))
        article = self.c/'zhihu'
        article.mkdir()
        (article/'post.md').write_text('# Demo\n\n1. A\n2. B\n\n[More](https://example.org)')
        (article/'handoff.md').write_text('Include <disclosure>')
        config = article/'handoff.json'
        market.save(config, {'guide':'Photo here', 'after':[1]})
        before = market.digest(article)
        handoff.build(self.c, self.out, [])
        standalone = subprocess.check_output([sys.executable, '-B',
            Path(market.__file__).with_name('copy_article.py'), article/'post.md','zhihu'], text=True)
        for page in (standalone, (self.out/'index.html').read_text()):
            self.assertIn('Include &lt;disclosure&gt;', page)
            self.assertIn('Photo here', page)
            self.assertNotIn('disclosure', page.split('<article')[1].split('</article>')[0])
        self.assertEqual((self.out/'text/zhihu.txt').read_text(),
                         'Demo\n\n1. A\n2. B\nMore (https://example.org)')
        config.write_text('{"guide":"Photo here"}')
        self.assertNotEqual(before, market.digest(article))
