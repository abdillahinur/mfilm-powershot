#!/usr/bin/env python3
"""Measure the unchanged artistic pipeline at confirmed sensor geometry.

Creates synthetic local fixtures. Never reads camera media or executes camera code.
"""
import json
import os
import subprocess
import shutil
import tempfile
import sys
import time
from pathlib import Path
from stage import ROOT


def main():
    import numpy as np
    sys.path.insert(0,str(ROOT/'tests'))
    from dng_fixture import write_dng
    out=ROOT/'build/memory';out.mkdir(parents=True,exist_ok=True)
    hw=json.loads((ROOT/'audit/memory-hardware.json').read_text())
    src=ROOT/'build/reference/ml-dev/filmos/sim'
    env=dict(os.environ,FOS_FONT=str(src/'out/FOSFONT.BIN'),FOS_FILMS=str(src/'out/FOSFILMS.BIN'),
             FOS_LUT_DIR=str(ROOT/'build/assets/tables'),FOS_CARD='build/memory/card/')
    (out/'card').mkdir(exist_ok=True)
    # 4:3 crop from the pinned CHDK source; synthetic samples, not a calibration reference.
    path=out/'sensor.DNG'
    if not path.exists():
        x=np.arange(5344,dtype=np.uint16)[None,:];y=np.arange(3950,dtype=np.uint16)[:,None]
        raw=(127+((x//2*3+y//2*5)%3500)).astype(np.uint16)
        write_dng(path,raw,bits=12,black=127,white=4095,crop=(128,40,5184,3888),
                  matrix=(8275,-2905,-1261,-128,5305,505,52,482,2450),opcode=True)
    cases=[]
    def case(name,args,extra=None,cwd=ROOT):
        profile=out/(name+'.json'); local={**env, 'MF_PROFILE_PATH':str(profile), **(extra or {})}
        profile.unlink(missing_ok=True)
        started=time.monotonic();r=subprocess.run(list(map(str,args)),cwd=cwd,env=local,capture_output=True,text=True)
        elapsed=time.monotonic()-started;(out/(name+'.log')).write_text(r.stdout+r.stderr)
        item=dict(name=name,returncode=r.returncode,host_wall_seconds=round(elapsed,4),
                  allocation_profile=json.loads(profile.read_text()) if profile.exists() else None,
                  output_size_requested=local.get('FOS_SIZE'),heap_limit=local.get('MF_MEMORY_LIMIT'))
        item['completed_without_allocation_denial']=r.returncode==0 and item['allocation_profile'] is not None and item['allocation_profile']['failures']==0
        cases.append(item)
        print(name,'exit',r.returncode,'peak',item['allocation_profile']['peak_charged_bytes'] if item['allocation_profile'] else 'no report',flush=True)
    for scene in ['shelf','pages','load','screen','darkroom','prints']:
        case('ui-'+scene,[ROOT/'build/host/sim',src/'scenes'/f'{scene}.txt','-'])
    case('ui-shelf-heap',[ROOT/'build/host/sim',src/'scenes/shelf.txt','-'],{'MF_MEMORY_LIMIT':str(hw['free_heap_bytes'])})
    for size in range(3):
        case('develop-'+str(size),[ROOT/'build/host/develop','-f','cinestill800t',path,out/f'print{size}.BMP'],
             {'FOS_SIZE':str(size),'FOS_JPEG':str(out/f'print{size}.JPG'),'FOS_ZOOM':str(out/f'print{size}.ZOM'),'FOS_STAMP':'1'})
    case('develop-heap',[ROOT/'build/host/develop',path,out/'limited.BMP'],{'MF_MEMORY_LIMIT':str(hw['free_heap_bytes'])})
    for suffix, limit in [('unrestricted', '0'), ('heap', str(hw['free_heap_bytes']))]:
        with tempfile.TemporaryDirectory(dir=out) as temp:
            card = Path(temp)
            folder = card/'DCIM/100CANON'
            folder.mkdir(parents=True)
            shutil.copyfile(path, folder/'IMG_0001.DNG')
            (folder/'ROLL_001.TXT').write_text(
                'roll = 001\nfilm = cinestill800t\nexposures = 12\nloaded = 2026-10-01 09:00:00\n'
                '1 IMG_0001.DNG 2026-10-01 09:01:00 f/2.8\n')
            tables = card/'ML/DARKROOM'
            tables.mkdir(parents=True)
            shutil.copy(ROOT/'build/assets/tables/LOOK01.LUT', tables)
            case('populated-darkroom-' + suffix,
                 [ROOT/'build/host/sim', src/'scenes/darkroom_problems.txt', '-'],
                 {'FOS_CARD':'./', 'MF_MEMORY_LIMIT':limit}, cwd=card)
            cases[-1]['developed_print_exists'] = (tables/'R001/F01.BMP').is_file()
    report=dict(scope='Host measurements of original pipeline + DNG ingress; synthetic confirmed-size fixture',
                source_hardware='HW-USER-001/002/003',free_heap_ceiling=hw['free_heap_bytes'],
                largest_contiguous_block=None,fixture=dict(width=5344,height=3950,bits=12,originals='synthetic local data'),
                exclusions=['CHDK/module code and static data','Camera allocator metadata','Task stack','Firmware activity','SD latency'],cases=cases)
    (ROOT/'audit/memory-profile.json').write_text(json.dumps(report,indent=2)+'\n')
    print('audit/memory-profile.json')


if __name__=='__main__':main()
