#!/usr/bin/env python3
"""Ne transmet ni contenu de la conversation, ni nom du projet."""
import json
from pathlib import Path
import re
import sys
import urllib.parse
import urllib.request

EVENTS = {'CONSENT': 'Accord demandé', 'REVIEW': 'Étape à valider',
          'BLOCKED': 'Intervention nécessaire', 'DONE': 'Projet terminé'}


def event(payload):
    if payload.get('agent_id') or payload.get('agent-id'):
        return
    if payload.get('type') == 'agent-turn-complete':
        msg = payload.get('last-assistant-message')
    elif payload.get('hook_event_name') == 'Stop':
        msg = payload.get('last_assistant_message')
    else:
        return
    match = re.search(r'^\[(CONSENT|REVIEW|BLOCKED|DONE)\]\s*\Z', msg or '', re.M)
    return EVENTS[match[1]] if match else None


def main():
    label = event(json.loads(sys.argv[2] if len(sys.argv) > 2 else sys.stdin.read()))
    if not label:
        return
    keyfile = Path.home() / '.config/project-pilot/pushover.json'
    if keyfile.stat().st_mode & 0o077:
        raise ValueError('Permissions')
    keys = json.loads(keyfile.read_text())
    body = urllib.parse.urlencode(dict(user=keys['user'], token=keys['token'],
                                       message=label, title='Project Pilot')).encode()
    with urllib.request.urlopen('https://api.pushover.net/1/messages.json', body, timeout=5) as r:
        if json.load(r)['status'] != 1:
            raise ValueError('Notification refusée')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, OSError, TypeError):
        print('Project Pilot : notification non envoyée.', file=sys.stderr)
