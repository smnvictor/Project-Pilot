"""Un seul consommateur getUpdates et une boîte de sortie locale."""
import fcntl
import re
import time
from pathlib import Path

from alerts import codex, store
from alerts.events import display_name, render
from alerts.telegram import Bot, Refused, Retry, location, private
from engines import settings, notifications

WORKING = 'Working ⚙️'
STATUS = {
    'queued': WORKING,
    'accepted': WORKING,
    'received': WORKING,
    'stale': 'Request changed ⚠️',
    'expired': 'Expired ⏳',
    'unavailable': 'Open Codex ⚠️',
    'unknown': 'Check Codex ⚠️',
}


def keyboard(key, expanded=False):
    return {'inline_keyboard': [[
        {'text': '✅ GO', 'callback_data': key},
        {'text': 'Masquer' if expanded else 'ℹ️', 'callback_data': 'info:' + key},
    ]]}


def send(db, bot, options, root, row):
    key = row['id']
    if options.get(row['kind'].lower()) is not True:
        store.change(db, key, 'new', 'disabled')
        return
    state = 'outgoing' if row['thread'].startswith('claude:') else codex.inspect_thread(row, root)
    if state == 'unknown':
        # Laisser passer les autres projets pendant que la vérification est indisponible.
        store.change(db, key, 'new', 'new', retry_at=int(time.time()) + 30)
        return
    if state in ('foreign', 'stale'):
        store.change(db, key, 'new', state)
        return
    params = dict(chat_id=bot.chat, text=render(row['project'], row['kind']),
                  link_preview_options={'is_disabled': True})
    button = (row['kind'] == 'CONSENT' and bool(row['operation']) and state == 'ready'
              and options.get('buttons') is True)
    if button:
        params['reply_markup'] = keyboard(key)
    elif row['kind'] == 'CONSENT':
        params['text'] += '\nOpen Codex'
    if not store.change(db, key, 'new', 'sending'):
        return
    try:
        msg = bot.call('sendMessage', **params)
        message = msg['message_id']
    except Retry:
        store.change(db, key, 'sending', 'new')
        raise
    except Exception:
        # Après un délai réseau, impossible de savoir si Telegram a déjà publié le message.
        store.change(db, key, 'sending', 'unknown')
        raise
    if not store.change(db, key, 'sending', 'pending' if button else 'sent', message=message):
        # Une réponse manuelle a pu arriver pendant l'envoi.
        db.execute('UPDATE events SET message=?, dirty=1 WHERE id=?', (message, key))


def route(db, bot, options, root, query):
    message = query.get('message', {})
    chat, sender = message.get('chat', {}), query.get('from', {})
    data = query.get('data')
    if not isinstance(data, str):
        return 'Refusé.'
    key = data.removeprefix('info:')
    if (sender.get('id') != bot.owner or sender.get('is_bot') is not False
            or chat.get('type') != 'private' or chat.get('id') != bot.chat
            or not re.fullmatch(r'[a-zA-Z0-9_-]{24}', key)):
        return 'Refusé.'
    row = store.get(db, key)
    if (not row or row['state'] != 'pending' or row['kind'] != 'CONSENT' or not row['operation']
            or message.get('message_id') != row['message']
            or options.get('buttons') is not True or options.get('consent') is not True):
        return 'Demande invalide ou déjà traitée.'
    compact = render(row['project'], row['kind'])
    expanded = compact + '\n\n' + row['operation']
    # Un ancien bouton peut encore accompagner le texte complet d'avant la mise à jour.
    if message.get('text') not in (compact, expanded, row['body']):
        return 'Demande invalide.'
    if row['expires'] <= time.time():
        store.change(db, key, 'pending', 'expired', dirty=1)
        return STATUS['expired']
    if data != key:
        show = message['text'] == compact
        try:
            bot.call('editMessageText', chat_id=bot.chat, message_id=row['message'],
                     text=expanded if show else compact, link_preview_options={'is_disabled': True},
                     reply_markup=keyboard(key, show))
        except Refused:
            return 'Vérifier dans Codex.'
        return ''
    check = codex.inspect_thread(row, root)
    if check != 'ready':
        state = 'stale' if check == 'stale' else 'unavailable'
        store.change(db, key, 'pending', state, dirty=1)
        return STATUS[state]
    if not db.execute("""UPDATE events SET state='routing'
                         WHERE id=? AND state='pending' AND expires>?""", (key, time.time())).rowcount:
        return 'Demande remplacée ou expirée.'
    state = 'queued' if codex.enqueue(row) else 'unknown'
    store.change(db, key, 'routing', state, dirty=1)
    return STATUS.get(store.get(db, key)['state'], STATUS['unknown'])


def refresh(db, bot):
    for row in db.execute('SELECT * FROM events WHERE dirty=1 AND message IS NOT NULL').fetchall():
        state = row['state']
        label = STATUS[state]
        text = label if label == WORKING else f"{display_name(row['project'])} · {label}"
        try:
            bot.call('editMessageText', chat_id=bot.chat, message_id=row['message'],
                     text=text,
                     link_preview_options={'is_disabled': True}, reply_markup={'inline_keyboard': []})
        except Refused:
            # Message déjà modifié, supprimé ou non modifiable.
            pass
        store.change(db, row['id'], state, state, dirty=0)


def cycle(db, bot, options, root):
    store.maintain(db, options)
    refresh(db, bot)
    for row in db.execute("""SELECT * FROM events WHERE state='new' AND retry_at<=?
                             ORDER BY created LIMIT 5""", (time.time(),)).fetchall():
        send(db, bot, options, root, row)
    offset = db.execute('SELECT offset FROM polling WHERE id=1').fetchone()
    updates = bot.call('getUpdates', timeout=6, offset=offset[0] if offset else 0,
                       allowed_updates=['callback_query'])
    for update in updates:
        if query := update.get('callback_query'):
            text = route(db, bot, options, root, query)
            try:
                bot.call('answerCallbackQuery', callback_query_id=query['id'],
                         **({'text': text} if text and text != WORKING else {}))
            except Refused:
                pass
        db.execute('INSERT OR REPLACE INTO polling VALUES(1,?)', (update['update_id'] + 1,))
    refresh(db, bot)


def run():
    if not notifications(settings()):
        return
    with location().open('rb') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        bot = Bot(**private(location()))
        db = store.connect()
        store.recover(db)
        delay = 2
        while True:
            try:
                cfg = settings()
                options = notifications(cfg)
                if not options:
                    return
                cycle(db, bot, options, Path(cfg['projects']).expanduser().resolve())
                delay = 2
            except Retry as err:
                time.sleep(err.args[0])
            except Exception:
                print('Service Telegram indisponible. Nouvel essai différé.', flush=True)
                time.sleep(delay)
                delay = min(delay * 2, 120)
