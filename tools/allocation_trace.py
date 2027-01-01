#!/usr/bin/env python3
"""Replay the populated fixture with source-attributed host allocation events."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from build_host import CORE
from stage import ROOT

def build_trace(src, out):
    # Preserve each staged translation unit. Only its port allocator calls
    # acquire source labels in this separate diagnostic executable.
    files = []
    for name in CORE:
        unit = out/name
        unit.write_text('#include "runtime.h"\n'
            'extern void *trace_alloc(int, const char *, int, const char *);\n'
            'extern void trace_free(void *);\n'
            '#define fos_port_alloc(n) trace_alloc((n), "' + name + '", __LINE__, #n)\n'
            '#define fos_port_free trace_free\n'
            '#include "' + str(src/name) + '"\n')
        files.append(unit)
    for name in ['assets.c', 'simulator.c']:
        unit = out/name
        code = (ROOT/'src/host'/name).read_text()
        # Track blob loads and unlabelled simulator allocations as well.
        code = code.replace('#include "runtime.h"', '#include "runtime.h"\n'
            'extern void *trace_alloc(int,const char *,int,const char *);\n'
            'extern void trace_free(void *);\n'
            '#define mf_alloc(n) trace_alloc((n), "'+name+'", __LINE__, #n)\n'
            '#define mf_free trace_free')
        unit.write_text(code)
        files.append(unit)
    trace = out/'trace.c'
    trace.write_text(r'''#include "runtime.h"
#include "mf_profile.h"
#include <stdio.h>
static const char *stage(void) {
    return mf_stage_count ? mf_stages[mf_current_stage].name : "bootstrap";
}
void *trace_alloc(int n,const char *file,int line,const char *expr) {
    void *p=mf_alloc(n);
    fprintf(stderr,"TRACE\tA\t%p\t%d\t%s\t%d\t%s\t%s\t%zu\n",
            p,n,file,line,expr,stage(),mf_memory.live_charged);
    return p;
}
void trace_free(void *p) {
    if (!p) return;
    fprintf(stderr,"TRACE\tF\t%p\t%s\n",p,stage());
    mf_free(p);
}
''')
    binary = out/'sim'
    deps = ['src/host/files.c','src/host/profile.c','src/common/memory.c','src/common/state.c','src/common/hold.c',
            'src/common/dng.c','src/common/finish_print.c','src/common/jpeg_output.c','src/common/profile.c']
    subprocess.run([os.environ.get('CC','cc'),'-O2','-std=gnu99','-DMFILM_VERSION="0.2.5"',
        '-DMF_DNG','-DMF_PROFILE','-I'+str(src),'-I'+str(src/'sim'),'-I'+str(ROOT/'src/common'),
        *files,*[ROOT/p for p in deps],trace,'-lm','-o',binary],check=True)
    return binary

def summarize(log):
    records, live, phases = [], {}, []
    peak = 0
    peak_ids = []
    for line in log.splitlines():
        if not line.startswith('TRACE\t'):
            continue
        _,kind,address,*fields = line.split('\t')
        if kind=='A':
            size,file,lineno,expr,phase,total = fields
        else:
            phase, = fields
        if not phases or phases[-1]['phase'] != phase:
            if phases:
                phases[-1]['live_after'] = list(live.values())
            phases.append({'phase':phase})
        if kind=='A':
            allocated = address not in ('0x0','(nil)')
            number = len(records)
            records.append(dict(id=number,bytes=int(size),owner=file,line=int(lineno),
                                expression=expr,allocated=allocated,begin= len(phases)-1,end=None))
            if allocated:
                live[address] = number
            if int(total)>peak:
                peak=int(total)
                peak_ids=list(live.values())
        else:
            records[live.pop(address)]['end']=len(phases)-1
    phases[-1]['live_after']=list(live.values())
    return dict(peak_charged=peak,peak_ids=peak_ids,allocations=records,phases=phases)

def replay(binary,limit):
    sim=ROOT/'build/reference/ml-dev/filmos/sim'
    with tempfile.TemporaryDirectory(dir=ROOT/'build') as temp:
        card=Path(temp)
        folder=card/'DCIM/100CANON'
        folder.mkdir(parents=True)
        shutil.copyfile(ROOT/'build/memory/sensor.DNG', folder/'IMG_0001.DNG')
        (folder/'ROLL_001.TXT').write_text('roll = 001\nfilm = cinestill800t\nexposures = 12\n'
            'loaded = 2026-10-01 09:00:00\n1 IMG_0001.DNG 2026-10-01 09:01:00 f/2.8\n')
        tables=card/'ML/DARKROOM'
        tables.mkdir(parents=True)
        shutil.copy(ROOT/'build/assets/tables/LOOK01.LUT',tables)
        env=dict(os.environ,FOS_CARD='./',FOS_FILMS=str(sim/'out/FOSFILMS.BIN'),
                 FOS_FONT=str(sim/'out/FOSFONT.BIN'),MF_MEMORY_LIMIT=str(limit))
        result=subprocess.run([binary,sim/'scenes/darkroom_problems.txt','-'],env=env,cwd=card,
                              capture_output=True,text=True,check=True)
        report=summarize(result.stderr)
        report['print']=(tables/'R001/F01.BMP').exists()
        report['sheet']=(tables/'R001/SHEET.BMP').exists()
        return report

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--src',type=Path,default=ROOT/'build/mfilm/ml-dev/filmos')
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    with tempfile.TemporaryDirectory(dir=ROOT/'build') as tmp:
        binary=build_trace(args.src.resolve(),Path(tmp))
        cases={str(n):replay(binary,n) for n in (0,1087704)}
    args.output.write_text(json.dumps(cases,indent=2)+'\n')
