"""A populated card with several rolls, developed and then browsed, against unmodified upstream.

Upstream has no DNG input, so both read the same CR2 files. Development is compared by its files:
the port draws fewer frames while it works. Browsing is compared frame by frame."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor

ROOT = Path(__file__).resolve().parents[1]
SIM = ROOT/'build/reference/ml-dev/filmos/sim'
BINARIES = dict(upstream=SIM/'out/sim', port=ROOT/'build/host/sim')
ROLLS = [(1, 'portra400', 3), (2, 'cinestill800t', 2), (3, 'hp5', 2)]
# What the larger of the two camera builds, the capture pair, leaves; firmware use is unknown.
CAPTURE = json.loads((ROOT/'audit/capture-build.json').read_text())
BUDGET = str(json.loads((ROOT/'audit/memory-hardware.json').read_text())['free_heap_bytes'] - 16384 -
             CAPTURE['module_residency']['resident'] - CAPTURE['core']['added_occupied'])


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Session(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(dir=ROOT/'build')
        cls.addClassCleanup(cls.temp.cleanup)
        cls.root = Path(cls.temp.name)
        raw = cls.root/'chart.CR2'
        subprocess.run([SIM/'out/mkcr2', raw, '--half'], check=True, capture_output=True)
        for name in BINARIES:
            folder = cls.root/name/'DCIM/100CANON'
            folder.mkdir(parents=True)
            number = 0
            for roll, film, frames in ROLLS:
                lines = ''
                for i in range(1, frames + 1):
                    number += 1
                    os.link(raw, folder/f'IMG_{number:04d}.CR2')
                    lines += f'{i}  IMG_{number:04d}.CR2  2026-10-0{roll} 09:{i:02d}:00  f/2.8\n'
                (folder/f'ROLL_{roll:03d}.TXT').write_text(
                    f'roll = {roll:03d}\nfilm = {film}\nexposures = 12\nloaded = 2026-10-0{roll} 09:00:00\n\n{lines}')
            (cls.root/name/'ML/DARKROOM').mkdir(parents=True)
            shutil.copytree(ROOT/'build/assets/tables', cls.root/name/'ML/DARKROOM', dirs_exist_ok=True)
        cls.negatives = digest(raw)
        # Every waiting roll in one go, at size M with dates.
        cls.logs = cls.both('noroll\nopen darkroom\n1500 info\n2400 set\n60000 end\n',
                            '-', FOS_SIZE='1', FOS_STAMP='1')

    @classmethod
    def both(cls, scene, out, **env):
        def run(name):
            card = cls.root/name
            (card/'scene.txt').write_text(scene)
            e = dict(os.environ, FOS_CARD='./', FOS_FONT=str(SIM/'out/FOSFONT.BIN'), FOS_FILMS=str(SIM/'out/FOSFILMS.BIN'), **env)
            r = subprocess.run([BINARIES[name], 'scene.txt', out], cwd=card, env=e, capture_output=True, text=True)
            assert r.returncode == 0, (name, r.stderr[-2000:])
            return r.stderr
        with ThreadPoolExecutor(2) as pool:
            return dict(zip(BINARIES, pool.map(run, BINARIES)))

    def outputs(self, name):
        card = self.root/name
        return {p.relative_to(card).as_posix(): digest(p) for p in card.rglob('*')
                if p.suffix in ('.JPG', '.BMP', '.ZOM') and p.parent.name != 'SAMPLES'}

    def test_developed_files_match(self):
        up, port = self.outputs('upstream'), self.outputs('port')
        frames = sum(n for _, _, n in ROLLS)
        for suffix, count in (('.JPG', frames), ('.ZOM', frames), ('.BMP', frames + len(ROLLS))):
            self.assertEqual(sum(p.endswith(suffix) for p in up), count, self.logs['upstream'][-1500:])
        self.assertEqual(port, up)
        for p in self.root.glob('*/DCIM/100CANON/*.CR2'):
            self.assertEqual(digest(p), self.negatives)

    def browse(self, name, scene):
        for binary in BINARIES:
            shutil.rmtree(self.root/binary/name, ignore_errors=True)
        self.both(scene, name, MF_MEMORY_LIMIT=BUDGET)
        frames = {b: [(p.name, digest(p)) for p in sorted((self.root/b/name).iterdir())] for b in BINARIES}
        self.assertGreater(len(frames['upstream']), 20)
        self.assertEqual(frames['port'], frames['upstream'])

    def test_browsing_matches_frame_by_frame(self):
        before = self.outputs('port')
        # Contact sheets, a frame, into the print and about it, its details, the next roll.
        self.browse('prints', 'open prints\n1400 right\n1700 right\n2600 set\n3600 left\n4600 info\n5400 wr\n6400 right\n'
                              '7000 down\n7800 wl\n9600 wr\n10400 set\n11200 menu\n12200 wr\n13400 set\n14600 menu\n15600 menu\n17000 end\n')
        self.browse('darkroom', 'noroll\nopen darkroom\n1500 down\n2100 down\n2700 up\n3300 play\n4600 set\n5800 menu\n7000 menu\n8600 end\n')
        self.browse('camera', 'roll 1 5 12 4\nopen home\n1500 down\n2200 down\n3000 set\n4600 menu\n6000 end\n')
        # A film's sample on the shelf: PLAY, the next film, its details, back.
        for name in BINARIES:
            samples = self.root/name/'ML/SAMPLES'
            samples.mkdir(exist_ok=True)
            for film, roll in ((0, 1), (1, 2)):
                shutil.copyfile(self.root/name/f'ML/DARKROOM/R{roll:03d}/F01.BMP', samples/f'F{film:03d}.BMP')
        before = self.outputs('port')
        self.browse('samples', 'noroll\nopen shelf\n900 play\n2000 right\n3000 wr\n4000 info\n4600 info\n5400 play\n6400 end\n')
        self.assertEqual(self.outputs('port'), before)

    def test_reprint_larger(self):
        # The newest roll's prints deleted, then developed again at size L.
        before = self.outputs('port')
        self.both('noroll\nopen darkroom\n1500 left\n2300 set\n3100 set\n60000 end\n', '-')
        gone = self.outputs('port')
        self.assertEqual(gone, self.outputs('upstream'))
        self.assertLess(len(gone), len(before))
        self.both('noroll\nopen darkroom\n1500 info\n2400 set\n60000 end\n', '-', FOS_SIZE='2', FOS_STAMP='1')
        port = self.outputs('port')
        self.assertEqual(port, self.outputs('upstream'))
        self.assertEqual(len(port), len(before))
        self.assertNotEqual(port, before)
        for p in self.root.glob('*/DCIM/100CANON/*.CR2'):
            self.assertEqual(digest(p), self.negatives)


if __name__ == '__main__':
    unittest.main()
