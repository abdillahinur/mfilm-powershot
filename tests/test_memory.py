"""Confirmed heap ceiling and stage reports, not a claim of target memory fit."""
import hashlib
import json
import numpy as np
import unittest
from pathlib import Path
from dng_fixture import write_dng
from test_regression import ROOT,SIM,run


class Memory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=ROOT/'build/test/memory';cls.tmp.mkdir(parents=True,exist_ok=True)
        cls.raw=cls.tmp/'input.DNG'
        y,x=np.indices((882,1320));write_dng(cls.raw,(128+(x//2+y//2)%2500).astype(np.uint16))
        cls.env={'FOS_FILMS':str(SIM/'out/FOSFILMS.BIN'),'FOS_LUT_DIR':str(ROOT/'build/assets/tables')}

    def test_confirmed_heap_preserves_requested_landscape_prints(self):
        from PIL import Image
        from tempfile import TemporaryDirectory
        ceiling = json.loads((ROOT/'audit/memory-hardware.json').read_text())['free_heap_bytes']
        with TemporaryDirectory(dir=self.tmp) as temp:
            work = Path(temp)
            raw = work/'sensor.DNG'
            x = np.arange(5344, dtype=np.uint16)[None,:]
            y = np.arange(3950, dtype=np.uint16)[:,None]
            write_dng(raw, 127 + (x//2 + y//2) % 3500, crop=(128,40,5184,3888))
            before = hashlib.sha256(raw.read_bytes()).digest()
            for size, dimensions in enumerate(((720,480), (1728,1296), (2592,1944))):
                with self.subTest(size=size):
                    jpeg = work/f'{size}.JPG'
                    profile = work/f'{size}.json'
                    zoom = work/f'{size}.ZOM'
                    run([ROOT/'build/host/develop', '-f', 'cinestill800t', raw, work/f'{size}.BMP'],
                        env=dict(self.env, MF_MEMORY_LIMIT=str(ceiling), MF_PROFILE_PATH=str(profile),
                                 FOS_SIZE=str(size), FOS_STAMP='1', FOS_JPEG=str(jpeg), FOS_ZOOM=str(zoom)))
                    report = json.loads(profile.read_text())
                    self.assertLessEqual(report['peak_charged_bytes'], ceiling)
                    self.assertEqual(report['failures'], 0)
                    with Image.open(jpeg) as image:
                        self.assertEqual(image.size, dimensions)
                        image.load()
                    if size:
                        self.assertEqual(zoom.read_bytes()[:4], b'FOZ1')
            self.assertEqual(hashlib.sha256(raw.read_bytes()).digest(), before)

    def test_every_small_development_stage_has_a_peak_and_allocation_record(self):
        profile=self.tmp/'unlimited.json'
        run([ROOT/'build/host/develop','-f','cinestill800t',self.raw,self.tmp/'full.BMP'],
            env=dict(self.env,MF_PROFILE_PATH=str(profile),FOS_JPEG=str(self.tmp/'full.JPG')))
        p=json.loads(profile.read_text());byname={s['name']:s for s in p['stages']}
        for name in ['open','decode','key','expose','glow','finish','jpeg','quant','dither','write']:
            with self.subTest(stage=name):
                s=byname['dev:'+name];self.assertGreater(s['peak_charged'],0)
                self.assertGreaterEqual(s['peak_charged'],s['peak_payload']);self.assertEqual(s['failures'],0)
        self.assertEqual(p['failures'],0);self.assertLessEqual(p['peak_charged_bytes'],1087704)


if __name__=='__main__':unittest.main()
