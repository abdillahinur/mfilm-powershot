"""Durable host queue for the production portable DNG developer."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
from contextlib import closing
from PIL import Image
from stage import ROOT


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def connect(folder):
    folder.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(folder/'queue.sqlite', timeout=10)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA synchronous=FULL')
    db.execute("""CREATE TABLE IF NOT EXISTS jobs (
        id INTEGER PRIMARY KEY, negative TEXT NOT NULL, digest TEXT NOT NULL,
        roll INTEGER NOT NULL, frame INTEGER NOT NULL, film TEXT NOT NULL, size INTEGER NOT NULL,
        taken TEXT NOT NULL, aperture TEXT NOT NULL, stamp INTEGER NOT NULL,
        state TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '')""")
    db.commit()
    return db


def enqueue(db, negative, roll, frame, film, size, taken='', aperture='', stamp=False, again=False):
    negative = negative.resolve(strict=True)
    if negative.suffix.lower() != '.dng' or not 1 <= roll <= 999 or not 1 <= frame <= 36 or size not in (0, 1, 2):
        raise ValueError('Expected a DNG, roll 1..999, frame 1..36 and size 0..2')
    if stamp and not taken:
        raise ValueError('Date stamping requires the capture date')
    values = (str(negative), sha(negative), roll, frame, film, size, taken, aperture, int(stamp))
    with db:
        db.execute('BEGIN IMMEDIATE')
        prior = db.execute("""SELECT id FROM jobs WHERE
            (negative,digest,roll,frame,film,size,taken,aperture,stamp)=(?,?,?,?,?,?,?,?,?)
            AND state!='cancelled' ORDER BY id DESC LIMIT 1""", values).fetchone()
        if prior and not again:
            return prior[0]
        return db.execute("""INSERT INTO jobs(negative,digest,roll,frame,film,size,taken,aperture,stamp,state)
                             VALUES (?,?,?,?,?,?,?,?,?,'pending')""", values).lastrowid


def change(db, job, action):
    allowed, target = {
        'pause': (('running', 'pending'), 'paused'),
        'resume': (('paused', 'failed'), 'pending'),
        'cancel': (('pending', 'running', 'paused', 'failed'), 'cancelled'),
    }[action]
    with db:
        cursor = db.execute(f"UPDATE jobs SET state=?, detail='' WHERE id=? AND state IN ({','.join('?'*len(allowed))})",
                            (target, job, *allowed))
        return cursor.rowcount == 1


def verify_images(work, dimensions, size):
    for name, expected in [('print.BMP', (720, 480)), ('print.JPG', dimensions)]:
        with Image.open(work/name) as im:
            im.load()
            if im.size != expected:
                raise ValueError(f'{name} dimensions differ from the developer result')
    if size:
        zoom = work/'print.ZOM'
        with zoom.open('rb') as f:
            header = f.read(16)
        dims = tuple(int.from_bytes(header[i:i+2], 'little') for i in (4, 6))
        if header[:4] != b'FOZ1' or dims != dimensions or zoom.stat().st_size != 16 + dims[0]*dims[1]:
            raise ValueError('invalid zoom file')


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def state(db, job):
    return db.execute('SELECT state FROM jobs WHERE id=?', (job,)).fetchone()[0]


def develop(db, folder, row, limit, inject):
    job = row['id']
    final = folder/f'job-{job}'
    source = Path(row['negative'])
    if final.exists():
        manifest = json.loads((final/'manifest.json').read_text())
        names = {'print.JPG', 'print.BMP'} | ({'print.ZOM'} if row['size'] else set())
        if (manifest['job'] != job or manifest['negative_sha256'] != row['digest']
                or set(manifest['outputs']) != names
                or any(sha(final/n) != manifest['outputs'][n] for n in names)):
            raise ValueError('existing result failed integrity check')
        verify_images(final, tuple(manifest['dimensions']), row['size'])
        return
    if sha(source) != row['digest']:
        raise ValueError('negative changed since enqueue')
    # An orphaned worker after a supervisor crash can only write its own private directory.
    with tempfile.TemporaryDirectory(dir=folder, prefix=f'work-{job}-') as tmp:
        work = Path(tmp)/'output'
        work.mkdir()
        (work/'input.DNG').symlink_to(source)
        env = dict(os.environ, FOS_FILMS=str(ROOT/'build/reference/ml-dev/filmos/sim/out/FOSFILMS.BIN'),
                   FOS_LUT_DIR=str(ROOT/'build/assets/tables'))
        cmd = [ROOT/'build/host/job-worker', row['film'], str(row['frame']), str(row['size']),
               row['taken'], row['aperture'], str(row['stamp']), str(1 if inject == 'allocation' else limit)]
        with (work/'worker.log').open('w') as log, (work/'geometry').open('w') as output:
            with subprocess.Popen(cmd, cwd=work, env=env, stdout=output, stderr=log) as proc:
                try:
                    while proc.poll() is None:
                        if state(db, job) != 'running':
                            return
                        try:
                            proc.wait(timeout=.2)
                        except subprocess.TimeoutExpired:
                            pass
                finally:
                    if proc.poll() is None:
                        proc.terminate()
                        proc.wait()
            if proc.returncode:
                raise ValueError((work/'worker.log').read_text()[-400:])
        (work/'input.DNG').unlink()
        width, height, peak = map(int, (work/'geometry').read_text().strip().splitlines()[-1].split())
        if peak > limit:
            raise ValueError('worker exceeded admission limit')
        if inject == 'jpeg':
            with (work/'print.JPG').open('r+b') as f:
                f.truncate(32)
        verify_images(work, (width, height), row['size'])
        if sha(source) != row['digest']:
            raise ValueError('negative changed during development')
        names = ['print.BMP', 'print.JPG'] + (['print.ZOM'] if row['size'] else [])
        manifest = dict(job=job, negative_sha256=row['digest'], dimensions=[width, height],
                        peak=peak, outputs={name: sha(work/name) for name in names})
        (work/'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
        for path in work.iterdir():
            with path.open('rb') as stream:
                os.fsync(stream.fileno())
        if inject == 'storage':
            raise OSError('injected insufficient storage before publication')
        sync_directory(work)
        # Serialize cancellation against publication. A crash after rename is recovered from the manifest.
        with db:
            db.execute('BEGIN IMMEDIATE')
            if state(db, job) != 'running':
                return
            work.rename(final)
            sync_directory(folder)
            if inject == 'restart':
                raise InterruptedError('injected restart after publication')
            db.execute("UPDATE jobs SET state='done',detail='' WHERE id=?", (job,))


def run(db, folder, limit=1087704, inject=None):
    if not 0 < limit <= 1087704:
        raise ValueError('working budget must be between 1 and 1087704 bytes')
    with (folder/'worker.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with db:
            db.execute("UPDATE jobs SET state='pending' WHERE state='running'")
        while True:
            with db:
                db.execute('BEGIN IMMEDIATE')
                row = db.execute("SELECT * FROM jobs WHERE state='pending' ORDER BY id LIMIT 1").fetchone()
                if row is None:
                    return
                job = row['id']
                if inject in ('thermal', 'battery'):
                    db.execute("UPDATE jobs SET state='paused',detail=? WHERE id=?", (inject, job))
                    return
                db.execute("UPDATE jobs SET state='running',detail='' WHERE id=?", (job,))
            try:
                develop(db, folder, row, limit, inject)
            except InterruptedError:
                raise
            except (OSError, ValueError, KeyError) as exc:
                with db:
                    db.execute("UPDATE jobs SET state='failed',detail=? WHERE id=? AND state='running'", (str(exc), job))
            else:
                with db:
                    db.execute("UPDATE jobs SET state='done' WHERE id=? AND state='running'", (job,))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    add = sub.add_parser('add')
    add.add_argument('negatives', type=Path, nargs='+')
    add.add_argument('--roll', type=int, required=True)
    add.add_argument('--first-frame', type=int, default=1)
    add.add_argument('--film', required=True)
    add.add_argument('--size', type=int, choices=range(3), default=1)
    add.add_argument('--taken', default='')
    add.add_argument('--aperture', default='')
    add.add_argument('--stamp', action='store_true')
    add.add_argument('--again', action='store_true')
    sub.add_parser('status')
    worker = sub.add_parser('run')
    worker.add_argument('--budget', type=int, default=1087704)
    for action in ('pause', 'resume', 'cancel'):
        sub.add_parser(action).add_argument('job', type=int)
    opts = parser.parse_args()
    folder = ROOT/'build/development-queue'
    with closing(connect(folder)) as db:
        if opts.action == 'add':
            for i, path in enumerate(opts.negatives, opts.first_frame):
                print(enqueue(db, path, opts.roll, i, opts.film, opts.size, opts.taken,
                              opts.aperture, opts.stamp, opts.again))
        elif opts.action == 'run':
            run(db, folder, opts.budget)
        elif opts.action == 'status':
            for row in db.execute('SELECT id,roll,frame,film,state,detail FROM jobs ORDER BY id'):
                print(*row)
        elif not change(db, opts.job, opts.action):
            parser.error('job is absent or does not allow this transition')


if __name__ == '__main__':
    main()
