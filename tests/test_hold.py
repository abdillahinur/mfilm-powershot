"""The darkroom waits for battery, heat and card space, and loses nothing."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from dng_fixture import write_dng

ROOT = Path(__file__).resolve().parents[1]
SIM = ROOT/'build/reference/ml-dev/filmos/sim'
GOOD = '90,30,9000000'

POLICY = r'''
#include <stdio.h>
#include "hold.h"
int main(void)
{
    int current = 0, battery, between, h[3];
    unsigned card;
    while (scanf("%d %d %d %d %u %d", &battery, h, h + 1, h + 2, &card, &between) == 6) {
        struct mf_vitals v = {.battery = battery, .card_kb = card, .card_known = 1};
        for (int i = 0; i < 3; i++) mf_vitals_heat(&v, h[i]);
        printf("%d\n", current = mf_hold(current, &v, between));
    }
    return 0;
}
'''


class Hold(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(dir=ROOT/'build')
        cls.addClassCleanup(cls.temp.cleanup)
        cls.raw = Path(cls.temp.name)/'raw.DNG'
        x, y = np.arange(1344)[None, :], np.arange(1000)[:, None]
        write_dng(cls.raw, (127 + (3*(x//2) + 5*(y//2) + x*y % 97) % 3500).astype(np.uint16), crop=(16, 16, 1296, 972))
        cls.full = cls.develop(cls.card('full'))[0]

    @classmethod
    def card(cls, name):
        card = Path(cls.temp.name)/name
        folder = card/'DCIM/100CANON'
        folder.mkdir(parents=True)
        lines = ''
        for n in (1, 2, 3):
            shutil.copy(cls.raw, folder/f'IMG_000{n}.DNG')
            lines += f'{n} IMG_000{n}.DNG 2026-10-01 09:0{n}:00 f/2.8\n'
        (folder/'ROLL_001.TXT').write_text('roll = 001\nfilm = cinestill800t\nexposures = 12\n'
                                           'loaded = 2026-10-01 09:00:00\n\n' + lines)
        (card/'ML/DARKROOM').mkdir(parents=True)
        shutil.copy(ROOT/'build/assets/tables/LOOK01.LUT', card/'ML/DARKROOM')
        return card

    @staticmethod
    def develop(card, vitals=None, end=40000, keys=''):
        (card/'scene.txt').write_text(f'noroll\nopen darkroom\n1500 info\n2400 set\n{keys}{end} end\n')
        env = dict(os.environ, FOS_CARD='./', FOS_FONT=str(SIM/'out/FOSFONT.BIN'), FOS_FILMS=str(SIM/'out/FOSFILMS.BIN'))
        if vitals:
            env['MF_VITALS'] = vitals
        r = subprocess.run([ROOT/'build/host/sim', 'scene.txt', '-'], cwd=card, env=env, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        outputs = {p.relative_to(card).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                   for p in card.rglob('*') if p.suffix in ('.JPG', '.BMP', '.ZOM')}
        return outputs, r.stderr

    def photos(self, outputs):
        return sum(name.endswith('.JPG') for name in outputs)

    def test_policy(self):
        binary = Path(self.temp.name)/'policy'
        source = binary.with_suffix('.c')
        source.write_text(POLICY)
        subprocess.run([os.environ.get('CC', 'cc'), '-std=gnu99', '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined',
                        '-I', ROOT/'src/common', source, ROOT/'src/common/hold.c', '-o', binary], check=True)
        rows = [  # battery, three sensors, card KB, between photographs, expected
            (80, 30, 31, 32, 99999, 1, 0), (11, 30, 30, 30, 99999, 0, 0), (10, 30, 30, 30, 99999, 0, 1),
            (19, 30, 30, 30, 99999, 0, 1), (20, 30, 30, 30, 99999, 0, 0), (19, 30, 30, 30, 99999, 0, 0),
            (80, 30, 59, 30, 99999, 0, 0), (80, 30, 60, 30, 99999, 0, 2), (80, 51, 30, 30, 99999, 0, 2),
            (80, 50, 30, 30, 99999, 0, 0), (80, 30, 999, -99, 99999, 0, 0), (80, 999, 999, 999, 99999, 0, 0),
            (80, 30, 30, 30, 32767, 0, 0), (80, 30, 30, 30, 32767, 1, 3), (80, 30, 30, 30, 32768, 1, 0),
            (5, 70, 30, 30, 0, 1, 1), (80, 70, 30, 30, 0, 1, 2), (-1, 30, 30, 30, 99999, 1, 0)]
        out = subprocess.run([binary], input='\n'.join(' '.join(map(str, r[:-1])) for r in rows), text=True,
                             capture_output=True, check=True).stdout.split()
        self.assertEqual(out, [str(r[-1]) for r in rows])

    def test_waiting_changes_no_picture(self):
        self.assertEqual(self.photos(self.full), 3)
        for reason, bad in (('the battery is low', '5,30,9000000'), ('the camera is hot', '90,70,9000000'),
                            ('the card is almost full', '90,30,100')):
            with self.subTest(reason):
                vitals = f'0:{GOOD};3000:{bad};20000:{GOOD}'
                outputs, log = self.develop(self.card(reason.replace(' ', '-')), vitals, 60000)
                self.assertIn(f'waiting, {reason}', log)
                self.assertIn('darkroom: going on', log)
                self.assertEqual(outputs, self.full)

    def test_switched_off_while_waiting(self):
        card = self.card('off')
        negatives = {p: p.read_bytes() for p in card.rglob('*.DNG')}
        bad = f'0:{GOOD};3000:5,30,9000000'
        first, log = self.develop(card, bad)
        self.assertIn('waiting, the battery is low', log)
        self.assertLess(self.photos(first), 3)
        for name, digest in first.items():
            self.assertEqual(self.full[name], digest)
        kept = {p: p.stat().st_mtime_ns for p in card.rglob('*.JPG')}
        # Still low at the next start: nothing is begun.
        again, _ = self.develop(card, '0:5,30,9000000')
        self.assertEqual(again, first)
        last, _ = self.develop(card)
        self.assertEqual(last, self.full)
        for path, when in kept.items():
            self.assertEqual(path.stat().st_mtime_ns, when)
        for path, data in negatives.items():
            self.assertEqual(path.read_bytes(), data)

    def test_stopping_while_waiting(self):
        card = self.card('stop')
        outputs, log = self.develop(card, f'0:{GOOD};3000:90,70,9000000', keys='8000 menu\n10000 set\n')
        self.assertIn('action 4 (0, 0)', log)
        self.assertLess(self.photos(outputs), 3)
        self.assertEqual(self.develop(card)[0], self.full)


if __name__ == '__main__':
    unittest.main()
