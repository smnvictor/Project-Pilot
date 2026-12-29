"""Worktrees de mission et temporaires privés. Aucun balayage de /tmp."""
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import secrets
import subprocess as sp
import tempfile
import sys
from functools import lru_cache

NAME = r'[A-Za-z0-9][A-Za-z0-9_-]{0,62}'
MISSION = r'[1-9][0-9]*\.[A-Z]'
ERRORS = (OSError, sp.SubprocessError, ValueError, RuntimeError)
STATE = Path.home() / '.local/share/project-pilot/maintenance'


def git(repo, *args):
    if any(key in os.environ for key in ('GIT_DIR', 'GIT_COMMON_DIR', 'GIT_WORK_TREE', 'GIT_INDEX_FILE')):
        raise ValueError('Contexte Git externe refusé')
    return sp.check_output(
        ['git', '--no-optional-locks', '-C', repo, *args],
        stderr=sp.PIPE, text=True, timeout=30,
        env={**os.environ, 'GIT_TERMINAL_PROMPT': '0', 'GIT_NO_REPLACE_OBJECTS': '1',
             'GIT_SSH_COMMAND': 'ssh -o BatchMode=yes -o ConnectTimeout=10'}
    ).rstrip('\n')


def owned(path):
    if path.resolve() != path or not path.is_dir() or path.stat().st_uid != os.getuid():
        raise ValueError(f'Chemin ou propriétaire inattendu : {path}')


def private(path):
    if path.resolve() != path:
        raise ValueError('Chemin symbolique refusé')
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    owned(path)
    if path.stat().st_mode & 0o077:
        raise ValueError(f'Dossier privé requis : {path}')


@contextmanager
def lock(root):
    # Sérialise split et maintenance sans écrire dans le dépôt.
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)


def write_json(path, data):
    private(path.parent)
    with tempfile.NamedTemporaryFile('w', dir=path.parent, delete=False) as f:
        json.dump(data, f)
    os.replace(f.name, path)


def verify_repo(root, repo):
    owned(repo)
    if (repo.parent != root or not re.fullmatch(NAME, repo.name) or
            (repo/'.git').is_symlink() or not (repo/'.git').is_dir() or
            git(repo, 'rev-parse', '--show-toplevel') != str(repo)):
        raise ValueError('Exécuter depuis la racine du dépôt principal.')
    folder = root/'.worktrees'/repo.name
    if folder.resolve() != folder:
        raise ValueError('Racine de worktrees symbolique refusée.')
    return folder


def identity(path):
    s = path.stat()
    return [s.st_dev, s.st_ino]


def scratch_id(path):
    owned(path)
    marker = path/'.pilot-id'
    if marker.is_symlink() or not marker.is_file() or marker.stat().st_size != 32:
        raise ValueError('Marqueur manquant ou invalide')
    return [*identity(path), marker.read_text()]


def scratch(root, mission):
    """Le reçu est externe au répertoire que le worker peut remplir ou vider."""
    if not re.fullmatch(MISSION, mission):
        raise ValueError('Mission attendue au format 3.A')
    repo = Path.cwd()
    folder = verify_repo(root, repo)
    path = folder/'.scratch'/mission
    receipt = STATE/repo.name/(mission + '.tmp')
    with lock(root):
        private(path.parent)
        private(STATE)
        private(receipt.parent)
        if os.path.lexists(path):
            owned(path)
            if (not receipt.is_file() or receipt.is_symlink() or
                    json.loads(receipt.read_text()) != scratch_id(path)):
                raise ValueError('Dossier temporaire non enregistré, conservé.')
        else:
            private(path)
            (path/'.pilot-id').write_text(secrets.token_hex(16))
        write_json(receipt, scratch_id(path))
    print(path)


@lru_cache(maxsize=1)
def warn_protected():
    print('Visibilité partielle : certains processus protégés ne permettent pas '
          'de vérifier leurs fichiers ouverts.', file=sys.stderr)


def is_user_manager(proc):
    """Le gestionnaire lui-même, jamais ses services ni un simple homonyme."""
    if not proc.name.isdecimal() or int(proc.name) <= 0:
        return False
    try:
        if (proc/'comm').read_bytes().strip() != b'systemd':
            return False
        pid = sp.check_output(
            ['/usr/bin/systemctl', '--system', '--no-pager', 'show',
             '--property=MainPID', '--value', f'user@{os.getuid()}.service'],
            env={'LC_ALL': 'C', 'PATH': '/usr/bin:/bin'}, stdin=sp.DEVNULL,
            stderr=sp.DEVNULL, timeout=3,
        )
    except (OSError, sp.SubprocessError):
        return False
    return pid.strip() == proc.name.encode('ascii')


def process_activity(proc, tree):
    """Examiner les liens accessibles même si un autre lien est protégé."""
    uid = os.getuid()
    if proc.stat().st_uid != uid:
        return ''
    denied = False
    links = [proc/'cwd', proc/'exe']
    try:
        links.extend((proc/'fd').iterdir())
    except PermissionError:
        denied = True
    for link in links:
        try:
            if link.readlink().is_relative_to(tree):
                return 'utilisé par un processus'
        except FileNotFoundError:
            continue  # Descripteur fermé pendant la lecture.
        except PermissionError:
            denied = True
    if not denied:
        return ''
    # Linux peut attribuer les entrées privées d'un processus non dumpable
    # à un autre UID. Le gestionnaire utilisateur peut garder le même UID
    # malgré des liens illisibles. Vérifier son PID et conserver le contrôle
    # des arguments ci-dessous. Tout autre refus du même UID reste bloquant.
    if (proc/'fd').stat().st_uid == uid and not is_user_manager(proc):
        return 'activité non vérifiable'
    # Ne jamais journaliser les arguments. Une référence explicite suffit
    # à protéger le dossier même si les descripteurs sont inaccessibles.
    args = (proc/'cmdline').read_bytes()
    if not args or os.fsencode(tree) in args:
        return 'activité non vérifiable'
    warn_protected()
    return ''


def in_use(tree):
    for line in Path('/proc/self/mountinfo').read_text().splitlines():
        target = re.sub(r'\\([0-7]{3})', lambda m: chr(int(m[1], 8)), line.split()[4])
        if Path(target).is_relative_to(tree):
            return 'point de montage'
    unknown = False
    seen_self = False
    for proc in Path('/proc').iterdir():
        if not proc.name.isdecimal():
            continue
        seen_self |= proc.name == str(os.getpid())
        try:
            activity = process_activity(proc, tree)
        except (FileNotFoundError, ProcessLookupError):
            continue  # Processus terminé pendant le contrôle.
        except PermissionError:
            unknown = True
            continue
        if activity == 'utilisé par un processus':
            return activity
        if activity:
            unknown = True
    return 'activité non vérifiable' if unknown or not seen_self else ''


class Keep(ValueError):
    # Seuls les motifs fixes de cette classe sont repris dans le journal.
    pass


def sensitive(p):
    return (any(part.lower() in ('private', 'secrets', '.ssh', '.git', '.npmrc', '.netrc')
                or part.lower().startswith('.env') for part in p.parts)
            or p.suffix.lower() in ('.pem', '.key', '.parquet', '.sqlite', '.sqlite3', '.db', '.duckdb'))


def generated(name):
    """Ensembles reproductibles connus. Ni .cache générique ni données privées."""
    p = Path(name)
    if sensitive(p):
        return False
    if name.endswith('/'):
        return False  # Dépôt imbriqué ou répertoire opaque.
    return (p.parts[0] in ('.venv', 'node_modules', '.pytest_cache', '.mypy_cache',
                            '.ruff_cache', '.next') or
            name.startswith(('apps/web/node_modules/', 'apps/web/.next/')) or
            name == 'apps/web/tsconfig.tsbuildinfo' or
            ('__pycache__' in p.parts and p.suffix == '.pyc') or
            (len(p.parts) == 2 and p.parts[0].endswith('.egg-info') and
             p.name in ('PKG-INFO', 'SOURCES.txt', 'requires.txt', 'entry_points.txt',
                        'dependency_links.txt', 'top_level.txt')))


def reason(repo, tree):
    owned(tree)
    if (git(tree, 'rev-parse', '--show-toplevel') != str(tree) or
            git(tree, 'rev-parse', '--path-format=absolute', '--git-common-dir') != str(repo/'.git') or
            git(tree, 'symbolic-ref', '-q', 'HEAD') != 'refs/heads/worker/' + tree.name):
        return 'dépôt ou branche inattendus'
    admin = Path(git(tree, 'rev-parse', '--absolute-git-dir'))
    if (admin/'locked').exists():
        return 'verrouillé'
    active = in_use(tree)
    if active and active != 'utilisé par un processus':
        return active
    if git(tree, 'status', '--porcelain', '-z', '-uall', '--ignore-submodules=none'):
        return 'modifications locales'
    files = git(tree, 'ls-files', '-v', '--stage', '-z')
    if any(row and (row[0] != 'H' or row.startswith('H 160000')) for row in files.split('\0')):
        return 'index spécial ou sous-module'
    for ref in ('refs/heads/dev', 'refs/remotes/origin/dev'):
        if git(tree, 'rev-list', '--max-count=1', 'HEAD', '--not', ref):
            return 'non intégré dans ' + ref
    ignored = git(tree, 'ls-files', '-o', '-i', '--exclude-standard', '-z')
    if any(not generated(f) for f in ignored.split('\0') if f):
        return 'fichiers ignorés à vérifier'
    return active


def remote_dev(repo):
    try:
        ref = git(repo, 'ls-remote', '--exit-code', 'origin', 'refs/heads/dev').split()
    except sp.SubprocessError:
        raise Keep('vérification distante indisponible') from None
    if ref != [git(repo, 'rev-parse', 'refs/remotes/origin/dev'), 'refs/heads/dev']:
        raise Keep('référence origin/dev à actualiser')
    return ref[0]


def fingerprint(tree):
    owned(tree)
    return [*identity(tree), git(tree, 'rev-parse', 'HEAD')]


def eligible_age(path, cutoff, scratch=False):
    """Dernière modification de toute l'arborescence, sans suivre les liens."""
    def fail(error):
        raise error
    if cutoff is not None and path.lstat().st_mtime >= cutoff:
        return False
    for folder, dirs, files in os.walk(path, onerror=fail):
        for name in dirs + files:
            item = Path(folder)/name
            if scratch and sensitive(item.relative_to(path)):
                raise Keep('fichier à vérifier dans les temporaires')
            if cutoff is not None and item.lstat().st_mtime >= cutoff:
                return False
    return True


def clean_temp(tree, apply, cutoff, quiet=False):
    path = tree.parent/'.scratch'/tree.name
    receipt = STATE/tree.parent.name/(tree.name + '.tmp')
    if not os.path.lexists(path):
        return
    owned(path)
    if (receipt.resolve() != receipt or not receipt.is_file()
            or json.loads(receipt.read_text()) != scratch_id(path)):
        raise Keep('temporaires non enregistrés')
    blocker = in_use(path)
    if blocker:
        raise Keep(blocker)
    if cutoff is not None and receipt.stat().st_mtime >= cutoff:
        return
    if not eligible_age(path, cutoff, scratch=True):
        return
    if apply:
        if (os.path.lexists(tree) or in_use(path) or
                json.loads(receipt.read_text()) != scratch_id(path)):
            raise Keep('temporaires modifiés')
        shutil.rmtree(path)
        receipt.unlink()
    if not quiet:
        print(tree.name, 'temporaires retirés' if apply else 'temporaires candidats')


def phase(root, repo, number, apply=False, cutoff=None):
    """Un rattrapage ne peut retirer qu'un worktree déjà désigné à la clôture."""
    if re.fullmatch(MISSION, number):
        pattern = number
    elif re.fullmatch(r'[1-9][0-9]*', number):
        pattern = number + '.[A-Z]'
    else:
        raise ValueError('Phase ou mission attendue (3 ou 3.A).')
    folder = verify_repo(root, repo)
    if apply:
        if os.getuid() == 0:
            raise ValueError('Utiliser le compte du projet sans privilèges.')
        private(STATE)
    names = {p.name for p in folder.glob(pattern)}
    if (folder/'.scratch').is_dir() and not (folder/'.scratch').is_symlink():
        names.update(p.name for p in (folder/'.scratch').glob(pattern))
    if not apply:
        print('Simulation locale. Clôture et distant à confirmer.')
    success = True
    remote = None
    for mission in sorted(names):
        tree = folder/mission
        receipt = STATE/repo.name/(mission + '.closed')
        try:
            if os.path.lexists(tree):
                if cutoff is not None:
                    if receipt.resolve() != receipt or not receipt.is_file():
                        if tree.lstat().st_mtime < cutoff:
                            print(mission, 'CONSERVER — clôture non enregistrée')
                        continue
                    if receipt.stat().st_mtime >= cutoff:
                        continue
                stamp = fingerprint(tree)
                if cutoff is not None and json.loads(receipt.read_text()) != stamp:
                    raise Keep('mission modifiée')
                blocker = reason(repo, tree)
                if blocker:
                    if apply and cutoff is None and blocker == 'utilisé par un processus':
                        write_json(receipt, stamp)
                    print(mission, 'CONSERVER — ' + blocker)
                    success = False
                    continue
                if cutoff is not None and not eligible_age(tree, cutoff):
                    continue
                # Un worker peut encore avoir son répertoire temporaire ouvert.
                clean_temp(tree, False, cutoff, quiet=apply)
                if not apply:
                    print(mission, 'CANDIDAT')
                    continue
                if cutoff is None:
                    write_json(receipt, stamp)
                remote = remote or remote_dev(repo)
                if (git(tree, 'rev-list', '--max-count=1', 'HEAD', '--not', remote)
                        or reason(repo, tree) or fingerprint(tree) != stamp):
                    raise Keep('état modifié avant retrait')
                git(repo, 'worktree', 'remove', str(tree))
                receipt.unlink()
                # Ne retirer que la référence locale au SHA contrôlé, même en cas de course.
                ref = 'refs/heads/worker/' + mission
                try:
                    if 'branch ' + ref in git(repo, 'worktree', 'list', '--porcelain').splitlines():
                        raise Keep('worktree retiré, branche utilisée ailleurs')
                    git(repo, 'update-ref', '--no-deref', '-d', ref, stamp[-1])
                except sp.SubprocessError:
                    raise Keep('worktree retiré, branche locale à vérifier') from None
                print(mission, 'RETIRÉ')
            clean_temp(tree, apply, cutoff)
        except Keep as reason_text:
            success = False
            print(mission, 'CONSERVER —', reason_text)
        except ERRORS:
            success = False
            print(mission, 'CONSERVER — contrôle impossible ou retrait refusé')
    return success
