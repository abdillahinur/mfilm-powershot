#!/usr/bin/env python3
"""Rebuild the historical CHDK baseline. No installation, camera or disk access."""
import argparse
import hashlib
import json
import os
import subprocess
from stage import ROOT,stage_chdk
from toolchain import toolchain


def build(fetch=False,capture=False):
    chdk=stage_chdk(fetch,capture); bins=toolchain(fetch); (chdk/'bin').mkdir(exist_ok=True)
    env=dict(os.environ,PATH=str(bins)+os.pathsep+os.environ['PATH'],SOURCE_DATE_EPOCH='1598889600')
    cmd=['make','PLATFORM=ixus285_elph360hs','PLATFORMSUB=100c','OPT_USE_GCC_EABI=1','OPT_GEN_STUBS=',
         'BUILD_SVNREV=5560','fir']
    name='capture-target' if capture else 'target'
    log=ROOT/f'build/{name}-build.log'
    with log.open('w') as f: r=subprocess.run(cmd,cwd=chdk,env=env,stdout=f,stderr=subprocess.STDOUT)
    artifacts={}
    if not r.returncode:
        for p in (chdk/'bin/DISKBOOT.BIN',chdk/'platform/ixus285_elph360hs/sub/100c/main.elf'):
            if p.exists(): artifacts[str(p.relative_to(ROOT))]={'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
    report=dict(scope='Experimental CHDK core with the resident capture collector' if capture else 'CHDK baseline, not M-Film-integrated firmware',hardware='pending; never executed',
                command=cmd,returncode=r.returncode,artifacts=artifacts,
                toolchain=subprocess.check_output([str(bins/'arm-none-eabi-gcc'),'--version'],text=True).splitlines()[0])
    (ROOT/f'build/{name}-report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(log.read_text()[-3000:])
    if r.returncode: raise SystemExit(r.returncode)
    print('CHDK capture experiment compiled;' if capture else 'CHDK baseline compiled;','hardware compatibility PENDING')
    return chdk,bins,env


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--fetch',action='store_true');ap.add_argument('--capture',action='store_true');args=ap.parse_args();build(args.fetch,args.capture)
