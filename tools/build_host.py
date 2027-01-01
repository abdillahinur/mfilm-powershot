#!/usr/bin/env python3
"""Compile adapters against the pinned portable core, retaining upstream as oracle."""
import os
import subprocess
from pathlib import Path
from stage import ROOT, stage_mfilm

CORE = ['fos_gfx.c','fos_film.c','fos_ui.c','fos_shelf.c','fos_pages.c','fos_hud.c',
        'fos_print.c','fos_dark.c','fos_dev.c','fos_lab.c','fos_looks.c','fos_jpeg.c']


def build(sanitize=False, interactive=False):
    up=stage_mfilm(); src=up/'ml-dev/filmos'; out=ROOT/'build/host'; out.mkdir(parents=True,exist_ok=True)
    cc=os.environ.get('CC','cc')
    flags=['-O2','-g','-Wall','-Wextra','-Wno-unused-parameter','-std=gnu99','-DMFILM_VERSION="0.2.5"','-DMF_DNG','-DMF_PROFILE',
           '-I'+str(src),'-I'+str(src/'sim'),'-I'+str(ROOT/'src/common')]
    if sanitize: flags+=['-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-omit-frame-pointer']
    sources=[ROOT/'src/host/simulator.c',ROOT/'src/host/files.c',ROOT/'src/common/memory.c',ROOT/'src/common/state.c',ROOT/'src/common/hold.c',
             ROOT/'src/host/assets.c',ROOT/'src/common/dng.c',ROOT/'src/common/finish_print.c',ROOT/'src/common/jpeg_output.c',ROOT/'src/common/profile.c',ROOT/'src/host/profile.c']+[src/x for x in CORE]
    path=out/('sim-san' if sanitize else 'sim')
    if interactive:
        sources[0] = ROOT/'simulator/macos/live.c'
        window = out/'window.o'
        subprocess.run([cc, '-fobjc-arc', '-I'+str(src), '-c', ROOT/'simulator/macos/window.m',
                        '-o', window], check=True)
        path = out/'simulator'
        subprocess.run([cc, *flags, '-DMF_LIVE_HOST', *sources, window, '-framework', 'Cocoa', '-lm', '-o', path], check=True)
        return
    subprocess.run([cc,*flags,*map(str,sources),'-lm','-o',str(path)],check=True)
    print(path.relative_to(ROOT))
    dev=['fos_dev.c','fos_print.c','fos_looks.c','fos_film.c','fos_gfx.c','fos_jpeg.c']
    devsources=[ROOT/'src/host/develop.c',src/'sim/port_files.c',ROOT/'src/host/assets.c',
                ROOT/'src/common/memory.c',ROOT/'src/common/dng.c',ROOT/'src/common/finish_print.c',ROOT/'src/common/jpeg_output.c',ROOT/'src/common/profile.c',ROOT/'src/host/profile.c']+[src/x for x in dev]
    devpath=out/('develop-san' if sanitize else 'develop')
    subprocess.run([cc,*flags,'-DFOS_DEV_TEST',*map(str,devsources),'-lm','-o',str(devpath)],check=True)
    print(devpath.relative_to(ROOT))
    if not sanitize:
        worker = out/'job-worker'
        subprocess.run([cc, *flags, ROOT/'src/host/job_worker.c', *devsources[1:],
                        '-lm', '-o', worker], check=True)



if __name__=='__main__':
    import sys
    build('--sanitize' in sys.argv, '--interactive' in sys.argv)
