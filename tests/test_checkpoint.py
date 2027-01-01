"""Recette locale. Décisions de l'orchestrateur scénarisées, CLI, Git et tests réels."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess as sp
import tempfile
import unittest

from engines import ROOT


class Checkpoint(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name)
        self.repo = home / 'projects/demo'
        self.repo.mkdir(parents=True)
        self.env = dict(HOME=str(home), CODEX_HOME=str(home / '.codex'),
                        GIT_CONFIG_NOSYSTEM='1', PATH=os.environ['PATH'])
        self.call('git', 'init', '-b', 'dev')
        self.call('git', 'config', 'user.name', 'Test')
        self.call('git', 'config', 'user.email', 'test@localhost')
        self.roadmap = self.repo / 'docs/roadmap.md'
        self.roadmap.parent.mkdir()
        self.original = '- [ ] 1. Total exact 42\n- [ ] 2. Export validé\n'
        self.roadmap.write_text(self.original)
        self.commit('Roadmap')
        self.rev = 0

    def call(self, *args, fail=False):
        result = sp.run(args, cwd=self.repo, env=self.env, text=True, capture_output=True, timeout=10)
        self.assertEqual(bool(result.returncode), fail, result.stderr)
        return result.stderr if fail else result.stdout

    def commit(self, msg):
        self.call('git', 'add', '.')
        self.call('git', 'commit', '-m', msg)

    def state(self, name='mvp1'):
        return json.loads(self.call(ROOT/'project', 'checkpoint', '--run', name))

    def move(self, state, *keys, note='preuve', fail=False):
        result = self.call(ROOT/'project', 'checkpoint', '--run', 'mvp1', state, *keys,
                           '--revision', str(self.rev), '--note', note, fail=fail)
        if not fail:
            self.rev += 1
            self.assertEqual(int(result), self.rev)
        return result

    def test_failure_restart_blocker_and_regression(self):
        self.move('queued', 'total', note='42')
        self.move('queued', 'export', '--after', 'total')
        self.move('running', 'export', fail=True)
        self.move('running', 'total')
        source = self.repo / 'total.py'
        source.write_text('total = 41\n')
        check = ['python3', '-B', '-c', 'from total import total; assert total == 42']
        self.assertIn('AssertionError', self.call(*check, fail=True))
        self.move('failed', 'total', note='41')
        self.assertEqual(self.roadmap.read_text(), self.original)
        self.move('queued', 'total')
        self.move('running', 'total')
        source.write_text('total = 42\n')
        self.call(*check)
        self.roadmap.write_text(self.original.replace('[ ]', '[x]', 1))
        self.commit('Total')
        # Interruption après commit, avant acquittement. Relire, sans réexécuter.
        resumed = self.state()
        self.assertEqual(resumed['items']['total']['state'], 'running')
        self.move('running', 'total', fail=True)
        self.assertEqual(self.call('git', 'log', '-1', '--format=%s').strip(), 'Total')
        self.call(*check)
        self.move('verified', 'total', note='assert total == 42')
        self.assertEqual(self.state()['ready'], ['export'])
        self.move('running', 'export')
        script = ["python3", "-c", 'data=open("format").read(); open("out", "x").write(data)']
        self.assertIn('FileNotFoundError', self.call(*script, fail=True))
        self.move('blocked', 'export', note='format absent')
        self.move('verified', 'export', fail=True)
        self.move('queued', 'audit')
        self.assertEqual(self.state()['ready'], ['audit'])
        self.move('running', 'audit')
        self.call(*check)
        self.move('verified', 'audit')
        (self.repo / 'format').write_text('42')
        self.move('queued', 'export')
        self.move('running', 'export')
        self.call(*script)
        self.assertEqual((self.repo / 'out').read_text(), '42')
        self.roadmap.write_text(self.original.replace('[ ]', '[x]'))
        self.commit('Export')
        self.move('verified', 'export')
        self.move('running', 'export', fail=True)
        self.assertEqual(self.call('git', 'status', '--porcelain'), '')
        self.assertEqual(self.roadmap.read_text().replace('[x]', '[ ]'), self.original)
        self.move('failed', 'total', note='régression')
        self.assertEqual(self.state()['items']['export']['state'], 'blocked')
        self.assertEqual(self.state('mvp2')['items'], {})

    def test_queue_and_release(self):
        missions = ['3.' + chr(65+i) for i in range(21)]
        self.move('queued', *missions)
        self.move('running', *missions[:4])
        self.assertEqual(self.state()['free'], 16)
        self.move('running', *missions[4:20])
        self.assertIn('Plafond', self.move('running', missions[-1], fail=True))
        self.assertEqual(self.state()['ready'], missions[20:])
        self.move('verified', '3.A', fail=True)
        self.move('returned', '3.A', note='SHA worker')
        self.move('running', '3.U')
        self.assertEqual(self.state()['free'], 0)
        self.move('verified', '3.A')
        self.assertEqual(self.state()['items']['3.A']['history'][-2]['note'], 'SHA worker')

    def test_concurrent_reservations_and_symlinks(self):
        self.move('queued', '1.A')
        command = [ROOT/'project', 'checkpoint', '--run', 'mvp1', 'running',
                   '1.A', '--revision', '1', '--note', 'base']
        with ThreadPoolExecutor(2) as pool:
            codes = list(pool.map(lambda _: sp.run(command, cwd=self.repo, env=self.env,
                                                   capture_output=True, timeout=10).returncode, range(2)))
        self.assertEqual(sorted(codes), [0, 1])
        self.assertEqual(self.state()['revision'], 2)
        path = self.repo / '.git/project-pilot/mvp1.json'
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        path.unlink()
        path.symlink_to(self.roadmap)
        self.call(*command, fail=True)
        self.assertEqual(self.roadmap.read_text(), self.original)
