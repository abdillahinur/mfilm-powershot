"""Real production DNG jobs on temporary local cards, including crash boundaries."""
from contextlib import closing
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
import numpy as np
from dng_fixture import write_dng
from test_regression import ROOT

sys.path.insert(0, str(ROOT/'tools'))
import development_queue as queue


class Queue(unittest.TestCase):
    def test_publication_recovery_and_refusals(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'build') as temp:
            folder = Path(temp)
            raw = folder/'source.DNG'
            data = np.arange(1320*882, dtype=np.uint16).reshape((882,1320))
            write_dng(raw, 128 + data % 3200)
            before = queue.sha(raw)
            with closing(queue.connect(folder)) as db:
                def add(frame=1, again=False):
                    return queue.enqueue(db, raw, 1, frame, 'cinestill800t', 0, again=again)
                job = add()
                self.assertEqual(add(), job)
                for fault in ('thermal', 'battery'):
                    queue.run(db, folder, inject=fault)
                    self.assertEqual(queue.state(db, job), 'paused')
                    self.assertTrue(queue.change(db, job, 'resume'))
                for fault in ('allocation', 'jpeg', 'storage'):
                    queue.run(db, folder, inject=fault)
                    self.assertEqual(queue.state(db, job), 'failed')
                    self.assertFalse((folder/f'job-{job}').exists())
                    self.assertTrue(queue.change(db, job, 'resume'))
                with self.assertRaises(InterruptedError):
                    queue.run(db, folder, inject='restart')
                output = folder/f'job-{job}/print.JPG'
                committed = queue.sha(output)
            with closing(queue.connect(folder)) as db:
                queue.run(db, folder)
                self.assertEqual(queue.state(db, job), 'done')
                redo = add(again=True)
                self.assertNotEqual(redo, job)
                for _ in range(3):
                    self.assertTrue(queue.change(db, redo, 'pause'))
                    self.assertTrue(queue.change(db, redo, 'resume'))
                self.assertTrue(queue.change(db, redo, 'cancel'))
                missing = add(2)
                self.assertEqual(before, queue.sha(raw))
                raw.rename(folder/'unavailable.DNG')
                queue.run(db, folder)
                self.assertEqual(queue.state(db, missing), 'failed')
                self.assertEqual(queue.state(db, redo), 'cancelled')
                self.assertEqual(queue.sha(output), committed)
            (folder/'queue.sqlite').write_bytes(b'corrupt queue data')
            with self.assertRaises(sqlite3.DatabaseError):
                queue.connect(folder)
            self.assertEqual(queue.sha(output), committed)
