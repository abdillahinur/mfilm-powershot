"""Confirmed heap ceiling and stage reports, not a claim of target memory fit."""
import hashlib
import json
import numpy as np
import unittest
from dng_fixture import write_dng
from test_regression import ROOT,SIM,run


class Memory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=ROOT/'build/test/memory';cls.tmp.mkdir(parents=True,exist_ok=True)
        cls.raw=cls.tmp/'input.DNG'
        y,x=np.indices((882,1320));write_dng(cls.raw,(128+(x//2+y//2)%2500).astype(np.uint16))
        cls.env={'FOS_FILMS':str(SIM/'out/FOSFILMS.BIN'),'FOS_LUT_DIR':str(ROOT/'build/assets/tables')}

    def test_confirmed_heap_refuses_full_preview_sums_and_reports_requirement(self):
        profile=self.tmp/'limited.json';ceiling=json.loads((ROOT/'audit/memory-hardware.json').read_text())['free_heap_bytes']
        before=hashlib.sha256(self.raw.read_bytes()).digest()
        r=run([ROOT/'build/host/develop',self.raw,self.tmp/'limited.BMP'],
              env=dict(self.env,MF_MEMORY_LIMIT=str(ceiling),MF_PROFILE_PATH=str(profile)),ok=False)
        self.assertNotEqual(r.returncode,0)
        p=json.loads(profile.read_text());self.assertLessEqual(p['peak_charged_bytes'],ceiling)
        self.assertEqual(p['largest_requested_payload_bytes'],720*480*3*4)
        self.assertTrue(any(s['name']=='dev:open' and s['failures'] for s in p['stages']))
        self.assertEqual(hashlib.sha256(self.raw.read_bytes()).digest(),before)

    def test_every_small_development_stage_has_a_peak_and_allocation_record(self):
        profile=self.tmp/'unlimited.json'
        run([ROOT/'build/host/develop','-f','cinestill800t',self.raw,self.tmp/'full.BMP'],
            env=dict(self.env,MF_PROFILE_PATH=str(profile),FOS_JPEG=str(self.tmp/'full.JPG')))
        p=json.loads(profile.read_text());byname={s['name']:s for s in p['stages']}
        for name in ['open','decode','key','expose','glow','finish','jpeg','quant','dither','write']:
            with self.subTest(stage=name):
                s=byname['dev:'+name];self.assertGreater(s['peak_charged'],0)
                self.assertGreaterEqual(s['peak_charged'],s['peak_payload']);self.assertEqual(s['failures'],0)
        self.assertEqual(p['failures'],0);self.assertGreater(p['peak_charged_bytes'],1087704)


if __name__=='__main__':unittest.main()
