"""Adaptateurs interactifs. Le modèle et l'effort sont définis dans config.toml."""
import json
import os
import socket
from pathlib import Path
import shlex
import tomllib

from codex_config import LIMIT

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
            personal = tomllib.load(stream)
        maintenance = personal.get('maintenance', {})
        if not isinstance(maintenance, dict):
            raise SystemExit('Section maintenance invalide.')
        cfg.setdefault('maintenance', {}).update(maintenance)
        codex = personal.get('codex', {})
        alerts = personal.get('notifications', {})
        if isinstance(alerts, dict) and isinstance(cfg.get('notifications'), dict):
            cfg['notifications'].update(alerts)
        else:
            cfg['notifications'] = {}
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
    if engine == 'codex':
        args = ['codex']
        if mode == 'open':
            args += ['resume', '--last']
        args += ['--model', model, '-c', 'model_reasoning_effort=' + json.dumps(effort)]
        # Le daemon relit la couche utilisateur installée par sync. Les flags
        # agents seuls ne sont pas transmis par tous les clients distants.
        args += ['-c', f'agents.max_concurrent_threads_per_session={LIMIT}',
                 '-c', 'agents.max_depth=1']
        shared = notifications(cfg).get('buttons') is True and daemon_available()
        if shared:
            args += ['--remote', 'unix://', '--cd', str(trees.parent.parent / name)]
        if p.get('yolo') is True:
            args.append('--yolo')
        else:
            args += ['--sandbox', 'workspace-write', '--ask-for-approval', 'on-request']
            # --remote refuse --add-dir. Ne jamais élargir les permissions pour le contourner.
            if not shared:
                args += ['--add-dir', str(trees)]
        # notify est commun à la CLI et à Remote, dans la configuration utilisateur.
        if mode != 'open':
            args.append('$' + skill)
        return args
    if engine != 'claude':
        raise ValueError('Moteur inconnu')
    role = dict(description='Mission bornée déléguée par l’orchestrateur.', prompt=worker(),
                model=p['worker_model'], effort=p['worker_effort'])
    args = ['claude', '--add-dir', str(trees), '--model', model, '--effort', effort,
            '--agents', json.dumps({'worker': role}, ensure_ascii=False)]
    if notifications(cfg):
        alert = [str(NOTIFY), 'claude', name]
        hook = {'type': 'command', 'command': shlex.join(alert), 'timeout': 10}
        args += ['--settings', json.dumps({'hooks': {'Stop': [{'hooks': [hook]}]}})]
    return args + (['--continue'] if mode == 'open' else ['/' + skill])


def notifications(cfg):
    options = cfg.get('notifications')
    if (isinstance(options, dict) and options.get('enabled') is True
            and options.get('provider') == 'telegram'
            and type(options.get('expiry_minutes')) is int
            and 1 <= options['expiry_minutes'] <= 1440
            and type(options.get('retention_days')) is int
            and 1 <= options['retention_days'] <= 90):
        return options
    return {}


def daemon_available():
    if not (Path.home() / '.config/project-pilot/telegram.json').is_file():
        return False
    home = Path(os.getenv('CODEX_HOME', Path.home() / '.codex'))
    try:
        with socket.socket(socket.AF_UNIX) as probe:
            probe.settimeout(0.3)
            probe.connect(str(home / 'app-server-control/app-server-control.sock'))
        return True
    except OSError:
        return False
