import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import restore_timers as restore


class RestoreTimers(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name)
        repo = home/'tools/project-pilot'
        (home/'.local/bin').mkdir(parents=True)
        (home/'projects').mkdir()
        repo.mkdir(parents=True)
        (repo/'project').touch(mode=0o700)
        (home/'.local/bin/project').symlink_to(repo/'project')
        for system in (False, True):
            for src in restore.units(system):
                target = repo/src.relative_to(restore.ROOT)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(src.read_bytes())
        self.user = home/'.config/systemd/user'
        self.system = home/'system'
        self.system.mkdir()
        self.enterContext(patch.object(Path, 'home', return_value=home))
        self.enterContext(patch.multiple(restore, ROOT=repo, USER_DIR=self.user, SYSTEM_DIR=self.system))
        self.enterContext(patch.object(restore, 'output', side_effect=self.query))
        self.enterContext(patch.object(restore.sp, 'check_output',
                                      side_effect=lambda argv, **_: (repo/argv[-1][5:]).read_bytes()))
        self.run_cmd = self.enterContext(patch.object(restore.sp, 'run', side_effect=self.command))

    def command(self, argv, **kwargs):
        if '/usr/bin/install' in argv:
            argv[-1].write_bytes(argv[-2].read_bytes())
            argv[-1].chmod(int(argv[argv.index('-m') + 1], 8))

    def query(self, *args):
        if 'show-user' in args:
            return 'yes'
        if 'FragmentPath' in args:
            return str((self.user if '--user' in args else self.system)/args[-1])
        if 'DropInPaths' in args:
            return ''
        if 'is-enabled' in args:
            return 'enabled'
        if 'is-active' in args:
            return 'active'
        self.fail(args)

    def test_user_roundtrip(self):
        restore.handle(False, install=True)
        self.assertEqual(len(list(self.user.iterdir())), 4)
        self.run_cmd.reset_mock()
        restore.handle(False)
        self.run_cmd.assert_not_called()
        restore.handle(False, install=True)
        self.assertFalse(any('/usr/bin/install' in call.args[0] for call in self.run_cmd.call_args_list))

    def test_system_only_enables_timers(self):
        with patch.object(os, 'access', return_value=True):
            restore.handle(True, install=True)
        calls = [c.args[0] for c in self.run_cmd.call_args_list]
        self.assertEqual(len(calls), 7)
        self.assertTrue(all(c[0] == '/usr/bin/sudo' for c in calls[1:]))
        self.assertEqual(calls[-1][-4:], ['enable', '--now', 'project-pilot-apt.timer',
                                          'project-pilot-docker.timer'])
        self.assertFalse(any('start' in c or 'restart' in c for c in calls))

    def test_conflict_prevents_partial_write(self):
        self.user.mkdir(parents=True)
        target = self.user/restore.units(False)[-1].name
        target.write_text('custom')
        with self.assertRaises(ValueError):
            restore.handle(False, install=True)
        self.assertEqual(target.read_text(), 'custom')
        self.run_cmd.assert_not_called()

    def test_modified_source_and_symlink_refused(self):
        with patch.object(restore.sp, 'check_output', return_value=b'unexpected'):
            with self.assertRaises(ValueError):
                restore.handle(False, install=True)
        self.user.mkdir(parents=True)
        (self.user/restore.units(False)[0].name).symlink_to(self.user/'missing')
        with self.assertRaises(ValueError):
            restore.handle(False, install=True)
        self.run_cmd.assert_not_called()

    def test_missing_unit_audit_is_read_only(self):
        with self.assertRaises(ValueError):
            restore.handle(False)
        self.assertFalse(self.user.exists())
        self.run_cmd.assert_not_called()
