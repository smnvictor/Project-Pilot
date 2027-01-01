"""Reprise locale par mandat. Ce journal n'exécute ni n'autorise aucune action."""
import json
from pathlib import Path
import re

from cleanup import MISSION, git, lock, write_json
from codex_config import LIMIT

IDENTIFIER = r'[A-Za-z0-9][A-Za-z0-9._-]{0,79}'
TRANSITIONS = {
    'queued': {'running', 'blocked'},
    'running': {'returned', 'failed', 'blocked', 'verified'},
    'returned': {'failed', 'verified', 'blocked'},
    'blocked': {'queued'},
    'failed': {'queued'},
    'verified': {'failed'},
}


def arguments(subs):
    sub = subs.add_parser('checkpoint', allow_abbrev=False,
                          help='consulter ou actualiser la file locale de reprise')
    sub.add_argument('--run', help='identifiant stable du mandat')
    sub.add_argument('state', nargs='?', choices=TRANSITIONS)
    sub.add_argument('keys', nargs='*', metavar='ID')
    sub.add_argument('--note', help='plan, constat ou preuve, sans secret')
    sub.add_argument('--after', action='append', default=[], metavar='ID',
                     help='dépendance déjà enregistrée, à la création uniquement')
    sub.add_argument('--revision', type=int, help='version lue avant la transition')


def ready(items):
    return [key for key, item in items.items() if item['state'] == 'queued'
            and all(items[parent]['state'] == 'verified' for parent in item['after'])]


def active(items):
    # Les étapes et opérations Git ne réservent pas de place worker.
    return sum(bool(re.fullmatch(MISSION, k)) and v['state'] == 'running'
               for k, v in items.items())


def transition(items, args, head):
    if not args.keys or not (args.note or '').strip() or len(args.note) > 1024:
        raise ValueError('Identifiant et --note de 1 à 1024 caractères requis.')
    if len(args.keys) != len(set(args.keys)):
        raise ValueError('Identifiant répété.')
    for key in args.keys:
        if not re.fullmatch(IDENTIFIER, key):
            raise ValueError('Identifiant invalide.')
        if key not in items:
            if args.state != 'queued' or not set(args.after) <= items.keys():
                raise ValueError('Enregistrer les dépendances puis le plan avant exécution.')
            items[key] = dict(after=args.after, history=[])
        else:
            item = items[key]
            if args.after or args.state not in TRANSITIONS[item['state']]:
                raise ValueError(f'{key} déjà enregistré ou transition interdite.')
            if args.state in ('running', 'verified') and any(
                    items[parent]['state'] != 'verified' for parent in item['after']):
                raise ValueError(f'{key} attend ses dépendances.')
            if args.state == 'verified' and re.fullmatch(MISSION, key) and item['state'] != 'returned':
                raise ValueError('Retour du worker manquant.')
        items[key]['state'] = args.state
        items[key]['history'].append(dict(state=args.state, head=head, note=args.note))
    if active(items) > LIMIT:
        raise ValueError('Plafond atteint. Garder les missions supplémentaires en file.')
    # Les parents existent avant les enfants. Invalider les preuves dérivées,
    # sans libérer un worker en cours ni perdre son retour.
    for item in items.values():
        if item['state'] == 'verified' and any(
                items[parent]['state'] != 'verified' for parent in item['after']):
            item['state'] = 'blocked'
            item['history'].append(dict(state='blocked', head=head, note='Dépendance à revalider'))


def run(args):
    repo = Path.cwd()
    folder = repo / '.git' / 'project-pilot'
    if (folder.resolve() != folder or not folder.parent.is_dir()
            or git(repo, 'rev-parse', '--show-toplevel') != str(repo)):
        raise ValueError('Utiliser la racine du dépôt principal sans lien symbolique.')
    if not args.run and not args.state:
        print(json.dumps(sorted(p.stem for p in folder.glob('*.json'))))
        return
    if not re.fullmatch(IDENTIFIER, args.run or ''):
        raise ValueError('Indiquer --run et un identifiant de mandat valide.')
    path = folder / (args.run + '.json')
    with lock(repo):
        if path.is_symlink() or (path.exists() and not path.is_file()):
            raise ValueError('Journal non régulier, opération refusée.')
        data = json.loads(path.read_text()) if path.exists() else dict(revision=0, items={})
        if args.state:
            if args.revision != data['revision']:
                raise ValueError('Relire la file et fournir --revision à jour.')
            transition(data['items'], args, git(repo, 'rev-parse', 'HEAD'))
            data['revision'] += 1
            write_json(path, data)
            print(data['revision'])
        elif args.note or args.after or args.revision is not None:
            raise ValueError('Transition manquante.')
        else:
            print(json.dumps(dict(**data, ready=ready(data['items']),
                                  free=LIMIT - active(data['items'])), ensure_ascii=False))
