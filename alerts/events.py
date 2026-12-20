"""Contrat de sortie, indépendant du transport. Aucun extrait de prose implicite."""
import hashlib
import json
from pathlib import Path
import re
from uuid import UUID

LABELS = {'REVIEW': ('🟢', 'Étape terminée. Synthèse disponible.'),
          'DONE': ('🟢', 'Projet terminé.'),
          'BLOCKED': ('🔴', 'Intervention nécessaire.'),
          'CONSENT': ('🟠', 'Accord demandé dans la conversation.')}
NAME = r'[A-Za-z0-9][A-Za-z0-9_-]{0,62}'


def uuid(value):
    try:
        return isinstance(value, str) and str(UUID(value)) == value
    except ValueError:
        return False


def public(value, size):
    # Texte explicitement destiné à Telegram, sans balisage ni URL.
    return (isinstance(value, str) and 0 < len(value) <= size and value == value.strip()
            and re.fullmatch(r"[\w À-ÿ.,’'?!()/_+%-]+", value)
            and not re.search(r'(?i)\b(token|secret|password|bearer|clé|mot de passe|api[_ -]?key)\b'
                              r'|[a-zA-Z0-9_-]{32,}|\d{9,}|(?:^| )/|\.\.', value))


def parse(message):
    if not isinstance(message, str):
        return
    lines = message.rstrip().splitlines()
    if len(lines) < 2 or not lines[-2].startswith('PP ') or len(lines[-2]) > 500:
        return
    marker = re.fullmatch(r'\[(REVIEW|DONE|CONSENT|BLOCKED)\]', lines[-1])
    if not marker or any(re.fullmatch(r'\[(REVIEW|DONE|CONSENT|BLOCKED)\]', line)
                         for line in lines[:-1]):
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
    if 'operation' in meta and (kind != 'CONSENT' or not public(meta['operation'], 240)):
        return
    return kind, meta


def render(project, kind, meta):
    color, label = LABELS[kind]
    head = f'{color} {project}'
    if 'phase' in meta:
        head += f" · Phase {meta['phase']}"
    if 'title' in meta:
        head += '\n' + meta['title']
    return head + '\n\n' + meta.get('operation', label)


def identify(payload, root, claude=None):
    if any(payload.get(k) for k in ('agent_id', 'agent-id', 'agent_type', 'parent_thread_id')):
        return
    path = Path(payload['cwd'])
    if path.parent != root or path.resolve() != path or not re.fullmatch(NAME, path.name):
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
        skill = r'\$(?:project-init|orchestrator)'
        pattern = rf'^\s*(?:{skill}|\[{skill}\]\([^\n)]+/SKILL\.md\))(?:\s|$)'
        if not any(re.match(pattern, text) for text in payload.get('input-messages', [])):
            return
        msg = payload.get('last-assistant-message')
    data = parse(msg)
    if data:
        kind, meta = data
        return thread, turn, path.name, kind, render(path.name, kind, meta), meta.get('operation')
