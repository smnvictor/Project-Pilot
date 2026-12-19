"""Transmissions temporaires. Pas de registre de phase ou de suppression par motif."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess as sp
import tempfile


def arguments(subs):
    report = subs.add_parser('report', help='transmission de recherches entre agents')
    actions = report.add_subparsers(dest='operation', required=True)
    ready = actions.add_parser('ready', help='publier le manifeste d’un rapport terminé')
    ready.add_argument('mission')
    ready.add_argument('--recommend', action='append', required=True)
    ready.add_argument('--prototype', action='append', default=[])
    actions.add_parser('show', help='vérifier le manifeste et afficher le rapport').add_argument('mission')
    close = actions.add_parser('close', help='après clôture humaine, retirer les rapports lus')
    close.add_argument('phase')
    close.add_argument('--read', action='append', required=True, metavar='X.A=SHA256')


def paths(mission):
    if not re.fullmatch(r'[1-9][0-9]*\.[A-Z]', mission):
        raise ValueError('Mission attendue au format 3.A')
    report = Path('docs/temp') / (mission + '.md')
    marker = Path('data/research') / mission / 'READY.json'
    for path in (report, marker):
        if path.resolve() != path.absolute():
            raise ValueError(f'Lien symbolique refusé : {path}')
        if sp.check_output(['git', 'ls-files', '--', path]):
            raise ValueError(f'Fichier versionné protégé : {path}')
        if sp.run(['git', 'check-ignore', '-q', '--', path]).returncode:
            raise ValueError(f'Exclure de Git avant transmission : {path}')
    return report, marker


def publish(args):
    report, marker = paths(args.mission)
    if not report.is_file() or not report.stat().st_size:
        raise ValueError('Rapport vide ou manquant.')
    for item in args.prototype:
        path = Path(item)
        if path.is_absolute() or not path.resolve().is_relative_to(Path.cwd()) or not path.exists():
            raise ValueError(f'Prototype hors dépôt ou introuvable : {item}')
    data = dict(version=1, date=datetime.now(timezone.utc).isoformat(),
                mission=args.mission, status='ready', report=str(report),
                sha256=hashlib.sha256(report.read_bytes()).hexdigest(),
                prototypes=args.prototype, recommendations=args.recommend)
    marker.parent.mkdir(parents=True, exist_ok=True)
    # Publication atomique sans remplacer un dépôt de preuve existant.
    with tempfile.NamedTemporaryFile('w', dir=marker.parent) as temp:
        json.dump(data, temp, ensure_ascii=False, indent=2)
        temp.flush()
        os.link(temp.name, marker)
    print(marker, data['sha256'])


def verify(mission):
    report, marker = paths(mission)
    if not marker.is_file() or not report.is_file():
        raise ValueError(f'Transmission incomplète pour {mission}')
    data = json.loads(marker.read_text())
    content = report.read_bytes()
    if (not isinstance(data, dict) or data.get('version') != 1
            or data.get('status') != 'ready' or data.get('mission') != mission
            or data.get('report') != str(report)
            or data.get('sha256') != hashlib.sha256(content).hexdigest()):
        raise ValueError(f'Rapport ou manifeste modifié pour {mission}')
    return report, marker, data, content


def run(args):
    if Path(sp.check_output(['git','rev-parse','--show-toplevel'], text=True).strip()) != Path.cwd():
        raise ValueError('Lancer depuis la racine du dépôt ou du worktree concerné.')
    if args.operation == 'ready':
        publish(args)
    elif args.operation == 'show':
        _, _, data, content = verify(args.mission)
        print(json.dumps(data, ensure_ascii=False))
        print(content.decode())
    else:
        batch = {}
        for receipt in args.read:
            mission, _, digest = receipt.partition('=')
            if mission.partition('.')[0] != args.phase or mission in batch:
                raise ValueError('Étape différente ou mission en double.')
            report, marker, data, _ = verify(mission)
            if digest != data['sha256']:
                raise ValueError(f'La version lue diffère pour {mission}')
            batch[mission] = digest
        for mission, digest in batch.items():
            report, marker, data, _ = verify(mission)
            if data['sha256'] != digest:
                raise ValueError('Transmission modifiée pendant la clôture.')
            report.unlink()
            marker.unlink()
            print('Rapport et marqueur retirés', mission)
