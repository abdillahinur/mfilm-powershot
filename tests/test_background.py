"""The packed background against unmodified upstream: a clock that moves, and Canon drawing over the screen."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
from test_regression import ROOT, SIM

CORE = ['gfx', 'film', 'ui', 'shelf', 'pages', 'hud', 'print', 'dark', 'dev', 'lab', 'looks', 'jpeg']
SHELF = 'roll 2 12 36\n600 wr\n900 wr\n1500 set\n2100 menu\n2500 down\n3100 play\n4200 menu\n5600 wr\n6400 set\n7000 set\n9200 end\n'
PAGES = 'roll 2 12 36\nopen home\n700 down\n900 set\n1900 menu\n2300 info\n3300 menu\n3900 play\n4900 menu\n6200 end\n'


class Background(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(dir=ROOT/'build')
        cls.addClassCleanup(cls.temp.cleanup)
        def build(tree):
            sim = ROOT/'build'/tree/'ml-dev/filmos/sim'
            code = (sim/'sim.c').read_text()
            still = 'snprintf(buf, size, "09:41");'
            assert code.count(still) == 1
            source = Path(cls.temp.name)/f'{tree}.c'
            source.write_text(code.replace(still, 'snprintf(buf, size, "09:%02d", now_ms / 700 % 60);'))
            subprocess.run([os.environ.get('CC', 'cc'), '-O1', '-std=gnu99', '-w', '-DMFILM_VERSION="test"',
                            '-I'+str(sim), '-I'+str(sim.parent), source, *(sim/f for f in ('port_files.c', 'fonts.c', 'films.c')),
                            *(sim.parent/f'fos_{n}.c' for n in CORE), '-lm', '-o', Path(cls.temp.name)/tree],
                           check=True, env=dict(os.environ, SOURCE_DATE_EPOCH='1796833315'))
        with ThreadPoolExecutor() as pool:
            list(pool.map(build, ('reference', 'mfilm')))

    def replay(self, tree, name, scene, **env):
        out = Path(self.temp.name)/f'{tree}-{name}'
        script = Path(self.temp.name)/f'{tree}-{name}.txt'
        script.write_text(scene)
        r = subprocess.run([Path(self.temp.name)/tree, script, out], capture_output=True, text=True, check=True,
                           cwd=self.temp.name, env=dict(os.environ, FOS_CARD='./', FOS_FILMS=str(SIM/'out/FOSFILMS.BIN'),
                                                        FOS_FONT=str(SIM/'out/FOSFONT.BIN'), **env))
        return {p.name: hashlib.sha256(p.read_bytes()).digest() for p in out.iterdir()}, r.stderr

    def test_moving_clock_matches_upstream(self):
        for name, scene, env in [('shelf', SHELF, {}), ('cut', SHELF, {'FOS_FADE': '0'}), ('pages', PAGES, {})]:
            with self.subTest(name):
                original, _ = self.replay('reference', name, scene, **env)
                port, _ = self.replay('mfilm', name, scene, **env)
                self.assertGreater(len(original), 40)
                self.assertEqual(port, original)

    def test_overdrawn_rows_are_painted_again(self):
        for name, scene in [('over-shelf', SHELF), ('over-pages', PAGES)]:
            with self.subTest(name):
                _, log = self.replay('mfilm', name, scene, FOS_OVERDRAW='1')
                scribbles, missed = re.search(r'overdraw: (\d+) scribbles, (\d+) not', log).groups()
                self.assertGreater(int(scribbles), 5)
                self.assertEqual(int(missed), 0, log)


if __name__ == '__main__':
    unittest.main()
