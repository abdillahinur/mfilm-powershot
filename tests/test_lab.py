import os
import sys
import tempfile
import unittest
from pathlib import Path
from test_regression import ROOT, run


class Lab(unittest.TestCase):
    def test_resolve_raw_before_jpeg_in_matching_dcim_folder(self):
        src = ROOT/'build/mfilm/ml-dev/filmos'
        out = ROOT/'build/test'
        out.mkdir(exist_ok=True)
        probe = out/'lab-probe'
        discard = '-Wl,-dead_strip' if sys.platform == 'darwin' else '-Wl,--gc-sections'
        run([os.environ.get('CC', 'cc'), '-std=gnu99', '-ffunction-sections', '-fdata-sections',
             discard, '-I'+str(src), 'tests/lab_probe.c', src/'fos_lab.c', src/'sim/port_files.c',
             '-o', probe])
        with tempfile.TemporaryDirectory(dir=out) as temp:
            card = Path(temp)
            folder = card/'DCIM/100CANON'
            other = card/'DCIM/100MEDIA'
            wrong = card/'DCIM/101CANON'
            for directory in (folder, other, wrong, card/'RAW/100CANON'):
                directory.mkdir(parents=True)
            (folder/'ROLL_001.TXT').write_text(
                '1 IMG_0001.CR2\n2 IMG_0002.DNG\n3 IMG_0003.DNG\n4 IMG_0004.CR2\n5 IMG_0005.CR2\n')
            for file in (folder/'IMG_0001.JPG', other/'CRW_0001.DNG', folder/'IMG_0002.JPG',
                         wrong/'IMG_0003.DNG', folder/'IMG_0004.CR2', folder/'IMG_0004.DNG', card/'RAW/100CANON/CRW_0005.DNG'):
                file.touch()
            result = run([probe], cwd=card, env={'FOS_CARD': './'})
            self.assertEqual(result.stdout.splitlines(), [
                './DCIM/100MEDIA/CRW_0001.DNG 0 0', './DCIM/100CANON/IMG_0002.JPG 1 1',
                './DCIM/100CANON/CRW_0003.DNG 1 0', './DCIM/100CANON/IMG_0004.CR2 0 0',
                './RAW/100CANON/CRW_0005.DNG 0 0'])
