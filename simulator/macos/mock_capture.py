"""Generate and associate synthetic exposures on the simulator's private mock card."""
import datetime
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def prepare(card):
    import numpy as np
    from PIL import Image
    sys.path.insert(0, str(ROOT/'tests'))
    from dng_fixture import write_dng
    src = card/'source'
    src.mkdir(exist_ok=True)
    if not (src/'chart.DNG').exists() or not (src/'chart.JPG').exists():
        y, x = np.ogrid[:1944, :2592]
        chart = ((x//192 + y//192) % 2) * 1000 + (x*1700//2592) + 320
        with tempfile.TemporaryDirectory(dir=src) as tmp:
            dng = Path(tmp)/'chart.DNG'
            jpg = Path(tmp)/'chart.JPG'
            write_dng(dng, chart.astype(np.uint16))
            Image.fromarray((chart*255//4095).astype('uint8')).save(jpg, quality=92)
            dng.replace(src/dng.name)
            jpg.replace(src/jpg.name)
    with Image.open(src/'chart.JPG') as im:
        (src/'view.rgb').write_bytes(im.resize((720,480)).convert('RGB').tobytes())
    tables = card/'ML/DARKROOM'
    tables.mkdir(parents=True, exist_ok=True)
    for lut in (ROOT/'build/assets/tables').glob('*.LUT'):
        target = tables/lut.name
        if not target.exists():
            # Keep all writes inside the mock card.
            import shutil
            shutil.copyfile(lut, target)


def expose(card, roll, shot, count, film, aperture, loaded):
    if not (1 <= roll <= 999 and 1 <= shot <= count and count in (12,24,36)):
        raise ValueError('invalid virtual roll or exposure')
    folder = card/f'DCIM/100R{roll:04d}'
    folder.mkdir(parents=True, exist_ok=True)
    log = folder/f'ROLL_{roll:03d}.TXT'
    header = f'roll = {roll:03d}\nfilm = {film}\nexposures = {count}\nloaded = {loaded}\n'
    content = log.read_text() if log.exists() else header
    if not content.startswith(header):
        raise ValueError('roll header mismatch')
    entries = content[len(header):].splitlines()
    for i, line in enumerate(entries, 1):
        if not line.startswith(f'{i} CRW_{i:04d}.DNG '):
            raise ValueError('inconsistent mock capture log')
    if shot > len(entries) + 1:
        raise ValueError('gap in roll')
    for ext, prefix in [('DNG','CRW'), ('JPG','IMG')]:
        template = card/'source'/f'chart.{ext}'
        path = folder/f'{prefix}_{shot:04d}.{ext}'
        try:
            os.link(template, path)
        except FileExistsError:
            if not path.samefile(template):
                raise ValueError(f'conflicting capture file {path.name}')
    if shot <= len(entries):
        return
    when = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    with tempfile.NamedTemporaryFile(mode='w', dir=folder, delete=False) as f:
        f.write(content + f'{shot} CRW_{shot:04d}.DNG {when} f/{aperture}\n')
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, log)
    fd = os.open(folder, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


if __name__ == '__main__':
    r, n, count, film, aperture, loaded = sys.argv[1:]
    expose(Path.cwd(), int(r), int(n), int(count), film, aperture, loaded)
