"""Seul l'orchestrateur appelle prepare depuis la racine du dépôt."""
from pathlib import Path
import re
import subprocess as sp


def git(*args):
    return sp.check_output(['git', *args], text=True).strip()


def prepare(root, missions):
    repo = Path.cwd()
    if repo.parent != root or Path(git('rev-parse', '--show-toplevel')) != repo:
        raise ValueError('Exécuter project split à la racine du projet.')
    if git('branch', '--show-current') != 'dev' or git('status', '--porcelain'):
        raise ValueError('Une branche dev propre est nécessaire. Préserver les travaux en cours.')
    base = git('rev-parse', 'HEAD')
    if len(set(missions)) != len(missions):
        raise ValueError('Mission en double.')
    targets = []
    for mission in missions:
        if not re.fullmatch(r'[1-9][0-9]*\.[A-Z]', mission):
            raise ValueError('Format attendu : 3.A 3.B')
        branch = 'worker/' + mission
        path = root / '.worktrees' / repo.name / mission
        if path.resolve() != path or path.exists() or git('branch', '--list', branch):
            raise ValueError(f'{mission} existe déjà. Vérifier avant toute reprise.')
        targets.append((branch, path))
    for branch, path in targets:
        git('worktree', 'add', '-b', branch, str(path), base)
        print(branch, path, base)
