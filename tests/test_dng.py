import os
import re
import struct
import subprocess
import unittest
from pathlib import Path
import numpy as np
from dng_fixture import write_dng
from test_regression import ROOT,SIM,run


class DNG(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=ROOT/'build/test/dng'; cls.tmp.mkdir(parents=True,exist_ok=True)
        cls.probe=cls.tmp/'probe'
        run([os.environ.get('CC','cc'),'-std=c99','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
             '-I'+str(ROOT/'src/common'),'tests/dng_probe.c','src/common/dng.c','-o',cls.probe])
        cls.env={'FOS_FILMS':str(SIM/'out/FOSFILMS.BIN'),'FOS_LUT_DIR':str(ROOT/'build/assets/tables')}

    def test_packed_words_both_orders(self):
        raw=(np.arange(160*120,dtype=np.uint16).reshape(120,160)*17)%4096
        for bits in (12,16):
            for big in (False,True):
                with self.subTest(bits=bits,big=big):
                    path=self.tmp/f'pack{bits}{big}.DNG'; out=path.with_suffix('.u16')
                    write_dng(path,raw,bits=bits,big=big,black=128,white=4095)
                    run([self.probe,path,out]); self.assertEqual(out.read_bytes(),raw.astype('<u2').tobytes())

    def test_malformed_metadata_fails_explicitly(self):
        path=self.tmp/'valid.DNG'; raw=np.full((120,160),512,np.uint16)
        loc=write_dng(path,raw); data=path.read_bytes()
        def bad(name,blob):
            p=self.tmp/(name+'.DNG');p.write_bytes(blob)
            r=run([self.probe,p],ok=False)
            self.assertEqual(r.returncode,1,r.stderr);self.assertTrue(r.stderr.strip())
            self.assertNotIn('Sanitizer',r.stderr)
        for n in (0,1,7,8,64,len(data)-1): bad('short'+str(n),data[:n])
        for name,entry,value in [('compression',('raw',0x103),7),('width',('raw',0x100),0xffffffff),
                                 ('length',('raw',0x117),0xffffffff),('offset',('raw',0x111),0xfffffff0),
                                 ('cycle',('root',0x14a),8),('illum',('root',0xc65a),17),
                                 ('orient',('root',0x112),5)]:
            b=bytearray(data); at=loc[entry]+8; b[at:at+4]=struct.pack('<I',value);bad(name,b)
        b=bytearray(data); at=loc[('root',0xc628,'value')]; b[at+4:at+8]=bytes(4);bad('zero-denominator',b)
        b=bytearray(data);at=loc[('root',0xc621,'value')]; b[at:at+72]=bytes(72);bad('singular',b)

    def test_dng_12_and_16_develop_identically(self):
        # Same raw numbers, metadata and finishing chain, independent container layout.
        y,x=np.indices((882,1320)); raw=(128+((x//2*7+y//2*3)%2400)).astype(np.uint16)
        outputs=[]
        for bits,big in ((12,False),(12,True),(16,False),(16,True)):
            path=self.tmp/f'image{bits}{big}.DNG'; out=self.tmp/f'image{bits}{big}.BMP'
            write_dng(path,raw,bits=bits,big=big,crop=(20,16,1296,864),white=4095)
            r=run([ROOT/'build/host/develop','-f','cinestill800t',path,out],env=self.env)
            self.assertIn('memory:',r.stderr); outputs.append(out.read_bytes())
        for output in outputs[1:]: self.assertEqual(output,outputs[0])

    def test_chdk_opcode_never_silently_ignored(self):
        raw=np.full((882,1320),512,np.uint16); path=self.tmp/'opcode.DNG'
        raw[98,99], raw[98,103] = 317, 2125
        raw[102,99], raw[102,103] = 1004, 1900
        expected = raw.copy()
        expected[100,101] = (317 + 2125 + 1004 + 1900) // 4
        raw[100,101] = raw[0,0] = 0
        reference = self.tmp/'corrected.u16'
        expected.tofile(reference)
        for bits, big in ((12,False),(16,True)):
            write_dng(path,raw,opcode=True,bits=bits,big=big)
            original = path.read_bytes()
            r=run([ROOT/'build/host/develop','-r',reference,path,self.tmp/'fixed.BMP'],env=self.env)
            self.assertIn('0 wrong',r.stdout)
            self.assertEqual(original,path.read_bytes())
        raw[2,2] = 0
        write_dng(path,raw,opcode=True)
        r=run([ROOT/'build/host/develop',path,self.tmp/'bad.BMP'],env=self.env,ok=False)
        self.assertNotEqual(r.returncode,0)
        self.assertIn('no readable nonzero neighbours',r.stderr)

    def test_original_cr2_same_pipeline_and_accurate_dng_bridge(self):
        cr2=self.tmp/'chart.CR2'; rawpath=self.tmp/'chart.u16'
        run([SIM/'out/mkcr2',cr2,'--small','--raw',rawpath,'--wb','2,1.5'])
        outputs=[]; dumps=[]
        for binary,label in [(SIM/'out/devtest','ref'),(ROOT/'build/host/develop','port')]:
            out=self.tmp/(label+'.BMP'); dump=self.tmp/(label+'.lin')
            r=run([binary,'-r',rawpath,cr2,out],env=dict(self.env,FOS_DUMP_LIN=str(dump)))
            self.assertIn('0 wrong',r.stdout); outputs.append(out.read_bytes());dumps.append(dump.read_bytes())
        self.assertEqual(outputs[0],outputs[1]);self.assertEqual(dumps[0],dumps[1])
        # Carry the same mosaic into a standards-shaped DNG without changing its samples.
        raw=np.fromfile(rawpath,dtype='<u2').reshape(882,1320)
        dng=self.tmp/'chart.DNG'; lin=self.tmp/'dng.lin'
        black=re.search(r'dump: black (\d+)/16',r.stderr);self.assertIsNotNone(black)
        write_dng(dng,raw,bits=16,white=13600,black=int(black[1])/16,crop=(20,16,1296,864),wb=(2,1,1.5))
        run([ROOT/'build/host/develop','-r',rawpath,dng,self.tmp/'dng.BMP'],env=dict(self.env,FOS_DUMP_LIN=str(lin)))
        a=np.frombuffer(dumps[0],'<i4').astype(np.int64); b=np.fromfile(lin,'<i4').astype(np.int64)
        self.assertLessEqual(np.abs(a-b).max(),4)  # <= 4/4096 linear light; black rational rounding


if __name__=='__main__':unittest.main()
