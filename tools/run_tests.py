#!/usr/bin/env python3
"""Run each test file in its own process, several at once. Any failure fails the run."""
from concurrent.futures import ThreadPoolExecutor
import os
import subprocess
import sys
from stage import ROOT


def run(path):
    r = subprocess.run([sys.executable, '-m', 'unittest', '-v', path.stem], cwd=ROOT/'tests', stdin=subprocess.DEVNULL,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace')
    return path.stem, r.returncode, r.stdout


def main():
    files = sorted((ROOT/'tests').glob('test_*.py'))
    failed = []
    with ThreadPoolExecutor(min(6, os.cpu_count() or 1)) as pool:
        for name, code, output in pool.map(run, files):
            print(f'== {name}\n{output}', flush=True)
            if code or '\nRan 0 tests' in output:
                failed.append(name)
    print(f'{len(files)} test files, failed: {", ".join(failed) or "none"}')
    raise SystemExit(bool(failed) or not files)


if __name__ == '__main__':
    main()
