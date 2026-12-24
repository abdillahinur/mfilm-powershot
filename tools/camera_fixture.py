"""Import only the named owner fixtures and develop private, local comparison images."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

import rawpy
from PIL import Image, ImageOps, ImageChops, ImageStat
from stage import ROOT

NAMES = ('CRW_0511.DNG', 'IMG_0511.JPG')


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path, help='explicit directory containing the camera pair')
    args = parser.parse_args()
    private = ROOT/'build/private-fixtures/0511'
    private.mkdir(parents=True, exist_ok=True)
    for name in NAMES:
        src = args.folder/name
        if not src.is_file():
            parser.error(f'missing {src}')
        dest = private/name
        if dest.exists() and digest(dest) != digest(src):
            parser.error(f'existing local fixture differs: {dest}')
        if not dest.exists():
            shutil.copyfile(src, dest)
    negative, jpeg = [private/n for n in NAMES]
    before = digest(negative)
    with rawpy.imread(str(negative)) as raw:
        report = dict(sizes=raw.sizes._asdict(), white=raw.white_level,
                      black=raw.black_level_per_channel, cfa=raw.raw_pattern.tolist(),
                      wb=raw.camera_whitebalance, matrix=raw.rgb_xyz_matrix.tolist())
        neutral = Image.fromarray(raw.postprocess(use_camera_wb=True, no_auto_bright=True,
                                                  output_color=rawpy.ColorSpace.sRGB))
        neutral.save(private/'neutral.png')
    with Image.open(jpeg) as canon:
        display = ImageOps.exif_transpose(canon).convert('RGB')
        report['canon_dimensions'] = display.size
        if display.size == neutral.size:
            report['mean_absolute_srgb_difference'] = ImageStat.Stat(ImageChops.difference(display, neutral)).mean
    if shutil.which('exiftool'):
        subprocess.run(['exiftool', '-a', '-G1', '-s', str(negative)], check=True,
                       stdout=(private/'metadata.txt').open('w'))
    report['outputs'] = {}
    for film in ('cinestill800t', 'portra400'):
        out = private/(film+'.JPG')
        env = dict(os.environ, FOS_FILMS=str(ROOT/'build/reference/ml-dev/filmos/sim/out/FOSFILMS.BIN'),
                   FOS_LUT_DIR=str(ROOT/'build/assets/tables'), FOS_SIZE='1', FOS_JPEG=str(out))
        result = subprocess.run([ROOT/'build/host/develop', '-f', film, negative, private/(film+'.BMP')],
                                env=env, capture_output=True, text=True)
        item = dict(exit=result.returncode, log=result.stderr)
        if result.returncode == 0:
            with Image.open(out) as developed:
                developed.load()
                item['dimensions'] = developed.size
        report['outputs'][film] = item
    if digest(negative) != before:
        raise RuntimeError('fixture integrity failure')
    (private/'comparison.json').write_text(json.dumps(report, indent=2, default=str)+'\n')
    if any(item['exit'] for item in report['outputs'].values()):
        raise SystemExit('See local comparison.json for development failures')


if __name__ == '__main__':
    main()
