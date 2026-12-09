"""Dual-backend room and session persistence (SQLite for local/CI, PostgreSQL via DATABASE_URL)."""
import json
import logging
import os
import sqlite3
import threading
from pathlib import Path


def saved_records(rows, kind, recovery):
    """Leave damaged rows untouched so one bad save cannot hide healthy rooms."""
    valid = {}
    for key, body in rows:
        try:
            value = body if isinstance(body, dict) else json.loads(body)
            json.dumps(value, allow_nan=False)
            if not isinstance(value, dict):raise ValueError('Expected an object')
            if kind == 'settings':
                if value.get('code')!=key or not isinstance(value.get('settings'),dict):raise ValueError('Invalid settings')
                valid[key]=value
                continue
            required = ('id', 'name') if kind == 'session' else ('code', 'mode', 'phase', 'players', 'version')
            if any(field not in value for field in required):raise ValueError('Missing fields')
            if kind == 'session':
                if not all(isinstance(value[f], str) for f in required):raise ValueError('Invalid identity')
            else:
                if value['code'] != key or not isinstance(value['players'], list) or type(value['version']) is not int:raise ValueError('Invalid room')
                if any(not isinstance(p, dict) or not isinstance(p.get('id'), str) or not isinstance(p.get('name'), str) for p in value['players']):raise ValueError('Invalid managers')
                fields = ('franchises', 'pool', '_sessions', 'gavelCount', 'timerStart') if kind == 'auction' else ('modeName', 'max', 'host', 'matches', 'draft', 'season')
                if any(field not in value for field in fields):raise ValueError('Incomplete room')
                if not isinstance(value['mode'],str) or not isinstance(value['phase'],str) or value['version']<0:raise ValueError('Invalid room state')
                if kind == 'auction':
                    if not isinstance(value['franchises'],dict) or not isinstance(value['pool'],list) or not isinstance(value['_sessions'],dict) or type(value['gavelCount']) is not int or not isinstance(value['timerStart'],(int,float)):raise ValueError('Invalid auction state')
                elif not isinstance(value['matches'],list) or not isinstance(value['host'],str) or any(value[f] is not None and not isinstance(value[f],dict) for f in ('draft','season')):raise ValueError('Invalid season state')
            valid[key] = value
        except (ValueError, TypeError, OverflowError):
            if kind != 'session':recovery.add(key)
            logging.warning('Preserved an unreadable %s save%s in the database; restore its backup or repair the original row.', kind, '' if kind=='session' else f' ({key})')
    return valid


def catalog_compatible(room, cards, auction=False):
    try:
        if auction:
            keys=[p['key'] for p in room['pool']]
            keys += [p['key'] for team in room['franchises'].values() for p in team['squad']]
        else:
            cards=cards | room.get('auctionCards',{})
            keys=[key for p in room['players'] for key in [*p['slots'],*p['picks'],*(p.get('away') or [])] if key is not None]
        if any(not isinstance(key,str) or key not in cards for key in keys):raise ValueError('Unavailable player')
        return True
    except (KeyError,TypeError,ValueError):
        logging.warning('Preserved room %s because its player catalog is incompatible; restore the matching catalog before reopening it.',room['code'])
        return False

try:
    import psycopg
    from psycopg_pool import ConnectionPool
    DB_ERRORS = (sqlite3.Error, psycopg.Error, OSError)
except ImportError:
    psycopg = None
    ConnectionPool = None
    DB_ERRORS = (sqlite3.Error, OSError)


class SqliteRoomStore:
    def __init__(self, path, kind='auction'):
        self.path = str(path)
        self.kind = kind
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()
        self.recovery_rooms = set()
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("CREATE TABLE IF NOT EXISTS rooms(code TEXT PRIMARY KEY, body TEXT NOT NULL)")
        self.db.commit()

    def save(self, room):
        body = json.dumps({k: v for k, v in room.items() if k != "cond"}, allow_nan=False)
        with self.lock, self.db:
            self.db.execute("INSERT OR REPLACE INTO rooms VALUES(?,?)", (room["code"], body))
        return body

    def load(self):
        with self.lock:
            return list(saved_records(self.db.execute("SELECT code, body FROM rooms"), self.kind, self.recovery_rooms).values())

    def close(self):
        self.db.close()


class PostgresRoomStore:
    def __init__(self, dsn):
        if ConnectionPool is None:
            raise RuntimeError("psycopg[binary,pool] is required when DATABASE_URL is set.")
        self.pool = ConnectionPool(dsn, min_size=1, max_size=5, kwargs={"connect_timeout": 10})
        self.recovery_rooms = set()
        with self.pool.connection() as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS auction_rooms ("
                "code TEXT PRIMARY KEY, body JSONB NOT NULL, updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW())"
            )
            conn.commit()

    def save(self, room):
        body = json.dumps({k: v for k, v in room.items() if k != "cond"}, allow_nan=False)
        with self.pool.connection() as conn:
            conn.execute(
                "INSERT INTO auction_rooms (code, body, updated_at) VALUES (%s, %s::jsonb, NOW()) "
                "ON CONFLICT (code) DO UPDATE SET body = EXCLUDED.body, updated_at = NOW()",
                (room["code"], body),
            )
            conn.commit()
        return body

    def load(self):
        with self.pool.connection() as conn:
            rows = conn.execute("SELECT code, body FROM auction_rooms").fetchall()
        return list(saved_records(rows, 'auction', self.recovery_rooms).values())

    def close(self):
        self.pool.close()


class SqliteOnlineStore:
    def __init__(self, path):
        self.path = str(path)
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()
        self.recovery_rooms = set()
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, body TEXT NOT NULL)")
        self.db.execute("CREATE TABLE IF NOT EXISTS rooms(code TEXT PRIMARY KEY, body TEXT NOT NULL)")
        self.db.commit()

    def load_all(self):
        with self.lock:
            sessions = saved_records(self.db.execute("SELECT token, body FROM sessions"), 'session', self.recovery_rooms)
            rooms = list(saved_records(self.db.execute("SELECT code, body FROM rooms"), 'online', self.recovery_rooms).values())
            return sessions, rooms

    def save_session(self, token, body):
        with self.lock, self.db:
            self.db.execute("INSERT OR REPLACE INTO sessions VALUES(?,?)", (token, body))

    def save_room(self, code, body):
        with self.lock, self.db:
            self.db.execute("INSERT OR REPLACE INTO rooms VALUES(?,?)", (code, body))

    def save_batch(self, rooms, sessions):
        with self.lock, self.db:
            self.db.executemany('INSERT OR REPLACE INTO rooms VALUES(?,?)',rooms.items())
            self.db.executemany('INSERT OR REPLACE INTO sessions VALUES(?,?)',sessions.items())

    def close(self):
        self.db.close()


class PostgresOnlineStore:
    def __init__(self, dsn):
        if ConnectionPool is None:
            raise RuntimeError("psycopg[binary,pool] is required when DATABASE_URL is set.")
        self.pool = ConnectionPool(dsn, min_size=1, max_size=5, kwargs={"connect_timeout": 10})
        self.recovery_rooms = set()
        with self.pool.connection() as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS online_sessions ("
                "token TEXT PRIMARY KEY, body JSONB NOT NULL, updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW())"
            )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS online_rooms ("
                "code TEXT PRIMARY KEY, body JSONB NOT NULL, updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW())"
            )
            conn.commit()

    def load_all(self):
        with self.pool.connection() as conn:
            s_rows = conn.execute("SELECT token, body FROM online_sessions").fetchall()
            r_rows = conn.execute("SELECT code, body FROM online_rooms").fetchall()
        sessions = saved_records(s_rows, 'session', self.recovery_rooms)
        rooms = list(saved_records(r_rows, 'online', self.recovery_rooms).values())
        return sessions, rooms

    def save_session(self, token, body):
        with self.pool.connection() as conn:
            conn.execute(
                "INSERT INTO online_sessions (token, body, updated_at) VALUES (%s, %s::jsonb, NOW()) "
                "ON CONFLICT (token) DO UPDATE SET body = EXCLUDED.body, updated_at = NOW()",
                (token, body),
            )
            conn.commit()

    def save_room(self, code, body):
        with self.pool.connection() as conn:
            conn.execute(
                "INSERT INTO online_rooms (code, body, updated_at) VALUES (%s, %s::jsonb, NOW()) "
                "ON CONFLICT (code) DO UPDATE SET body = EXCLUDED.body, updated_at = NOW()",
                (code, body),
            )
            conn.commit()

    def save_batch(self, rooms, sessions):
        with self.pool.connection() as conn:
            for table,values in (('online_rooms',rooms),('online_sessions',sessions)):
                column='code' if table=='online_rooms' else 'token'
                for key,body in values.items():
                    conn.execute(f'INSERT INTO {table} ({column},body,updated_at) VALUES (%s,%s::jsonb,NOW()) ON CONFLICT ({column}) DO UPDATE SET body=EXCLUDED.body,updated_at=NOW()',(key,body))
            conn.commit()

    def close(self):
        self.pool.close()


def open_auction_store(sqlite_path, database_url=None):
    dsn = (database_url if database_url is not None else os.environ.get("DATABASE_URL", "")).strip()
    if dsn:
        return PostgresRoomStore(dsn), "postgres"
    return SqliteRoomStore(sqlite_path), "sqlite"


def open_online_store(sqlite_path, database_url=None):
    dsn = (database_url if database_url is not None else os.environ.get("DATABASE_URL", "")).strip()
    if dsn:
        return PostgresOnlineStore(dsn), "postgres"
    return SqliteOnlineStore(sqlite_path), "sqlite"
