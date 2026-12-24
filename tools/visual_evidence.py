"""Render paired local screenshots from the two original indexed simulators."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from PIL import Image
from stage import ROOT


def frame(path):
    colors = path.with_suffix('.pal').read_bytes()
    palette = [colors[i+c] for i in range(0, 1024, 4) for c in (2, 1, 0)]
    palette[:3] = [40, 70, 60]
    im = Image.frombytes('P', (720, 480), path.read_bytes())
    im.putpalette(palette)
    return im


def main():
    sim = ROOT/'build/reference/ml-dev/filmos/sim'
    output = ROOT/'build/visuals'
    output.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, FOS_CARD='./', FOS_FONT=str(sim/'out/FOSFONT.BIN'),
               FOS_FILMS=str(sim/'out/FOSFILMS.BIN'))
    evidence = []
    for scene in sorted((sim/'scenes').glob('*.txt')):
        hashes = []
        for label, binary in [('reference', sim/'out/sim'), ('port', ROOT/'build/host/sim')]:
            with tempfile.TemporaryDirectory(dir=output) as tmp:
                folder = Path(tmp)/'frames'
                subprocess.run([binary, scene, folder], cwd=tmp, env=env, check=True, capture_output=True)
                paths = sorted(folder.glob('*.idx'))
                if not paths:
                    raise ValueError(f'{scene} produced no frames')
                digest = hashlib.sha256()
                for p in paths:
                    for f in (p, p.with_suffix('.pal')):
                        digest.update(f.name.encode())
                        digest.update(f.read_bytes())
                hashes.append(digest.hexdigest())
                image = frame(paths[len(paths)//2])
                image.save(output/f'{scene.stem}-{label}.png')
                if label == 'port' and scene.stem in ('shelf', 'load', 'darkroom_problems'):
                    selected = paths[::3]
                    frames = [frame(p).convert('RGB') for p in selected]
                    times = [int(p.stem.split('_')[-1]) for p in selected]
                    durations = [max(10, b-a) for a,b in zip(times, times[1:])] + [100]
                    frames[0].save(output/f'{scene.stem}.gif', save_all=True, append_images=frames[1:],
                                   duration=durations, loop=0)
        if hashes[0] != hashes[1]:
            raise ValueError(f'{scene.stem}: frame or palette mismatch')
        evidence.append(dict(scene=scene.stem, frames=len(paths), sequence_sha256=hashes[0]))
    (output/'comparison.json').write_text(json.dumps(evidence, indent=2)+'\n')


if __name__ == '__main__':
    main()
