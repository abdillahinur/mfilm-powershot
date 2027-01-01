"""Populated production darkroom admission and output regression."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

import numpy as np
from dng_fixture import write_dng

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
from darkroom_budget import trial


class Integrated(unittest.TestCase):
    def test_populated_medium_fits_what_the_loaded_module_leaves(self):
        heap = json.loads((ROOT/'audit/memory-hardware.json').read_text())['free_heap_bytes']
        module = json.loads((ROOT/'audit/module-build.json').read_text())['runtime_bytes']['resident']
        budget = heap - module - 16384      # its task stack; firmware use is unknown
        for orientation, size in ((1, [1728, 1296]), (6, [1296, 1728])):
            with self.subTest(orientation), tempfile.TemporaryDirectory(dir=ROOT/'build') as temp:
                raw = Path(temp)/'sensor.DNG'
                x = np.arange(5344, dtype=np.uint16)[None, :]
                y = np.arange(3950, dtype=np.uint16)[:, None]
                write_dng(raw, 127 + (3*(x//2) + 5*(y//2)) % 3500,
                          crop=(128, 40, 5184, 3888), orientation=orientation)
                unrestricted = trial(0, raw)
                capped = trial(budget, raw)
                self.assertEqual(capped['exit'], 0)
                self.assertEqual(capped['failures'], 0)
                self.assertTrue(capped['source_preserved'])
                self.assertEqual(set(capped['outputs']), {'IMG_0001.JPG', 'F01.BMP', 'F01.ZOM', 'SHEET.BMP'})
                self.assertEqual(capped['outputs']['IMG_0001.JPG']['dimensions'], size)
                self.assertEqual(capped['outputs'], unrestricted['outputs'])
                # Size L does not fit: upstream's rule is the next size down, not a failed frame.
                with mock.patch.dict(os.environ, FOS_SIZE='2'):
                    larger, stepped = trial(0, raw), trial(budget, raw)
                self.assertEqual(larger['outputs']['IMG_0001.JPG']['dimensions'], [n*3//2 for n in size])
                self.assertEqual((stepped['exit'], stepped['outputs']), (0, unrestricted['outputs']))

    def test_stamped_rolls_fit_what_the_capture_pair_leaves(self):
        """Every size that is accepted is finished, with its date, or the next one down is made."""
        heap = json.loads((ROOT/'audit/memory-hardware.json').read_text())['free_heap_bytes']
        capture = json.loads((ROOT/'audit/capture-build.json').read_text())
        budget = heap - capture['module_residency']['resident'] - capture['core']['added_occupied'] - 16384
        with tempfile.TemporaryDirectory(dir=ROOT/'build') as temp, mock.patch.dict(os.environ, FOS_STAMP='1'):
            x = np.arange(5344, dtype=np.uint16)[None, :]
            y = np.arange(3950, dtype=np.uint16)[:, None]
            jobs = {}
            # 840,000: room for a portrait L only when its passes sum fewer rows.
            for size, limits in (('1', (0, budget)), ('2', (0, budget, 797584, 840000))):
                with mock.patch.dict(os.environ, FOS_SIZE=size), ThreadPoolExecutor(4) as pool:
                    for orientation in (1, 6):
                        raw = Path(temp)/f'{orientation}.DNG'
                        if not raw.exists():
                            write_dng(raw, 127 + (3*(x//2) + 5*(y//2)) % 3500,
                                      crop=(128, 40, 5184, 3888), orientation=orientation)
                        for limit in limits:
                            jobs[orientation, size, limit] = pool.submit(trial, limit, raw)
            done = {key: job.result()['outputs'] for key, job in jobs.items()}
        for orientation in (1, 6):
            medium, large = done[orientation, '1', 0], done[orientation, '2', 0]
            self.assertEqual(done[orientation, '1', budget], medium)
            self.assertEqual(done[orientation, '2', budget], medium)
            self.assertEqual(done[orientation, '2', 797584], medium)
            self.assertEqual(done[orientation, '2', 840000], large if orientation == 6 else medium)
            self.assertNotEqual(medium, large)

    def test_two_frame_production_grain_against_upstream(self):
        import subprocess
        with tempfile.TemporaryDirectory(dir=ROOT/'build') as temp:
            raw = Path(temp)/'chart.CR2'
            sim = ROOT/'build/reference/ml-dev/filmos/sim/out'
            subprocess.run([sim/'mkcr2', raw, '--half'], check=True, capture_output=True)
            original = trial(0, raw, binary=sim/'sim', frames=2)
            port = trial(0, raw, frames=2)
            self.assertTrue(original['source_preserved'] and port['source_preserved'])
            self.assertEqual(port['failures'], 0)
            self.assertEqual(len(port['outputs']), 7)
            self.assertEqual(port['outputs'], original['outputs'])
