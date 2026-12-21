import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1]/'scripts'
sys.path.insert(0, str(SCRIPTS))
from copy_article import render


class Preferences(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root/'app-marketing/preferences.json'

    def cli(self, *args, ok=True):
        p = subprocess.run([sys.executable, '-B', SCRIPTS/'preferences.py', *args],
                           env=dict(os.environ, XDG_CONFIG_HOME=str(self.root)),
                           capture_output=True, text=True)
        self.assertEqual(p.returncode == 0, ok, p.stderr)
        return p.stdout

    def test_reuse(self):
        self.assertIsNone(json.loads(self.cli('show')))
        self.assertFalse(self.path.exists())
        args = ['init', '--directory', str(self.root), '--delivery', 'manual', '--audio', 'defer']
        self.cli(*args)
        self.cli('update', '--audio', 'clone', '--engine', 'local', '--voice', 'alias')
        self.cli(*args, ok=False)
        data = json.loads(self.cli('show'))
        self.assertEqual((data['voice'], data['delivery']), ('alias', 'manual'))
        self.assertEqual(self.path.stat().st_mode & 0o077, 0)
        self.cli('update', '--audio', 'off')
        self.assertEqual(json.loads(self.cli('show'))['voice'], '-')

    def test_invalid(self):
        self.cli('init', '--directory', '.', '--audio', 'off', '--delivery', 'manual', ok=False)
        self.cli('init', '--directory', '/tmp', '--audio', 'tts', '--delivery', 'manual', ok=False)
        self.assertFalse(self.path.exists())
        self.path.parent.mkdir()
        self.path.write_text('broken')
        self.cli('init', ok=False)
        self.assertEqual(self.path.read_text(), 'broken')

    def test_formats(self):
        post = '# Title\n\n## Topic\n\n<script>alert(1)</script> & text'
        z = render(post, ['zhihu'], 'Image <1>')
        self.assertIn('Image &lt;1&gt;', z)
        self.assertNotIn('Image', z.split('<article')[1].split('</article>')[0])
        w = render(post, ['wechat'])
        self.assertIn('<h2>Topic</h2>', z)
        self.assertIn('<strong>Topic</strong>', w)
        self.assertNotIn('<script>alert', z+w)
        self.assertNotIn('## Topic', z+w)
        self.assertNotIn('wechat-body', z)
        with self.assertRaises(ValueError):
            render('# Title\n\n![bad](file:///private)', ['wechat'])

    def test_directory_only(self):
        self.cli('init', '--directory', str(self.root))
        data = json.loads(self.cli('show'))
        self.assertIsNone(data['delivery'])
        self.assertEqual(data['audio'], 'defer')

    def test_tutorial(self):
        post = '# Guide\n\n1. Start\n2. [Read](https://example.org)\n\n- One\n- Two'
        for target in ['zhihu', 'wechat']:
            page = render(post, [target])
            self.assertIn('1. Start<br>2. Read (https://example.org)', page)
            self.assertIn('- One<br>- Two', page)
