#!/usr/bin/env python3
"""Association privée, test sortant ou service utilisateur."""
import argparse
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from alerts import service, telegram


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['pair', 'test', 'run'])
    action = parser.parse_args().action
    if action == 'pair':
        telegram.pair()
    elif action == 'test':
        from alerts.events import render
        bot = telegram.Bot(**telegram.private(telegram.location()))
        bot.call('sendMessage', chat_id=bot.chat, text=render('Test Project Pilot', 'REVIEW', {}))
        print('Notification de test acceptée par Telegram.')
    else:
        service.run()


if __name__ == '__main__':
    os.umask(0o077)
    try:
        main()
    except FileExistsError:
        sys.exit('Association existante conservée.')
    except Exception:
        sys.exit('Telegram indisponible. Vérifier association, permissions et réseau.')
