"""Limites Codex communes au lanceur et au serveur Remote (CLI 0.180)."""
import os
from pathlib import Path
import re
import sys
import tempfile
import tomllib

LIMIT = 20
KEY = 'max_concurrent_threads_per_session'
ALIAS = 'max_threads'
DEPTH = 'max_depth'


def _replace(source, table, key, value, *, old=None):
    """N'accepter le texte proposé que si tomllib confirme exactement le delta."""
    expected = tomllib.loads(source)
    target = expected
    for part in table:
        target = target.setdefault(part, {})
        if not isinstance(target, dict):
            raise ValueError(f'Table Codex invalide : {part}')
    old = old or key
    existing = old in target
    if existing:
        if type(target[old]) is not int:
            raise ValueError(f'Entier Codex requis : {old}')
        if old == key and target[old] == value:
            return source
        del target[old]
    target[key] = value

    def candidates():
        if existing:
            # Accepter les formes usuelles en section et en notation pointée.
            pattern = (rf"""(?m)^([ \t]*(?:[\w"'-]+[ \t]*\.[ \t]*)*)"""
                       rf"""["']?{old}["']?[ \t]*=[ \t]*[+-]?[0-9_]+""")
            for m in re.finditer(pattern, source):
                yield source[:m.start()] + m[1] + f'{key} = {value}' + source[m.end():]
        else:
            line = f'{key} = {value}\n'
            yield 'agents.' + line + source
            for m in re.finditer(r'''(?m)^[ \t]*\[[ \t]*["']?agents["']?[ \t]*\][ \t]*(?:#.*)?(?=\r?$)''', source):
                yield source[:m.end()] + '\n' + line.rstrip() + source[m.end():]
    for proposal in candidates():
        try:
            if tomllib.loads(proposal) == expected:
                return proposal
        except tomllib.TOMLDecodeError:
            continue
    raise ValueError(f'Forme TOML ambiguë, configuration préservée. Vérifier {key}.')


def _v2(cfg):
    features = cfg.get('features', {})
    if not isinstance(features, dict):
        raise ValueError('Table features Codex invalide.')
    return features.get('multi_agent_v2')


def configured(source):
    cfg = tomllib.loads(source)
    agents = cfg.get('agents', {})
    if not isinstance(agents, dict) or (KEY in agents and ALIAS in agents):
        raise ValueError('Table agents invalide ou double définition max_threads et ' + KEY)
    source = _replace(source, ('agents',), KEY, LIMIT, old=ALIAS if ALIAS in agents else KEY)
    source = _replace(source, ('agents',), DEPTH, 1)
    # V2 compte la racine. Sans surcharge, Codex prend déjà agents + 1.
    v2 = _v2(cfg)
    if isinstance(v2, dict) and KEY in v2:
        source = _replace(source, ('features', 'multi_agent_v2'), KEY, LIMIT + 1)
    return source


def check_overrides(path, *, synced=False):
    if path.is_symlink() or path.parent.is_symlink():
        raise ValueError(f'Lien de configuration Codex à vérifier : {path}')
    if not path.exists():
        if synced:
            raise ValueError('Exécuter project sync pour installer les limites Codex.')
        return
    if not path.is_file():
        raise ValueError(f'Fichier de configuration Codex attendu : {path}')
    with path.open('rb') as stream:
        cfg = tomllib.load(stream)
    agents = cfg.get('agents', {})
    v2 = _v2(cfg)
    if synced and isinstance(agents, dict) and (KEY not in agents or DEPTH not in agents):
        raise ValueError('Exécuter project sync pour restaurer les limites Codex.')
    if (not isinstance(agents, dict) or ALIAS in agents or agents.get(KEY, LIMIT) != LIMIT
            or agents.get(DEPTH, 1) != 1
            or (isinstance(v2, dict) and v2.get(KEY, LIMIT + 1) != LIMIT + 1)):
        raise ValueError(f'Surcharge Codex incompatible, fichier préservé : {path}')


def check_project(folder):
    root = next((p for p in (folder, *folder.parents) if (p / '.git').exists()), folder)
    while True:
        check_overrides(folder / '.codex/config.toml')
        if folder == root:
            break
        folder = folder.parent


def sync(home):
    path = home / 'config.toml'
    if home.is_symlink() or path.is_symlink() or (path.exists() and not path.is_file()):
        raise ValueError(f'Chemin de configuration Codex à vérifier : {path}')
    for profile in sorted(home.glob('*.config.toml')):
        try:
            check_overrides(profile)
        except (OSError, ValueError) as err:
            print(f'Profil optionnel à vérifier : {profile} ({err})', file=sys.stderr)
    original = path.read_bytes() if path.exists() else None
    content = configured((original or b'').decode()).encode()
    if content == original:
        return
    home.mkdir(mode=0o700, parents=True, exist_ok=True)
    if original is not None:
        with tempfile.NamedTemporaryFile(dir=home, prefix='config.toml.pilot-', delete=False) as backup:
            backup.write(original)
        print(f'Sauvegarde Codex : {backup.name}')
    with tempfile.NamedTemporaryFile(dir=home, delete=False) as f:
        f.write(content)
    try:
        if path.is_symlink() or (path.read_bytes() if path.exists() else None) != original:
            raise ValueError(f'Configuration Codex modifiée en parallèle, arrêt : {path}')
        os.replace(f.name, path)
    finally:
        Path(f.name).unlink(missing_ok=True)
