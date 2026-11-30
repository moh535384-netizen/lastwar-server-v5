import sqlite3
import os
import threading
import time
import hashlib
from contextlib import contextmanager


class Database:
    def __init__(self, config):
        self.config = config
        self._local = threading.local()
        os.makedirs(os.path.dirname(config.db_path), exist_ok=True)
        os.makedirs(config.backup_dir, exist_ok=True)
        self._run_migrations()

    def _get_conn(self):
        if not hasattr(self._local, 'conn') or self._local.conn is None:
            self._local.conn = sqlite3.connect(self.config.db_path, timeout=30)
            self._local.conn.row_factory = sqlite3.Row
            self._local.conn.execute("PRAGMA journal_mode=WAL")
            self._local.conn.execute("PRAGMA busy_timeout=30000")
            self._local.conn.execute("PRAGMA foreign_keys=ON")
        return self._local.conn

    @contextmanager
    def transaction(self):
        conn = self._get_conn()
        try:
            conn.execute("BEGIN IMMEDIATE")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise

    def execute(self, sql, params=()):
        conn = self._get_conn()
        cursor = conn.execute(sql, params)
        conn.commit()
        return cursor.lastrowid

    def query_one(self, sql, params=()):
        row = self._get_conn().execute(sql, params).fetchone()
        return dict(row) if row else None

    def query_all(self, sql, params=()):
        return [dict(r) for r in self._get_conn().execute(sql, params).fetchall()]

    def is_command_processed(self, player_id, command_id):
        if not command_id:
            return False
        return self.query_one(
            "SELECT 1 FROM processed_commands WHERE player_id=? AND command_id=?",
            (player_id, command_id)) is not None

    def mark_command_processed(self, player_id, command_id, result_hash=''):
        if not command_id:
            return
        self.execute(
            "INSERT OR IGNORE INTO processed_commands (player_id, command_id, result_hash) VALUES (?,?,?)",
            (player_id, command_id, result_hash))

    def _run_migrations(self):
        mdir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'migrations')
        conn = self._get_conn()
        conn.execute(
            "CREATE TABLE IF NOT EXISTS _migrations "
            "(id INTEGER PRIMARY KEY, name TEXT UNIQUE, applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
        conn.commit()
        if not os.path.isdir(mdir):
            return
        for fn in sorted(os.listdir(mdir)):
            if not fn.endswith('.sql'):
                continue
            if self.query_one("SELECT id FROM _migrations WHERE name=?", (fn,)):
                continue
            with open(os.path.join(mdir, fn)) as f:
                sql = f.read()
            try:
                with self.transaction() as c:
                    c.executescript(sql)
                    c.execute("INSERT INTO _migrations (name) VALUES (?)", (fn,))
                print(f"[DB] Migration applied: {fn}")
            except Exception as e:
                print(f"[DB] Migration FAILED {fn}: {e}")
                raise

    def backup(self):
        ts = time.strftime('%Y%m%d_%H%M%S')
        path = os.path.join(self.config.backup_dir, f"lastwar_{ts}.db")
        self._get_conn().execute("VACUUM INTO ?", (path,))
        sha = hashlib.sha256(open(path, 'rb').read()).hexdigest()
        with open(path + '.sha256', 'w') as f:
            f.write(f"{sha}  {os.path.basename(path)}\n")
        return path, sha

    def restore(self, path):
        if not os.path.exists(path):
            return False
        sha_path = path + '.sha256'
        if os.path.exists(sha_path):
            expected = open(sha_path).read().split()[0]
            actual = hashlib.sha256(open(path, 'rb').read()).hexdigest()
            if expected != actual:
                return False
        if hasattr(self._local, 'conn') and self._local.conn:
            self._local.conn.close()
            self._local.conn = None
        import shutil
        shutil.copy2(path, self.config.db_path)
        return True
