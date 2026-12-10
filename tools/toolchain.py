#!/usr/bin/env python3
"""Fetch only a SHA-pinned compiler into build/, never into system paths."""
import argparse
import hashlib
import json
import platform
import subprocess
import tarfile
from pathlib import Path
from stage import ROOT


def toolchain(fetch=False):
    lock=json.loads((ROOT/'locks/toolchain.json').read_text())
    host={'Darwin':'darwin','Linux':'linux'}.get(platform.system(),'unsupported')
    arch={'arm64':'arm64','aarch64':'arm64','x86_64':'x64'}.get(platform.machine(),'unsupported')
    key=host+'-'+arch; spec=lock['platforms'].get(key)
    if not spec: raise SystemExit('No verified toolchain for '+key)
    dest=ROOT/'build/toolchain/xpack-arm-none-eabi-gcc-10.3.1-2.3'
    exe=dest/'bin/arm-none-eabi-gcc'
    marker=dest/'.archive-sha256'
    if exe.exists() and marker.exists() and marker.read_text().strip()==spec['sha256']: return exe.parent
    archive=ROOT/'build/downloads'/spec['url'].rsplit('/',1)[1]
    archive.parent.mkdir(parents=True,exist_ok=True)
    # Reuse the locally verified initial download when present.
    old=ROOT/'build/downloads/gcc.tar.gz'
    if not archive.exists() and old.exists() and hashlib.sha256(old.read_bytes()).hexdigest()==spec['sha256']:
        import shutil
        shutil.copyfile(old,archive)
    if not archive.exists():
        if not fetch: raise SystemExit('Missing compiler: run python3 tools/toolchain.py --fetch')
        subprocess.run(['curl','-fL','--retry','2','--max-time','180','-o',str(archive),spec['url']],check=True)
    if hashlib.sha256(archive.read_bytes()).hexdigest()!=spec['sha256']: raise SystemExit('Compiler archive hash mismatch')
    with tarfile.open(archive) as t: t.extractall(ROOT/'build/toolchain',filter='data')
    marker.write_text(spec['sha256']+'\n')
    return exe.parent


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--fetch',action='store_true');args=ap.parse_args()
    print(toolchain(args.fetch))
