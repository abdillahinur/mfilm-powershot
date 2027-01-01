#!/usr/bin/env python3
"""Put the failing part of a log in a GitHub annotation, readable without signing in."""
from pathlib import Path
import sys

log = Path(sys.argv[1])
lines = log.read_text(errors='replace').splitlines() if log.exists() else ['no log: an earlier step failed']
marks = [i for i, line in enumerate(lines) if line.startswith(('ERROR:', 'FAIL:')) or 'error:' in line]
start = max(0, marks[0] - 3) if marks else 0
for part in (lines[start:start + 45], lines[-25:]):
    text = '\n'.join(part)[:3500]
    print('::error::' + text.replace('%', '%25').replace('\r', '').replace('\n', '%0A'))
