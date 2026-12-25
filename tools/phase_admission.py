"""Check both sides of the allocation boundary for each recorded host workload."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
from darkroom_budget import trial
from stage import ROOT


def main():
    baseline = json.loads((ROOT/'audit/memory-profile.json').read_text())
    raw = ROOT/'build/memory/sensor.DNG'
    sim = ROOT/'build/reference/ml-dev/filmos/sim'
    env = dict(os.environ, FOS_FILMS=str(sim/'out/FOSFILMS.BIN'), FOS_FONT=str(sim/'out/FOSFONT.BIN'),
               FOS_LUT_DIR=str(ROOT/'build/assets/tables'), FOS_CARD='./')
    cases = []
    for case in baseline['cases']:
        name = case['name']
        if name.endswith('-heap'):
            continue
        peak = case['allocation_profile']['peak_charged_bytes']
        if name.startswith('populated'):
            name = 'populated-darkroom-through-return'
            peak = trial(0, raw)['peak']
        checks = []
        for budget in [peak-1, peak]:
            if name.startswith('populated'):
                result = trial(budget, raw)
                passed = (result['exit'] == result['failures'] == 0 and result['source_preserved']
                          and len(result['outputs']) == 4)
            else:
                with tempfile.TemporaryDirectory(dir=ROOT/'build') as tmp:
                    profile = Path(tmp)/'profile.json'
                    flags = dict(env, MF_MEMORY_LIMIT=str(budget), MF_PROFILE_PATH=str(profile))
                    if name.startswith('ui-'):
                        cmd = [ROOT/'build/host/sim', sim/'scenes'/(name[3:]+'.txt'), '-']
                    else:
                        flags.update(FOS_SIZE=name[-1], FOS_JPEG='out.JPG', FOS_ZOOM='out.ZOM', FOS_STAMP='1')
                        cmd = [ROOT/'build/host/develop', '-f', 'cinestill800t', raw, 'out.BMP']
                    r = subprocess.run(cmd, cwd=tmp, env=flags, capture_output=True)
                    passed = r.returncode == 0 and profile.exists() and json.loads(profile.read_text())['failures'] == 0
            checks.append(dict(bytes=budget, passed=passed))
        cases.append(dict(workload=name, boundary_checks=checks))
    print(json.dumps(cases, indent=2))


if __name__ == '__main__':
    main()
