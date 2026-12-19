"""Adaptateurs interactifs. Le modèle et l'effort sont définis dans config.toml."""
import json
from pathlib import Path
import shlex
import tomllib

ROOT = Path(__file__).resolve().parent
NOTIFY = ROOT / 'scripts/notify.py'


def settings():
    with (ROOT / 'config.toml').open('rb') as stream:
        cfg = tomllib.load(stream)
    # Une mise à jour du dépôt ne doit pas activer l'accès complet.
    local = Path.home() / '.config/project-pilot/config.toml'
    yolo = False
    if local.is_file():
        with local.open('rb') as stream:
            codex = tomllib.load(stream).get('codex', {})
        if not isinstance(codex, dict) or type(codex.get('yolo', False)) is not bool:
            raise SystemExit(f'{local} : codex.yolo doit valoir true ou false')
        yolo = codex.get('yolo', False)
    cfg['codex']['yolo'] = yolo
    return cfg


def worker():
    return ((ROOT / 'agents/worker.md').read_text().strip() + '\n\n' +
            (ROOT / 'workflow/rules.md').read_text().split('## Communication')[0].strip())


def codex_worker(profile):
    fields = dict(name='worker', description='Mission bornée confiée par l’orchestrateur.',
                  model=profile['worker_model'], model_reasoning_effort=profile['worker_effort'],
                  developer_instructions=worker())
    return ''.join(f'{key} = {json.dumps(value, ensure_ascii=False)}\n'
                   for key, value in fields.items())


def command(cfg, engine, name, trees, mode):
    p = cfg[engine]
    skill = 'project-init' if mode == 'new' else 'orchestrator'
    model, effort = p['model'], p['effort']
    alert = [str(NOTIFY), name]
    if engine == 'codex':
        args = ['codex']
        if mode == 'open':
            args += ['resume', '--last']
        args += ['--model', model, '-c', 'model_reasoning_effort=' + json.dumps(effort)]
        if p.get('yolo') is True:
            args.append('--yolo')
        else:
            args += ['--sandbox', 'workspace-write', '--ask-for-approval', 'on-request',
                     '--add-dir', str(trees)]
        if cfg['notifications']:
            args += ['-c', 'notify=' + json.dumps(alert)]
        if mode != 'open':
            args.append('$' + skill)
        return args
    if engine != 'claude':
        raise ValueError('Moteur inconnu')
    role = dict(description='Mission bornée déléguée par l’orchestrateur.', prompt=worker(),
                model=p['worker_model'], effort=p['worker_effort'])
    args = ['claude', '--add-dir', str(trees), '--model', model, '--effort', effort,
            '--agents', json.dumps({'worker': role}, ensure_ascii=False)]
    if cfg['notifications']:
        hook = {'type': 'command', 'command': shlex.join(alert), 'timeout': 10}
        args += ['--settings', json.dumps({'hooks': {'Stop': [{'hooks': [hook]}]}})]
    return args + (['--continue'] if mode == 'open' else ['/' + skill])
