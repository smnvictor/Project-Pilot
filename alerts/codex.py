"""Lecture du daemon existant via son socket Unix. Aucune reprise implicite."""
import asyncio
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess as sp

from alerts.events import GOAL, START, parse, snapshot
from engines import NOTIFY, ROOT


@dataclass(frozen=True)
class Goal:
    status: str
    key: str


def goal_origin(goal, uid, pilot):
    if (not goal or goal['threadId'] != uid or type(goal['createdAt']) is not int
            or not goal['objective'].strip() or not (pilot or GOAL.match(goal['objective']))):
        return
    # Stable après compression et entre tours. Ne pas conserver le texte du mandat.
    digest = hashlib.sha256(f"{uid}:{goal['createdAt']}".encode()).hexdigest()
    return Goal(goal['status'], ('pilot:' if pilot else 'goal:') + digest)


async def command_origin(call, uid):
    """Certains catalogues Codex transmettent /goal avec arguments comme texte."""
    cursor = None
    while True:
        page = await call('thread/turns/list', threadId=uid, sortDirection='desc',
                          cursor=cursor, limit=3, itemsView='full', deferImages=True)
        for turn in page['data']:
            for item in reversed(turn['items']):
                if item['type'] != 'userMessage':
                    continue
                text = next((p['text'] for p in item['content'] if p['type'] == 'text'), '')
                if text.lstrip().startswith('/goal ') and GOAL.match(text):
                    digest = hashlib.sha256(f"{uid}:{turn['id']}".encode()).hexdigest()
                    return Goal('command', 'command:' + digest)
                if START.match(text):
                    return 'orchestrator'
        cursor = page.get('nextCursor')
        if not cursor:
            return 'foreign'


def ticket(event_id):
    return f'Project Pilot [{event_id}] — Vérification uniquement. Sans accord du hook, ne rien faire.'


def approval(row):
    return (f"GO — J’autorise uniquement l’opération de la demande [{row['id']}] "
            f"du tour {row['turn']} pour {row['project']} : {row['operation']}\n"
            "Si la demande a changé ou a déjà reçu une réponse, ne rien exécuter.")


def target(thread, row, root):
    path = root / row['project']
    if row['id'].startswith('pilot:'):
        if row['kind'] != 'DONE' or row['project'] != ROOT.name:
            return False
        path = ROOT
    return (thread['id'] == row['thread'] and thread['cwd'] == str(path)
            and thread['parentThreadId'] is None and thread['agentRole'] is None
            and thread['source'] in ('cli', 'vscode', 'appServer')
            and not thread['ephemeral'])


async def inspect(ws, row, root, receiving=None, *, check_skill=False):
    seq = 0

    async def call(method, **params):
        nonlocal seq
        seq += 1
        await ws.send(json.dumps(dict(id=seq, method=method, params=params)))
        while True:
            reply = json.loads(await ws.recv())
            if reply.get('id') == seq:
                return reply['result']

    await call('initialize', clientInfo=dict(name='project_pilot', version='1'),
               capabilities=dict(experimentalApi=True))
    await ws.send(json.dumps(dict(method='initialized')))
    uid = row['thread']
    thread = (await call('thread/read', threadId=uid))['thread']
    if not target(thread, row, root):
        return 'foreign'
    pilot = row['id'].startswith('pilot:')
    if check_skill or row['id'].startswith(('pilot:', 'goal:', 'command:')):
        try:
            goal = (await call('thread/goal/get', threadId=uid))['goal']
        except KeyError:
            # Ancien daemon sans /goal. Garder la preuve classique seulement.
            goal = None
        origin = goal_origin(goal, uid, pilot)
        if goal is None and not pilot:
            origin = await command_origin(call, uid)
        if not check_skill:
            if row['kind'] != 'DONE' or origin not in (
                    Goal('complete', row['id']), Goal('command', row['id'])):
                return 'stale'
            return 'outgoing'
        if origin:
            return origin
        if pilot:
            return 'foreign'
        return 'orchestrator' if row.get('classic') else await command_origin(call, uid)
    if row['kind'] != 'CONSENT' or not row['operation']:
        return 'outgoing'
    status = thread['status']['type']
    if receiving is None:
        if status != 'idle' or thread['canAcceptDirectInput'] is not True:
            return 'unavailable'
        hooks = (await call('hooks/list', threadId=uid))['data']
        if not any(h['eventName'] == 'userPromptSubmit' and h['enabled']
                   and h['trustStatus'] == 'trusted' and not h['async']
                   and h['command'] == str(NOTIFY) + ' submit'
                   for group in hooks for h in group['hooks']):
            return 'unavailable'
    elif status != 'active':
        return 'stale'
    queue = await call('thread/queue/list', threadId=uid, limit=1)
    if queue['data'] or queue['nextCursor']:
        return 'stale'
    turns = (await call('thread/turns/list', threadId=uid, sortDirection='desc',
                        limit=2 if receiving else 1, itemsView='full'))['data']
    # Le tour courant peut ne pas être matérialisé avant UserPromptSubmit.
    if receiving and turns and turns[0]['id'] == receiving and turns[0]['status'] == 'inProgress':
        turns.pop(0)
    if not turns or turns[0]['id'] != row['turn'] or turns[0]['status'] != 'completed':
        return 'stale'
    last = next((i for i in reversed(turns[0]['items']) if i['type'] == 'agentMessage'), None)
    if not last or last.get('phase') == 'commentary':
        return 'stale'
    data = parse(last['text'])
    if (not data or data[0] != 'CONSENT' or data[1].get('operation') != row['operation']
            or snapshot(row['project'], *data) != row['body']):
        return 'stale'
    return 'ready'


async def check(row, root, receiving, check_skill=False):
    import websockets
    home = Path(os.getenv('CODEX_HOME', Path.home() / '.codex'))
    socket = home / 'app-server-control/app-server-control.sock'
    async with websockets.unix_connect(str(socket), uri='ws://localhost/', open_timeout=2, close_timeout=1,
                                       max_size=16 * 1024 * 1024) as ws:
        return await inspect(ws, row, root, receiving, check_skill=check_skill)


def origin(thread, project, root, kind, classic, pilot):
    row = dict(thread=thread, project=project, kind=kind, classic=classic,
               id='pilot:' if pilot else '')
    return inspect_thread(row, root, check_skill=True)


def inspect_thread(row, root, receiving=None, *, check_skill=False):
    async def bounded():
        return await asyncio.wait_for(check(row, root, receiving, check_skill), timeout=5)

    try:
        return asyncio.run(bounded())
    except Exception:
        # Version incompatible, lecture ambiguë, daemon indisponible.
        return 'unknown'


def enqueue(row):
    uid = row['thread']
    try:
        result = sp.run(['codex', 'queue', '--remote', 'unix://', '--thread', uid,
                         '--message', ticket(row['id'])], stdin=sp.DEVNULL,
                        capture_output=True, timeout=8, text=True)
    except (OSError, sp.SubprocessError, UnicodeError):
        return False
    return result.returncode == 0 and bool(re.fullmatch(
        r'Queued message [0-9a-f-]{36} for thread ' + re.escape(uid) + r'\.', result.stdout.strip()))
