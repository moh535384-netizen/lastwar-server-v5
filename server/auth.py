"""Unified auth: PBKDF2 + SQLite sessions (survive restarts).

register() creates account + player + resources + initial buildings + starter
heroes in ONE atomic transaction. login() always finds a player profile.
"""
import hashlib
import secrets
import time


class AuthManager:
    def __init__(self, db, timeout=3600):
        self.db = db
        self.timeout = timeout
        self._mem = {}

    def register(self, username, password, player_name=None, device_id=''):
        """Register account + full player profile in one atomic transaction.

        Returns (success, message, player_id).
        """
        if not username or len(username) < 3:
            return False, "Username must be 3+ characters", None
        if not password or len(password) < 6:
            return False, "Password must be 6+ characters", None
        if player_name is None:
            player_name = username
        if self.db.query_one("SELECT id FROM accounts WHERE username=?", (username,)):
            return False, "Username already exists", None
        if self.db.query_one("SELECT id FROM players WHERE name=?", (player_name,)):
            return False, "Player name already exists", None

        salt = secrets.token_bytes(32)
        ph = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, 200000).hex()
        now = int(time.time())

        try:
            with self.db.transaction() as conn:
                cur = conn.execute(
                    "INSERT INTO accounts (username,password_hash,salt,device_id,created_at,last_login) "
                    "VALUES (?,?,?,?,datetime('now'),datetime('now'))",
                    (username, ph, salt.hex(), device_id))
                account_id = cur.lastrowid

                cur = conn.execute(
                    "INSERT INTO players (account_id,name,level,exp,created_at,last_login) "
                    "VALUES (?,?,1,0,datetime('now'),datetime('now'))",
                    (account_id, player_name))
                player_id = cur.lastrowid

                conn.execute(
                    "INSERT INTO player_resources (player_id,wood,food,iron,gold,gems,last_update) "
                    "VALUES (?,?,?,?,?,?,?)",
                    (player_id, 100000, 100000, 100000, 10000, 1000, now))

                # Initial buildings: HQ + 2 farms + 2 sawmills + 1 ironmine + wall
                initial_buildings = [
                    ('hq', 1, 0, 0, 0),
                    ('farm', 1, 10, 0, 0),
                    ('farm', 1, 20, 0, 0),
                    ('sawmill', 1, 10, 5, 0),
                    ('sawmill', 1, 20, 5, 0),
                    ('ironmine', 1, 15, 10, 0),
                    ('wall', 1, 30, 0, 0),
                ]
                for btype, level, x, y, z in initial_buildings:
                    conn.execute(
                        "INSERT INTO city_buildings "
                        "(player_id,building_type,level,position_x,position_y,position_z,state,created_at) "
                        "VALUES (?,?,?,?,?,?,'completed',datetime('now'))",
                        (player_id, btype, level, x, y, z))

                # Starter heroes (3)
                for template_id in (1, 2, 3):
                    conn.execute(
                        "INSERT OR IGNORE INTO heroes "
                        "(player_id,template_id,level,exp,star,state,created_at) "
                        "VALUES (?,?,1,0,1,'idle',datetime('now'))",
                        (player_id, template_id))

                conn.execute(
                    "INSERT INTO audit_log (player_id,action,details) "
                    "VALUES (?,'register',?)",
                    (player_id, f"account={account_id} user={username}"))

            return True, "OK", player_id
        except Exception as e:
            return False, str(e), None

    def login(self, username, password):
        """Returns (success, message, session_data). Player always exists."""
        acc = self.db.query_one("SELECT * FROM accounts WHERE username=?", (username,))
        if not acc:
            return False, "Invalid credentials", None
        if acc['banned']:
            return False, "Account banned", None
        salt = bytes.fromhex(acc['salt'])
        computed = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, 200000).hex()
        if not secrets.compare_digest(acc['password_hash'], computed):
            return False, "Invalid credentials", None

        player = self.db.query_one("SELECT * FROM players WHERE account_id=?", (acc['id'],))
        if not player:
            return False, "No player profile", None

        self.db.execute(
            "UPDATE accounts SET last_login=datetime('now'), login_count=login_count+1 WHERE id=?",
            (acc['id'],))
        self.db.execute(
            "UPDATE players SET last_login=datetime('now') WHERE id=?", (player['id'],))

        token = secrets.token_hex(32)
        expires = int(time.time()) + self.timeout
        self.db.execute(
            "INSERT INTO persistent_sessions (token,account_id,player_id,created_at,expires_at) "
            "VALUES (?,?,?,?,?)",
            (token, acc['id'], player['id'], int(time.time()), expires))

        data = {'account_id': acc['id'], 'player_id': player['id'], 'token': token}
        self._mem[token] = {**data, 'last_activity': time.time()}
        return True, "OK", data

    def login_by_token(self, token):
        """PHP-issued token works in TCP. Reads SQLite so it survives restarts."""
        if not token:
            return None
        m = self._mem.get(token)
        if m and time.time() - m['last_activity'] < self.timeout:
            m['last_activity'] = time.time()
            return m
        s = self.db.query_one(
            "SELECT * FROM persistent_sessions WHERE token=? AND expires_at > ?",
            (token, int(time.time())))
        if not s:
            return None
        data = {'account_id': s['account_id'], 'player_id': s['player_id'],
                'token': token, 'last_activity': time.time()}
        self._mem[token] = data
        return data

    def logout(self, token):
        if not token:
            return False
        self._mem.pop(token, None)
        self.db.execute("DELETE FROM persistent_sessions WHERE token=?", (token,))
        return True

    def validate(self, token):
        return self.login_by_token(token)
