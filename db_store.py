"""Dual-backend room and session persistence (SQLite for local/CI, PostgreSQL via DATABASE_URL)."""
import json
import os
import sqlite3
import threading
from pathlib import Path

try:
    import psycopg
    from psycopg_pool import ConnectionPool
    DB_ERRORS = (sqlite3.Error, psycopg.Error, OSError)
except ImportError:
    psycopg = None
    ConnectionPool = None
    DB_ERRORS = (sqlite3.Error, OSError)


class SqliteRoomStore:
    def __init__(self, path):
        self.path = str(path)
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()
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
            return [json.loads(row[0]) for row in self.db.execute("SELECT body FROM rooms")]

    def close(self):
        self.db.close()


class PostgresRoomStore:
    def __init__(self, dsn):
        if ConnectionPool is None:
            raise RuntimeError("psycopg[binary,pool] is required when DATABASE_URL is set.")
        self.pool = ConnectionPool(dsn, min_size=1, max_size=5, kwargs={"connect_timeout": 10})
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
            rows = conn.execute("SELECT body FROM auction_rooms").fetchall()
        return [r[0] if isinstance(r[0], dict) else json.loads(r[0]) for r in rows]

    def close(self):
        self.pool.close()


class SqliteOnlineStore:
    def __init__(self, path):
        self.path = str(path)
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, body TEXT NOT NULL)")
        self.db.execute("CREATE TABLE IF NOT EXISTS rooms(code TEXT PRIMARY KEY, body TEXT NOT NULL)")
        self.db.commit()

    def load_all(self):
        with self.lock:
            sessions = {r[0]: json.loads(r[1]) for r in self.db.execute("SELECT token, body FROM sessions")}
            rooms = [json.loads(r[1]) for r in self.db.execute("SELECT code, body FROM rooms")]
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
            r_rows = conn.execute("SELECT body FROM online_rooms").fetchall()
        sessions = {t: (b if isinstance(b, dict) else json.loads(b)) for t, b in s_rows}
        rooms = [b if isinstance(b, dict) else json.loads(b) for (b,) in r_rows]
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
