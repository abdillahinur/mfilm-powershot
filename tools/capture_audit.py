#!/usr/bin/env python3
"""Measure what the capture experiment adds to the pinned CHDK core.

Everything here comes from ARM compilation and linking. It is not evidence that
the core boots, that the hook behaves, or how much heap the camera has left.
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from stage import CAPTURE_CORE, ROOT
from toolchain import toolchain

sys.path.insert(0, str(ROOT/'diagnostics'))
from package import residency

SUB = 'platform/ixus285_elph360hs/sub/100c'
# core flags from the staged arm_rules.inc and build_rules.inc
FLAGS = ['-fno-inline', '-Os', '-fno-strict-aliasing', '-fno-schedule-insns2', '-march=armv5te',
         '-mtune=arm946e-s', '-fcommon', '-fno-tree-loop-distribute-patterns', '-mthumb', '-nostdinc', '-DVER_CHDK']
ENTRIES = {'raw hook': ['mf_capture_begin', 'mf_capture_note'], 'after hook release': ['mf_capture_service', 'mf_capture_draw'], 'keyboard task': ['mf_capture_key'],
           'boot': ['mf_capture_boot'], 'module task': ['mf_collector_arm', 'mf_collector_status']}


def artifact(path):
    return dict(path=str(path.relative_to(ROOT)), bytes=path.stat().st_size,
                sha256=hashlib.sha256(path.read_bytes()).hexdigest())


def core(tree, bins):
    elf = tree/SUB/'main.elf'
    text, data, bss = map(int, subprocess.check_output([bins/'arm-none-eabi-size', elf], text=True).splitlines()[1].split()[:3])
    symbols = {name: int(at, 16) for at, _, name in
               re.findall(r'^([0-9a-f]+) (\w) (\S+)$', subprocess.check_output([bins/'arm-none-eabi-nm', elf], text=True), re.M)}
    return dict(text=text, data=data, bss=bss, total=text+data+bss, start=symbols['_start'], end=symbols['_end'],
                occupied=symbols['_end']-symbols['_start']), symbols, elf


def stack(chdk, bins):
    """Deepest path through our own functions; CHDK and firmware callees are listed, not measured."""
    own, calls = {}, {}
    with tempfile.TemporaryDirectory(dir=ROOT/'build') as temp:
        for name in [n for n in CAPTURE_CORE if n.endswith('.c')]:
            include = [f'-I{chdk/p}' for p in ('include', 'core', 'modules', 'platform/ixus285_elph360hs')]
            subprocess.run([bins/'arm-none-eabi-gcc', *FLAGS, *include, '-fcallgraph-info=su', '-c', chdk/'core'/name,
                            '-o', Path(temp)/(name+'.o')], check=True)
        for graph in Path(temp).glob('*.ci'):
            body = graph.read_text()
            own.update({n.split(':')[-1]: int(size) for n, size in
                        re.findall(r'node: \{ title: "([^"]+)" label: "[^"]*\\n(\d+) bytes \(static\)', body)})
            for a, b in re.findall(r'edge: \{ sourcename: "([^"]+)" targetname: "([^"]+)"', body):
                calls.setdefault(a.split(':')[-1], set()).add(b.split(':')[-1])

    def depth(name):
        below = [depth(c) for c in calls.get(name, ()) if c in own]
        return own[name] + max(below, default=0)
    external = sorted({c for targets in calls.values() for c in targets if c not in own})
    return {where: {name: depth(name) for name in names} for where, names in ENTRIES.items()}, external


def measure():
    bins = toolchain()
    baseline, _, _ = core(ROOT/'build/chdk', bins)
    tree = ROOT/'build/chdk-capture'
    capture, symbols, elf = core(tree, bins)
    path, external = stack(tree, bins)
    raw = elf.read_bytes()
    # The interface object as linked: magic, version, size, three Thumb entry points.
    sections = subprocess.check_output([bins/'arm-none-eabi-objdump', '-h', elf], text=True)
    for address, offset, size in [(int(v, 16), int(o, 16), int(s, 16)) for s, v, o in
                                  re.findall(r'^\s*\d+ \S+\s+(\w+)\s+(\w+)\s+\w+\s+(\w+)', sections, re.M)]:
        if address <= symbols['mf_capture'] < address + size:
            at = offset + symbols['mf_capture'] - address
            words = [int.from_bytes(raw[at+i:at+i+4], 'little') for i in range(0, 24, 4)]
    expected = [0x4341464d, 3, 24, symbols['mf_collector_arm'] | 1, symbols['mf_collector_status'] | 1, symbols['page_opened'] | 1]
    if words != expected:
        raise SystemExit(f'interface object differs: {words} != {expected}')
    module = ROOT/'build/capture-module/mfilmcap.flt'
    return dict(
        scope='ARM compilation and static analysis. Never loaded, booted or executed on a camera.',
        artifacts=dict(core=artifact(tree/'bin/DISKBOOT.BIN'), module=artifact(module)),
        core=dict(baseline=baseline, capture=capture, added_occupied=capture['occupied']-baseline['occupied']),
        interface=dict(export='mf_capture', words=[hex(w) for w in words]),
        module_residency=residency(module.read_bytes()),
        stack=dict(unit='bytes, compiler-reported frames of this project\'s functions', spytask_allocation=0x2000,
                   deepest_path=path, unmeasured_callees=external),
        pairing='The module imports mf_capture. The baseline core does not export it, so CHDK\'s loader refuses the pair.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='compare with the recorded audit')
    args = parser.parse_args()
    record = ROOT/'audit/capture-build.json'
    text = json.dumps(measure(), indent=2)+'\n'
    if args.check:
        if record.read_text() != text:
            raise SystemExit('audit/capture-build.json differs from this build')
    else:
        record.write_text(text)
    print(text)
