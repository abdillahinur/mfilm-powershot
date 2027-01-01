#!/usr/bin/env python3
"""Stage pinned sources without changing either upstream checkout."""
import argparse
import hashlib
import io
import json
import os
import subprocess
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCK = json.loads((ROOT / "locks/sources.json").read_text())


def archive(repo, commit, dest, paths=()):
    data = subprocess.check_output(["git", "-C", str(repo), "archive", commit, *paths])
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(data)) as t:
        t.extractall(dest, filter="data")


def apply_patch(patch, dest):
    """git apply exits 0 after skipping git-format patches below another repository's root."""
    names = [line[6:].split("\t")[0] for line in patch.read_text().splitlines() if line.startswith("+++ b/")]
    def state():
        return [(dest/n).read_bytes() if (dest/n).exists() else None for n in names]
    before = state()
    subprocess.run(["git", "apply", "--unsafe-paths", str(patch)], cwd=dest, check=True)
    if not names or any(a == b for a, b in zip(before, state())):
        raise SystemExit(f"{patch.name} was not applied; use plain a/ b/ headers without 'diff --git' lines")


def ensure_repo(path, url, commit, fetch):
    if not (path / ".git").exists():
        if not fetch:
            raise SystemExit(f"Missing {path}; run this command with --fetch")
        subprocess.run(["git", "clone", "--filter=blob:none", url, str(path)], check=True)
        # Only the checkout we just created is changed. Supplied upstream trees
        # remain untouched, even when their branch has advanced since our pin.
        subprocess.run(["git", "-C", str(path), "checkout", "--detach", commit], check=True)
    subprocess.run(["git", "-C", str(path), "cat-file", "-e", commit + "^{commit}"], check=True)


def stage_mfilm(fetch=False):
    lock = LOCK["mfilm"]
    repo = ROOT / "upstream-mfilm"
    ensure_repo(repo, lock["url"], lock["commit"], fetch)
    dest = ROOT / "build/mfilm"
    patches = sorted((ROOT / "patches/mfilm").glob("*.patch"))
    stamp = lock["commit"] + "\n" + "\n".join(hashlib.sha256(p.read_bytes()).hexdigest() for p in patches)
    marker = dest / ".stage-pin"
    if marker.exists() and marker.read_text() == stamp:
        return dest
    if dest.exists():
        import shutil
        cache=ROOT/'build/cache/filmluts'
        old=dest/'ml-dev/films/luts/filmluts'
        if old.exists():
            cache.parent.mkdir(parents=True,exist_ok=True)
            shutil.copytree(old,cache,dirs_exist_ok=True)
        shutil.rmtree(dest)
    archive(repo, lock["commit"], dest)
    for patch in patches:
        apply_patch(patch, dest)
    cache=ROOT/'build/cache/filmluts'
    if cache.exists():
        import shutil
        shutil.copytree(cache,dest/'ml-dev/films/luts/filmluts',dirs_exist_ok=True)
    marker.write_text(stamp)
    return dest


def stage_reference(fetch=False):
    lock=LOCK['mfilm']; repo=ROOT/'upstream-mfilm'; dest=ROOT/'build/reference'
    ensure_repo(repo,lock['url'],lock['commit'],fetch)
    marker=dest/'.stage-pin'
    if not marker.exists():
        archive(repo,lock['commit'],dest); marker.write_text(lock['commit'])
    elif marker.read_text()!=lock['commit']:
        raise SystemExit('Reference source pin differs; remove build/reference')
    return dest


# Shared with the host tests and the module; the resident core compiles these copies.
CAPTURE_CORE = ["mf_libc.h", "mf_receipt.h", "mf_receipt.c", "mf_store.h", "mf_store.c",
                "mf_collector.h", "mf_collector.c", "mf_prompt.h", "mf_capture_chdk.h", "mf_capture_chdk.c"]


def stage_chdk(fetch=False, capture=False):
    """The reproducible baseline, or a separate tree with the capture experiment."""
    lock = LOCK["chdk"]
    repo = ROOT / "build/chdk-source"
    ensure_repo(repo, lock["mirror_url"], lock["base_commit"], fetch)
    dest = ROOT / ("build/chdk-capture" if capture else "build/chdk")
    marker = dest / ".stage-pin"
    patches=sorted((ROOT/'patches/chdk').glob('*.patch'))
    extra = []
    if capture:
        patches += sorted((ROOT/'patches/chdk-capture').glob('*.patch'))
        extra = [ROOT/'src/capture'/name for name in CAPTURE_CORE] + [ROOT/'src/chdk/stdint.h']
    stamp = lock["base_commit"] + "+" + lock["port_commit"]+'\n'+'\n'.join(hashlib.sha256(p.read_bytes()).hexdigest() for p in patches+extra)
    if marker.exists() and marker.read_text()!=stamp:
        import shutil
        shutil.rmtree(dest)
    if not marker.exists():
        archive(repo, lock["base_commit"], dest)
        archive(repo, lock["port_commit"], dest, ("platform/ixus285_elph360hs/sub/100c",))
        for patch in patches:
            apply_patch(patch, dest)
        for source in extra:
            (dest/'core'/source.name).write_bytes(source.read_bytes())
        marker.write_text(stamp)
    elif marker.read_text() != stamp:
        raise SystemExit(f"CHDK stage pin differs; remove {dest} before restaging")
    return dest


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--chdk", action="store_true")
    ap.add_argument("--reference", action="store_true")
    args = ap.parse_args()
    print(stage_chdk(args.fetch) if args.chdk else stage_reference(args.fetch) if args.reference else stage_mfilm(args.fetch))
