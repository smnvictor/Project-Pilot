#!/usr/bin/python3 -I
"""Points d'entrée locaux de Codex et Claude. Aucun accès à Telegram."""
from contextlib import closing
import json
import os
from pathlib import Path
import re
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from alerts import events, store
from engines import ROOT, settings, notifications


def submit(db, payload, options, root):
    from alerts import codex

    thread = payload['session_id']
    if payload.get('hook_event_name') != 'UserPromptSubmit' or not events.uuid(thread):
        return
    match = re.fullmatch(r'Project Pilot \[([\w-]{24})\].*', payload['prompt'])
    if not match or payload['prompt'] != codex.ticket(match[1]):
        store.invalidate(db, thread)
        return
    row = store.get(db, match[1])
    if not row or row['thread'] != thread or row['state'] not in ('routing', 'queued'):
        return
    turn = payload['turn_id']
    if (options.get('buttons') is True and options.get('consent') is True
            and events.uuid(turn) and turn != row['turn']
            and payload['cwd'] == str(root / row['project'])
            and codex.inspect_thread(row, root, turn) == 'ready'
            and row['expires'] > time.time()):
        if db.execute("""UPDATE events SET state='accepted',received=?,dirty=1
                         WHERE id=? AND state IN ('routing','queued')""", (turn, row['id'])).rowcount:
            print(json.dumps({'hookSpecificOutput': {'hookEventName': 'UserPromptSubmit',
                                                     'additionalContext': codex.approval(row)}}))
    else:
        store.invalidate(db, thread)


def handle(payload, cfg, mode='notify', claude=None):
    options = notifications(cfg)
    if not options or payload.get('agent_id') or payload.get('agent-id'):
        return
    root = Path(cfg['projects']).expanduser().resolve()
    path = Path(payload['cwd'])
    if path.parent != root and not (mode == 'notify' and path == ROOT):
        return
    with closing(store.connect()) as db:
        if mode == 'submit':
            submit(db, payload, options, root)
            return
        if path.parent == root and mode == 'notify' and payload.get('type') == 'agent-turn-complete':
            db.execute("""UPDATE events SET state='received',dirty=1
                          WHERE thread=? AND received=? AND state='accepted'""",
                       (payload['thread-id'], payload['turn-id']))
        event = events.identify(payload, root, claude)
        if event:
            store.add(db, options, event)


if __name__ == '__main__':
    os.umask(0o077)
    try:
        if sys.argv[1:] == ['submit']:
            handle(json.load(sys.stdin), settings(), 'submit')
        elif sys.argv[1:2] == ['claude']:
            handle(json.load(sys.stdin), settings(), 'claude', sys.argv[2])
        elif len(sys.argv) == 2:
            handle(json.loads(sys.argv[1]), settings())
    except Exception:
        # Ne jamais afficher une exception contenant un message ou perturber un tour.
        pass
