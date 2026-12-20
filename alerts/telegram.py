"""Client HTTPS minimal. Ni redirection, ni affichage des URL ou des réponses."""
from getpass import getpass
import http.client
import json
import os
from pathlib import Path
import re
import secrets
import stat
import time


class Retry(Exception):
    pass


class Refused(Exception):
    pass


def location():
    return Path.home() / '.config/project-pilot/telegram.json'


def private(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise PermissionError
    return json.loads(path.read_text())


class Bot:
    def __init__(self, token, user_id, chat_id):
        if not re.fullmatch(r'[0-9]+:[A-Za-z0-9_-]+', token):
            raise ValueError
        if type(user_id) is not int or type(chat_id) is not int or user_id <= 0 or user_id != chat_id:
            raise ValueError
        self.token, self.owner, self.chat = token, user_id, chat_id
        self.next_send = 0

    def call(self, method, **params):
        if method in ('sendMessage', 'editMessageText'):
            time.sleep(max(0, self.next_send - time.monotonic()))
            self.next_send = time.monotonic() + 1.1
        conn = http.client.HTTPSConnection('api.telegram.org', timeout=10 + params.get('timeout', 0))
        try:
            # Avant l'envoi du premier octet, une reconnexion est sans risque.
            try:
                conn.connect()
            except OSError:
                raise Retry(15) from None
            conn.request('POST', '/bot' + self.token + '/' + method, json.dumps(params),
                         {'Content-Type': 'application/json'})
            response = conn.getresponse()
            data = json.load(response)
            if data.get('ok') is True:
                return data['result']
            if data.get('error_code') == 429:
                raise Retry(max(1, int(data.get('parameters', {}).get('retry_after', 30))))
            if response.status >= 500:
                raise OSError
            raise Refused
        finally:
            conn.close()


def pair():
    path = location()
    if path.exists() or path.is_symlink():
        raise FileExistsError
    if not os.isatty(0):
        raise ValueError
    bot = Bot(getpass('Jeton BotFather (saisie masquée) : '), 1, 1)
    name = bot.call('getMe')['username']
    code = secrets.token_hex(10)
    print(f'Dans le chat privé avec @{name}, envoyer exactement {code}', flush=True)
    offset = 0
    for _ in range(12):
        updates = bot.call('getUpdates', allowed_updates=['message'], offset=offset, timeout=15)
        for update in updates:
            offset = update['update_id'] + 1
            msg = update.get('message', {})
            chat, sender = msg.get('chat', {}), msg.get('from', {})
            if (chat.get('type') != 'private' or sender.get('is_bot') is not False
                    or msg.get('text') != code or chat.get('id') != sender.get('id')):
                continue
            uid = sender['id']
            if input(f'Utilisateur et chat privé {uid}. Confirmer avec OUI : ') != 'OUI':
                return
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), 'w') as out:
                json.dump(dict(token=bot.token, user_id=uid, chat_id=uid), out)
            print('Association enregistrée.')
            return
    raise TimeoutError
