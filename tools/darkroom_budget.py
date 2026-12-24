#!/usr/bin/env python3
"""Exercise a fresh, local populated roll at explicit admission budgets."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from PIL import Image
from stage import ROOT

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def trial(budget, raw, binary=None, frames=1):
    sim=ROOT/'build/reference/ml-dev/filmos/sim'
    binary=binary or ROOT/'build/host/sim'
    with tempfile.TemporaryDirectory(dir=ROOT/'build') as temp:
        card=Path(temp)
        folder=card/'DCIM/100CANON'
        folder.mkdir(parents=True)
        negatives = []
        entries = []
        for number in range(1, frames + 1):
            negative = folder/f'IMG_{number:04d}{raw.suffix}'
            shutil.copyfile(raw, negative)
            negatives.append(negative)
            entries.append(f'{number} {negative.name} 2026-10-01 09:01:00 f/2.8\n')
        (folder/'ROLL_001.TXT').write_text('roll = 001\nfilm = cinestill800t\nexposures = 12\n'
            'loaded = 2026-10-01 09:00:00\n' + ''.join(entries))
        tables=card/'ML/DARKROOM'
        tables.mkdir(parents=True)
        shutil.copy(ROOT/'build/assets/tables/LOOK01.LUT',tables)
        profile=card/'memory.json'
        scene=card/'develop.txt'
        finish = 10000 + frames * 8000
        scene.write_text(f'noroll\nopen darkroom\n1500 info\n2400 set\n{finish} menu\n{finish+6000} end\n')
        before=digest(raw)
        env=dict(os.environ,FOS_CARD='./',FOS_FONT=str(sim/'out/FOSFONT.BIN'),
                 FOS_FILMS=str(sim/'out/FOSFILMS.BIN'),MF_MEMORY_LIMIT=str(budget),MF_PROFILE_PATH=str(profile))
        result=subprocess.run([binary,scene,'-'],cwd=card,env=env,capture_output=True,text=True)
        memory=json.loads(profile.read_text()) if profile.exists() else {}
        outputs={}
        for path in sorted(card.rglob('*')):
            if path.suffix.upper() in ('.JPG','.BMP','.ZOM'):
                item={'sha256':digest(path)}
                if path.suffix.upper()!='.ZOM':
                    with Image.open(path) as image:
                        image.load()
                        item['dimensions']=list(image.size)
                outputs[path.name]=item
        return dict(budget=budget,exit=result.returncode,peak=memory.get('peak_charged_bytes'),
                    failures=memory.get('failures'),source_preserved=all(before==digest(n) for n in negatives),
                    outputs=outputs,live_at_exit=memory.get('live_charged_bytes'),
                    messages=[line for line in result.stderr.splitlines() if 'memory' in line or 'developed in' in line])

if __name__=='__main__':
    raw=ROOT/'build/memory/sensor.DNG'
    budgets=[0,512<<10,640<<10,768<<10,896<<10,1087704]
    results=[trial(b,raw) for b in budgets]
    print(json.dumps(results,indent=2))
