"""Verify a zoom publication failure reaches the real job worker and is retryable."""
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
import numpy as np
from PIL import Image
from dng_fixture import write_dng
from test_regression import ROOT, SIM


class ZoomPublication(unittest.TestCase):
    def test_publish_failure_then_retry(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'build') as tmp:
            card = Path(tmp)
            raw = card/'input.DNG'
            y,x = np.ogrid[:1944,:2592]
            write_dng(raw, (200 + (x//2 + y//2) % 3000).astype(np.uint16))
            before = hashlib.sha256(raw.read_bytes()).digest()
            cmd = [ROOT/'build/host/job-worker', 'cinestill800t', '1', '1', '', '', '0', '1087704']
            env = dict(os.environ, FOS_FILMS=str(SIM/'out/FOSFILMS.BIN'), FOS_LUT_DIR=str(ROOT/'build/assets/tables'))
            def work():
                return subprocess.run(cmd, env=env, cwd=card, capture_output=True, text=True)
            previous = card/'print.ZOM'
            previous.write_bytes(b'previous output')
            obstruction = card/'print.ZOM.mft'
            obstruction.mkdir()
            failed = work()
            self.assertNotEqual(failed.returncode, 0)
            self.assertIn('cannot open zoom output', failed.stderr)
            self.assertEqual(previous.read_bytes(), b'previous output')
            self.assertFalse((card/'print.BMP').exists())
            obstruction.rmdir()
            result = work()
            self.assertEqual(result.returncode, 0, result.stderr)
            with Image.open(card/'print.JPG') as image:
                image.load()
                w,h = image.size
            data = previous.read_bytes()
            self.assertEqual(data[:8], b'FOZ1' + w.to_bytes(2,'little') + h.to_bytes(2,'little'))
            self.assertEqual(len(data), 16 + w*h)
            self.assertFalse(obstruction.exists())
            self.assertEqual(hashlib.sha256(raw.read_bytes()).digest(), before)
