"""Capture receipts: collection, interruption, association and roll logs."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import numpy as np

from dng_fixture import write_dng
from test_regression import ROOT

T0 = 1796833315     # 2026-12-09 16:21:55 UTC
ROLL = 'roll 12 3 12 cinestill800t 2026-12-09 14:00'
SOURCES = ['mf_receipt.c', 'mf_store.c', 'mf_collector.c', 'mf_reconcile.c']


def fields(line):
    return {k: int(v) if v.lstrip('-').isdigit() else v for k, v in (x.split('=', 1) for x in line.split(' '))}


class Capture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.build = tempfile.TemporaryDirectory(dir=ROOT/'build')
        cls.binary = Path(cls.build.name)/'capture-probe'
        subprocess.run([os.environ.get('CC', 'cc'), '-std=gnu99', '-Wall', '-Wextra', '-Werror', '-g',
                        '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-DMF_STORE_FAULTS',
                        '-I'+str(ROOT/'src/capture'), ROOT/'tests/capture_probe.c',
                        *(ROOT/'src/capture'/n for n in SOURCES), '-o', cls.binary], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.build.cleanup()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=ROOT/'build')
        self.addCleanup(self.temp.cleanup)
        self.card = Path(self.temp.name)/'A'
        (self.card/'DCIM/101___12').mkdir(parents=True)

    def run_probe(self, *commands, code=0):
        r = subprocess.run([self.binary], input='\n'.join(commands)+'\n', text=True, cwd=self.temp.name,
                           capture_output=True)
        self.assertEqual(r.returncode, code, r.stderr)
        return r.stdout.splitlines()

    def note(self, n, raw=1, tick=None, folder='DCIM/101___12', jpeg_folder='DCIM/101___12', dng=None):
        dng = dng or (f'A/{folder}/CRW_{n:04d}.DNG' if raw == 1 else f'A/{folder}/STALE.DNG')
        return f'note {raw} {tick or 1000*n} {T0+n} {n} {dng} A/{jpeg_folder}/IMG_{n:04d}.JPG'

    def files(self, n, folder='DCIM/101___12', jpeg=True):
        path = self.card/folder
        path.mkdir(parents=True, exist_ok=True)
        (path/f'CRW_{n:04d}.DNG').write_bytes(b'II*\0' + bytes(1200))
        if jpeg:
            (self.card/f'DCIM/101___12/IMG_{n:04d}.JPG').write_bytes(b'\xff\xd8\xff\xe1')

    def receipts(self):
        return sorted(self.card.glob('ML/CAPTURE/R*/*.MFR'))

    def log(self, folder='101___12'):
        return (self.card/f'DCIM/{folder}/ROLL_012.TXT').read_text()

    def frames(self, **kw):
        return [line.split()[:2] for line in self.log(**kw).splitlines() if line[:1].isdigit()]

    def test_exposures_survive_restart_without_the_module(self):
        for n in (1, 2, 3):
            self.files(n)
        out = self.run_probe('boot', self.note(9), ROLL, 'arm', self.note(1), 'service 0', 'status')
        self.assertEqual(fields(out[-1]), dict(armed=1, roll=12, pending=0, written=1, duplicates=0,
                                               collisions=0, ignored=1, lost=0, failures=0))
        before = self.receipts()[0].read_bytes()
        # A reboot, no module: the arming record alone identifies the roll.
        out = self.run_probe('boot', self.note(2), self.note(3), 'service 0', 'service 1', 'status')
        self.assertEqual(out[:2], ['1', '0'])
        self.assertEqual(fields(out[-1])['written'], 2)
        self.assertEqual([p.name for p in self.receipts()], ['01.MFR', '02.MFR', '03.MFR'])
        self.assertEqual(self.receipts()[0].read_bytes(), before)
        out = [fields(x) for x in self.run_probe(ROLL, 'reconcile 0', 'reconcile 0', 'reconcile 3')]
        self.assertEqual((out[0]['ok'], out[0]['shot'], out[0]['added'], out[0]['dng_present'], out[0]['jpeg_present']),
                         (1, 3, 3, 3, 3))
        self.assertEqual((out[1]['shot'], out[1]['added']), (3, 0))
        self.assertEqual(out[2]['dng_unchecked'], 3)
        self.assertEqual(self.frames(), [['1', 'CRW_0001.DNG'], ['2', 'CRW_0002.DNG'], ['3', 'CRW_0003.DNG']])
        self.assertIn('film = cinestill800t\nexposures = 12\nloaded = 2026-12-09 14:00:00\n', self.log())
        self.assertIn('2026-12-09 16:21:56  f/3.5\n', self.log())
        self.assertEqual(out[0]['recent'], '3/16:21/3.5,2/16:21/3.5,1/16:21/3.5,')

    def test_viewfinder_count_and_signals(self):
        def view(*commands):
            return tuple(fields(self.run_probe('boot', *commands, 'view')[-1]).values())
        # loaded known taken of finished wind options | frame beeps no_raw past_end
        self.assertEqual(view(), (0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0))
        self.assertEqual(view(ROLL, 'arm'), (1, 0, 0, 12, 0, 0, 0, 0, 0, 0, 0))
        self.assertEqual(view('service 0'), (1, 1, 0, 12, 0, 0, 0, 0, 0, 0, 0))
        # Waiting for the card already counts; the signal comes with the receipt.
        self.assertEqual(view('service 0', self.note(1)), (1, 1, 1, 12, 0, 0, 0, 0, 0, 0, 0))
        self.assertEqual(view(self.note(1), 'service 0'), (1, 1, 1, 12, 0, 1, 0, 1, 0, 0, 0))
        self.assertEqual(view(self.note(2, raw=0), 'service 0'), (1, 1, 2, 12, 0, 1, 0, 2, 1, 1, 0))
        # After a reboot one file is looked for per call.
        self.assertEqual(view('service 0', 'service 1'), (1, 0, 0, 12, 0, 0, 0, 0, 0, 0, 0))
        self.assertEqual(view('service 0', 'service 1', 'service 2'), (1, 1, 2, 12, 0, 0, 0, 0, 0, 0, 0))
        for n in range(3, 12):
            self.run_probe('boot', self.note(n), 'service 0')
        self.assertEqual(view(self.note(12), 'service 0'), (1, 1, 12, 12, 1, 0, 0, 12, 2, 0, 0))
        self.assertEqual(view(self.note(13, raw=0), 'service 0'), (1, 1, 13, 12, 1, 0, 0, 13, 1, 0, 1))
        # A new roll starts at nothing; an exposure of the old one still waiting is not its own.
        other = ROLL.replace('12 3 12', '13 3 12')
        self.assertEqual(view(self.note(14), other, 'arm', 'service 1', 'service 2'), (1, 1, 0, 12, 0, 0, 0, 0, 0, 0, 0))

    def test_winding(self):
        def wind(*commands):
            line = fields(self.run_probe('boot', *commands, 'view')[-1])
            return line['wind'], line['options'], line['taken']
        self.assertEqual(wind(ROLL, 'arm', self.note(1), 'service 0'), (1, 0, 1))
        self.assertEqual(wind('service 0', 'service 1'), (0, 0, 1))      # not kept over a reboot
        self.assertEqual(wind(self.note(2), 'service 0', 'wind'), (0, 0, 2))
        self.assertEqual(wind(self.note(3), 'service 0', 'wind', self.note(4), 'service 1'), (1, 0, 4))
        # Switched off in the settings: stored with the roll, which keeps its receipts.
        self.assertEqual(wind(ROLL + ' 3', 'arm', self.note(5), 'service 0'), (0, 3, 5))
        self.assertEqual(wind(self.note(6), 'service 0'), (0, 3, 6))
        self.assertEqual(wind(self.note(7), 'service 0', ROLL, 'arm', self.note(8), 'service 1'), (1, 0, 8))
        self.assertEqual(len(self.receipts()), 8)

    def test_power_on_and_play_button(self):
        OFF, EMPTY, ALWAYS, NAME = 0, 4, 8, 16
        SHELF, BOOT, BOOT_LV, PRINTS = 2, 3, 4, 5
        start = lambda loaded, known, finished, options, quiet, touched, now: \
            f'start {loaded} {known} {finished} {options} {quiet} {touched} {now}'
        def power_on(loaded, finished, options):
            out = [int(x) for x in self.run_probe(*(start(loaded, 1, finished, options, 1, 0, t) for t in (0, 299, 300, 900)))]
            self.assertEqual(out[:2] + out[3:], [0, 0, 0])
            return out[2]
        for options, expected in ((OFF, (0, 0, 0)), (OFF | NAME, (0, 0, 0)), (ALWAYS, (SHELF, SHELF, SHELF)),
                                  (ALWAYS | NAME, (BOOT, BOOT, BOOT)), (EMPTY, (SHELF, 0, SHELF)),
                                  (EMPTY | NAME, (BOOT, BOOT_LV, BOOT))):
            self.assertEqual(tuple(power_on(*roll, options) for roll in ((0, 0), (1, 0), (1, 1))), expected, options)
        run = lambda *c: [int(x) for x in self.run_probe(*c)]
        # Waits for the receipts to be counted and for the shooting screen; gives way to the photographer.
        self.assertEqual(run(start(1, 0, 0, ALWAYS, 1, 0, 0), start(1, 0, 0, ALWAYS, 1, 0, 900), start(1, 1, 0, ALWAYS, 0, 0, 1000),
                             start(1, 1, 0, ALWAYS, 1, 0, 1100), start(1, 1, 0, ALWAYS, 1, 0, 1300)), [0, 0, 0, 0, SHELF])
        self.assertEqual(run(start(0, 0, 0, ALWAYS, 1, 0, 0), start(0, 0, 0, ALWAYS, 0, 1, 100), start(0, 0, 0, ALWAYS, 1, 0, 900)), [0]*3)
        self.assertEqual(run(start(0, 0, 0, ALWAYS, 0, 0, 0), start(0, 0, 0, ALWAYS, 1, 0, 15001), start(0, 0, 0, ALWAYS, 1, 0, 16000)), [0]*3)
        # PLAY, with or without a roll: hidden until let go, then the prints; forgotten if the camera stays busy.
        play = lambda options, pressed, free, now=0: f'play 0 0 0 {options} {pressed} {free} {now}'
        step = lambda quiet, screen, now: f'step 0 0 0 {quiet} {screen} {now}'
        self.assertEqual(run(play(32, 1, 1), step(0, 0, 50), play(32, 1, 1), play(32, 0, 1), step(1, 0, 200), step(0, 1, 300), step(0, 2, 900)),
                         [1, 0, 1, 0, 1, 0, 2])
        self.assertEqual(run(play(32, 1, 1), play(32, 0, 1), step(0, 0, 1900), step(1, 0, 2001)), [1, 0, 0, 0])
        self.assertEqual(run(play(0, 1, 1), step(1, 0, 50), play(32, 0, 1), play(32, 1, 0), play(32, 1, 1), step(1, 0, 60)), [0]*6)

    def test_end_page_and_set_button(self):
        PASS, KEEP, WIND, END = range(4)
        SHOOTING, PAGE, LEFT = range(3)
        def run(*commands):
            return [int(x) for x in self.run_probe(*commands)]
        step = lambda finished, last, quiet, screen, now: f'step {finished} 0 {last} {quiet} {screen} {now}'
        # Opens once, a moment after the last frame, when the camera is quiet; then back to shooting.
        self.assertEqual(run(step(1, 1, 1, SHOOTING, 1000), step(1, 0, 1, SHOOTING, 2499), step(1, 0, 0, SHOOTING, 3000),
                             step(1, 0, 1, SHOOTING, 3001), step(1, 0, 0, PAGE, 3100), step(1, 0, 0, LEFT, 9000),
                             step(1, 0, 1, SHOOTING, 9100), step(1, 0, 1, SHOOTING, 99999)), [0, 0, 0, 1, 0, 2, 0, 0])
        # Another roll loaded meanwhile; the clock wrapping; ALT left by hand.
        self.assertEqual(run(step(1, 1, 0, SHOOTING, 1000), step(0, 0, 1, SHOOTING, 5000), step(1, 0, 1, SHOOTING, 6000)), [0, 0, 0])
        self.assertEqual(run(step(1, 1, 1, SHOOTING, 2**32 - 500), step(1, 0, 1, SHOOTING, 999), step(1, 0, 1, SHOOTING, 1000)), [0, 0, 1])
        self.assertEqual(run(step(1, 1, 1, SHOOTING, 0), step(1, 0, 1, SHOOTING, 1500), step(1, 0, 0, SHOOTING, 1600),
                             step(1, 0, 1, LEFT, 1700)), [0, 1, 0, 0])
        # SET: one press winds and is hidden until let go; the next is Canon's.
        button = lambda finished, wind, pressed, free, now=0: f'set {finished} {wind} {pressed} {free} 0 {now}'
        self.assertEqual(run(button(0, 1, 1, 1), button(0, 0, 1, 1), button(0, 0, 0, 1), button(0, 0, 1, 1), button(0, 1, 1, 1)),
                         [WIND, KEEP, PASS, PASS, PASS])
        # Pressed in a Canon menu: Canon's, even if the menu closes under it.
        self.assertEqual(run(button(0, 1, 1, 0), button(0, 1, 1, 1), button(0, 1, 0, 1), button(0, 1, 1, 1)), [PASS, PASS, PASS, WIND])
        # At the end of the roll SET asks for the page again.
        self.assertEqual(run(button(1, 0, 1, 1, 5000), step(1, 0, 0, SHOOTING, 5001), button(1, 0, 0, 1), step(1, 0, 1, SHOOTING, 5100)),
                         [END, 0, PASS, 1])

    def test_every_interruption_keeps_or_repeats_the_receipt(self):
        """Process exit at each store step, then a retry as after a reboot."""
        for step, landed in [('create', False), ('written', False), ('verify', False), ('rename', False), ('renamed', True)]:
            with self.subTest(step=step):
                shutil.rmtree(self.card/'ML', ignore_errors=True)
                self.run_probe('boot', ROLL, 'arm', self.note(1), 'service 0')
                self.run_probe('boot', f'fault {step} 0 1', self.note(2), 'service 0', code=9)
                self.assertEqual(len(self.receipts()), 1 + landed)
                out = self.run_probe('boot', self.note(2), 'service 0', 'status')
                status = fields(out[-1])
                self.assertEqual((status['written'], status['duplicates']), (not landed, landed))
                self.assertEqual(len(self.receipts()), 2)
                self.assertEqual(fields(self.run_probe(ROLL, 'reconcile 0')[0])['receipts'], 2)

    def test_write_failures_retry_in_order(self):
        for step in ('create', 'short', 'verify', 'rename'):
            with self.subTest(step=step):
                shutil.rmtree(self.card/'ML', ignore_errors=True)
                out = self.run_probe('boot', ROLL, 'arm', self.note(1), self.note(2), f'fault {step} 0 0',
                                     'service 100', 'service 200', 'service 600', 'service 601', 'status')
                self.assertEqual(out[1:5], ['2', '2', '1', '0'])
                self.assertEqual(fields(out[-1])['failures'], 1)
                self.run_probe(ROLL, 'reconcile 0')
                self.assertEqual([f[1] for f in self.frames()], ['CRW_0001.DNG', 'CRW_0002.DNG'])
                (self.card/'DCIM/101___12/ROLL_012.TXT').unlink()

    def test_queue_overflow_is_reported_by_the_next_receipt(self):
        out = self.run_probe('boot', ROLL, 'arm', *(self.note(n) for n in range(1, 9)),
                             *(f'service {n}' for n in range(6)), self.note(9), 'service 9', 'status', 'reconcile 0')
        self.assertEqual(fields(out[-2])['lost'], 2)
        self.assertEqual((fields(out[-1])['receipts'], fields(out[-1])['lost']), (7, 2))

    def test_damaged_and_foreign_receipts_keep_their_number(self):
        self.run_probe('boot', ROLL, 'arm', self.note(1), self.note(2), 'service 0', 'service 1', 'reconcile 0')
        first, second = self.receipts()
        good = second.read_bytes()
        for damage in (b'', good[:100], good[:-1] + bytes([good[-1] ^ 1]), good + b'x',
                       good[:80] + b'Z' + good[81:], first.read_bytes()):
            second.write_bytes(damage)
            third = first.with_name('03.MFR')
            third.unlink(missing_ok=True)
            out = self.run_probe('boot', self.note(3), 'service 0', 'status', ROLL, 'reconcile 0')
            self.assertTrue(third.exists())
            self.assertEqual(second.read_bytes(), damage)
            result = fields(out[-1])
            self.assertEqual((result['shot'], result['damaged'], result['receipts']), (3, 1, 2))
            self.assertEqual(result['conflicts'], 0)
        self.assertEqual([f[0] for f in self.frames()], ['1', '2', '3'])

    def test_all_receipt_truncations_and_bit_flips_are_refused(self):
        self.run_probe('boot', ROLL, 'arm', self.note(1), 'service 0')
        path = self.receipts()[0]
        good = path.read_bytes()
        self.assertEqual(len(good), 256)
        commands = []
        for i in range(256):
            self.assertNotEqual(good[i] ^ 0x10, good[i])
        for i in list(range(0, 256, 5)) + [255]:
            for data in (good[:i], good[:i] + bytes([good[i] ^ 0x10]) + good[i+1:]):
                path.write_bytes(data)
                self.assertEqual(fields(self.run_probe(ROLL, 'reconcile 0')[0])['damaged'], 1)
        path.write_bytes(good)
        self.assertEqual(fields(self.run_probe(ROLL, 'reconcile 0')[0])['receipts'], 1)

    def test_missing_late_bad_and_conflicting_files(self):
        commands = ['boot', ROLL, 'arm']
        for n in (1, 2, 3):
            commands += [self.note(n), f'service {n}']
        # A later shot reuses number 2: both receipts name the same files.
        commands += [self.note(2, tick=77777), 'service 9']
        self.run_probe(*commands)
        self.files(1, jpeg=False)
        self.files(2)
        (self.card/'DCIM/101___12/CRW_0003.DNG').write_bytes(b'II*\0' + bytes(500))     # shorter than the sensor data
        (self.card/'DCIM/101___12/IMG_0003.JPG').write_bytes(b'')
        r = fields(self.run_probe(ROLL, 'reconcile 0')[0])
        self.assertEqual((r['dng_present'], r['dng_shared'], r['dng_bad'], r['dng_missing']), (1, 2, 1, 0))
        self.assertEqual((r['jpeg_present'], r['jpeg_shared'], r['jpeg_bad'], r['jpeg_missing']), (0, 2, 1, 1))
        log = self.log()
        self.files(1)       # Canon's JPEG arrives after the first look
        r = fields(self.run_probe(ROLL, 'reconcile 0')[0])
        self.assertEqual((r['jpeg_present'], r['jpeg_missing'], r['added']), (1, 0, 0))
        self.assertEqual(self.log(), log)

    def test_failed_and_disabled_raw_never_name_a_stale_file(self):
        out = self.run_probe('boot', ROLL, 'arm', self.note(1), self.note(2, raw=2), self.note(3, raw=0),
                             self.note(4, dng='A/RAW/' + 'x'*80 + '.DNG'),
                             *(f'service {n}' for n in range(4)), 'reconcile 0')
        r = fields(out[-1])
        self.assertEqual((r['shot'], r['dng_none'], r['dng_missing']), (4, 3, 1))
        self.assertFalse(any(b'STALE' in p.read_bytes() for p in self.receipts()))
        self.assertEqual(self.frames()[1:], [['2', 'IMG_0002.DNG'], ['3', 'IMG_0003.DNG'], ['4', 'IMG_0004.DNG']])

    def test_configured_raw_folders_and_new_dcim_folder(self):
        for folder in ('RAW/101___12', 'DCIM/101___01', 'RAW/102___01'):
            (self.card/folder).mkdir(parents=True, exist_ok=True)
        self.run_probe('boot', ROLL, 'arm', self.note(1, folder='RAW/101___12'), 'service 0',
                       self.note(2, folder='DCIM/101___01'), 'service 1',
                       self.note(3, folder='RAW/102___01', jpeg_folder='DCIM/102___01'), 'service 2', 'reconcile 0')
        self.assertEqual(self.frames(), [['1', 'CRW_0001.DNG']])
        self.assertEqual(self.frames(folder='101___01'), [['2', 'CRW_0002.DNG']])
        self.assertEqual(self.frames(folder='102___01'), [['3', 'CRW_0003.DNG']])
        self.assertIn('- continued', self.log(folder='102___01'))

    def test_roll_end_rewind_and_next_roll(self):
        commands = ['boot', ROLL, 'arm']
        for n in range(1, 15):
            commands += [self.note(n), f'service {n}']
        r = fields(self.run_probe(*commands, 'reconcile 0')[-1])
        self.assertEqual((r['shot'], r['receipts'], r['extra']), (12, 14, 2))
        self.assertEqual(len(self.frames()), 12)
        note = 'rewound 2026-12-09 17:00:00 after 12 of 12 frames'
        following = 'roll 13 4 24 portra400 2026-12-09 17:01'
        out = self.run_probe('boot', ROLL, 'disarm', f'reconcile 0 {note}', f'reconcile 0 {note}', 'reconcile 0',
                             self.note(15), following, 'arm', self.note(16), 'service 0', 'status', 'reconcile 0')
        self.assertEqual(self.log().count(note), 1)
        self.assertEqual(fields(out[-2])['ignored'], 1)
        self.assertEqual(fields(out[-1])['shot'], 1)
        self.assertEqual(len(self.frames()), 12)
        # Rewound and restarted: no roll is stamped.
        out = self.run_probe('boot', following, 'disarm', 'boot', self.note(17), 'service 0', 'status')
        self.assertEqual((fields(out[-1])['armed'], fields(out[-1])['ignored']), (0, 1))

    def test_pending_exposure_keeps_the_roll_it_was_shot_on(self):
        self.run_probe('boot', ROLL, 'arm', self.note(1), 'disarm', 'roll 13 4 24 portra400 2026-12-09 17:01',
                       'arm', self.note(2), 'service 0', 'service 1')
        self.assertEqual([(p.parent.name[:4], p.name) for p in self.receipts()], [('R012', '01.MFR'), ('R013', '01.MFR')])

    def test_reused_roll_number_does_not_mix_rolls(self):
        self.run_probe('boot', ROLL, 'arm', self.note(1), 'service 0', 'reconcile 0')
        log = self.log()
        again = ROLL.replace('14:00', '18:30')
        r = fields(self.run_probe('boot', again, 'arm', self.note(2), 'service 0', 'reconcile 0')[-1])
        self.assertEqual((r['ok'], r['receipts'], r['conflicts']), (0, 1, 1))
        self.assertEqual(self.log(), log)

    def test_arming_failure_stamps_nothing_and_keeps_the_last_record(self):
        following = 'roll 13 4 24 portra400 2026-12-09 17:01'
        for step in ('create', 'short', 'verify'):
            with self.subTest(step=step):
                shutil.rmtree(self.card/'ML', ignore_errors=True)
                out = self.run_probe('boot', ROLL, 'arm', following, f'fault {step} 0 0', 'arm', self.note(1), 'status',
                                     'arm', 'status')
                self.assertEqual(out[1], '0')
                self.assertEqual((fields(out[2])['armed'], fields(out[2])['ignored']), (0, 1))
                self.assertEqual((out[3], fields(out[4])['roll']), ('1', 13))
                out = self.run_probe('boot', 'status')
                self.assertEqual(fields(out[0])['roll'], 13)

    def test_interrupted_log_update_recovers(self):
        self.run_probe('boot', ROLL, 'arm', self.note(1), 'service 0', 'reconcile 0', self.note(2), 'service 1')
        original = self.log()
        for step in ('create', 'written', 'remove', 'rename', 'renamed'):
            with self.subTest(step=step):
                self.run_probe(ROLL, f'fault {step} 0 1', 'reconcile 0', code=9)
                r = fields(self.run_probe(ROLL, 'reconcile 0')[0])
                self.assertEqual((r['ok'], r['shot']), (1, 2))
                self.assertEqual(len(self.frames()), 2)
                self.assertFalse(list(self.card.glob('DCIM/*/*.NEW')))
                (self.card/'DCIM/101___12/ROLL_012.TXT').write_text(original)
        # A torn append, a comment the owner added, then an edited frame.
        log = self.card/'DCIM/101___12/ROLL_012.TXT'
        log.write_text(original + '# my note\n2  CRW_00')
        self.run_probe(ROLL, 'reconcile 0')
        self.assertIn('# my note\n2  CRW_0002.DNG', self.log())
        edited = self.log().replace('CRW_0002', 'CRW_0099')
        log.write_text(edited)
        r = fields(self.run_probe(ROLL, 'reconcile 0')[0])
        self.assertEqual((r['ok'], r['conflicts'], self.log() == edited), (0, 1, True))

    def test_original_darkroom_develops_a_reconciled_roll(self):
        """Upstream's own log reader and developer accept what reconciliation wrote."""
        y, x = np.ogrid[:1944, :2592]
        chart = (((x//192 + y//192) % 2)*1000 + (x*1700//2592) + 320).astype(np.uint16)
        (self.card/'RAW/101___12').mkdir(parents=True)
        for n in (1, 3):
            write_dng(self.card/f'RAW/101___12/CRW_{n:04d}.DNG', chart)
        (self.card/'DCIM/101___12/IMG_0002.JPG').write_bytes(b'\xff\xd8\xff\xe1')
        before = {p: p.read_bytes() for p in self.card.glob('RAW/*/*')}
        r = fields(self.run_probe('boot', ROLL, 'arm', self.note(1, folder='RAW/101___12'), self.note(2, raw=0),
                                  self.note(3, folder='RAW/101___12'), 'service 0', 'service 1', 'service 2',
                                  'reconcile 0')[-1])
        self.assertEqual((r['dng_present'], r['dng_none'], r['jpeg_present']), (2, 1, 1))
        tables = self.card/'ML/DARKROOM'
        tables.mkdir(parents=True)
        shutil.copy(ROOT/'build/assets/tables/LOOK01.LUT', tables)
        sim = ROOT/'build/reference/ml-dev/filmos/sim/out'
        scene = Path(self.temp.name)/'develop.txt'
        scene.write_text('noroll\nopen darkroom\n1500 info\n2400 set\n26000 menu\n32000 end\n')
        env = dict(os.environ, FOS_CARD='A/', FOS_FONT=str(sim/'FOSFONT.BIN'), FOS_FILMS=str(sim/'FOSFILMS.BIN'))
        subprocess.run([ROOT/'build/host/sim', scene, '-'], cwd=self.temp.name, env=env, check=True, capture_output=True)
        prints = sorted(p.name for p in self.card.glob('ML/DARKROOM/R012/F*.BMP'))
        self.assertEqual(prints, ['F01.BMP', 'F03.BMP'])
        self.assertEqual({p: p.read_bytes() for p in before}, before)


class ModuleRolls(unittest.TestCase):
    """The module's own load, resume and rewind code; only CHDK's services are stand-ins."""
    @classmethod
    def setUpClass(cls):
        cls.build = tempfile.TemporaryDirectory(dir=ROOT/'build')
        cls.binary = Path(cls.build.name)/'module-probe'
        # Copied away from the CHDK headers beside it, which would win the search.
        for name in ('capture.c', 'capture.h'):
            shutil.copy(ROOT/'src/chdk'/name, cls.build.name)
        subprocess.run([os.environ.get('CC', 'cc'), '-std=gnu99', '-Wall', '-Wextra', '-Werror', '-g',
                        '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                        '-I'+str(ROOT/'tests/capture_shim'), '-I'+cls.build.name, '-I'+str(ROOT/'src/capture'),
                        '-I'+str(ROOT/'src/common'), '-I'+str(ROOT/'build/mfilm/ml-dev/filmos'),
                        ROOT/'tests/module_capture_probe.c', Path(cls.build.name)/'capture.c', ROOT/'src/common/state.c',
                        *(ROOT/'src/capture'/n for n in SOURCES), '-o', cls.binary], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.build.cleanup()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=ROOT/'build')
        self.addCleanup(self.temp.cleanup)
        self.card = Path(self.temp.name)/'A'
        (self.card/'DCIM/101___12').mkdir(parents=True)

    def power_cycle(self, *commands):
        text = '\n'.join(c if len(c.split()) == 3 else c + ' 0 0' for c in commands)
        r = subprocess.run([self.binary], input=text+'\n', text=True, cwd=self.temp.name, capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.logged = [x for x in r.stdout.splitlines() if x.startswith('log: ')]
        return [fields(x.split(' ', 1)[1]) for x in r.stdout.splitlines() if not x.startswith('log: ')]

    def logs(self):
        return {p.name: p.read_text() for p in self.card.glob('DCIM/*/ROLL_*.TXT')}

    def test_roll_across_launches_and_reboots(self):
        loaded = self.power_cycle('launch', 'load 0 12')[-1]
        self.assertEqual((loaded['result'], loaded['number'], loaded['armed'], loaded['roll']), (1, 1, 1, 1))
        self.assertIn('film = cinestill800t', self.logs()['ROLL_001.TXT'])  # listed before its first frame
        # Booted and shot without launching the module.
        self.assertEqual(self.power_cycle('shoot 1 3')[-1]['pending'], 1)
        # That last exposure lost power before its receipt: three shot, two known.
        self.assertEqual(self.power_cycle('launch')[-1]['shot'], 2)
        first, second = self.power_cycle('shoot 4 11', 'launch')
        self.assertEqual((second['shot'], second['recent'], second['ended'], second['pending']), (10, 10, 0, 0))
        last = self.power_cycle('launch', 'shoot 12 15', 'launch', 'launch')
        self.assertEqual([(x['shot'], x['ended']) for x in last], [(10, 0), (10, 0), (12, 1), (12, 0)])
        self.assertEqual(sum(l[:1].isdigit() for l in self.logs()['ROLL_001.TXT'].splitlines()), 12)

    def test_loading_and_rewinding(self):
        out = self.power_cycle('launch', 'load 0 12', 'shoot 1 2', 'load 1 24', 'shoot 3 3', 'rewind', 'shoot 4 4', 'launch')
        self.assertEqual((out[3]['number'], out[3]['film'], out[3]['shot'], out[3]['roll']), (2, 1, 0, 2))
        self.assertEqual((out[5]['loaded'], out[5]['shot'], out[5]['armed']), (0, 1, 0))
        self.assertEqual((out[7]['loaded'], out[7]['shot'], out[7]['pending']), (0, 1, 0))
        # Each film sets the camera's ISO once, when it is loaded.
        self.assertEqual([x['iso'] for x in out], [0, 800, 800, 400, 400, 400, 400, 400])
        logs = self.logs()
        self.assertRegex(logs['ROLL_001.TXT'], r'2  CRW_0002.DNG .*\n\n# rewound .* after 2 of 12 frames\n$')
        self.assertRegex(logs['ROLL_002.TXT'], r'film = portra400\n(.*\n)*1  CRW_0003.DNG .*\n\n# rewound .* after 1 of 24')

    def test_settings_and_end_page(self):
        HUD, WIND = 0, 3            # FS_HUD, FS_WIND
        out = self.power_cycle('launch', 'load 0 12', f'setting {HUD} 0', f'setting {WIND} 0', f'setting {HUD} 1', 'reapply')
        self.assertEqual([x['options'] for x in out], [0, 0, 1, 3, 2, 2])
        self.assertEqual(out[-1]['iso'], 800)
        # After a reboot the record alone carries them, and the count goes on.
        out = self.power_cycle('shoot 1 12', 'launch', 'launch', 'opened 1 0', 'launch', 'launch')
        self.assertEqual([x['options'] for x in out], [2]*6)
        self.assertEqual((out[1]['shot'], out[1]['ended']), (12, 1))
        # An ordinary launch later opens the shelf; one the core asked for, the end page.
        self.assertEqual([x['ended'] for x in out[2:]], [0, 0, 1, 0])
        self.assertEqual(self.power_cycle('opened 1 0', 'launch', 'rewind', 'opened 1 0', 'launch')[-1]['ended'], 0)

    def test_power_on_and_play_settings_outlive_the_roll(self):
        STARTUP, PLAYLOCK, BOOTANIM = 7, 8, 9      # FS_*
        SHELF, BOOT, BOOT_LV, PRINTS, END = 0, 2, 3, 4, 5       # FOS_OPEN_*
        out = self.power_cycle('launch', f'setting {STARTUP} 2', f'setting {BOOTANIM} 1', f'setting {PLAYLOCK} 1',
                               'load 0 12', 'rewind')
        self.assertEqual([x['options'] for x in out], [0, 8, 24, 56, 56, 56])
        # No film: the record keeps them for the next power-on.
        out = self.power_cycle('opened 3 0', 'launch', 'launch', 'opened 4 0', 'launch', 'opened 5 0', 'launch', 'opened 2 0', 'launch')
        self.assertEqual([x['options'] for x in out], [56]*9)
        self.assertEqual([out[i]['opening'] for i in (1, 2, 4, 6, 8)], [BOOT, SHELF, BOOT_LV, PRINTS, SHELF])
        # A roll that ended meanwhile comes first.
        self.power_cycle('launch', 'load 0 12')
        self.assertEqual(self.power_cycle('shoot 1 12', 'opened 3 0', 'launch')[-1]['opening'], END)

    def test_number_in_use_on_the_card_is_skipped(self):
        (self.card/'DCIM/100CANON').mkdir()
        (self.card/'DCIM/100CANON/roll_001.txt').write_text('roll = 001\n')
        (self.card/'DCIM/101___12/ROLL_002.TXT').write_text('roll = 002\n')
        self.assertEqual(self.power_cycle('launch', 'load 0 12')[-1]['number'], 3)

    def test_failed_state_save_changes_nothing_durable(self):
        out = self.power_cycle('launch', 'load 0 12', 'shoot 1 1', 'set 1 0', 'rewind', 'load 1 24', 'set 0 0', 'rewind')
        for refused in (out[4], out[5]):
            self.assertEqual((refused['result'], refused['loaded'], refused['number'], refused['roll'], refused['iso']), (0, 1, 1, 1, 800))
        self.assertEqual((out[7]['result'], out[7]['loaded'], out[7]['shot']), (1, 0, 1))

    def test_low_memory_and_slow_card_delay_the_count(self):
        out = self.power_cycle('launch', 'load 0 12', 'shoot 1 2', 'set 2 0', 'launch', 'set 0 0', 'launch',
                               'shoot 3 3', 'set 4 0', 'launch', 'set 0 0', 'launch')
        self.assertEqual([x['shot'] for x in out], [0, 0, 0, 0, 0, 0, 2, 2, 2, 2, 2, 3])
        self.assertTrue(all(x['armed'] for x in out[1:]))


if __name__ == '__main__':
    unittest.main()
