#!/usr/bin/env python3
"""Recette facultative du TUI partagé avec fournisseur simulé, sans bot ni clé."""
from contextlib import closing
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import sqlite3
import subprocess as sp
import tempfile
import threading
import time
import tomllib
from unittest.mock import patch

from check_codex_agents import Handler, ROOT, check
from engines import command, NOTIFY


class Scenario:
    def __init__(self):
        self.errors = []
        self.classic = threading.Event()
        self.goal = threading.Event()
        self.prompt = next(line for line in (ROOT / 'docs/commandes.md').read_text().splitlines()
                           if line.startswith('/goal $autonomous-roadmap Lis '))

    def reply(self, meta, body):
        content = json.dumps(body['input'], ensure_ascii=False)
        text = 'OK'
        if '# Une conversation, un projet' in content:
            check('21 available concurrency slots' in content, 'Capacité du serveur incorrecte')
            if self.prompt in content:
                check('# Conduite autonome sur mandat' in content, 'Skill autonome absent')
                text = '**Projet terminé** — Terminé.'
                self.goal.set()
            else:
                check('# Conduite autonome sur mandat' not in content, 'Activation implicite')
                self.classic.set()
        return dict(type='message', id='m1', role='assistant',
                    content=[dict(type='output_text', text=text)])


def smoke(home, server):
    repo = home / 'projects/demo'
    repo.mkdir(parents=True)
    env = dict(HOME=str(home), CODEX_HOME=str(home / '.codex'), TMPDIR=str(home),
               PATH=os.environ['PATH'], TERM='xterm-256color', SHELL='/bin/sh', LANG='C.UTF-8',
               HTTP_PROXY='http://127.0.0.1:1', HTTPS_PROXY='http://127.0.0.1:1', NO_PROXY='127.0.0.1')
    local = home / '.config/project-pilot'
    local.mkdir(parents=True)
    (local / 'config.toml').write_text('[notifications]\nenabled=true\nbuttons=true\n')
    (local / 'telegram.json').write_text('{}')
    codex = home / '.codex'
    codex.mkdir()
    cfg = tomllib.loads((ROOT / 'config.toml').read_text())
    cfg['notifications'].update(enabled=True, buttons=True)
    (codex / 'config.toml').write_text(f"""
model_provider = "mock"
model = "{cfg['codex']['model']}"
notify = [{json.dumps(str(NOTIFY))}]
check_for_update_on_startup = false
[model_providers.mock]
name = "mock"
base_url = "http://127.0.0.1:{server.server_port}/v1"
wire_api = "responses"
[features]
plugins = false
multi_agent_v2 = true
enable_request_compression = false
[analytics]
enabled = false
[projects."{repo}"]
trust_level = "trusted"
""")
    tmux = ['tmux', '-S', str(home / 'tmux'), '-f', '/dev/null']

    def run(*args, required=True):
        return sp.run(args, cwd=repo, env=env, stdin=sp.DEVNULL, capture_output=True,
                      text=True, timeout=10, check=required).stdout

    # Vérifier que le serveur déjà démarré lit la configuration synchronisée.
    daemon = sp.Popen(['codex', 'app-server', '--listen', 'unix://'], cwd=repo, env=env,
                      stdin=sp.DEVNULL, stdout=sp.DEVNULL, stderr=sp.DEVNULL)
    try:
        for _ in range(100):
            if (codex / 'app-server-control/app-server-control.sock').is_socket():
                break
            time.sleep(.1)
        run(ROOT / 'project', 'sync')
        with patch.dict(os.environ, env, clear=True):
            argv = command(cfg, 'codex', 'demo', home / 'projects/.worktrees/demo', 'start')
        check('--remote' in argv and '--yolo' not in argv, 'Serveur partagé indisponible')
        run(*tmux, 'new-session', '-d', '-x', '155', '-y', '48', '-s', 'probe', *argv)
        check(server.probe.classic.wait(15), 'Initialisation classique absente')
        for _ in range(100):
            if '• OK' in run(*tmux, 'capture-pane', '-p'):
                break
            time.sleep(.1)
        run(*tmux, 'send-keys', '-l', server.probe.prompt)
        time.sleep(.6)
        run(*tmux, 'send-keys', 'Enter')
        check(server.probe.goal.wait(15), 'Commande /goal non reçue')
        db = home / '.local/share/project-pilot/alerts/telegram.sqlite3'
        for _ in range(100):
            if db.exists():
                with closing(sqlite3.connect(f'file:{db}?mode=ro', uri=True)) as conn:
                    events = conn.execute('SELECT project,kind,state FROM events').fetchall()
                if events:
                    check(events == [('demo', 'DONE', 'new')], 'Notification inattendue')
                    print('TUI partagé, 21 places, mode classique puis /goal, un DONE local')
                    return
            time.sleep(.1)
        raise RuntimeError('Notification absente, vérifier python3-websockets et le catalogue.')
    finally:
        run(*tmux, 'kill-server', required=False)
        daemon.terminate()
        daemon.wait(timeout=10)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp, ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server:
        server.probe = Scenario()
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            smoke(Path(tmp), server)
        finally:
            server.shutdown()
            if server.probe.errors:
                raise server.probe.errors[0]
