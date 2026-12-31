"""Interrupted development never replaces the previously published JPEG."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from PIL import Image
from test_regression import ROOT


class JPEGPublication(unittest.TestCase):
    def test_interruption_short_write_and_retry(self):
        src = ROOT/'build/mfilm/ml-dev/filmos'
        with tempfile.TemporaryDirectory(dir=ROOT/'build') as tmp:
            folder = Path(tmp)
            binary = folder/'jpeg-writer'
            subprocess.run([os.environ.get('CC', 'cc'), '-std=gnu99', '-DMF_DNG', '-I'+str(src),
                            '-I'+str(ROOT/'src/common'), ROOT/'tests/jpeg_interruption.c',
                            src/'fos_jpeg.c', ROOT/'src/common/jpeg_output.c', '-o', binary], check=True)
            path = folder/'frame.JPG'
            def write(mode):
                return subprocess.run([binary, mode], cwd=folder).returncode
            for existing in (False, True):
                if existing:
                    self.assertEqual(write('old'), 0)
                before = path.read_bytes() if existing else None
                for mode, code in [('crash', 9), ('cancel', 1), ('short', 1)]:
                    self.assertEqual(write(mode), code)
                    self.assertEqual(path.read_bytes() if path.exists() else None, before)
            self.assertEqual(write('retry'), 0)
            self.assertNotEqual(path.read_bytes(), before)
            with Image.open(path) as im:
                im.load()
                self.assertEqual(im.size, (32, 32))
