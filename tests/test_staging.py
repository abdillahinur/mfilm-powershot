"""Pin selection without modifying an existing user-supplied upstream checkout."""
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from test_regression import ROOT

spec=importlib.util.spec_from_file_location('stage',ROOT/'tools/stage.py')
stage=importlib.util.module_from_spec(spec);spec.loader.exec_module(stage)


class Staging(unittest.TestCase):
    def test_new_clone_detaches_at_pin_and_existing_clone_is_unchanged(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'build') as tmp:
            root=Path(tmp); origin=root/'origin'; origin.mkdir()
            def git(*args,cwd=origin):
                return subprocess.check_output(['git',*args],cwd=cwd,text=True,stderr=subprocess.DEVNULL).strip()
            git('init','-q');git('config','user.name','Fixture');git('config','user.email','fixture@localhost')
            (origin/'value').write_text('pinned');git('add','value');git('commit','-qm','pin');pin=git('rev-parse','HEAD')
            (origin/'value').write_text('advanced');git('commit','-qam','advance');advanced=git('rev-parse','HEAD')
            clone=root/'clone';stage.ensure_repo(clone,str(origin),pin,True)
            self.assertEqual(git('rev-parse','HEAD',cwd=clone),pin)
            self.assertEqual((clone/'value').read_text(),'pinned')
            git('checkout','--detach',advanced,cwd=clone);(clone/'local').write_text('user file')
            stage.ensure_repo(clone,str(origin),pin,False)
            self.assertEqual(git('rev-parse','HEAD',cwd=clone),advanced)
            self.assertEqual((clone/'local').read_text(),'user file')

    def test_a_patch_git_skips_is_an_error(self):
        # Inside another repository git apply resolves 'diff --git' paths from its root and skips them.
        with tempfile.TemporaryDirectory(dir=ROOT/'build') as tmp:
            subprocess.run(['git','init','-q',tmp],check=True)
            dest=Path(tmp)/'stage';dest.mkdir();(dest/'value').write_text('old\n')
            body='--- a/value\n+++ b/value\n@@ -1 +1 @@\n-old\n+new\n'
            patch=Path(tmp)/'0001.patch';patch.write_text('diff --git a/value b/value\n'+body)
            with self.assertRaises(SystemExit): stage.apply_patch(patch,dest)
            patch.write_text(body);stage.apply_patch(patch,dest)
            self.assertEqual((dest/'value').read_text(),'new\n')


class Tools(unittest.TestCase):
    def test_allocation_trace_follows_the_build(self):
        """It lists its own sources: a new one must not break it unnoticed."""
        sys.path.insert(0, str(ROOT/'tools'))
        from allocation_trace import build_trace
        with tempfile.TemporaryDirectory(dir=ROOT/'build') as temp:
            self.assertTrue(build_trace(ROOT/'build/mfilm/ml-dev/filmos', Path(temp)).exists())


if __name__=='__main__':unittest.main()
