import os
from pathlib import Path
import shutil
import subprocess as sp
import tempfile
import tomllib
import unittest

import codex_config as cfg

ROOT = Path(__file__).resolve().parents[1]


class CodexConfig(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.codex = self.home / 'custom'
        self.codex.mkdir()
        self.path = self.codex / 'config.toml'
        self.env = dict(HOME=tmp.name, CODEX_HOME=str(self.codex), PATH=os.environ['PATH'])

    def sync(self, *, fail=False):
        result = sp.run([ROOT / 'project', 'sync'], cwd=self.home, env=self.env,
                        capture_output=True, text=True, timeout=10)
        self.assertEqual(bool(result.returncode), fail, result.stderr)
        return result

    def test_backup_migration_security_and_idempotence(self):
        source = b'''approval_policy = "on-request"
sandbox_mode = "workspace-write"
notify = ["example"]
[agents] # roles
max_threads=3 # old
max_depth = 8
[agents.worker]
config_file = "role.toml"
[features.multi_agent_v2]
enabled = false
max_concurrent_threads_per_session = 4
'''
        self.path.write_bytes(source)
        self.sync()
        data = self.path.read_text()
        expected = tomllib.loads(source.decode())
        del expected['agents']['max_threads']
        expected['agents'].update(max_concurrent_threads_per_session=20, max_depth=1)
        expected['features']['multi_agent_v2']['max_concurrent_threads_per_session'] = 21
        self.assertEqual(tomllib.loads(data), expected)
        self.assertIn('# roles', data)
        self.assertIn('# old', data)
        self.sync()
        self.assertEqual(data, self.path.read_text())
        backup, = self.codex.glob('config.toml.pilot-*')
        self.assertEqual(backup.read_bytes(), source)
        for f in (self.path, backup):
            self.assertEqual(f.stat().st_mode & 0o777, 0o600)
        self.assertFalse((self.home / '.codex').exists())

    def test_new_config_and_skills(self):
        self.sync()
        self.assertEqual(tomllib.loads(self.path.read_text()), {
            'agents': {'max_depth': 1, 'max_concurrent_threads_per_session': 20}})
        self.assertFalse(list(self.codex.glob('config.toml.pilot-*')))
        for skill in (ROOT / 'skills').iterdir():
            if (skill / 'SKILL.md').is_file():
                self.assertEqual((self.home / '.agents/skills' / skill.name).resolve(), skill)
                self.assertEqual((self.home / '.claude/skills' / skill.name).exists(),
                                 skill.name != 'autonomous-roadmap')

    def test_missing_shared_config_requires_sync(self):
        with self.assertRaisesRegex(ValueError, 'project sync'):
            cfg.check_overrides(self.path, synced=True)
        self.path.write_text('approval_policy = "on-request"')
        with self.assertRaisesRegex(ValueError, 'project sync'):
            cfg.check_overrides(self.path, synced=True)
        self.sync()
        cfg.check_overrides(self.path, synced=True)

    def test_dotted_and_multiline(self):
        source = '''note = """
[agents]
max_threads=5
"""
agents.max_threads = 8
features.multi_agent_v2 = true
'''
        data = tomllib.loads(cfg.configured(source))
        self.assertEqual(data['note'], tomllib.loads(source)['note'])
        self.assertEqual(data['agents'], {'max_concurrent_threads_per_session': 20, 'max_depth': 1})
        self.assertIs(data['features']['multi_agent_v2'], True)

    def test_config_conflicts_keep_worker_and_original(self):
        for source in ('agents.max_depth=true', '[agents', 'agents = {max_threads=6}',
                       'agents.max_threads=4\nagents.max_concurrent_threads_per_session=5'):
            self.path.write_text(source)
            self.sync(fail=True)
            self.assertEqual(source, self.path.read_text())
            self.assertFalse((self.codex / 'agents/worker.toml').exists())
        self.path.unlink()
        target = self.home / 'external'
        target.write_text('')
        self.path.symlink_to(target)
        self.sync(fail=True)
        self.assertTrue(self.path.is_symlink())
        self.assertEqual(target.read_text(), '')

    def test_optional_profile_and_nested_project_overrides(self):
        profile = self.codex / 'other.config.toml'
        source = 'features.multi_agent_v2.max_concurrent_threads_per_session = 4'
        profile.write_text(source)
        self.assertIn(str(profile), self.sync().stderr)
        self.assertEqual(profile.read_text(), source)
        repo = self.home / 'repo'
        child = repo / 'app'
        child.mkdir(parents=True)
        (repo / '.git').mkdir()
        settings = repo / '.codex/config.toml'
        settings.parent.mkdir()
        for content in (source, 'agents.max_depth=2', 'agents.max_threads=20',
                        'agents.max_concurrent_threads_per_session=22'):
            settings.write_text(content)
            with self.assertRaises(ValueError):
                cfg.check_project(child)
            self.assertEqual(settings.read_text(), content)
        settings.write_text(cfg.configured(source))
        cfg.check_project(child)
        (child / '.codex').symlink_to(self.codex)
        with self.assertRaises(ValueError):
            cfg.check_project(child)

    @unittest.skipUnless(shutil.which('codex'), 'CLI Codex facultative')
    def test_real_codex_accepts_generated_limits_without_model(self):
        self.path.write_text('agents.max_threads=3\n[features.multi_agent_v2]\n'
                             'max_concurrent_threads_per_session=4\n')
        self.sync()
        command = ['codex', 'app-server', '--strict-config', '--print-startup-config']
        result = sp.run(command, cwd=self.home, env=self.env, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
