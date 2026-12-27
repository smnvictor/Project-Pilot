"""Entretien du compte utilisateur. Pas de sudo ni d'accès au socket Docker."""
from contextlib import nullcontext
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import time

import cleanup
from engines import notifications


def options(cfg):
    opts = cfg['maintenance']
    for key, limit in [('ttl_days', 3650), ('disk_alert_percent', 100)]:
        if type(opts[key]) != int or not 1 <= opts[key] <= limit:
            raise ValueError(f'maintenance.{key} hors limites')
    for key in ('disk_alert', 'monthly_caches'):
        if type(opts[key]) != bool:
            raise ValueError(f'maintenance.{key} doit être booléen')
    return opts


def disk(root, cfg, opts, apply):
    usage = shutil.disk_usage(root)
    percent = 100 * usage.used / (usage.used + usage.free)
    print(f'Disque des projets occupé à {percent:.1f} %')
    pending = cleanup.STATE/'disk-alert'
    threshold = opts['disk_alert_percent']
    if not apply or not opts['disk_alert']:
        return
    cleanup.private(cleanup.STATE)
    if percent < threshold:
        if percent < threshold - min(5, threshold / 2):
            pending.unlink(missing_ok=True)
        return
    if pending.exists() or not notifications(cfg):
        return
    # Une seule alerte au propriétaire. Aucun envoi de chemin ni de contenu privé.
    from alerts import telegram
    try:
        bot = telegram.Bot(**telegram.private(telegram.location()))
        bot.call('sendMessage', chat_id=bot.chat,
                 text=f'Project Pilot · Disque à {percent:.0f} % (seuil {threshold} %)')
    except Exception:
        raise RuntimeError('Alerte disque indisponible') from None
    cleanup.write_json(pending, threshold)


def monthly(apply):
    home = Path.home()
    # Sans shell, sans charger le projet actif et sans installer de gestionnaire.
    for name, folder, cmd in [
        ('pip', home/'.cache/pip', [sys.executable, '-I', '-m', 'pip', '--isolated', 'cache', 'purge']),
        ('npm', home/'.npm', ['npm', 'cache', 'verify', '--ignore-scripts']),
    ]:
        if not folder.is_dir():
            continue
        cleanup.owned(folder)
        reason = cleanup.in_use(folder)
        if reason:
            print(name, 'cache conservé —', reason)
            continue
        if not apply:
            print(name, 'entretien prévu')
            continue
        if name == 'pip':
            if sp.run([*cmd[:4], '--version'], cwd=home, stdout=sp.DEVNULL,
                      stderr=sp.DEVNULL, timeout=30).returncode:
                print('pip absent, cache conservé')
                continue
            args = [*cmd, '--cache-dir', str(folder)]
        else:
            if not shutil.which('npm'):
                print('npm absent, cache conservé')
                continue
            args = [*cmd, '--cache', str(folder)]
        sp.run(args, cwd=home, check=True, timeout=300, stdout=sp.DEVNULL, stderr=sp.DEVNULL)
        print(name, 'entretien terminé')


def sweep(root, cutoff, apply):
    trees = root/'.worktrees'
    if not trees.exists():
        return True
    cleanup.owned(trees)
    success = True
    for folder in sorted(trees.iterdir()):
        if not re.fullmatch(cleanup.NAME, folder.name):
            continue
        repo = root/folder.name
        try:
            cleanup.owned(folder)
            names = list(folder.iterdir())
            scratch = folder/'.scratch'
            if scratch.exists():
                cleanup.owned(scratch)
                names.extend(scratch.iterdir())
            phases = {p.name.split('.')[0] for p in names if re.fullmatch(cleanup.MISSION, p.name)}
            if phases:
                print(folder.name)
            for number in sorted(phases, key=int):
                if not cleanup.phase(root, repo, number, apply, cutoff):
                    success = False
        except cleanup.ERRORS:
            print(folder.name, 'contrôle impossible, conserver')
            success = False
    return success


def run(root, cfg, apply=False, caches=False):
    opts = options(cfg)
    if os.getuid() == 0:
        raise ValueError('Utiliser le compte Project Pilot sans privilèges.')
    with cleanup.lock(root) if apply else nullcontext():
        if caches:
            if opts['monthly_caches']:
                monthly(apply)
            return
        ok = sweep(root, time.time() - opts['ttl_days'] * 86400, apply)
        disk(root, cfg, opts, apply)
        if not ok and apply:
            sys.exit('Contrôles incomplets. Consulter le journal utilisateur.')
