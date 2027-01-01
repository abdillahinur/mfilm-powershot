"""Integration assertions against the independently compiled pinned upstream."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SIM=ROOT/'build/reference/ml-dev/filmos/sim'
AUDIT=json.loads((ROOT/'audit/upstream.json').read_text())


def run(args,cwd=ROOT,env=None,ok=True):
    r=subprocess.run(list(map(str,args)),cwd=cwd,env=dict(os.environ,**(env or {})),capture_output=True,text=True)
    if ok and r.returncode: raise AssertionError(f'{args}: exit {r.returncode}\n{r.stdout}\n{r.stderr}')
    return r


class Regression(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=ROOT/'build/test'; cls.tmp.mkdir(parents=True,exist_ok=True)
        cls.env={'FOS_FONT':str(SIM/'out/FOSFONT.BIN'),'FOS_FILMS':str(SIM/'out/FOSFILMS.BIN')}

    def test_inventory_and_protected_backups(self):
        run(['python3','tools/audit.py','--check'])
        lock=json.loads((ROOT/'locks/sources.json').read_text())
        for name,digest in lock['protected_files'].items():
            if (ROOT/name).exists(): self.assertEqual(hashlib.sha256((ROOT/name).read_bytes()).hexdigest(),digest)

    def test_state_and_budget(self):
        exe=self.tmp/'state-test'
        run([os.environ.get('CC','cc'),'-std=c99','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
             '-I'+str(ROOT/'src/common'),'-I'+str(SIM.parent),'tests/state_test.c','src/common/state.c','src/common/memory.c','-o',exe])
        r=run([exe]); self.assertIn('512 truncations',r.stdout)

    def test_display_mapping(self):
        exe=self.tmp/'display-test'
        run([os.environ.get('CC','cc'),'-std=c99','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
             '-I'+str(ROOT/'src/common'),'tests/display_test.c','src/common/display.c','-o',exe])
        self.assertIn('bounded mapping',run([exe]).stdout)

    def test_all_ui_scenes_match_original(self):
        # Relative mock card paths fit the original camera's path bounds.
        card=self.tmp/'card'; card.mkdir(exist_ok=True)
        for scene in AUDIT['scenes']:
            with self.subTest(scene=scene):
                name=Path(scene).stem
                dirs=[self.tmp/(name+'-ref'),self.tmp/(name+'-port')]
                for d in dirs:
                    if d.exists(): shutil.rmtree(d)
                    d.mkdir()
                env=dict(self.env,FOS_CARD='build/test/card/')
                run([SIM/'out/sim',ROOT/'upstream-mfilm'/scene,dirs[0]],env=env)
                limited = name in {'shelf', 'pages', 'load', 'screen', 'darkroom', 'prints'}
                if limited:
                    hardware = json.loads((ROOT/'audit/memory-hardware.json').read_text())
                    # What the loaded module and its task stack leave; firmware use is unknown.
                    module = json.loads((ROOT/'audit/module-build.json').read_text())['runtime_bytes']
                    budget = hardware['free_heap_bytes'] - module['resident'] - 16384
                    profile = self.tmp/f'{name}-limited.json'
                    env.update(MF_MEMORY_LIMIT=str(budget), MF_PROFILE_PATH=str(profile))
                r=run([ROOT/'build/host/sim',ROOT/'upstream-mfilm'/scene,dirs[1]],env=env)
                if limited:
                    self.assertEqual(json.loads(profile.read_text())['failures'], 0)
                self.assertIn('memory:',r.stderr)
                left={p.name:hashlib.sha256(p.read_bytes()).digest() for p in dirs[0].iterdir()}
                right={p.name:hashlib.sha256(p.read_bytes()).digest() for p in dirs[1].iterdir()}
                self.assertTrue(left); self.assertEqual(left,right)
                shutil.rmtree(dirs[0]); shutil.rmtree(dirs[1])

    def test_all_film_prints_and_jpegs_match_original(self):
        import tempfile
        with tempfile.TemporaryDirectory(dir=self.tmp) as temp:
            work = Path(temp)
            run([SIM/'out/mkcr2', 'chart.CR2', '--small'], cwd=work)
            env = dict(self.env, FOS_LUT_DIR=str(ROOT/'build/assets/tables'),
                       FOS_JPEG='frame.JPG', FOS_STAMP='1', FOS_SIZE='0')
            for film in AUDIT['profiles']:
                with self.subTest(film=film['key']):
                    outputs = []
                    for binary in (SIM/'out/devtest', ROOT/'build/host/develop'):
                        run([binary, '-f', film['key'], 'chart.CR2', 'frame.BMP'], cwd=work, env=env)
                        hashes = []
                        for name in ('frame.BMP', 'frame.JPG'):
                            path = work/name
                            self.assertGreater(path.stat().st_size, 0)
                            hashes.append(hashlib.sha256(path.read_bytes()).digest())
                            path.unlink()
                        outputs.append(hashes)
                    self.assertEqual(outputs[0], outputs[1])

    def test_deterministic_grain(self):
        r=run([SIM/'out/graintest'],cwd=SIM)
        self.assertNotIn('FAIL',r.stdout+r.stderr)

    def test_memory_refuses_missing_budget(self):
        r=run([ROOT/'build/host/sim',SIM/'scenes/shelf.txt','-'],env=dict(self.env,MF_MEMORY_LIMIT='1000'),ok=False)
        self.assertNotEqual(r.returncode,0); self.assertIn('exceeds memory budget',r.stderr)

    def test_persistence_restart_and_torn_write(self):
        state=self.tmp/'state'; state.mkdir(exist_ok=True)
        for p in state.iterdir(): p.unlink()
        scene=self.tmp/'persist.txt'; scene.write_text('noroll\nopen home\n100 end\n')
        env=dict(self.env,MF_STATE=str(state))
        for _ in range(2): run([ROOT/'build/host/sim',scene,'-'],env=env)
        slots=list(state.glob('STATE*.DAT')); self.assertEqual(len(slots),2)
        newest=max(slots,key=lambda p:int.from_bytes(p.read_bytes()[8:12],'little'))
        newest.write_bytes(newest.read_bytes()[:31])
        run([ROOT/'build/host/sim',scene,'-'],env=env)
        for p in state.glob('STATE*.DAT'): p.write_bytes(b'corrupt')
        r=run([ROOT/'build/host/sim',scene,'-'],env=env,ok=False)
        self.assertEqual(r.returncode,3); self.assertIn('refusing to reset',r.stderr)


if __name__=='__main__': unittest.main()
