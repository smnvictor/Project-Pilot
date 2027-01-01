"""Un enregistrement par notification, aucune copie des conversations."""
import os
from pathlib import Path
import secrets
import sqlite3
import time

LIVE = "('new','sending','pending','routing','queued')"


def connect():
    root = Path.home() / '.local/share/project-pilot/alerts'
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    if root.is_symlink() or root.stat().st_mode & 0o077 or root.stat().st_uid != os.getuid():
        raise PermissionError
    db = sqlite3.connect(root / 'telegram.sqlite3', timeout=1, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.executescript("""
        CREATE TABLE IF NOT EXISTS events (
            id TEXT PRIMARY KEY, thread TEXT, turn TEXT, project TEXT, kind TEXT,
            body TEXT, operation TEXT, created INTEGER, expires INTEGER,
            state TEXT DEFAULT 'new', message INTEGER, received TEXT, dirty INTEGER DEFAULT 0,
            retry_at INTEGER DEFAULT 0,
            UNIQUE(thread, turn)
        );
        CREATE TABLE IF NOT EXISTS polling (id INTEGER PRIMARY KEY, offset INTEGER);
    """)
    return db


def change(db, event_id, before, state, **values):
    # Verrou logique par transition conditionnelle, sans transaction ouverte sur le réseau.
    updates = ', '.join(f'{key}=?' for key in values)
    return db.execute('UPDATE events SET state=?' + (', ' + updates if updates else '') +
                      ' WHERE id=? AND state=?', (state, *values.values(), event_id, before)).rowcount


def invalidate(db, thread):
    db.execute(f"""UPDATE events SET state='stale', dirty=1
                   WHERE thread=? AND kind='CONSENT' AND state IN {LIVE}""", (thread,))


def add(db, options, event):
    thread, turn, project, kind, body, operation, key = event
    if options.get(kind.lower()) is not True:
        return
    now = int(time.time())
    db.execute("""INSERT OR IGNORE INTO events
                  (id,thread,turn,project,kind,body,operation,created,expires)
                  VALUES(?,?,?,?,?,?,?,?,?)""",
               (key or secrets.token_urlsafe(18), thread, turn, project, kind, body, operation,
                now, now + 60 * options['expiry_minutes']))


def maintain(db, options):
    now = int(time.time())
    db.execute(f"""UPDATE events SET state='expired',dirty=1
                   WHERE expires<=? AND state IN {LIVE}""", (now,))
    if options.get('buttons') is not True or options.get('consent') is not True:
        db.execute("""UPDATE events SET state='stale',dirty=1
                      WHERE state IN ('pending','routing','queued')""")
    db.execute("DELETE FROM events WHERE created < ?", (now - 86400 * options['retention_days'],))


def recover(db):
    # Une interruption peut suivre une écriture distante réussie. Ne jamais la rejouer.
    db.execute("UPDATE events SET state='unknown', dirty=1 WHERE state IN ('sending','routing')")


def get(db, event_id):
    return db.execute('SELECT * FROM events WHERE id=?', (event_id,)).fetchone()
