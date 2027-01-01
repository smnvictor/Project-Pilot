"""Contrat de sortie, indépendant du transport. Aucun extrait de prose implicite."""
import hashlib
import json
from pathlib import Path
import re
from uuid import UUID

from engines import ROOT

LABELS = {'REVIEW': 'Need Review 🟢', 'DONE': 'Done ✅',
          'BLOCKED': 'Blocked 🔴', 'CONSENT': 'Need Approval 🟠'}
HEADINGS = {'Accord demandé': 'CONSENT', 'Bilan prêt': 'REVIEW',
            'Intervention nécessaire': 'BLOCKED', 'Projet terminé': 'DONE'}
CLOSING = re.compile(r'\*\*(' + '|'.join(HEADINGS) + r')\*\* — (.+)')
MARKER = re.compile(r'\[(REVIEW|DONE|CONSENT|BLOCKED)\]')
SKILL = r'\$(?:project-init|orchestrator)'
START = re.compile(rf'^\s*(?:{SKILL}|\[{SKILL}\]\([^\n)]+/SKILL\.md\))(?:\s|$)')
ROADMAP = r'\$autonomous-roadmap'
GOAL = re.compile(rf'^\s*(?:/goal\s+)?(?:{ROADMAP}|\[{ROADMAP}\]\([^\n)]+/SKILL\.md\))(?:\s|$)')
NAME = r'[A-Za-z0-9][A-Za-z0-9_-]{0,62}'


def uuid(value):
    try:
        return isinstance(value, str) and str(UUID(value)) == value
    except ValueError:
        return False


def public(value, size):
    # Texte explicitement destiné à Telegram, sans balisage ni URL.
    return (isinstance(value, str) and 0 < len(value) <= size and value == value.strip()
            and re.fullmatch(r"[\w À-ÿ.,’'?!()/_+%:–—-]+", value)
            and not re.search(r'(?i)\b(token|secret|password|bearer|clé|mot de passe|api[_ -]?key)\b'
                              r'|:(?=\S)|[a-zA-Z0-9_-]{32,}|\d{9,}|(?:^| )/|\.\.', value))


def parse(message):
    if not isinstance(message, str):
        return
    lines = message.rstrip().splitlines()
    if not lines or any(MARKER.fullmatch(line) or CLOSING.fullmatch(line) for line in lines[:-1]):
        return
    closing = CLOSING.fullmatch(lines[-1])
    if closing:
        kind = HEADINGS[closing[1]]
        if (kind == 'CONSENT' and closing[2].startswith('Autorises-tu ')
                and closing[2].endswith('?') and public(closing[2], 240)):
            return kind, {'operation': closing[2]}
        return kind, {}
    if len(lines) < 2 or not lines[-2].startswith('PP ') or len(lines[-2]) > 500:
        return
    marker = MARKER.fullmatch(lines[-1])
    if not marker:
        return
    kind = marker[1]

    def unique(pairs):
        if len(dict(pairs)) != len(pairs):
            raise ValueError
        return dict(pairs)

    try:
        meta = json.loads(lines[-2][3:], object_pairs_hook=unique)
    except ValueError:
        return
    if not isinstance(meta, dict) or meta.keys() - {'phase', 'title', 'operation'}:
        return
    if 'phase' in meta and (type(meta['phase']) is not int or not 1 <= meta['phase'] <= 9999):
        return
    if 'title' in meta and not public(meta['title'], 80):
        return
    if 'operation' in meta:
        if kind != 'CONSENT' or not isinstance(meta['operation'], str):
            return
        if not public(meta['operation'], 240):
            del meta['operation']
    return kind, meta


def display_name(project):
    # Seuls les dossiers temporaires des essais ont un suffixe mktemp.
    return re.sub(r'^(PilotTestB?)-[a-zA-Z0-9]{8}\Z', r'\1', project)


def render(project, kind, meta=None):
    return f'{display_name(project)} · {LABELS[kind]}'


def snapshot(project, kind, meta):
    """Conserver le périmètre complet des accords, y compris ceux déjà en attente."""
    if kind != 'CONSENT' or not meta.get('operation'):
        return render(project, kind)
    head = f'🟠 {project}'
    if 'phase' in meta:
        head += f" · Phase {meta['phase']}"
    if 'title' in meta:
        head += '\n' + meta['title']
    return head + '\n\n' + meta['operation']


def identify(payload, root, claude=None):
    if any(payload.get(k) for k in ('agent_id', 'agent-id', 'agent_type', 'parent_thread_id')):
        return
    path = Path(payload['cwd'])
    pilot = not claude and path == ROOT and path.parent != root
    if (path.parent != root and not pilot) or path.resolve() != path or not re.fullmatch(NAME, path.name):
        return
    if claude:
        if payload.get('hook_event_name') != 'Stop' or claude != path.name:
            return
        msg = payload['last_assistant_message']
        # Stop de Claude ne fournit pas toujours un identifiant de tour.
        turn = payload.get('turn_id') or hashlib.sha256(msg.encode()).hexdigest()
        thread = 'claude:' + payload['session_id']
    else:
        if payload.get('type') != 'agent-turn-complete':
            return
        thread, turn = payload['thread-id'], payload['turn-id']
        if not uuid(thread) or not uuid(turn):
            return
        msg = payload.get('last-assistant-message')
    data = parse(msg)
    if not data:
        return
    kind, meta = data
    key = None
    if not claude:
        from alerts import codex
        if pilot and kind != 'DONE':
            return
        messages = [msg for msg in payload.get('input-messages', []) if isinstance(msg, str)]
        classic = any(START.match(msg) for msg in messages)
        origin = codex.origin(thread, path.name, root, kind, classic, pilot)
        if isinstance(origin, codex.Goal):
            if kind != 'DONE' or origin.status not in ('complete', 'command'):
                return
            key = origin.key
        elif (pilot or any(GOAL.match(msg) for msg in messages)
              or not classic and origin != 'orchestrator'):
            return
    return thread, turn, path.name, kind, snapshot(path.name, kind, meta), meta.get('operation'), key
