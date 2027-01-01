#!/usr/bin/env python3
"""Sonde facultative Codex V2. Vrais threads, réponses HTTP locales prédéterminées.

Aucune clé, aucun appel de modèle, aucun outil autre que spawn_agent et list_agents.
La sonde joue l'orchestrateur, y compris la remise en file de la mission refusée.
"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import tomllib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engines import codex_worker, command, worker


def check(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def spawn(index):
    return 'spawn_agent', dict(agent_type='worker', task_name=f'w{index}',
                               message='OK', fork_turns='none')


def wait_completed(names):
    for _ in range(50):
        output = yield 'list_agents', {}
        states = {a['agent_name']: a['agent_status'] for a in json.loads(output)['agents']}
        if all(states.get(name) == {'completed': 'OK'} for name in names):
            return
        time.sleep(0.05)
    raise RuntimeError(f'Agents non terminés : {states}')


class Probe:
    def __init__(self, limit):
        self.limit = limit
        self.condition = threading.Condition()
        self.started = {}
        self.role = worker().splitlines()[0]
        self.first = threading.Event()
        self.others = threading.Event()
        self.steps = self.scenario()
        self.counter = 0
        self.done = False
        self.errors = []

    def barrier(self, count):
        with self.condition:
            ok = self.condition.wait_for(lambda: len(self.started) >= count, timeout=15)
            check(ok and set(self.started) == {f'/root/w{i}' for i in range(1, count + 1)},
                  f'{count} missions attendues, reçues : {self.started}')

    def scenario(self):
        for i in range(1, self.limit + 1):
            result = yield spawn(i)
            check(json.loads(result)['task_name'] == f'/root/w{i}', result)
            if i in (4, self.limit):
                self.barrier(i)
                print(f'{i} workers simultanés, réponses encore suspendues')
        pending = self.limit + 1
        result = yield spawn(pending)
        check('agent thread limit reached' in result, result)
        print(f'Mission {pending} refusée par Codex et mise en attente par la sonde')
        self.first.set()
        yield from wait_completed(['/root/w1'])
        result = yield spawn(pending)
        check(json.loads(result)['task_name'] == f'/root/w{pending}', result)
        self.barrier(pending)
        self.others.set()
        yield from wait_completed([f'/root/w{i}' for i in range(2, pending + 1)])
        self.done = True
        print(f'Mission {pending} réaffectée après libération, toutes terminées')

    def reply(self, meta, body):
        name = meta['agent_name']
        if name != '/root':
            check(meta.get('subagent_kind') == 'thread_spawn'
                  and meta.get('parent_thread_id') == meta['session_id'],
                  f'Origine inattendue pour {name}')
            check(self.role in json.dumps(body, ensure_ascii=False), f'Profil absent pour {name}')
            with self.condition:
                check(name not in self.started, f'Requête en double : {name}')
                check(meta['thread_id'] not in self.started.values(), 'Fil réutilisé')
                self.started[name] = meta['thread_id']
                self.condition.notify_all()
            gate = self.first if name == '/root/w1' else self.others
            check(gate.wait(timeout=45), f'Attente expirée : {name}')
        elif not self.done:
            output = None
            if self.counter:
                output = next(i['output'] for i in reversed(body['input'])
                              if i.get('call_id') == f'c{self.counter}'
                              and i['type'] == 'function_call_output')
            else:
                check(f'{self.limit + 1} available concurrency slots' in json.dumps(body),
                      'Nombre de places annoncé inattendu')
            try:
                tool, arguments = self.steps.send(output)
            except StopIteration:
                check(self.done, 'Scénario interrompu')
            else:
                self.counter += 1
                return dict(type='function_call', namespace='collaboration', name=tool,
                            call_id=f'c{self.counter}', arguments=json.dumps(arguments))
        return dict(type='message', id='m1', role='assistant',
                    content=[dict(type='output_text', text='OK')])


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        probe = self.server.probe
        try:
            check(self.path == '/v1/responses', self.path)
            meta = json.loads(self.headers['x-codex-turn-metadata'])
            body = json.loads(self.rfile.read(int(self.headers['content-length'])))
            item = probe.reply(meta, body)
        except Exception as error:
            probe.errors.append(error)
            self.send_error(400)
            return
        events = [dict(type='response.created', response=dict(id='r1')),
                  dict(type='response.output_item.done', item=item),
                  dict(type='response.completed', response=dict(id='r1', status='completed'))]
        self.send_response(200)
        self.send_header('Content-type', 'text/event-stream')
        self.end_headers()
        for event in events:
            self.wfile.write(('data: ' + json.dumps(event) + '\n\n').encode())


def run(cfg, limit, overrides):
    probe = Probe(limit)
    with tempfile.TemporaryDirectory() as tmp, ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server:
        home = Path(tmp)
        (home / 'agents').mkdir()
        (home / 'agents/worker.toml').write_text(codex_worker(cfg['codex']))
        (home / 'config.toml').write_text(f"""
model_provider = "mock"
model = "{cfg['codex']['model']}"
[model_providers.mock]
name = "mock"
base_url = "http://127.0.0.1:{server.server_port}/v1"
wire_api = "responses"
[features]
multi_agent_v2 = true
plugins = false
enable_request_compression = false
[analytics]
enabled = false
""")
        (home / 'tmp').mkdir()
        env = dict(HOME=tmp, CODEX_HOME=tmp, TMPDIR=str(home / 'tmp'), PATH=os.environ['PATH'],
                   HTTP_PROXY='http://127.0.0.1:1', HTTPS_PROXY='http://127.0.0.1:1',
                   NO_PROXY='127.0.0.1')
        server.probe = probe
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            result = subprocess.run(
                ['codex', 'exec', '--skip-git-repo-check', '--ephemeral', '--sandbox',
                 'read-only', '--json', *overrides, 'Probe'],
                cwd=tmp, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                text=True, timeout=60)
        finally:
            probe.first.set()
            probe.others.set()
            server.shutdown()
        if probe.errors:
            raise probe.errors[0]
        check(result.returncode == 0 and probe.done, result.stderr)
        events = [json.loads(line) for line in result.stdout.splitlines()]
        check(events[-1]['type'] == 'turn.completed', 'Tour Codex incomplet')


def main():
    cfg = tomllib.loads((ROOT / 'config.toml').read_text())
    run(cfg, 3, [])
    args = command(cfg, 'codex', 'probe', ROOT / '.worktrees/probe', 'start')
    overrides = []
    for key, value in zip(args, args[1:]):
        if key == '-c' and value.startswith(('agents.', 'features.multi_agent_v2.')):
            overrides += [key, value]
    check('agents.max_concurrent_threads_per_session=20' in overrides,
          'Plafond 20 absent du lancement Codex')
    run(cfg, 20, overrides)


if __name__ == '__main__':
    main()
