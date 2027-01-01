#!/usr/bin/env python3
"""Compile the complete portable film OS and HAL into a checked CHDK FLT module."""
import argparse
import hashlib
import json
import os
import subprocess
from pathlib import Path
from stage import ROOT,stage_mfilm,stage_chdk
from toolchain import toolchain
from build_host import CORE
from build_target import build as baseline


def build(fetch=False,build_baseline=True,diagnostic=False,capture=False):
    chdk,bins,env=baseline(fetch,capture) if build_baseline else (stage_chdk(fetch,capture),toolchain(fetch),None)
    env=env or dict(os.environ,PATH=str(bins)+os.pathsep+os.environ['PATH'],SOURCE_DATE_EPOCH='1598889600')
    up=stage_mfilm(fetch)/'ml-dev/filmos'; out=ROOT/('build/diagnostic-module' if diagnostic else 'build/capture-module' if capture else 'build/module');out.mkdir(parents=True,exist_ok=True)
    cc=str(bins/'arm-none-eabi-gcc')
    flags=['-std=gnu99','-Os','-g','-marm','-mlong-calls','-march=armv5te','-mtune=arm946e-s',
           '-fstack-usage','-fcommon','-fno-builtin','-fno-strict-aliasing','-fno-reorder-functions','-fno-schedule-insns2',
           '-fno-unwind-tables','-fno-asynchronous-unwind-tables','-fno-tree-loop-distribute-patterns',
           '-Wall','-Wextra','-Wno-unused-parameter','-Wno-builtin-declaration-mismatch',
           '-DCHDK_MODULE_CODE','-DOPT_ARCHITECTURE=2','-DMF_DNG','-DMFILM_VERSION="0.2.5-powershot-dev"',
           '-include',str(ROOT/'src/chdk/compat.h')]
    for p in [up,ROOT/'src/common',ROOT/'src/chdk',chdk/'include',chdk/'core',chdk/'modules',ROOT/'third_party/printf']:
        flags+=['-I'+str(p)]
    sources=[up/n for n in CORE]+[ROOT/p for p in ['src/common/memory.c','src/common/state.c','src/common/hold.c','src/common/dng.c','src/common/finish_print.c','src/common/jpeg_output.c',
              'src/common/display.c','src/chdk/port.c','src/chdk/module.c','src/chdk/compat.c','third_party/printf/printf.c']]
    if capture:
        # This module imports a symbol only the experimental core exports.
        flags += ['-DMF_CAPTURE', '-I'+str(ROOT/'src/capture')]
        sources += [ROOT/'src/chdk/capture.c'] + [ROOT/'src/capture'/n for n in ('mf_receipt.c', 'mf_store.c', 'mf_reconcile.c')]
    stem = 'mfdiag' if diagnostic else 'mfilmcap' if capture else 'mfilm'
    if diagnostic:
        sources = [ROOT/'diagnostics/mfdiag.c']
    # The C-only module discards EH tables. Remove their references before
    # archive selection so the linker does not pull in a runtime unwinder.
    libraries = []
    for name in ('libm.a', 'libgcc.a'):
        source = subprocess.check_output(
            [cc, '-marm', '-march=armv5te', '-print-file-name=' + name], text=True
        ).strip()
        library = out / name
        subprocess.run([bins / 'arm-none-eabi-objcopy', '-R', '.ARM.exidx*',
                        '-R', '.ARM.extab*', source, library], check=True)
        libraries.append(str(library))
    objects=[]; log=out/'build.log'; result=0
    with log.open('w') as f:
        for n,p in enumerate(sources):
            obj=out/f'{n:02}-{p.stem}.o';objects.append(obj)
            f.write(str(p.relative_to(ROOT))+'\n');f.flush()
            r=subprocess.run([cc,*flags,'-c',str(p),'-o',str(obj)],stdout=f,stderr=subprocess.STDOUT,env=env)
            if r.returncode:result=r.returncode;break
        if not result:
            elf=out/(stem+'.elf')
            r=subprocess.run([cc,*flags,'-nostdlib','-o',str(elf),'-Wl,-Map,'+str(out/'module.map'),'-Wl,--start-group',*map(str,objects),
                              *libraries,'-Wl,--end-group','-Wl,--allow-shlib-undefined',
                              '-Wl,-T,'+str(ROOT/'src/chdk/module.ld'),'-Wl,-N,-Ttext,0x24','-r','-Wl,-d',
                              '-Wl,--gc-sections,-u,_module_info,-u,_librun'],
                             stdout=f,stderr=subprocess.STDOUT,env=env)
            result=r.returncode
        if not result:
            tool=chdk/'tools/elf2flt/elf2flt'
            r=subprocess.run([str(tool),str(elf),str(out/(stem+'.flt')),'-e','-f','-h','-r','-s','-v','-S',
                              '-i'+str(chdk/'modules/exportlist.inc'),'-!'+str(chdk/'tools/elf2flt/stoplist.txt')],
                             stdout=f,stderr=subprocess.STDOUT,env=env)
            result=r.returncode
    artifacts={}
    if not result:
        for name in [stem+'.elf',stem+'.flt']:
            p=out/name;artifacts[name]={'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
        size=subprocess.check_output([str(bins/'arm-none-eabi-size'),str(out/(stem+'.elf'))],text=True)
        print(size)
    report=dict(scope='Simple-module memory and input diagnostic' if diagnostic else 'Film OS + HAL + receipt reconciliation; loads only on the capture core' if capture else 'Complete original film OS + experimental CHDK HAL; resident capture/HUD hooks pending',
                returncode=result,hardware='pending; never loaded',artifacts=artifacts,
                source_files=[str(p.relative_to(ROOT)) for p in sources])
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    if result:
        print(log.read_text()[-6000:]);raise SystemExit(result)
    print(out/(stem+'.flt'), 'compiled and export-checked; hardware validation PENDING')


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--fetch',action='store_true');ap.add_argument('--skip-baseline',action='store_true')
    ap.add_argument('--diagnostic',action='store_true')
    ap.add_argument('--capture',action='store_true',help='companion of build_target.py --capture')
    args=ap.parse_args()
    if args.capture and args.diagnostic: ap.error('choose one module')
    build(args.fetch,not args.skip_baseline,args.diagnostic,args.capture)
