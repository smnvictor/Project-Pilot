from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess as sp
import tempfile
import time
import tomllib
import unittest

from engines import ROOT, settings, command
from alerts.events import parse


class Pilot(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.base = self.home / 'projects'
        self.bin = self.home / '.local/bin'
        self.env = dict(HOME=tmp.name, CODEX_HOME=str(self.home / '.codex'),
                        TMUX_TMPDIR=tmp.name, TERM='xterm-256color',
                        PATH=f'{self.bin}:' + os.environ['PATH'],
                        GIT_CONFIG_NOSYSTEM='1', LC_ALL='C.UTF-8')
        self.call(ROOT / 'project', 'sync')
        self.repo = self.base / 'demo'

    def call(self, *args, cwd=None, fail=False):
        result = sp.run(args, env=self.env, cwd=cwd or self.home,
                        capture_output=True, text=True, timeout=10)
        self.assertEqual(bool(result.returncode), fail, result.stderr + result.stdout)
        return result.stdout.strip()

    def git(self, *args, cwd=None):
        return self.call('git', *args, cwd=cwd or self.repo)

    def test_config(self):
        self.call('project','sync')
        spec = tomllib.loads((self.home / '.codex/agents/worker.toml').read_text())
        self.assertEqual(spec['model'], settings()['codex']['worker_model'])
        self.assertEqual(spec['model_reasoning_effort'], settings()['codex']['worker_effort'])
        for folder in ['.agents','.claude']:
            for skill in ['project-init','orchestrator']:
                self.assertTrue((self.home / folder / 'skills' / skill / 'rules.md').is_file())
        args = command(settings(), 'claude','demo',self.home,'new')
        self.assertEqual(args[-1],'/project-init')
        self.assertEqual(json.loads(args[args.index('--agents')+1])['worker']['prompt'],
                         spec['developer_instructions'])
        self.assertIn('--continue',command(settings(),'claude','demo',self.home,'open'))
        args = command(settings(),'codex','demo',self.home,'open')
        self.assertEqual(args[1:3],['resume','--last'])
        self.assertNotIn('--dangerously-bypass-approvals-and-sandbox',args)

    def test_codex_limits_for_interactive_launch_and_resume(self):
        for mode in ('new', 'start', 'open'):
            args = command(settings(), 'codex', 'demo', self.home, mode)
            self.assertEqual(args.count('agents.max_concurrent_threads_per_session=20'), 1)
            self.assertEqual(args.count('agents.max_depth=1'), 1)
            self.assertNotIn('$autonomous-roadmap', args)
            self.assertFalse(any('agents.max_threads=' in arg for arg in args))
            self.assertNotIn('agents.max_depth=1', command(settings(), 'claude', 'demo', self.home, mode))

    def test_protect_user_files(self):
        worker = self.home / '.codex/agents/worker.toml'
        worker.unlink()
        worker.write_text('custom')
        self.call('project','sync',fail=True)
        self.assertEqual(worker.read_text(),'custom')
        for bad in ['../bad','-test','a/b','a.b','xx;ls']:
            self.call('project','new',bad,fail=True)

    def test_worker_regular_file_and_migration(self):
        for binary in ('tmux', 'codex'):
            (self.bin/binary).write_text('#!/bin/sh\nexit 1\n')
            (self.bin/binary).chmod(0o700)
        worker = self.home / '.codex/agents/worker.toml'
        self.assertFalse(worker.is_symlink())
        expected = worker.read_bytes()
        data = self.home / '.local/share/project-pilot'
        (data / 'worker.sha256').unlink()
        legacy = data / 'worker.toml'
        legacy.write_bytes(expected)
        worker.unlink()
        worker.symlink_to(legacy)
        self.assertIn('project sync', sp.run(
            ['project','new','demo'], env=self.env, cwd=self.home, text=True,
            capture_output=True, timeout=10).stderr)
        self.assertFalse(self.repo.exists())
        self.call('project','sync')
        self.call('project','sync')
        self.assertFalse(worker.is_symlink())
        self.assertEqual(legacy.read_bytes(), expected)
        with os.fdopen(os.open(worker, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as f:
            self.assertEqual(f.read(), expected)
        self.assertEqual(worker.stat().st_mode & 0o777, 0o600)

    def test_worker_updates_and_foreign_link(self):
        worker = self.home / '.codex/agents/worker.toml'
        expected = worker.read_bytes()
        instructions = tomllib.loads(worker.read_text())['developer_instructions']
        self.assertIn('Aucun push', instructions)
        self.assertRegex(instructions, r'\bSHA\b(?!-256)')
        self.assertNotIn('origin/worker/', instructions)
        # Simuler un ancien profil géré, sans changer le dépôt de travail.
        self.call('python3', '-c', """
import runpy
pilot = runpy.run_path('project')
profile = pilot['settings']()['codex']
profile['worker_effort'] = 'medium'
pilot['install_worker'](pilot['codex_worker'](profile).replace('Aucun push', 'Ancienne consigne'))
""", cwd=ROOT)
        self.assertEqual(tomllib.loads(worker.read_text())['model_reasoning_effort'], 'medium')
        self.assertNotIn('Aucun push', worker.read_text())
        self.call('project','sync')
        self.assertEqual(worker.read_bytes(), expected)
        target = self.home / 'personal.toml'
        target.write_bytes(expected)
        worker.unlink()
        worker.symlink_to(target)
        self.call('project','sync',fail=True)
        self.assertTrue(worker.is_symlink())
        self.assertEqual(target.read_bytes(), expected)

    def init_repo(self):
        self.repo.mkdir(parents=True)
        self.git('init','-b','dev')
        self.git('config','user.name','Test')
        self.git('config','user.email','test@localhost')
        self.git('commit','--allow-empty','-m','Initial')
        self.git('branch','main')
        self.git('init','--bare',str(self.home / 'origin.git'))
        self.git('remote','add','origin',str(self.home / 'origin.git'))
        self.git('push','origin','dev','main')

    def prepare_cleanup(self):
        self.init_repo()
        (self.repo/'.gitignore').write_text('private/\n')
        self.git('add', '.gitignore')
        self.git('commit', '-m', 'ignore')
        self.git('push', 'origin', 'dev')
        self.call('project', 'split', '3.A', '3.B', '30.A', cwd=self.repo)
        self.trees = self.base/'.worktrees/demo'
        self.a = self.trees/'3.A'

    def audit(self):
        return self.call('project', 'cleanup', '3', cwd=self.repo)

    def test_cleanup_scope_and_no_deletion(self):
        self.prepare_cleanup()
        output = self.audit()
        self.assertIn('3.A CANDIDAT', output)
        self.assertNotIn('30.A', output)
        self.assertTrue(self.a.is_dir())
        self.call('project', 'cleanup', '../3', cwd=self.repo, fail=True)

    def test_cleanup_private_and_untracked(self):
        self.prepare_cleanup()
        (self.a/'private').mkdir()
        (self.a/'private/input').write_text('secret')
        (self.trees/'3.B/local').touch()
        output = self.audit()
        self.assertIn('3.A CONSERVER', output)
        self.assertIn('3.B CONSERVER', output)
        self.assertNotIn('input', output)
        self.assertEqual((self.a/'private/input').read_text(), 'secret')

    def test_cleanup_unmerged_and_unpublished(self):
        self.prepare_cleanup()
        self.git('commit','--allow-empty','-m','work',cwd=self.a)
        self.assertIn('non intégré dans refs/heads/dev', self.audit())
        self.git('merge', '--ff-only', 'worker/3.A')
        self.assertIn('non intégré dans refs/remotes/origin/dev', self.audit())

    def test_cleanup_locked_and_busy(self):
        self.prepare_cleanup()
        self.git('worktree','lock',self.a)
        self.assertIn('verrouillé', self.audit())
        self.git('worktree','unlock',self.a)
        with (self.a/'.gitignore').open():
            self.assertIn('processus', self.audit())

    def test_protected_process_scope(self):
        # Un processus Linux protégé du même compte ne doit pas masquer
        # un fichier ouvert dans une autre mission ni bloquer tout le VPS.
        self.prepare_cleanup()
        script = """
import ctypes, sys
if ctypes.CDLL(None).prctl(4, 0, 0, 0, 0):
    sys.exit(1)
print('ready', flush=True)
sys.stdin.read()
"""
        with sp.Popen(['python3', '-c', script, str(self.a)], env=self.env,
                      cwd=self.home, stdin=sp.PIPE, stdout=sp.PIPE) as child:
            try:
                self.assertEqual(child.stdout.readline(), b'ready\n')
                with self.assertRaises(PermissionError):
                    (Path('/proc')/str(child.pid)/'cwd').readlink()
                result = self.audit()
                self.assertIn('3.A CONSERVER — activité non vérifiable', result)
                self.assertIn('3.B CANDIDAT', result)
                with (self.trees/'3.B/.gitignore').open():
                    self.assertIn('3.B CONSERVER — utilisé par un processus', self.audit())
                self.close_phase(fail=True)
                self.assertTrue(self.a.exists())
                self.assertFalse((self.trees/'3.B').exists())
            finally:
                child.stdin.close()

    def manager_fixture(self):
        proc = self.home/'112233'
        (proc/'fd').mkdir(parents=True)
        (proc/'fd/5').symlink_to('/dev/null')
        (proc/'comm').write_bytes(b'systemd\n')
        (proc/'cmdline').write_bytes(b'/lib/systemd/systemd\0--user\0')
        return proc

    def test_user_manager_partial_visibility(self):
        from unittest.mock import patch
        import cleanup
        proc = self.manager_fixture()
        with patch.object(Path, 'readlink', side_effect=PermissionError), \
                patch('cleanup.sp.check_output', return_value=b'112233\n') as show, \
                patch('cleanup.warn_protected') as warning:
            self.assertEqual(cleanup.process_activity(proc, self.repo), '')
            self.assertIn(f'user@{os.getuid()}.service', show.call_args.args[0])
            self.assertIn('--system', show.call_args.args[0])
            warning.assert_called_once()
            (proc/'cmdline').write_bytes(b'systemd\0--user\0' + os.fsencode(self.repo))
            self.assertEqual(cleanup.process_activity(proc, self.repo), 'activité non vérifiable')

    def test_user_manager_refuses_unconfirmed_identity(self):
        from unittest.mock import patch
        import cleanup
        proc = self.manager_fixture()
        with patch.object(Path, 'readlink', side_effect=PermissionError), \
                patch('cleanup.sp.check_output', return_value=b'112234\n') as show:
            self.assertEqual(cleanup.process_activity(proc, self.repo), 'activité non vérifiable')
            for error in (FileNotFoundError(), sp.TimeoutExpired('systemctl', 3),
                          sp.CalledProcessError(1, 'systemctl')):
                show.side_effect = error
                self.assertEqual(cleanup.process_activity(proc, self.repo), 'activité non vérifiable')

    def test_user_manager_visible_reference_blocks_cleanup(self):
        from unittest.mock import patch
        import cleanup
        proc = self.manager_fixture()
        (proc/'cwd').symlink_to(self.repo)
        with patch.object(Path, 'iterdir', side_effect=PermissionError), \
                patch('cleanup.sp.check_output') as show:
            self.assertEqual(cleanup.process_activity(proc, self.repo), 'utilisé par un processus')
            show.assert_not_called()

    def test_partial_visibility_still_checks_readable_links(self):
        from unittest.mock import patch
        import cleanup
        proc = self.home/'fake-proc'
        proc.mkdir()
        (proc/'fd').mkdir()
        (proc/'cwd').symlink_to(self.home)
        with patch.object(Path, 'iterdir', side_effect=PermissionError):
            self.assertEqual(cleanup.process_activity(proc, self.home), 'utilisé par un processus')
            self.assertEqual(cleanup.process_activity(proc, self.repo), 'activité non vérifiable')

    def test_unavailable_proc_does_not_authorize_cleanup(self):
        from unittest.mock import patch
        import cleanup
        with patch.object(Path, 'iterdir', return_value=iter([])):
            self.assertEqual(cleanup.in_use(self.repo), 'activité non vérifiable')
        with patch('cleanup.process_activity', side_effect=PermissionError):
            self.assertEqual(cleanup.in_use(self.repo), 'activité non vérifiable')

    def test_cleanup_link(self):
        self.prepare_cleanup()
        (self.trees/'3.C').symlink_to(self.a)
        self.assertIn('3.C CONSERVER', self.audit())

    def close_phase(self, fail=False):
        return self.call('project', 'cleanup', '3', '--apply', cwd=self.repo, fail=fail)

    def advance_ttl(self):
        old = time.time() - 11 * 86400
        for folder in (self.trees, self.home/'.local/share/project-pilot/maintenance'):
            if folder.exists():
                for path in folder.rglob('*'):
                    os.utime(path, (old, old), follow_symlinks=False)

    def test_apply_scoped_and_repeatable(self):
        self.prepare_cleanup()
        temp = Path(self.call('project', 'scratch', '3.A', cwd=self.repo))
        self.assertEqual(temp.stat().st_mode & 0o777, 0o700)
        (temp/'sample').write_text('temporary')
        (self.a/'.venv').mkdir()
        (self.a/'.venv/generated').touch()
        (self.repo/'.git/info/exclude').write_text('.venv/\n')
        self.call('project','cleanup','3','--a',cwd=self.repo,fail=True)
        self.assertIn('3.A RETIRÉ', self.close_phase())
        self.assertFalse(temp.exists())
        self.assertFalse(self.a.exists())
        self.assertTrue((self.trees/'30.A').is_dir())
        self.assertFalse(self.git('branch','--list','worker/3.A'))
        self.close_phase()

    def test_apply_blocked_by_local_data(self):
        self.prepare_cleanup()
        (self.repo/'.git/info/exclude').write_text('.venv/\n')
        (self.a/'.venv').mkdir()
        data = self.a/'.venv/input.parquet'
        data.write_bytes(b'data')
        self.git('update-index', '--assume-unchanged', '.gitignore', cwd=self.trees/'3.B')
        self.close_phase(fail=True)
        self.advance_ttl()
        self.call('project','maintain','--apply')
        self.assertEqual(data.read_bytes(), b'data')
        self.assertTrue((self.trees/'3.B').is_dir())

    def test_retry_after_remote_recovers(self):
        self.prepare_cleanup()
        self.git('remote', 'set-url', 'origin', str(self.home/'offline.git'))
        self.close_phase(fail=True)
        self.git('remote','set-url','origin',str(self.home/'origin.git'))
        self.call('project','maintain','--apply')
        self.assertTrue(self.a.exists())
        self.advance_ttl()
        self.call('project','maintain')
        self.assertTrue(self.a.exists())
        self.call('project','maintain','--apply')
        self.assertFalse(self.a.exists())
        self.assertFalse(self.git('branch','--list','worker/3.A'))
        self.assertTrue((self.trees/'30.A').exists())

    def test_changed_remote_blocks_removal(self):
        self.prepare_cleanup()
        self.git('update-ref','refs/heads/dev',self.git('rev-parse','main'),cwd=self.home/'origin.git')
        self.close_phase(fail=True)
        self.assertTrue(self.a.exists())

    def test_busy_closure_and_replaced_head(self):
        self.prepare_cleanup()
        with (self.a/'.gitignore').open():
            self.assertIn('processus', self.close_phase(fail=True))
            self.advance_ttl()
            self.call('project','maintain','--apply',fail=True)
        self.git('commit','--allow-empty','-m','new',cwd=self.a)
        self.git('merge','--ff-only','worker/3.A')
        self.git('push','origin','dev')
        self.advance_ttl()
        self.call('project','maintain','--apply',fail=True)
        self.assertTrue(self.a.exists())

    def test_orphan_scratch_receipt_and_ttl(self):
        self.prepare_cleanup()
        def scratch(name):
            return Path(self.call('project','scratch',name,cwd=self.repo))
        orphan, active, recent = map(scratch, ['4.A', '3.A', '4.B'])
        (self.trees.parent/'deleted').mkdir()
        self.advance_ttl()
        (recent/'nested').mkdir()
        (recent/'nested/data').touch()
        self.call('project','maintain','--apply')
        self.assertFalse(orphan.exists())
        self.assertTrue(active.exists())
        self.assertTrue(recent.exists())
        (recent/'.pilot-id').write_text('a'*32)
        self.advance_ttl()
        self.call('project','maintain','--apply',fail=True)
        self.assertTrue(recent.exists())

    def test_active_scratch_protects_worktree(self):
        self.prepare_cleanup()
        temp = Path(self.call('project','scratch','3.A',cwd=self.repo))
        with (temp/'running').open('w'):
            self.close_phase(fail=True)
        self.assertTrue(self.a.exists())
        self.assertTrue(temp.exists())

    def test_scratch_sensitive_and_link(self):
        self.prepare_cleanup()
        temp = Path(self.call('project','scratch','3.C',cwd=self.repo))
        (temp/'.env').touch()
        (temp.parent/'3.D').symlink_to(self.repo)
        self.close_phase(fail=True)
        self.assertTrue((temp/'.env').exists())
        self.assertTrue(self.repo.is_dir())
        self.call('project','scratch','../tree',cwd=self.repo,fail=True)

    def test_maintenance_config_and_disk_alert(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        import cleanup
        import maintenance
        cfg = settings()
        cfg['notifications']['enabled'] = True
        cfg['maintenance']['disk_alert_percent'] = 80
        opts = maintenance.options(cfg)
        with patch.object(cleanup,'STATE',self.home/'state'), \
                patch('alerts.telegram.private',return_value={}), \
                patch('alerts.telegram.Bot') as bot, \
                patch('maintenance.shutil.disk_usage') as usage:
            for percent, apply in [(81,False),(80,True),(89,True),(78,True),(83,True)]:
                usage.return_value = SimpleNamespace(used=percent,free=100-percent)
                maintenance.disk(self.home,cfg,opts,apply)
            bot.return_value.call.assert_called_once()
            self.assertNotIn(str(self.home), str(bot.return_value.call.call_args))
            for percent in (70,85):
                usage.return_value = SimpleNamespace(used=percent,free=100-percent)
                maintenance.disk(self.home,cfg,opts,True)
            self.assertEqual(bot.return_value.call.call_count,2)
        local = self.home/'.config/project-pilot/config.toml'
        local.parent.mkdir(parents=True,exist_ok=True)
        local.write_text('[maintenance]\nttl_days = 0\n')
        self.call('project','maintain',fail=True)

    def test_monthly_no_install_or_docker(self):
        from unittest.mock import patch
        import maintenance
        for name in ['.cache/pip','.npm']:
            (self.home/name).mkdir(parents=True)
        with patch('maintenance.Path.home',return_value=self.home), \
                patch('maintenance.shutil.which',return_value=None), \
                patch('maintenance.sp') as commands:
            # Isoler pip et npm sans intercepter systemctl dans cleanup.
            run = commands.run
            maintenance.monthly(False)
            run.assert_not_called()
            run.return_value.returncode = 1
            maintenance.monthly(True)
            run.assert_called_once()
            self.assertEqual(run.call_args.args[0][-2:], ['pip','--version'])

    def test_git_roundtrip(self):
        self.init_repo()
        labels = ('2.A','2.B')
        trees = self.base / '.worktrees/demo'
        self.call('project','split',*labels,cwd=self.repo)

        def worker(label):
            tree = trees / label
            self.assertEqual(self.git('branch','--show-current',cwd=tree),'worker/'+label)
            (tree / label).write_text('ok')
            self.assertEqual((tree / label).read_text(), 'ok')
            self.git('add',label,cwd=tree)
            self.git('commit','-m',label,cwd=tree)
            self.assertFalse((self.repo / label).exists())
            return self.git('rev-parse','HEAD',cwd=tree)

        with ThreadPoolExecutor(max_workers=2) as pool:
            commits = list(pool.map(worker, labels))
        self.assertEqual(self.git('rev-parse','main'),self.git('rev-parse','dev'))
        blocked = self.call('project','cleanup','2.A','--apply',cwd=self.repo,fail=True)
        self.assertIn('non intégré dans refs/heads/dev', blocked)
        for label, sha in zip(labels, commits):
            self.assertEqual(self.git('rev-parse','worker/'+label),sha)
            self.assertEqual(self.git('diff','--name-only','main',sha),label)
            self.git('merge','--no-edit',sha)
        self.git('push','origin','dev')
        self.assertNotEqual(self.git('rev-parse','origin/main'),self.git('rev-parse','origin/dev'))
        self.assertEqual(self.git('rev-parse','main'),self.git('rev-parse','origin/main'))
        self.assertEqual(self.git('rev-parse','dev'),self.git('ls-remote','origin','refs/heads/dev').split()[0])
        for label, sha in zip(labels, commits):
            self.git('merge-base','--is-ancestor',sha,'origin/dev')
            if label == '2.B':
                with (trees / label / label).open():
                    blocked = self.call('project','cleanup',label,'--apply',cwd=self.repo,fail=True)
                    self.assertIn('processus', blocked)
            self.assertIn(label+' CANDIDAT',self.call('project','cleanup',label,cwd=self.repo))
            self.assertEqual(self.git('rev-parse','worker/'+label),sha)
            self.call('project','cleanup',label,'--apply',cwd=self.repo)
            self.assertFalse((trees / label).exists())
            self.assertFalse(self.git('branch','--list','worker/'+label))
        refs = {row.split()[1] for row in self.git('ls-remote','--heads','origin').splitlines()}
        self.assertEqual(refs, {'refs/heads/main','refs/heads/dev'})

    def test_conflict_stays_on_dev(self):
        self.init_repo()
        self.call('project','split','1.A','1.B',cwd=self.repo)
        for label in ('1.A','1.B'):
            tree = self.base / '.worktrees/demo' / label
            (tree / 'shared').write_text(label)
            self.git('add','shared',cwd=tree)
            self.git('commit','-m',label,cwd=tree)
        self.git('merge','--no-edit','worker/1.A')
        self.call('git','merge','--no-edit','worker/1.B',cwd=self.repo,fail=True)
        self.assertIn('shared',self.git('diff','--name-only','--diff-filter=U'))
        self.call('project','split','2.A',cwd=self.repo,fail=True)
        (self.repo/'shared').write_text('1.A and 1.B')
        self.git('add','shared')
        self.git('commit','-m','Reconcile both missions')
        self.git('push','origin','dev')
        self.assertEqual(self.git('show','origin/dev:shared'),'1.A and 1.B')
        self.assertEqual(self.git('rev-parse','main'),self.git('rev-parse','origin/main'))

    def test_split_rejects(self):
        self.init_repo()
        for bad in [('1.A','1.A'),('1.A','2.x'),('../test',)]:
            self.call('project','split',*bad,cwd=self.repo,fail=True)
        self.assertFalse((self.base / '.worktrees').exists())
        self.git('switch','main')
        self.call('project','split','1.A',cwd=self.repo,fail=True)
        self.git('switch','dev')
        (self.repo / 'unrelated').write_text('preserve')
        self.call('project','split','1.A',cwd=self.repo,fail=True)
        self.assertEqual((self.repo / 'unrelated').read_text(),'preserve')

    def reports_setup(self):
        self.init_repo()
        (self.repo / 'docs/temp').mkdir(parents=True)
        (self.repo / '.git/info/exclude').write_text(
            '/docs/temp/[0-9]*.[A-Z].md\n/data/research/[0-9]*.[A-Z]/READY.json\n')
        (self.repo/'prototype.py').write_text('pass')

    def report(self, *args, fail=False):
        return self.call('project','report',*args,cwd=self.repo,fail=fail)

    def publish(self, mission):
        path = self.repo / 'docs/temp' / (mission + '.md')
        path.write_text('Texte de ' + mission)
        self.report('ready',mission,'--recommend','option A','--prototype','prototype.py')
        lines = self.report('show',mission).splitlines()
        self.assertEqual(lines[1],path.read_text())
        data = json.loads(lines[0])
        self.assertEqual(data['prototypes'],['prototype.py'])
        return mission + '=' + data['sha256']

    def test_scoped_cleanup(self):
        self.reports_setup()
        a,b = self.publish('3.A'),self.publish('3.B')
        later = self.publish('4.A')
        note = self.repo / 'docs/temp/personal.md'
        note.write_text('keep')
        self.report('ready','3.A','--recommend','overwrite',fail=True)
        self.report('close','3','--read',a,'--read',later,fail=True)
        self.report('close','3','--read',a,'--read','3.B=wrong',fail=True)
        self.assertTrue(self.report('show','3.A'))
        self.report('close','3','--read',a)
        self.assertFalse((self.repo/'docs/temp/3.A.md').exists())
        self.assertFalse((self.repo/'data/research/3.A/READY.json').exists())
        self.assertTrue(self.report('show','3.B'))
        self.assertTrue(self.report('show','4.A'))
        self.assertEqual(note.read_text(),'keep')
        self.assertTrue((self.repo/'prototype.py').exists())
        self.report('close','3','--read',b)

    def test_changed_and_tracked_report(self):
        self.reports_setup()
        ack = self.publish('2.A')
        path = self.repo/'docs/temp/2.A.md'
        path.write_text('modified')
        self.report('show','2.A',fail=True)
        self.report('close','2','--read',ack,fail=True)
        self.assertEqual(path.read_text(),'modified')
        path.write_text('Texte de 2.A')
        self.git('add','-f','docs/temp/2.A.md')
        self.report('close','2','--read',ack,fail=True)
        self.assertTrue(path.exists())

    def test_report_links_and_exclusions(self):
        self.reports_setup()
        path = self.repo / 'docs/temp/1.A.md'
        path.symlink_to(self.repo / 'prototype.py')
        self.report('ready','1.A','--recommend','x',fail=True)
        path.unlink()
        path.write_text('draft')
        (self.repo/'.git/info/exclude').write_text('')
        self.report('ready','1.A','--recommend','x',fail=True)
        self.report('show','../1.A',fail=True)
        self.assertFalse((self.repo/'data/research/1.A/READY.json').exists())

    def test_alert_filter(self):
        self.assertEqual(parse('secret\nPP {}\n[CONSENT]'), ('CONSENT', {}))
        self.assertIsNone(parse('PP {}\n[DONE] no'))
        self.assertIsNone(parse('[DONE]'))

    def test_tmux_argv(self):
        tool = self.bin / 'tmux'
        tool.write_text("""#!/usr/bin/env python3
from pathlib import Path
import sys, json
home = Path.home()
if 'has-session' in sys.argv:
    sys.exit(0 if (home / 'live').exists() else 1)
(home / 'argv').write_text(json.dumps(sys.argv[1:]))
""")
        tool.chmod(0o700)
        for engine in ('codex', 'claude'):
            (self.bin / engine).symlink_to('/bin/false')
        def args(*cmd):
            self.call('project', *cmd)
            return json.loads((self.home / 'argv').read_text())
        new = args('new','demo')
        ui = settings().get('tmux', {})
        opts = ['set-option', '-g', 'mouse', 'on' if ui.get('mouse', True) else 'off', ';',
                'set-option', '-g', 'status', 'on' if ui.get('status', False) else 'off', ';']
        self.assertEqual(new[:new.index('new-session')], ['-L','project-pilot','start-server',';',*opts])
        self.assertNotIn('--yolo', new)
        self.assertIn('workspace-write', new)
        self.assertIn('on-request', new)
        self.assertIn('new-session',new)
        self.assertEqual(new[-1],'$project-init')
        self.assertEqual(new[new.index('-c')+1],str(self.repo))
        (self.home/'live').touch()
        self.assertEqual(args('open','demo'),['-L','project-pilot',*opts,'attach-session','-t','=p-demo'])
        (self.home/'live').unlink()
        self.assertIn('--last',args('open','demo'))
        self.assertIn('/project-init',args('new','other','--engine','claude'))
        self.assertIn('--continue',args('open','other'))
        self.assertEqual(args('start','demo')[-1],'$orchestrator')

        local = self.home / '.config/project-pilot/config.toml'
        local.parent.mkdir(parents=True, exist_ok=True)
        local.write_text('codex.yolo = true\n')
        for action, name in [('new','alpha'), ('start','demo'), ('open','demo')]:
            with self.subTest(action=action):
                launch = args(action, name)
                self.assertEqual(launch.count('--yolo'), 1)
                for flag in ('--sandbox', '--ask-for-approval', '--add-dir'):
                    self.assertNotIn(flag, launch)
                if action == 'open':
                    self.assertIn('--last', launch)
                else:
                    self.assertEqual(launch[-1], '$project-init' if action == 'new' else '$orchestrator')
        self.assertNotIn('--yolo', args('open','other'))
        (self.home/'live').touch()
        self.assertEqual(args('open','demo')[-3:], ['attach-session','-t','=p-demo'])
        (self.home/'live').unlink()
        local.write_text('codex.yolo = false\n')
        self.assertIn('workspace-write', args('open','demo'))
        local.write_text('codex.yolo = "false"\n')
        self.call('project','start','demo',fail=True)

    @unittest.skipUnless(shutil.which('tmux') and shutil.which('script'), 'tmux + script')
    def test_real_tmux(self):
        try:
            socket.socket(socket.AF_UNIX).close()
        except PermissionError:
            self.skipTest("Sockets Unix interdits par l’hôte")
        # Pseudo-terminal et tmux réels, CLI simulés pour éviter tout appel facturé.
        fake = """#!/bin/sh
printf '%s %s\\n' "$PWD" "$*" | tr '\\n' ' ' >> "$HOME/calls"
echo >> "$HOME/calls"
sleep 0.1
tmux detach-client -s "$(tmux display-message -p '#S')"
exec sleep 30
"""
        for cli in ['codex','claude']:
            (self.bin / cli).write_text(fake)
            (self.bin / cli).chmod(0o700)
        def tmux(*args):
            return self.call('tmux','-L','project-pilot',*args)
        def launch(args):
            self.call('script','-qec','project '+args,'/dev/null')
        def cleanup():
            sp.run(['tmux','-L','project-pilot','kill-server'],env=self.env,capture_output=True)
        self.addCleanup(cleanup)
        launch('new demo')
        for key, default in [('mouse', True), ('status', False)]:
            enabled = settings().get('tmux', {}).get(key, default)
            self.assertEqual(tmux('show-options','-gv',key), 'on' if enabled else 'off')
        launch('new other --engine claude')
        self.assertIn('demo ● active',self.call('project','list'))
        self.assertIn('other ● active',self.call('project','list'))
        self.call('project','new','demo',fail=True)
        pid = tmux('display-message','-p','-t','p-demo','#{pane_pid}')
        proc = sp.Popen(['script','-qec','project open demo','/dev/null'],env=self.env,
                        stdin=sp.PIPE,stdout=sp.DEVNULL,stderr=sp.DEVNULL)
        try:
            for _ in range(100):
                if tmux('list-clients','-t','p-demo'):
                    break
                time.sleep(.04)
            else:
                self.fail('La reconnexion a échoué')
            self.assertEqual(pid,tmux('display-message','-p','-t','p-demo','#{pane_pid}'))
            tmux('detach-client','-s','p-demo')
            self.assertEqual(proc.wait(timeout=4),0)
        finally:
            proc.stdin.close()
            if proc.poll() is None:
                proc.kill()
                proc.wait()
        self.call('project','off','dem',fail=True)
        self.call('project','off','../demo',fail=True)
        self.assertIn('demo ● active',self.call('project','list'))
        self.call('project','off','demo')
        self.assertEqual(self.call('project','list'), 'demo ○ inactive\nother ● active')
        self.assertIn('inactive',self.call('project','off','demo'))
        launch('open demo')
        calls=(self.home / 'calls').read_text().splitlines()
        self.assertIn('$project-init',calls[0])
        self.assertIn('/project-init',calls[1])
        self.assertIn('resume --last',calls[-1])
